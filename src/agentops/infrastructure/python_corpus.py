"""Leitura do corpus oficial Python preservado pelo projeto."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import BadZipFile, ZipFile


class CorpusError(ValueError):
    """O corpus local está ausente ou não corresponde ao manifesto."""


@dataclass(frozen=True, slots=True)
class PythonDocument:
    text: str
    source: str
    url: str
    python_version: str


@dataclass(frozen=True, slots=True)
class PythonCorpus:
    documents: tuple[PythonDocument, ...]
    python_version: str
    sha256: str


def load_python_corpus(directory: Path) -> PythonCorpus:
    """Lê os textos diretamente do ZIP verificado, sem alterar o corpus."""
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        version = manifest["python_version"]
        archive_name = manifest["archive"]
        root = manifest["archive_root"]
        base_url = manifest["documentation_url"]
        if (not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+", version)
                or not isinstance(archive_name, str) or Path(archive_name).name != archive_name
                or not isinstance(root, str) or not root or "/" in root or "\\" in root
                or root in {".", ".."} or not isinstance(base_url, str)
                or not base_url.startswith("https://docs.python.org/")):
            raise CorpusError("Manifesto do corpus inválido.")
        archive = directory / archive_name
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != manifest["sha256"]:
            raise CorpusError("O SHA-256 do corpus difere do manifesto.")
        documents = []
        seen = set()
        with ZipFile(archive) as corpus:
            for item in sorted(corpus.infolist(), key=lambda entry: entry.filename):
                path = PurePosixPath(item.filename)
                if (not path.parts or path.parts[0] != root or ".." in path.parts
                        or "\\" in item.filename):
                    raise CorpusError("O corpus contém um caminho inesperado.")
                if item.is_dir() or path.suffix != ".txt":
                    continue
                relative = PurePosixPath(*path.parts[1:])
                source = relative.as_posix()
                if source in {"license.txt", "copyright.txt"}:
                    continue
                if source in seen or source == ".":
                    raise CorpusError("O corpus contém documentos duplicados ou inválidos.")
                seen.add(source)
                text = corpus.read(item).decode("utf-8")
                if text.strip():
                    url = base_url.rstrip("/") + "/" + relative.with_suffix(".html").as_posix()
                    documents.append(PythonDocument(text, source, url, version))
        if not documents:
            raise CorpusError("O corpus não contém documentos de texto utilizáveis.")
        return PythonCorpus(tuple(documents), version, digest)
    except CorpusError:
        raise
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as error:
        raise CorpusError("Não foi possível carregar o corpus Python local.") from error
