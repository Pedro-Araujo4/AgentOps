"""Inicialização do banco SQLite local do AgentOps."""

import sqlite3
from pathlib import Path


SCHEMA_VERSION = 1


def initialize_database(database_path: Path) -> None:
    """Cria o arquivo do banco e o esquema inicial, se ainda não existirem.

    O diretório pai também é criado quando necessário. Repetir a chamada é
    seguro: tabelas existentes são preservadas e a versão do esquema é
    registrada sem substituir versões futuras.
    """
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT (
                        strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    )
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS investigations (
                    id TEXT PRIMARY KEY,
                    source_path TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (
                        strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    ),
                    status TEXT NOT NULL,
                    result_json TEXT,
                    report_path TEXT
                )"""
            )
            connection.execute(
                "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                (SCHEMA_VERSION,),
            )
    finally:
        connection.close()
