"""Testes da gravação de resultados sem chamadas externas."""

import asyncio
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from agentops.application.error_analyzer import analyze_log
from agentops.application.investigation_service import InvestigationService
from agentops.application.investigator import InvestigationError
from agentops.domain.report import InvestigationReport
from agentops.domain.investigation_result import InvestigationResult
from agentops.domain.workflow_result import WorkflowResult
from agentops.infrastructure.database import initialize_database
from agentops.infrastructure.investigation_repository import InvestigationRepository


class InvestigationServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_saves_report_and_history_without_changing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "app.log"
            content = "ERROR: falha\n"
            source.write_text(content, encoding="utf-8")
            database = root / "history.db"
            initialize_database(database)
            repository = InvestigationRepository(database)
            workflow = Mock()
            workflow.run = AsyncMock(return_value=WorkflowResult(
                source, analyze_log(content), InvestigationResult((), (), ()), (), (),
            ))
            saved = await InvestigationService(workflow, repository, root / "reports").run(source)
            records = InvestigationRepository(database).search("app.log")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].report_path, str(saved.report_path))
            self.assertEqual(records[0].status, "completed")
            self.assertEqual(InvestigationReport.from_dict(records[0].result).source_path, str(source))
            self.assertTrue(saved.report_path.is_file())
            self.assertEqual(source.read_text(encoding="utf-8"), content)
            self.assertEqual(saved.warnings, ())

    async def test_history_failure_preserves_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "app.log"
            workflow = Mock()
            workflow.run = AsyncMock(return_value=WorkflowResult(
                source, analyze_log("ERROR: falha"), InvestigationResult((), (), ()), (), (),
            ))
            repository = Mock()
            repository.save.side_effect = sqlite3.OperationalError("indisponível")
            saved = await InvestigationService(workflow, repository, root / "reports").run(source)
            self.assertTrue(saved.report_path.is_file())
            self.assertTrue(saved.warnings)

    async def test_workflow_failure_creates_linked_report_and_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "history.db"
            initialize_database(database)
            repository = InvestigationRepository(database)
            workflow = Mock()
            workflow.run = AsyncMock(side_effect=InvestigationError("Agente indisponível"))
            service = InvestigationService(workflow, repository, root / "reports")

            with self.assertRaisesRegex(InvestigationError, "Relatório salvo"):
                await service.run(root / "app.log")

            record, = repository.list_all()
            self.assertEqual(record.status, "failed")
            self.assertIn("Agente indisponível", Path(record.report_path).read_text(encoding="utf-8"))
            self.assertIn("Agente indisponível", json.dumps(record.result, ensure_ascii=False))

    async def test_report_failure_records_failed_history_without_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "history.db"
            initialize_database(database)
            repository = InvestigationRepository(database)
            source = root / "app.log"
            workflow = Mock()
            workflow.run = AsyncMock(return_value=WorkflowResult(
                source, analyze_log("ERROR: falha"), InvestigationResult((), (), ()), (), (),
            ))
            with patch("agentops.application.investigation_service.save_markdown_report",
                       side_effect=OSError("indisponível")):
                with self.assertRaisesRegex(InvestigationError, "salvar o relatório"):
                    await InvestigationService(workflow, repository, root / "reports").run(source)
            record, = repository.list_all()
            self.assertEqual(record.status, "failed")
            self.assertIsNone(record.report_path)
            self.assertIsNotNone(record.result)

    async def test_failure_reports_unavailable_storage(self):
        workflow = Mock()
        workflow.run = AsyncMock(side_effect=ValueError("Log vazio"))
        repository = Mock()
        repository.save.side_effect = sqlite3.OperationalError("indisponível")
        with patch("agentops.application.investigation_service.save_markdown_report",
                   side_effect=OSError("indisponível")):
            with self.assertRaises(InvestigationError) as caught:
                await InvestigationService(workflow, repository).run(Path("app.log"))
        self.assertIn("Log vazio", str(caught.exception))
        self.assertIn("salvar o relatório", str(caught.exception))
        self.assertIn("registrar o histórico", str(caught.exception))

    async def test_cancellation_is_not_recorded_as_failure(self):
        workflow = Mock()
        workflow.run = AsyncMock(side_effect=asyncio.CancelledError())
        repository = Mock()
        with self.assertRaises(asyncio.CancelledError):
            await InvestigationService(workflow, repository).run(Path("app.log"))
        repository.save.assert_not_called()
