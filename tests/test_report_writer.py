"""Testes da gravação de relatórios em diretórios temporários."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agentops.application.markdown_report import render_markdown
from agentops.domain.report import InvestigationReport
from agentops.infrastructure.report_writer import save_markdown_report


class ReportWriterTests(unittest.TestCase):
    def test_creates_unique_files_without_modifying_source(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "app.log"
            source.write_text("conteúdo original", encoding="utf-8")
            report = InvestigationReport(str(source), recommendations=("Revisar entrada",))
            directory = root / "reports"
            first = save_markdown_report(report, directory)
            second = save_markdown_report(report, directory)
            self.assertNotEqual(first, second)
            self.assertEqual(first.parent, directory)
            self.assertEqual(first.suffix, ".md")
            self.assertEqual(first.read_text(encoding="utf-8"), render_markdown(report))
            self.assertEqual(source.read_text(encoding="utf-8"), "conteúdo original")

    def test_retries_collision_without_overwriting(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            existing = directory / "existing.md"
            existing.write_text("original", encoding="utf-8")
            original_open = Path.open
            attempts = 0

            def open_with_collision(path, *args, **kwargs):
                nonlocal attempts
                attempts += 1
                return original_open(existing if attempts == 1 else path, *args, **kwargs)

            with patch.object(Path, "open", open_with_collision):
                saved = save_markdown_report(InvestigationReport("app.log"), directory)
            self.assertEqual(attempts, 2)
            self.assertTrue(saved.exists())
            self.assertEqual(existing.read_text(encoding="utf-8"), "original")

    def test_propagates_filesystem_errors(self):
        with TemporaryDirectory() as temporary:
            file = Path(temporary) / "file"
            file.write_text("original", encoding="utf-8")
            with self.assertRaises(OSError):
                save_markdown_report(InvestigationReport("app.log"), file)
            self.assertEqual(file.read_text(encoding="utf-8"), "original")
