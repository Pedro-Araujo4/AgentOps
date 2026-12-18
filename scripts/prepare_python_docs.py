"""Verifica e prepara a cópia local da documentação Python."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tempfile
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


CORPUS_DIR = Path(__file__).resolve().parents[1] / "docs" / "python" / "3.14"


def verify_archive(archive: Path, expected_hash: str) -> None:
    """Confere a identidade do arquivo preservado."""
    with archive.open("rb") as stream:
        actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual_hash != expected_hash:
        raise ValueError("O SHA-256 do arquivo difere do manifesto.")


def download_archive(url: str, archive: Path, expected_hash: str) -> None:
    """Baixa uma cópia ausente e aceita apenas o hash registrado."""
    with tempfile.TemporaryDirectory(dir=archive.parent) as temporary:
        candidate = Path(temporary) / "download.zip"
        with urlopen(url, timeout=60) as response, candidate.open("wb") as output:
            shutil.copyfileobj(response, output)
        verify_archive(candidate, expected_hash)
        candidate.replace(archive)


def prepare_corpus(directory: Path = CORPUS_DIR, *, download: bool = False) -> Path:
    """Extrai o corpus verificado. Uma extração existente deve corresponder ao ZIP."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["python_version"] != "3.14":
        raise ValueError("O manifesto deve identificar a série Python 3.14.")
    if manifest["archive_root"] != "python-3.14-docs-text":
        raise ValueError("O diretório do ZIP deve corresponder à série Python 3.14.")
    archive = directory / manifest["archive"]
    if not archive.exists() and download:
        download_archive(manifest["source_url"], archive, manifest["sha256"])
    verify_archive(archive, manifest["sha256"])
    destination = directory / "extracted"
    with ZipFile(archive) as corpus:
        files = {}
        for item in corpus.infolist():
            path = PurePosixPath(item.filename)
            if (not path.parts or path.parts[0] != manifest["archive_root"]
                    or ".." in path.parts or "\\" in item.filename
                    or any(":" in part for part in path.parts)):
                raise ValueError("O ZIP contém um caminho inesperado.")
            if item.is_dir():
                continue
            relative = Path(*path.parts[1:])
            if relative == Path(".") or relative in files:
                raise ValueError("O ZIP contém um arquivo inválido ou duplicado.")
            files[relative] = item
        if not {Path("contents.txt"), Path("license.txt"), Path("copyright.txt")} <= files.keys():
            raise ValueError("O ZIP não contém os arquivos esperados da documentação.")
        if destination.exists():
            existing = {p.relative_to(destination) for p in destination.rglob("*") if p.is_file()}
            if existing != files.keys():
                raise ValueError("A extração existente difere do ZIP. Remova-a para recriar.")
            for relative, item in files.items():
                if (destination / relative).read_bytes() != corpus.read(item):
                    raise ValueError("A extração existente difere do ZIP. Remova-a para recriar.")
            return destination
        with tempfile.TemporaryDirectory(dir=directory) as temporary:
            staging = Path(temporary) / "corpus"
            staging.mkdir()
            for relative, item in files.items():
                target = staging / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(corpus.read(item))
            staging.rename(destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true",
                        help="Baixa o ZIP se estiver ausente e verifica o hash registrado.")
    args = parser.parse_args()
    try:
        destination = prepare_corpus(download=args.download)
    except (OSError, ValueError, KeyError, BadZipFile) as error:
        parser.exit(1, f"Falha na preparação da documentação. {error}\n")
    print(f"Corpus verificado em {destination}")


if __name__ == "__main__":
    main()
