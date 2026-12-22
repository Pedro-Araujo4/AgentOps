"""Coordenação das etapas de uma investigação de log."""

import asyncio
from pathlib import Path

from agentops.application.documentation_query import (
    DocumentationExcerpt,
    DocumentationQuery,
    DocumentationQueryError,
)
from agentops.application.error_analyzer import LogAnalysis, analyze_log
from agentops.application.investigator import Investigator
from agentops.application.log_reader import read_log_file
from agentops.domain.workflow_result import WorkflowResult


class InvestigationWorkflow:
    """Coordena a leitura, a consulta documental e o agente investigador."""

    def __init__(
        self, investigator: Investigator, documentation: DocumentationQuery | None = None,
    ) -> None:
        self._investigator = investigator
        self._documentation = documentation

    async def run(self, path: Path) -> WorkflowResult:
        """Investiga um arquivo sem modificar sua origem.

        Erros de leitura e do agente são propagados. Falhas documentais são
        registradas como avisos para permitir a continuação da investigação.
        """
        log = await asyncio.to_thread(read_log_file, path)
        if not log.content.strip():
            raise ValueError("O conteúdo do log não pode estar vazio.")
        analysis = analyze_log(log.content)
        excerpts, warnings = await self._retrieve_documentation(analysis)
        investigation = await self._investigator.investigate(
            log.content, documentation=excerpts,
        )
        return WorkflowResult(log.source_path, analysis, investigation, excerpts, warnings)

    async def _retrieve_documentation(
        self, analysis: LogAnalysis,
    ) -> tuple[tuple[DocumentationExcerpt, ...], tuple[str, ...]]:
        queries = _documentation_queries(analysis)
        if self._documentation is None:
            return (), ("Documentação Python não configurada.",)

        excerpts: dict[DocumentationExcerpt, None] = {}
        warnings: list[str] = []
        for query in queries:
            try:
                results = await asyncio.to_thread(self._documentation.query, query)
            except DocumentationQueryError:
                warnings.append(f"Não foi possível consultar a documentação para {query}.")
                continue
            for excerpt in results:
                excerpts[excerpt] = None
        return tuple(excerpts), tuple(warnings)


def _documentation_queries(analysis: LogAnalysis) -> tuple[str, ...]:
    """Gera consultas curtas e únicas a partir dos erros reconhecidos."""
    queries = [item.exception_type for item in analysis.tracebacks if item.exception_type]
    queries.extend(item.message for item in analysis.errors if item.message.strip())
    return tuple(dict.fromkeys(query.strip()[:500] for query in queries if query.strip()))
