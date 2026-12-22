"""Converte o resultado do workflow em dados de relatório."""

from agentops.domain.investigation_result import Evidence
from agentops.domain.report import (
    InvestigationReport, ReportAssessment, ReportFinding, ReportSource,
)
from agentops.domain.workflow_result import WorkflowResult


def build_report(result: WorkflowResult) -> InvestigationReport:
    """Organiza dados já coletados sem consultar arquivos ou serviços."""
    errors = [
        ReportFinding(error.text.strip(), (Evidence(error.line_number, error.text),))
        for error in result.analysis.errors
    ]
    limitations = list(result.warnings)
    for traceback in result.analysis.tracebacks:
        if not traceback.exception_type:
            limitations.append(f"Traceback incompleto na linha {traceback.start_line}.")
            continue
        lines = traceback.text.splitlines()
        if not lines:
            continue
        evidence = Evidence(traceback.end_line, lines[-1])
        errors.append(ReportFinding(lines[-1].strip(), (evidence,)))
    errors.sort(key=lambda finding: finding.evidence[0].line)
    investigation = result.investigation
    return InvestigationReport(
        source_path=str(result.source_path),
        confirmed_errors=tuple(errors),
        observations=tuple(
            ReportFinding(fact.description, (fact.evidence,)) for fact in investigation.facts
        ),
        probable_causes=tuple(ReportAssessment(text) for text in investigation.probable_causes),
        hypotheses=tuple(ReportAssessment(text) for text in investigation.hypotheses),
        sources=tuple(
            ReportSource(item.text, item.source, item.python_version, item.url)
            for item in result.documentation
        ),
        limitations=tuple(limitations),
    )
