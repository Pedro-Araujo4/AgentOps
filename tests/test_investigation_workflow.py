"""Testes do fluxo com investigador e documentação controlados."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock

from agentops.application.documentation_query import DocumentationExcerpt, DocumentationQueryError
from agentops.application.investigation_workflow import InvestigationWorkflow
from agentops.application.investigator import InvestigationError
from agentops.application.log_reader import LogReadError
from agentops.domain.investigation_result import Evidence, Fact, InvestigationResult


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "application.log"
        self.result = InvestigationResult(
            facts=(Fact("Erro observado", Evidence(2, "ValueError: inválido")),),
            probable_causes=(), hypotheses=(),
        )
        self.investigator = Mock()
        self.investigator.investigate = AsyncMock(return_value=self.result)
        self.excerpt = DocumentationExcerpt("Descrição", "library/exceptions", "3.14")
        self.documentation = Mock()
        self.documentation.query.return_value = (self.excerpt,)

    async def test_complete_flow_preserves_log_and_documentation(self):
        content = "Traceback (most recent call last):\nValueError: inválido\nERROR: falha\n"
        self.path.write_text(content, encoding="utf-8")
        workflow = InvestigationWorkflow(self.investigator, self.documentation)

        result = await workflow.run(self.path)

        self.assertEqual(result.source_path, self.path)
        self.assertEqual(result.analysis.tracebacks[0].exception_type, "ValueError")
        self.assertEqual(result.analysis.errors[0].line_number, 3)
        self.assertEqual(result.investigation, self.result)
        self.assertEqual(result.documentation, (self.excerpt,))
        self.assertEqual(result.warnings, ())
        self.assertEqual([call.args[0] for call in self.documentation.query.call_args_list],
                         ["ValueError", "falha"])
        self.investigator.investigate.assert_awaited_once_with(content, documentation=(self.excerpt,))
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)

    async def test_documentation_failure_warns_and_continues(self):
        self.path.write_text("ERROR: falha", encoding="utf-8")
        self.documentation.query.side_effect = DocumentationQueryError("indisponível")
        result = await InvestigationWorkflow(self.investigator, self.documentation).run(self.path)
        self.assertEqual(result.documentation, ())
        self.assertTrue(result.warnings)
        self.investigator.investigate.assert_awaited_once_with("ERROR: falha", documentation=())

    async def test_no_explicit_errors_still_investigates(self):
        self.path.write_text("INFO: iniciado", encoding="utf-8")
        result = await InvestigationWorkflow(self.investigator, self.documentation).run(self.path)
        self.assertEqual(result.analysis.errors, ())
        self.documentation.query.assert_not_called()
        self.investigator.investigate.assert_awaited_once_with("INFO: iniciado", documentation=())

    async def test_missing_documentation_is_reported(self):
        self.path.write_text("ERROR: falha", encoding="utf-8")
        result = await InvestigationWorkflow(self.investigator).run(self.path)
        self.assertTrue(result.warnings)

    async def test_invalid_input_does_not_start_investigation(self):
        workflow = InvestigationWorkflow(self.investigator, self.documentation)
        with self.assertRaises(LogReadError):
            await workflow.run(self.path)
        self.path.write_text("  \n", encoding="utf-8")
        with self.assertRaises(ValueError):
            await workflow.run(self.path)
        self.investigator.investigate.assert_not_awaited()
        self.documentation.query.assert_not_called()

    async def test_agent_failure_is_propagated(self):
        self.path.write_text("ERROR: falha", encoding="utf-8")
        self.investigator.investigate.side_effect = InvestigationError("falha do agente")
        with self.assertRaisesRegex(InvestigationError, "falha do agente"):
            await InvestigationWorkflow(self.investigator, self.documentation).run(self.path)
