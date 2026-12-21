"""Testes de recuperação com índice temporário e embeddings determinísticos."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from llama_index.core.base.embeddings.base import BaseEmbedding

from agentops.application.agent_tools import AgentTools
from agentops.application.documentation_query import DocumentationQueryError
from agentops.infrastructure.python_corpus import PythonCorpus, PythonDocument
from agentops.infrastructure.python_documentation import PythonDocumentationQuery
from agentops.infrastructure.python_index import build_python_index


class TopicEmbedding(BaseEmbedding):
    """Representa dois assuntos por vetores conhecidos, sem acessar a rede."""

    def _get_text_embedding(self, text: str) -> list[float]:
        return [1.0, 0.0] if "list" in text.lower() else [0.0, 1.0]

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._get_text_embedding(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._get_query_embedding(query)


class PythonDocumentationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "index"
        self.model = TopicEmbedding()
        corpus = PythonCorpus((
            PythonDocument("A list stores items.", "library/stdtypes.txt",
                           "https://docs.python.org/3.14/library/stdtypes.html", "3.14"),
            PythonDocument("An exception signals an error.", "library/exceptions.txt",
                           "https://docs.python.org/3.14/library/exceptions.html", "3.14"),
        ), "3.14", "test-hash")
        build_python_index(corpus, self.directory, self.model, model_name="topics")

    def provider(self, top_k: int = 4) -> PythonDocumentationQuery:
        return PythonDocumentationQuery(self.directory, self.model, model_name="topics", top_k=top_k)

    def test_relevance_and_references(self) -> None:
        provider = self.provider(top_k=1)
        for question, source in (("list", "library/stdtypes.txt"),
                                 ("exception", "library/exceptions.txt")):
            with self.subTest(question=question):
                excerpts = provider.query(question)
                self.assertEqual(len(excerpts), 1)
                self.assertEqual(excerpts[0].source, source)
                self.assertEqual(excerpts[0].python_version, "3.14")
                self.assertEqual(excerpts[0].url,
                                 "https://docs.python.org/3.14/" + source.replace(".txt", ".html"))
                self.assertTrue(excerpts[0].text)

    def test_limit_and_read_only(self) -> None:
        before = {p.relative_to(self.directory): p.read_bytes()
                  for p in self.directory.rglob("*") if p.is_file()}
        self.assertEqual(len(self.provider(top_k=10).query("list")), 2)
        after = {p.relative_to(self.directory): p.read_bytes()
                 for p in self.directory.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_missing_index_and_wrong_model(self) -> None:
        for path, name in ((self.directory / "missing", "topics"), (self.directory, "other")):
            with self.subTest(path=path, name=name), self.assertRaises(DocumentationQueryError):
                PythonDocumentationQuery(path, self.model, model_name=name)

    def test_invalid_inputs(self) -> None:
        for top_k in (0, -1, True, 1.5):
            with self.subTest(top_k=top_k), self.assertRaises(ValueError):
                self.provider(top_k=top_k)
        provider = self.provider()
        for question in (" ", "x" * 501, None):
            with self.subTest(question=question), self.assertRaises(ValueError):
                provider.query(question)

    def test_retrieval_failure_and_incomplete_reference(self) -> None:
        provider = self.provider()
        with patch.object(provider._retriever, "retrieve", side_effect=RuntimeError("failure")):
            with self.assertRaises(DocumentationQueryError):
                provider.query("list")
        node = SimpleNamespace(metadata={"source": "missing-url.txt"})
        with patch.object(provider._retriever, "retrieve", return_value=[SimpleNamespace(node=node)]):
            with self.assertRaises(DocumentationQueryError):
                provider.query("list")

    def test_agent_tool_returns_official_reference(self) -> None:
        result = json.loads(AgentTools("log", self.provider(top_k=1)).query_python_documentation("list"))
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["excerpts"][0]["source"], "library/stdtypes.txt")
        self.assertTrue(result["excerpts"][0]["url"].startswith("https://docs.python.org/"))
