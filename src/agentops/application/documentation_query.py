"""Contrato de consulta à documentação local do Python."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class DocumentationExcerpt:
    """Trecho recuperado com sua fonte e versão da documentação."""

    text: str
    source: str
    python_version: str
    url: str | None = None


class DocumentationQueryError(RuntimeError):
    """A consulta documental não pôde ser realizada."""


class DocumentationQuery(Protocol):
    """Consulta somente de leitura, a ser fornecida pela recuperação local."""

    def query(self, question: str) -> tuple[DocumentationExcerpt, ...]:
        """Retorna trechos relevantes e suas referências."""
        ...
