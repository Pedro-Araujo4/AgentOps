"""Testes da interface de terminal com arquivos e banco temporários."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from agentops.domain.investigation import Investigation
from agentops.infrastructure.database import initialize_database
from agentops.infrastructure.investigation_repository import InvestigationRepository
from agentops.application.investigation_service import SavedInvestigation
from agentops.presentation.cli import inspect_file, main


class CliTests(unittest.TestCase):
    def test_file_information_and_invalid_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "app.log"
            source.write_text("Python 3.14.2\nERROR: falha", encoding="utf-8")
            self.assertEqual(inspect_file(source).detected_version, "3.14")
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["arquivo", str(source)]), 0)
                self.assertEqual(main(["arquivo", str(source.with_name("missing.log"))]), 1)
            self.assertIn("Arquivo não encontrado", output.getvalue())

    def test_history_and_search_do_not_require_gemini(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "history.db"
            initialize_database(database)
            InvestigationRepository(database).save(Investigation("abc", "app.log", "completed"))
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["--database", str(database), "historico"]), 0)
                self.assertEqual(main(["--database", str(database), "pesquisar", "app"]), 0)
            self.assertIn("abc", output.getvalue())

    def test_rejects_database_as_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "app.log"
            source.write_text("ERROR: falha", encoding="utf-8")
            with redirect_stdout(StringIO()):
                self.assertEqual(main(["--database", str(source), "investigar", str(source)]), 1)
            self.assertEqual(source.read_text(encoding="utf-8"), "ERROR: falha")

    def test_menu_can_exit(self):
        with patch("builtins.input", return_value="0"), redirect_stdout(StringIO()):
            self.assertEqual(main([]), 0)

    def test_investigate_uses_confirmed_version(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "app.log"
            source.write_text("Python 3.14.2\nERROR: falha", encoding="utf-8")
            service = Mock()

            async def run(path):
                return SavedInvestigation(Path("reports/example.md"), ())

            service.run = run
            with patch("agentops.presentation.cli._service", return_value=service) as factory:
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(main(["investigar", str(source), "--python-version", "3.14"]), 0)
            self.assertEqual(factory.call_args.args[1], "3.14")
            self.assertIn("reports", output.getvalue())
