"""Testes locais da leitura do corpus Python."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from agentops.infrastructure.python_corpus import CorpusError, load_python_corpus


class PythonCorpusTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.archive = self.directory / "docs.zip"
        self.write_corpus()

    def write_corpus(self, extra: str | None = None) -> None:
        with ZipFile(self.archive, "w") as archive:
            archive.writestr("docs/library/os.txt", "Operating system interfaces.")
            archive.writestr("docs/license.txt", "License")
            archive.writestr("docs/copyright.txt", "Copyright")
            if extra:
                archive.writestr(extra, "Unexpected")
        manifest = {
            "python_version": "3.14", "archive": "docs.zip", "archive_root": "docs",
            "documentation_url": "https://docs.python.org/3.14/",
            "sha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
        }
        (self.directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_loads_documents_with_source_and_version(self) -> None:
        corpus = load_python_corpus(self.directory)
        self.assertEqual(corpus.python_version, "3.14")
        self.assertEqual(len(corpus.documents), 1)
        document = corpus.documents[0]
        self.assertEqual(document.source, "library/os.txt")
        self.assertEqual(document.url, "https://docs.python.org/3.14/library/os.html")
        self.assertEqual(document.python_version, "3.14")

    def test_rejects_changed_archive(self) -> None:
        self.archive.write_bytes(b"changed")
        with self.assertRaisesRegex(CorpusError, "SHA-256"):
            load_python_corpus(self.directory)

    def test_rejects_unexpected_paths(self) -> None:
        self.write_corpus("docs/../unexpected.txt")
        with self.assertRaisesRegex(CorpusError, "caminho"):
            load_python_corpus(self.directory)

    def test_missing_manifest_is_reported(self) -> None:
        (self.directory / "manifest.json").unlink()
        with self.assertRaises(CorpusError):
            load_python_corpus(self.directory)
