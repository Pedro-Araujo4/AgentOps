"""Renderização de relatórios de investigação em Markdown."""

import re

from agentops.domain.report import InvestigationReport, ReportAssessment, ReportFinding


def _inline(text: str) -> str:
    """Mantém texto recebido como conteúdo literal em uma linha Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#!|])", r"\\\1", " ".join(text.splitlines()))


def _excerpt(text: str) -> list[str]:
    # Uma cerca maior que qualquer sequência do trecho evita encerrá-la antes da hora.
    longest = max((len(match.group()) for match in re.finditer(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence + "text", text, fence]


def _findings(items: tuple[ReportFinding, ...]) -> list[str]:
    lines: list[str] = []
    for item in items:
        lines.extend(["- " + _inline(item.description), ""])
        for evidence in item.evidence:
            lines.extend([f"Evidência na linha {evidence.line}", "", *_excerpt(evidence.excerpt), ""])
    return lines or ["Nenhum registro disponível.", ""]


def _assessments(items: tuple[ReportAssessment, ...]) -> list[str]:
    lines = []
    for item in items:
        reference = ""
        if item.evidence_lines:
            reference = " (linhas " + ", ".join(map(str, item.evidence_lines)) + ")"
        lines.append("- " + _inline(item.description) + reference)
    return [*(lines or ["Nenhum registro disponível."]), ""]


def render_markdown(report: InvestigationReport) -> str:
    """Converte dados já estruturados em Markdown, sem acessar arquivos."""
    lines = ["# Relatório de investigação", "", "## Origem", "", _inline(report.source_path), ""]
    for title, findings in (("Erros confirmados", report.confirmed_errors),
                            ("Observações", report.observations)):
        lines.extend(["## " + title, "", *_findings(findings)])
    for title, assessments in (("Causas prováveis", report.probable_causes),
                               ("Hipóteses", report.hypotheses)):
        lines.extend(["## " + title, "", *_assessments(assessments)])
    for title, entries, empty in (
        ("Recomendações", report.recommendations, "Nenhuma recomendação disponível."),
        ("Limitações", report.limitations, "Nenhuma limitação registrada."),
    ):
        lines.extend(["## " + title, "", *(["- " + _inline(item) for item in entries] or [empty]), ""])
    lines.extend(["## Fontes documentais", ""])
    for source in report.sources:
        lines.extend([f"- {_inline(source.source)} (Python {_inline(source.python_version)})", ""])
        if source.url:
            lines.extend(["URL: " + _inline(source.url), ""])
        lines.extend([*_excerpt(source.text), ""])
    if not report.sources:
        lines.extend(["Nenhuma fonte disponível.", ""])
    return "\n".join(lines).rstrip() + "\n"
