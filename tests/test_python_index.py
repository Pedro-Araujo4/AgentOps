"""Testes do índice usando embeddings simulados, sem chamadas à API."""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from llama_index.core.embeddings import MockEmbedding

from agentops.infrastructure.python_corpus import PythonCorpus, PythonDocument
from agentops.infrastructure.python_index import (
    ChunkSettings, PythonIndexError, build_python_index, create_gemini_embedding,
    load_python_index, make_nodes,
)


class PythonIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "index"
        document = PythonDocument("First sentence. Second sentence. " * 20,
                                  "library/example.txt", "https://docs.python.org/3.14/", "3.14")
        self.corpus = PythonCorpus((document,), "3.14", "test-hash")
        self.model = MockEmbedding(embed_dim=8)
        self.chunks = ChunkSettings(size=12, overlap=2)

    def build(self, **kwargs: object) -> None:
        build_python_index(self.corpus, self.directory, self.model, model_name="mock",
                           chunks=self.chunks, **kwargs)

    def test_chunks_preserve_metadata_and_stable_ids(self) -> None:
        nodes = make_nodes(self.corpus, self.chunks)
        self.assertGreater(len(nodes), 1)
        self.assertEqual(nodes[0].metadata["source"], "library/example.txt")
        self.assertEqual(nodes[0].metadata["python_version"], "3.14")
        self.assertEqual(nodes[0].id_, make_nodes(self.corpus, self.chunks)[0].id_)

    def test_persist_load_and_rebuild(self) -> None:
        self.build()
        loaded = load_python_index(self.directory, self.model, model_name="mock")
        self.assertTrue(loaded.index_struct.nodes_dict)
        self.build()
        self.build(rebuild=True)
        self.assertTrue(load_python_index(self.directory, self.model, model_name="mock").index_struct.nodes_dict)

    def test_changed_configuration_requires_rebuild(self) -> None:
        self.build()
        with self.assertRaisesRegex(PythonIndexError, "Reconstrua|reconstruir"):
            load_python_index(self.directory, self.model, model_name="other")
        with self.assertRaisesRegex(PythonIndexError, "reconstruir"):
            build_python_index(self.corpus, self.directory, self.model, model_name="other")

    def test_failed_rebuild_preserves_previous_index(self) -> None:
        self.build()
        with patch("agentops.infrastructure.python_index.make_nodes", side_effect=ValueError("failure")):
            with self.assertRaises(PythonIndexError):
                self.build(rebuild=True)
        self.assertTrue(load_python_index(self.directory, self.model, model_name="mock").index_struct.nodes_dict)

    def test_existing_unrelated_directory_is_not_overwritten(self) -> None:
        self.directory.mkdir()
        marker = self.directory / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaises(PythonIndexError):
            self.build(rebuild=True)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_invalid_chunk_settings(self) -> None:
        with self.assertRaises(ValueError):
            ChunkSettings(size=10, overlap=10)

    def test_gemini_adapter_with_simulated_response(self) -> None:
        with patch("google.genai.Client") as client:
            client.return_value.models.embed_content.return_value = SimpleNamespace(
                embeddings=[SimpleNamespace(values=[0.1, 0.2])],
            )
            model = create_gemini_embedding("test-key")
            self.assertEqual(model.get_text_embedding_batch(["Example"]), [[0.1, 0.2]])
            call = client.return_value.models.embed_content.call_args
            self.assertEqual(call.kwargs["model"], "gemini-embedding-001")
            self.assertEqual(call.kwargs["config"].task_type, "RETRIEVAL_DOCUMENT")
