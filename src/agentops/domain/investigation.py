"""Modelo de domínio para um registro persistido de investigação."""

from dataclasses import dataclass
from typing import TypeAlias


StructuredResult: TypeAlias = dict[str, object] | list[object]


@dataclass(frozen=True, slots=True)
class Investigation:
    """Dados de uma investigação armazenados no histórico local."""

    id: str
    source_path: str
    status: str
    result: StructuredResult | None = None
    report_path: str | None = None
    created_at: str | None = None
