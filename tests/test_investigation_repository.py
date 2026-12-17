"""Testes do repositório de investigações SQLite."""

import tempfile
import sqlite3
import unittest
from pathlib import Path

from agentops.domain.investigation import Investigation
from agentops.infrastructure.database import initialize_database
from agentops.infrastructure.investigation_repository import InvestigationRepository


class InvestigationRepositoryTests(unittest.TestCase):
    def test_saves_and_recovers_investigation_by_id(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            investigation = Investigation(
                id="investigation-1",
                source_path="logs/service.log",
                status="completed",
                result={"errors": [{"type": "ValueError", "line": 12}]},
                report_path="reports/investigation-1.md",
            )

            repository.save(investigation)
            saved = repository.get_by_id("investigation-1")

        self.assertIsNotNone(saved)
        self.assertEqual(saved.id, investigation.id)
        self.assertEqual(saved.source_path, investigation.source_path)
        self.assertEqual(saved.status, investigation.status)
        self.assertEqual(saved.result, investigation.result)
        self.assertEqual(saved.report_path, investigation.report_path)
        self.assertIsNotNone(saved.created_at)

    def test_preserves_explicit_date_and_supports_optional_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            investigation = Investigation(
                id="investigation-2",
                source_path="service.txt",
                status="failed",
                created_at="2026-01-02T03:04:05Z",
            )

            repository.save(investigation)
            saved = repository.get_by_id("investigation-2")

        self.assertEqual(
            saved,
            Investigation(
                id="investigation-2",
                source_path="service.txt",
                status="failed",
                created_at="2026-01-02T03:04:05Z",
            ),
        )

    def test_returns_none_when_identifier_is_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)

            result = InvestigationRepository(database_path).get_by_id("missing")

        self.assertIsNone(result)

    def test_duplicate_identifier_is_rejected_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            original = Investigation("same-id", "first.log", "completed")
            repository.save(original)

            with self.assertRaises(sqlite3.IntegrityError):
                repository.save(Investigation("same-id", "second.log", "failed"))

            self.assertEqual(repository.get_by_id("same-id").source_path, "first.log")

    def test_lists_investigations_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            repository.save(
                Investigation("older", "old.log", "completed", created_at="2026-01-01T00:00:00Z")
            )
            repository.save(
                Investigation("newer", "new.log", "completed", created_at="2026-01-02T00:00:00Z")
            )

            listed = repository.list_all()

        self.assertEqual([item.id for item in listed], ["newer", "older"])

    def test_search_matches_identifier_and_file_name_case_insensitively(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            repository.save(Investigation("service-crash", "logs/Payment-API.LOG", "completed"))
            repository.save(Investigation("other", "logs/worker.txt", "failed"))

            by_id = repository.search("CRASH")
            by_file_name = repository.search("payment-api")

        self.assertEqual([item.id for item in by_id], ["service-crash"])
        self.assertEqual([item.id for item in by_file_name], ["service-crash"])

    def test_search_returns_empty_for_blank_or_unknown_query(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)

            self.assertEqual(repository.search("  "), [])
            self.assertEqual(repository.search("not-found"), [])

    def test_search_treats_like_wildcards_as_literal_text(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            repository = InvestigationRepository(database_path)
            repository.save(Investigation("literal_100%", "logs/a.log", "completed"))
            repository.save(Investigation("literalX100x", "logs/b.log", "completed"))

            results = repository.search("100%")

        self.assertEqual([item.id for item in results], ["literal_100%"])

    def test_history_is_available_after_reopening_database_connection(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            InvestigationRepository(database_path).save(
                Investigation("persistent", "logs/app.log", "completed")
            )

            results = InvestigationRepository(database_path).search("app.log")

        self.assertEqual([item.id for item in results], ["persistent"])


if __name__ == "__main__":
    unittest.main()
