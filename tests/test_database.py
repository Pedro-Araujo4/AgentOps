"""Testes da inicialização do banco SQLite local."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from agentops.infrastructure.database import initialize_database


class InitializeDatabaseTests(unittest.TestCase):
    def test_creates_database_directory_and_initial_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "data" / "agentops.db"

            initialize_database(database_path)

            self.assertTrue(database_path.is_file())
            with closing(sqlite3.connect(database_path)) as connection, connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                self.assertIn("investigations", tables)
                self.assertIn("schema_version", tables)

                columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(investigations)")
                }
                self.assertEqual(
                    columns,
                    {
                        "id",
                        "source_path",
                        "created_at",
                        "status",
                        "result_json",
                        "report_path",
                    },
                )
                self.assertEqual(
                    connection.execute("SELECT version FROM schema_version").fetchall(),
                    [(1,)],
                )

    def test_initialization_is_repeatable_and_preserves_existing_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "agentops.db"
            initialize_database(database_path)
            with closing(sqlite3.connect(database_path)) as connection, connection:
                connection.execute(
                    "INSERT INTO investigations (id, source_path, status) "
                    "VALUES (?, ?, ?)",
                    ("investigation-1", "service.log", "pending"),
                )

            initialize_database(database_path)

            with closing(sqlite3.connect(database_path)) as connection, connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT id, source_path, status FROM investigations"
                    ).fetchall(),
                    [("investigation-1", "service.log", "pending")],
                )
                self.assertEqual(
                    connection.execute("SELECT version FROM schema_version").fetchall(),
                    [(1,)],
                )


if __name__ == "__main__":
    unittest.main()
