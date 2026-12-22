"""Testes da gravação de resultados sem chamadas externas."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

from agentops.application.error_analyzer import analyze_log
from agentops.application.investigation_service import InvestigationService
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
