"""Testes locais da preparação da documentação."""

import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts.prepare_python_docs import prepare_corpus


class PreparePythonDocsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.archive = self.directory / "docs.zip"
        self.manifest = {
            "python_version": "3.14",
            "source_url": "https://example.invalid/docs.zip",
            "archive": "docs.zip",
            "archive_root": "python-3.14-docs-text",
        }
        self.write_archive()

    def write_archive(self, extra: str | None = None) -> None:
        with ZipFile(self.archive, "w") as archive:
            for name in ("contents.txt", "license.txt", "copyright.txt", "library/example.txt"):
                archive.writestr(f"python-3.14-docs-text/{name}", name)
            if extra:
                archive.writestr(extra, "example")
        self.manifest["sha256"] = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def test_extract_and_repeat(self) -> None:
        result = prepare_corpus(self.directory)
        self.assertEqual((result / "library/example.txt").read_text(), "library/example.txt")
        self.assertEqual(prepare_corpus(self.directory), result)

    def test_changed_archive_is_rejected(self) -> None:
        self.archive.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            prepare_corpus(self.directory)

    def test_changed_extraction_is_rejected(self) -> None:
        result = prepare_corpus(self.directory)
        (result / "contents.txt").write_text("changed")
        with self.assertRaisesRegex(ValueError, "extração"):
            prepare_corpus(self.directory)

    def test_wrong_version_is_rejected(self) -> None:
        self.manifest["python_version"] = "3.13"
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, "3.14"):
            prepare_corpus(self.directory)

    def test_unexpected_archive_path_is_rejected(self) -> None:
        self.write_archive("python-3.14-docs-text/../outside.txt")
        with self.assertRaisesRegex(ValueError, "caminho"):
            prepare_corpus(self.directory)
        self.assertFalse((self.directory / "extracted").exists())

    def test_download_missing_archive(self) -> None:
        data = self.archive.read_bytes()
        self.archive.unlink()
        with patch("scripts.prepare_python_docs.urlopen", return_value=io.BytesIO(data)):
            result = prepare_corpus(self.directory, download=True)
        self.assertTrue((result / "contents.txt").is_file())

    def test_download_with_different_hash_is_rejected(self) -> None:
        self.archive.unlink()
        with patch("scripts.prepare_python_docs.urlopen", return_value=io.BytesIO(b"changed")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                prepare_corpus(self.directory, download=True)
        self.assertFalse(self.archive.exists())


if __name__ == "__main__":
    unittest.main()
