"""Testes das consultas disponíveis ao agente."""

import json
import unittest
from unittest.mock import Mock

from agentops.application.agent_tools import AgentTools
from agentops.application.documentation_query import (
    DocumentationExcerpt,
    DocumentationQueryError,
)


class AgentToolsTests(unittest.TestCase):
    def test_excerpt_preserves_line_numbers_and_text(self):
        tools = AgentTools("INFO: início\nERROR: falha\nfim\n")
        result = json.loads(tools.get_log_excerpt(2, 3))
        self.assertEqual(result["lines"], [
            {"line": 2, "text": "ERROR: falha"}, {"line": 3, "text": "fim"},
        ])

    def test_excerpt_rejects_invalid_ranges(self):
        tools = AgentTools("linha\n" * 101)
        for start, end in ((0, 1), (2, 1), (1, 102), (1, 101), (True, 1), (1, "2")):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                tools.get_log_excerpt(start, end)

    def test_analysis_uses_existing_line_references(self):
        result = json.loads(AgentTools("INFO: ok\nERROR: falha").analyze_current_log())
        self.assertEqual(result["errors"][0]["line_number"], 2)
        self.assertEqual(result["errors"][0]["message"], "falha")

    def test_documentation_returns_source_and_version(self):
        provider = Mock()
        provider.query.return_value = (
            DocumentationExcerpt("Descrição", "library/exceptions", "3.14"),
        )
        result = json.loads(AgentTools("log", provider).query_python_documentation(" ValueError "))
        provider.query.assert_called_once_with("ValueError")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["excerpts"][0]["source"], "library/exceptions")
        self.assertEqual(result["excerpts"][0]["python_version"], "3.14")

    def test_documentation_unavailable_and_failure(self):
        self.assertEqual(json.loads(AgentTools("log").query_python_documentation("erro"))["status"],
                         "unavailable")
        provider = Mock()
        provider.query.side_effect = DocumentationQueryError("falha")
        self.assertEqual(json.loads(AgentTools("log", provider).query_python_documentation("erro"))["status"],
                         "error")

    def test_documentation_rejects_invalid_queries(self):
        for query in (" ", "x" * 501, None):
            with self.subTest(query=query), self.assertRaises(ValueError):
                AgentTools("log").query_python_documentation(query)
