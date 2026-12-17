"""Repositório SQLite para persistência de investigações."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from agentops.domain.investigation import Investigation


class InvestigationRepository:
    """Salva, lista e pesquisa investigações persistidas."""

    def __init__(self, database_path: Path) -> None:
        self._database_path = Path(database_path)

    def save(self, investigation: Investigation) -> None:
        """Insere uma investigação, preservando a data padrão do esquema."""
        result_json = (
            json.dumps(investigation.result, ensure_ascii=False)
            if investigation.result is not None
            else None
        )
        with closing(sqlite3.connect(self._database_path)) as connection, connection:
            if investigation.created_at is None:
                connection.execute(
                    """INSERT INTO investigations
                       (id, source_path, status, result_json, report_path)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        investigation.id,
                        investigation.source_path,
                        investigation.status,
                        result_json,
                        investigation.report_path,
                    ),
                )
            else:
                connection.execute(
                    """INSERT INTO investigations
                       (id, source_path, created_at, status, result_json, report_path)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        investigation.id,
                        investigation.source_path,
                        investigation.created_at,
                        investigation.status,
                        result_json,
                        investigation.report_path,
                    ),
                )

    def get_by_id(self, investigation_id: str) -> Investigation | None:
        """Retorna a investigação identificada, ou ``None`` se não existir."""
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """SELECT id, source_path, created_at, status, result_json, report_path
                   FROM investigations WHERE id = ?""",
                (investigation_id,),
            ).fetchone()

        return self._to_investigation(row) if row is not None else None

    def list_all(self) -> list[Investigation]:
        """Lista todas as investigações, da mais recente para a mais antiga."""
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT id, source_path, created_at, status, result_json, report_path
                   FROM investigations
                   ORDER BY created_at DESC, id ASC"""
            ).fetchall()

        return [self._to_investigation(row) for row in rows]

    def search(self, query: str) -> list[Investigation]:
        """Pesquisa por trecho do identificador ou caminho/nome do arquivo.

        A busca ignora diferenças entre maiúsculas e minúsculas. Caracteres
        ``%`` e ``_`` informados pelo usuário são tratados literalmente.
        """
        term = query.strip()
        if not term:
            return []

        escaped_term = (
            term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped_term}%"
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT id, source_path, created_at, status, result_json, report_path
                   FROM investigations
                   WHERE id LIKE ? ESCAPE '\\' COLLATE NOCASE
                      OR source_path LIKE ? ESCAPE '\\' COLLATE NOCASE
                   ORDER BY created_at DESC, id ASC""",
                (pattern, pattern),
            ).fetchall()

        return [self._to_investigation(row) for row in rows]

    @staticmethod
    def _to_investigation(row: sqlite3.Row) -> Investigation:
        result = json.loads(row["result_json"]) if row["result_json"] is not None else None
        return Investigation(
            id=row["id"],
            source_path=row["source_path"],
            status=row["status"],
            result=result,
            report_path=row["report_path"],
            created_at=row["created_at"],
        )
