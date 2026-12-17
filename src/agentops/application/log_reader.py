"""Leitura somente de arquivos de log para a investigação."""

from dataclasses import dataclass
from pathlib import Path


class LogReadError(ValueError):
    """Indica que um arquivo de log não pôde ser lido como texto UTF-8."""


@dataclass(frozen=True, slots=True)
class LogContent:
    """Conteúdo lido e sua origem, preservados para rastrear evidências."""

    source_path: Path
    content: str
    encoding: str


def read_log_file(path: Path) -> LogContent:
    """Lê um arquivo .log ou .txt em UTF-8, sem modificar sua origem.

    Um BOM UTF-8 é aceito e removido da string de conteúdo. Erros de acesso
    e de decodificação são convertidos em LogReadError, mantendo a causa
    original disponível por encadeamento.
    """
    source_path = Path(path)
    if source_path.suffix.lower() not in {".log", ".txt"}:
        raise LogReadError("Formato não suportado; informe um arquivo .log ou .txt.")

    try:
        content = source_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise LogReadError(
            f"Não foi possível decodificar o arquivo como UTF-8: {source_path}"
        ) from error
    except OSError as error:
        raise LogReadError(f"Não foi possível ler o arquivo: {source_path}") from error

    return LogContent(source_path=source_path, content=content, encoding="utf-8")
