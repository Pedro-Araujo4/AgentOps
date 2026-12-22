"""Coordena a investigação e a persistência dos resultados da CLI."""

from dataclasses import dataclass
from pathlib import Path
import sqlite3
from uuid import uuid4

from agentops.application.investigation_workflow import InvestigationWorkflow
from agentops.application.report_builder import build_report
from agentops.domain.investigation import Investigation
from agentops.infrastructure.investigation_repository import InvestigationRepository
from agentops.infrastructure.report_writer import save_markdown_report


@dataclass(frozen=True, slots=True)
class SavedInvestigation:
    """Caminho do relatório e avisos após a execução."""

    report_path: Path
    warnings: tuple[str, ...]


class InvestigationService:
    """Executa o fluxo e registra o relatório no histórico local."""

    def __init__(
        self, workflow: InvestigationWorkflow, repository: InvestigationRepository,
        reports_directory: Path = Path("reports"),
    ) -> None:
        self._workflow = workflow
        self._repository = repository
        self._reports_directory = reports_directory

    async def run(self, path: Path) -> SavedInvestigation:
        result = await self._workflow.run(path)
        report = build_report(result)
        report_path = save_markdown_report(report, self._reports_directory)
        warnings = list(result.warnings)
        try:
            self._repository.save(Investigation(
                id=uuid4().hex, source_path=str(result.source_path), status="completed",
                result=report.to_dict(), report_path=str(report_path),
            ))
        except (sqlite3.Error, OSError):
            warnings.append("O relatório foi salvo, mas não foi possível registrar o histórico.")
        return SavedInvestigation(report_path, tuple(warnings))
