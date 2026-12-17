"""Testes do leitor de arquivos de log."""

from pathlib import Path
import tempfile
import unittest

from agentops.application.log_reader import LogContent, LogReadError, read_log_file


class ReadLogFileTests(unittest.TestCase):
    def test_reads_log_and_preserves_source_and_content(self):
        for suffix in (".log", ".txt"):
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / f"application{suffix}"
                original = "Traceback (most recent call last):\nValueError: inválido\n"
                path.write_text(original, encoding="utf-8")

                result = read_log_file(path)

                self.assertEqual(
                    result,
                    LogContent(source_path=path, content=original, encoding="utf-8"),
                )
                self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "application.log"
            path.write_bytes(b"\xef\xbb\xbfErro: falha\n")

            result = read_log_file(path)

        self.assertEqual(result.content, "Erro: falha\n")
        self.assertEqual(result.encoding, "utf-8")

    def test_reports_invalid_utf8_with_original_cause(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "application.txt"
            path.write_bytes(b"\xff\xfe\xfa")

            with self.assertRaises(LogReadError) as error:
                read_log_file(path)

        self.assertIsInstance(error.exception.__cause__, UnicodeDecodeError)

    def test_reports_io_error_with_original_cause(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.log"

            with self.assertRaises(LogReadError) as error:
                read_log_file(path)

        self.assertIsInstance(error.exception.__cause__, OSError)

    def test_rejects_unsupported_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "application.csv"
            path.write_text("a,b\n", encoding="utf-8")

            with self.assertRaisesRegex(LogReadError, r"\.log ou \.txt"):
                read_log_file(path)


if __name__ == "__main__":
    unittest.main()
