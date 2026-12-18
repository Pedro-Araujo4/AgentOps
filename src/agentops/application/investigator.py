"""Contrato da investigação de contexto de log."""

from typing import Protocol

from agentops.domain.investigation_result import InvestigationResult


class InvestigationError(RuntimeError):
    """Falha ao obter uma investigação válida do agente."""


class Investigator(Protocol):
    """Investiga texto já carregado, sem acessar o arquivo de origem."""

    async def investigate(self, context: str) -> InvestigationResult:
        """Retorna fatos, causas prováveis e hipóteses para o contexto."""
        ...
