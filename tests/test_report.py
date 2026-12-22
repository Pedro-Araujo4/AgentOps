"""Testes do contrato e da conversão de relatórios sem serviços externos."""

import json
from pathlib import Path
import unittest

from agentops.application.documentation_query import DocumentationExcerpt
from agentops.application.error_analyzer import analyze_log
from agentops.application.report_builder import build_report
from agentops.domain.investigation_result import Evidence, Fact, InvestigationResult
from agentops.domain.report import (
    InvalidReport, InvestigationReport, ReportAssessment, ReportFinding, ReportSource,
)
from agentops.domain.workflow_result import WorkflowResult


class ReportTests(unittest.TestCase):
    def test_build_preserves_categories_and_references(self):
        log = "ERROR: falha inicial\nTraceback (most recent call last):\nValueError: inválido"
        workflow = WorkflowResult(
            Path("app.log"), analyze_log(log),
            InvestigationResult(
                (Fact("Falha registrada", Evidence(1, "falha inicial")),),
                ("Entrada incorreta",), ("Configuração incompleta",),
            ),
            (DocumentationExcerpt("Descrição", "library/exceptions", "3.14", "https://docs.python.org/3.14/"),),
            ("Consulta parcial",),
        )
        report = build_report(workflow)
        self.assertEqual([item.evidence[0].line for item in report.confirmed_errors], [1, 3])
        self.assertEqual(report.observations[0].description, "Falha registrada")
        self.assertEqual(report.probable_causes, (ReportAssessment("Entrada incorreta"),))
        self.assertEqual(report.hypotheses, (ReportAssessment("Configuração incompleta"),))
        self.assertEqual(report.sources[0].python_version, "3.14")
        self.assertEqual(report.limitations, ("Consulta parcial",))
        self.assertEqual(report.recommendations, ())
        report.validate_evidence(log)
        restored = InvestigationReport.from_dict(json.loads(json.dumps(report.to_dict())))
        self.assertEqual(restored, report)

    def test_incomplete_traceback_is_a_limitation(self):
        log = "Traceback (most recent call last):\n  File \"app.py\", line 1"
        workflow = WorkflowResult(Path("app.log"), analyze_log(log), InvestigationResult((), (), ()), (), ())
        report = build_report(workflow)
        self.assertEqual(report.confirmed_errors, ())
        self.assertIn("linha 1", report.limitations[0])

    def test_empty_results_and_recommendations(self):
        report = InvestigationReport("app.log", recommendations=("Revisar entrada",))
        self.assertEqual(InvestigationReport.from_dict(report.to_dict()), report)
        report.validate_evidence("")

    def test_invalid_fields_are_rejected(self):
        for create in (
            lambda: InvestigationReport(" "),
            lambda: InvestigationReport("app.log", schema_version=2),
            lambda: InvestigationReport("app.log", schema_version=True),
            lambda: ReportFinding("Erro", ()),
            lambda: ReportFinding("Erro", (Evidence(0, "texto"),)),
            lambda: ReportFinding("Erro", (Evidence(1, " "),)),
            lambda: ReportAssessment("Possível", (True,)),
            lambda: ReportSource("texto", "", "3.14"),
            lambda: InvestigationReport("app.log", recommendations=("",)),
        ):
            with self.subTest(create=create), self.assertRaises(InvalidReport):
                create()

    def test_evidence_is_checked_against_log(self):
        report = InvestigationReport("app.log", confirmed_errors=(ReportFinding("Erro", (Evidence(2, "falha"),)),))
        for log in ("falha", "info\noutra mensagem"):
            with self.subTest(log=log), self.assertRaises(InvalidReport):
                report.validate_evidence(log)
        assessment = InvestigationReport("app.log", hypotheses=(ReportAssessment("Possível", (3,)),))
        with self.assertRaises(InvalidReport):
            assessment.validate_evidence("linha")

    def test_invalid_json_data_is_rejected(self):
        valid = InvestigationReport("app.log").to_dict()
        for data in (None, {}, {**valid, "extra": 1}, {**valid, "hypotheses": "texto"},
                     {**valid, "confirmed_errors": [{"description": "Erro", "evidence": [{}]}]},
                     {**valid, "sources": [None]}, {**valid, "schema_version": 99}):
            with self.subTest(data=data), self.assertRaises(InvalidReport):
                InvestigationReport.from_dict(data)
