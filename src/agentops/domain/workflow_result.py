"""Resultado consolidado de uma execução do fluxo de investigação."""

from dataclasses import dataclass
from pathlib import Path

from agentops.application.documentation_query import DocumentationExcerpt
from agentops.application.error_analyzer import LogAnalysis
from agentops.domain.investigation_result import InvestigationResult


@dataclass(frozen=True, slots=True)
class WorkflowResult:
    """Reúne as evidências, a investigação e as fontes recuperadas."""

    source_path: Path
    analysis: LogAnalysis
    investigation: InvestigationResult
    documentation: tuple[DocumentationExcerpt, ...]
    warnings: tuple[str, ...]
