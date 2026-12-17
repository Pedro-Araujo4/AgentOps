"""Testes para a análise determinística de erros em logs."""

import unittest

from agentops.application.error_analyzer import analyze_log


class AnalyzeLogTests(unittest.TestCase):
    def test_extracts_traceback_exception_frames_and_source_lines(self):
        content = (
            "INFO inicial\n"
            "Traceback (most recent call last):\n"
            '  File "app.py", line 17, in run\n'
            "    run_task()\n"
            "ValueError: entrada inválida\n"
            "INFO final\n"
        )

        result = analyze_log(content)

        self.assertEqual(len(result.tracebacks), 1)
        traceback = result.tracebacks[0]
        self.assertEqual((traceback.start_line, traceback.end_line), (2, 5))
        self.assertEqual(traceback.exception_type, "ValueError")
        self.assertEqual(traceback.message, "entrada inválida")
        self.assertEqual(traceback.text, "\n".join(content.splitlines()[1:5]))
        self.assertEqual(
            traceback.frames[0].file_path,
            "app.py",
        )
        self.assertEqual(traceback.frames[0].line_number, 17)
        self.assertEqual(traceback.frames[0].source_line, 3)
        self.assertEqual(result.errors, ())

    def test_extracts_multiple_tracebacks_and_exception_without_message(self):
        content = (
            "Traceback (most recent call last):\nRuntimeError: falhou\n"
            "Traceback (most recent call last):\nKeyboardInterrupt\n"
        )

        result = analyze_log(content)

        self.assertEqual([item.exception_type for item in result.tracebacks], [
            "RuntimeError",
            "KeyboardInterrupt",
        ])
        self.assertEqual(result.tracebacks[1].message, "")

    def test_extracts_explicit_error_markers_outside_tracebacks(self):
        content = "INFO ok\nERROR: conexão recusada\nfalha ERRO - disco cheio\n"

        result = analyze_log(content)

        self.assertEqual(
            [(error.line_number, error.marker, error.message) for error in result.errors],
            [(2, "ERROR", "conexão recusada"), (3, "ERRO", "disco cheio")],
        )

    def test_preserves_incomplete_traceback_as_evidence(self):
        content = (
            "Traceback (most recent call last):\n"
            '  File "app.py", line 3\n'
            "ERROR: continuação interrompida\n"
        )

        result = analyze_log(content)

        self.assertEqual(len(result.tracebacks), 1)
        self.assertIsNone(result.tracebacks[0].exception_type)
        self.assertEqual(result.tracebacks[0].end_line, 2)
        self.assertEqual(result.errors[0].line_number, 3)

    def test_returns_empty_result_for_log_without_explicit_errors(self):
        self.assertEqual(analyze_log("INFO startup\nprocess ready\n").tracebacks, ())
        self.assertEqual(analyze_log("INFO startup\nprocess ready\n").errors, ())


if __name__ == "__main__":
    unittest.main()
