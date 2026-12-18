"""Criação e persistência local do índice da documentação Python."""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4

from llama_index.core import StorageContext, VectorStoreIndex, load_index_from_storage
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode

from agentops.infrastructure.python_corpus import PythonCorpus

DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
INDEX_FORMAT_VERSION = 1
MANIFEST_NAME = "agentops-index.json"


class PythonIndexError(RuntimeError):
    """O índice não pôde ser criado ou carregado com segurança."""


@dataclass(frozen=True, slots=True)
class ChunkSettings:
    """Limites aproximados em palavras para a divisão local."""

    size: int = 384
    overlap: int = 48

    def __post_init__(self) -> None:
        if self.size <= 0 or not 0 <= self.overlap < self.size:
            raise ValueError("A sobreposição deve ser menor que o tamanho do trecho.")


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])(?=\s)", text)


def make_nodes(corpus: PythonCorpus, chunks: ChunkSettings) -> list[TextNode]:
    """Divide os documentos e preserva a origem em cada trecho."""
    splitter = SentenceSplitter(
        chunk_size=chunks.size, chunk_overlap=chunks.overlap,
        tokenizer=_words, chunking_tokenizer_fn=_sentences,
    )
    nodes = []
    for document in corpus.documents:
        for number, text in enumerate(splitter.split_text(document.text)):
            if not text.strip():
                continue
            metadata = {
                "source": document.source,
                "url": document.url,
                "python_version": document.python_version,
                "chunk": number,
            }
            identity = f"{document.python_version}:{document.source}:{number}"
            nodes.append(TextNode(
                id_=hashlib.sha256(identity.encode()).hexdigest(), text=text,
                metadata=metadata, excluded_embed_metadata_keys=list(metadata),
            ))
    return nodes


def _manifest(corpus: PythonCorpus, model_name: str, chunks: ChunkSettings) -> dict:
    return {
        "format_version": INDEX_FORMAT_VERSION,
        "python_version": corpus.python_version,
        "corpus_sha256": corpus.sha256,
        "embedding_model": model_name,
        "chunks": asdict(chunks),
        "tokenizer": "whitespace-v1",
    }


def _read_manifest(directory: Path) -> dict:
    try:
        data = json.loads((directory / MANIFEST_NAME).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format_version") != INDEX_FORMAT_VERSION:
            raise ValueError("Formato desconhecido")
        return data
    except (OSError, ValueError) as error:
        raise PythonIndexError("Manifesto do índice ausente ou inválido.") from error


def load_python_index(directory: Path, embed_model: BaseEmbedding, *, model_name: str) -> VectorStoreIndex:
    """Carrega um índice salvo usando o mesmo modelo de embeddings."""
    manifest = _read_manifest(directory)
    if manifest.get("embedding_model") != model_name:
        raise PythonIndexError("O modelo difere do índice. Reconstrua o índice.")
    try:
        storage = StorageContext.from_defaults(persist_dir=str(directory))
        index = load_index_from_storage(storage, embed_model=embed_model)
        if not isinstance(index, VectorStoreIndex):
            raise ValueError("O índice não é vetorial.")
        return index
    except Exception as error:
        raise PythonIndexError("Não foi possível carregar o índice local.") from error


def build_python_index(
    corpus: PythonCorpus, directory: Path, embed_model: BaseEmbedding, *,
    model_name: str, chunks: ChunkSettings = ChunkSettings(), rebuild: bool = False,
) -> None:
    """Cria o índice em uma pasta temporária e publica após a gravação completa."""
    expected = _manifest(corpus, model_name, chunks)
    if directory.exists():
        current = _read_manifest(directory)
        if not rebuild:
            if current != expected:
                raise PythonIndexError("A configuração mudou. Use --rebuild para reconstruir.")
            load_python_index(directory, embed_model, model_name=model_name)
            return
    try:
        directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory.parent) as temporary:
            staging = Path(temporary) / "new"
            backup = directory.with_name(f".{directory.name}-previous-{uuid4().hex}")
            nodes = make_nodes(corpus, chunks)
            if not nodes:
                raise ValueError("Corpus sem trechos utilizáveis.")
            index = VectorStoreIndex(nodes, embed_model=embed_model)
            index.storage_context.persist(persist_dir=str(staging))
            (staging / MANIFEST_NAME).write_text(
                json.dumps(expected, indent=2, ensure_ascii=False), encoding="utf-8",
            )
            load_python_index(staging, embed_model, model_name=model_name)
            if directory.exists():
                directory.rename(backup)
            try:
                staging.rename(directory)
            except OSError:
                if backup.exists():
                    try:
                        backup.rename(directory)
                    except OSError as error:
                        raise PythonIndexError(
                            f"Falha ao restaurar o índice anterior. Ele está em {backup}."
                        ) from error
                raise
            if backup.exists():
                shutil.rmtree(backup)
    except PythonIndexError:
        raise
    except Exception as error:
        raise PythonIndexError("Não foi possível construir o índice local.") from error


def create_gemini_embedding(api_key: str, model_name: str = DEFAULT_EMBEDDING_MODEL) -> BaseEmbedding:
    """Configura a integração Gemini sem consultar a API nesta etapa."""
    from llama_index.embeddings.google_genai import GoogleGenAIEmbedding

    return GoogleGenAIEmbedding(model_name=model_name, api_key=api_key, retries=1, timeout=60)
