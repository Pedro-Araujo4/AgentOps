"""Testes da apresentação Markdown de relatórios."""

import unittest

from agentops.application.markdown_report import render_markdown
from agentops.domain.investigation_result import Evidence
from agentops.domain.report import (
    InvestigationReport, ReportAssessment, ReportFinding, ReportSource,
)


class MarkdownReportTests(unittest.TestCase):
    def test_renders_all_sections_and_evidence(self):
        report = InvestigationReport(
            "app.log",
            confirmed_errors=(ReportFinding("ValueError", (Evidence(12, "erro literal"),)),),
            observations=(ReportFinding("Falha", (Evidence(13, "falha"),)),),
            probable_causes=(ReportAssessment("Entrada inválida", (12,)),),
            hypotheses=(ReportAssessment("Configuração"),),
            recommendations=("Revisar entrada",),
            sources=(ReportSource("Descrição", "library/exceptions", "3.14", "https://docs.python.org/"),),
            limitations=("Consulta parcial",),
        )
        result = render_markdown(report)
        for expected in ("# Relatório de investigação", "app.log", "## Erros confirmados",
                         "linha 12", "erro literal", "## Observações", "linhas 12",
                         "## Causas prováveis", "## Hipóteses", "Revisar entrada",
                         "Consulta parcial", "library/exceptions", "3.14", "https://docs.python.org/"):
            with self.subTest(expected=expected):
                self.assertIn(expected, result)
        self.assertTrue(result.endswith("\n"))

    def test_empty_sections_are_explicit(self):
        result = render_markdown(InvestigationReport("app.log"))
        self.assertIn("Nenhuma recomendação disponível.", result)
        self.assertIn("Nenhuma limitação registrada.", result)
        self.assertIn("Nenhuma fonte disponível.", result)

    def test_preserves_literal_excerpts_and_escapes_formatting(self):
        report = InvestigationReport(
            "[app].log\n# título", confirmed_errors=(
                ReportFinding("*erro*", (Evidence(1, "``` código ```"),)),
            ),
        )
        result = render_markdown(report)
        self.assertIn(r"\[app\].log \# título", result)
        self.assertIn(r"\*erro\*", result)
        self.assertIn("````text\n``` código ```\n````", result)
