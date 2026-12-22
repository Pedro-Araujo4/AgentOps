"""Testes do agente e do formato de resposta, sem chamadas ao Gemini."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from llama_index.core.llms import ChatMessage, ChatResponse

from agentops.application.config import Settings
from agentops.application.documentation_query import DocumentationExcerpt
from agentops.application.investigator import InvestigationError
from agentops.domain.investigation_result import (
    InvalidInvestigationResult,
    parse_investigation_result,
)
from agentops.infrastructure.llama_investigator import LlamaInvestigator


LOG = "INFO: iniciado\nERROR: FileNotFoundError: config.json"
RESULT = {
    "facts": [{"description": "Arquivo não encontrado", "evidence": {
        "line": 2, "excerpt": "FileNotFoundError: config.json",
    }}],
    "probable_causes": ["O caminho pode estar incorreto."],
    "hypotheses": ["O arquivo pode não ter sido criado."],
}


class ResultTests(unittest.TestCase):
    def test_valid_result_preserves_evidence(self):
        result = parse_investigation_result(json.dumps(RESULT), LOG)
        self.assertEqual(result.facts[0].evidence.line, 2)
        self.assertEqual(result.facts[0].evidence.excerpt, "FileNotFoundError: config.json")
        self.assertEqual(len(result.probable_causes), 1)
        self.assertEqual(len(result.hypotheses), 1)

    def test_invalid_formats_and_evidence_are_rejected(self):
        for response in (
            "", "[]", "{}",
            json.dumps({**RESULT, "facts": [{"description": "Erro", "evidence": {
                "line": 1, "excerpt": "FileNotFoundError",
            }}]}),
            json.dumps({**RESULT, "hypotheses": [""]}),
        ):
            with self.subTest(response=response), self.assertRaises(InvalidInvestigationResult):
                parse_investigation_result(response, LOG)


class InvestigatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        client = patch("google.genai.Client").start()
        client.return_value.models.get.return_value = SimpleNamespace(
            input_token_limit=200000, output_token_limit=8192,
        )
        self.addCleanup(patch.stopall)

    @patch("agentops.infrastructure.gemini_client.GoogleGenAI.achat_with_tools")
    async def test_agent_returns_structured_result_with_read_tools(self, chat):
        chat.return_value = ChatResponse(message=ChatMessage(
            role="assistant", content=json.dumps(RESULT),
        ))
        investigator = LlamaInvestigator(Settings(google_api_key="test-key"))
        result = await investigator.investigate(LOG)
        self.assertEqual(result.facts[0].evidence.line, 2)
        tools = chat.await_args.kwargs["tools"]
        self.assertEqual({tool.metadata.name for tool in tools}, {
            "get_log_excerpt", "analyze_current_log", "query_python_documentation",
        })

    @patch("agentops.infrastructure.gemini_client.GoogleGenAI.achat_with_tools")
    async def test_invalid_response_and_service_failure(self, chat):
        investigator = LlamaInvestigator(Settings(google_api_key="test-key"))
        chat.return_value = ChatResponse(message=ChatMessage(role="assistant", content="inválido"))
        with self.assertRaisesRegex(InvestigationError, "Resposta inválida"):
            await investigator.investigate(LOG)
        chat.side_effect = RuntimeError("detalhe externo")
        with self.assertRaisesRegex(InvestigationError, "Não foi possível") as caught:
            await investigator.investigate(LOG)
        self.assertNotIn("detalhe externo", str(caught.exception))

    @patch("agentops.infrastructure.llama_investigator.FunctionAgent")
    async def test_documentation_is_separate_from_log_evidence(self, agent):
        agent.return_value.run = AsyncMock(return_value=SimpleNamespace(
            response=SimpleNamespace(content=json.dumps(RESULT)),
        ))
        excerpt = DocumentationExcerpt("Descrição", "library/exceptions", "3.14")
        investigator = LlamaInvestigator(Settings(google_api_key="test-key"))
        result = await investigator.investigate(LOG, documentation=(excerpt,))
        message = agent.return_value.run.await_args.kwargs["user_msg"]
        payload = json.loads(message.split("\n", 1)[1])
        self.assertEqual(payload["log"], LOG)
        self.assertEqual(payload["documentation"][0]["source"], "library/exceptions")
        self.assertEqual(result.facts[0].evidence.line, 2)

    async def test_empty_context_is_rejected(self):
        investigator = LlamaInvestigator(Settings(google_api_key="test-key"))
        with self.assertRaises(ValueError):
            await investigator.investigate(" ")
