"""Interface de terminal para investigações e consultas ao histórico."""

import argparse
import asyncio
from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
import sys

from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from agentops.application.config import load_settings
from agentops.application.investigation_service import InvestigationService
from agentops.application.investigation_workflow import InvestigationWorkflow
from agentops.application.investigator import InvestigationError
from agentops.application.log_reader import LogReadError, read_log_file
from agentops.domain.investigation import Investigation
from agentops.infrastructure.database import initialize_database
from agentops.infrastructure.investigation_repository import InvestigationRepository


@dataclass(frozen=True, slots=True)
class FileInfo:
    path: Path
    size: int
    encoding: str
    detected_version: str | None


def inspect_file(path: Path) -> FileInfo:
    """Valida a leitura e procura uma versão Python explicitamente citada."""
    log = read_log_file(path)
    versions = set(re.findall(r"\bPython\s+(\d+\.\d+)(?:\.\d+)?\b", log.content,
                              flags=re.IGNORECASE))
    try:
        size = path.stat().st_size
    except OSError as error:
        raise LogReadError(f"Não foi possível consultar o arquivo: {path}") from error
    return FileInfo(path, size, log.encoding, next(iter(versions)) if len(versions) == 1 else None)


def _version(value: str) -> str:
    if not re.fullmatch(r"\d+\.\d+", value):
        raise ValueError("Informe a versão Python no formato 3.14.")
    return value


def _repository(database: Path) -> InvestigationRepository:
    initialize_database(database)
    return InvestigationRepository(database)


def _service(database: Path, version: str | None, console: Console) -> InvestigationService:
    # Dependências da API são carregadas apenas ao iniciar uma investigação.
    from agentops.infrastructure.llama_investigator import LlamaInvestigator
    from agentops.infrastructure.gemini_client import GeminiError
    from agentops.infrastructure.python_documentation import PythonDocumentationQuery
    from agentops.infrastructure.python_index import DEFAULT_EMBEDDING_MODEL, create_gemini_embedding

    settings = load_settings()
    documentation = None
    if version == "3.14":
        directory = Path("data/indexes/python") / version
        try:
            if not directory.is_dir():
                raise FileNotFoundError("Índice local não encontrado.")
            documentation = PythonDocumentationQuery(
                directory, create_gemini_embedding(settings.google_api_key),
                model_name=DEFAULT_EMBEDDING_MODEL,
            )
        except Exception:
            console.print(Text("Aviso: não foi possível abrir o índice local. "
                               "A investigação continuará sem documentação.", style="yellow"))
    elif version:
        console.print(Text("Aviso: documentação local indisponível para esta versão.", style="yellow"))
    try:
        investigator = LlamaInvestigator(settings, documentation)
    except GeminiError as error:
        raise InvestigationError(str(error)) from None
    return InvestigationService(InvestigationWorkflow(investigator, documentation), _repository(database))


def _show_file(info: FileInfo, console: Console) -> None:
    table = Table(title="Informações do arquivo")
    table.add_column("Campo")
    table.add_column("Valor")
    for key, value in (("Caminho", str(info.path)), ("Tamanho", f"{info.size} bytes"),
                       ("Codificação", info.encoding),
                       ("Python detectado", info.detected_version or "Não identificado")):
        table.add_row(key, Text(value))
    console.print(table)


def _show_history(items: list[Investigation], console: Console) -> None:
    if not items:
        console.print("Nenhuma investigação encontrada.")
        return
    table = Table(title="Histórico de investigações")
    for title in ("ID", "Data", "Arquivo", "Status", "Relatório"):
        table.add_column(title)
    for item in items:
        table.add_row(*(Text(value or "—") for value in (
            item.id, item.created_at, item.source_path, item.status, item.report_path,
        )))
    console.print(table)


def _investigate(path: Path, version: str | None, database: Path, console: Console) -> None:
    info = inspect_file(path)
    if path.resolve() == database.resolve() or (database.exists() and path.samefile(database)):
        raise ValueError("O histórico deve usar um arquivo diferente do log investigado.")
    _show_file(info, console)
    if version is not None:
        version = _version(version)
    elif sys.stdin.isatty():
        if info.detected_version and Confirm.ask("Confirmar versão detectada?", console=console):
            version = info.detected_version
        else:
            entered = Prompt.ask("Versão Python (vazio para continuar sem documentação)",
                                 default="", console=console)
            version = _version(entered) if entered else None
    else:
        console.print(Text("Aviso: informe --python-version para usar documentação.", style="yellow"))
    service = _service(database, version, console)
    with console.status("Investigando o log..."):
        saved = asyncio.run(service.run(path))
    console.print(Text(f"Relatório salvo em {saved.report_path}", style="green"))
    for warning in saved.warnings:
        console.print(Text(f"Aviso: {warning}", style="yellow"))


def _menu(database: Path, console: Console) -> None:
    while True:
        console.print("\n1. Nova investigação\n2. Informações do arquivo\n3. Histórico\n4. Pesquisar\n0. Sair")
        choice = Prompt.ask("Opção", choices=["0", "1", "2", "3", "4"], console=console)
        try:
            if choice == "0":
                return
            if choice in {"1", "2"}:
                path = Path(Prompt.ask("Caminho do arquivo", console=console))
                if choice == "1":
                    _investigate(path, None, database, console)
                else:
                    _show_file(inspect_file(path), console)
            elif choice == "3":
                _show_history(_repository(database).list_all(), console)
            else:
                query = Prompt.ask("ID ou nome do arquivo", console=console)
                _show_history(_repository(database).search(query), console)
        except (ValueError, OSError, sqlite3.Error, InvestigationError) as error:
            console.print(Text(f"Erro: {error}", style="red"))


def main(argv: list[str] | None = None) -> int:
    """Executa o menu ou um comando e retorna o código de saída."""
    parser = argparse.ArgumentParser(description="AgentOps — investigação de logs Python")
    parser.add_argument("--database", type=Path, default=Path("data/agentops.db"),
                        help="Caminho do histórico SQLite")
    commands = parser.add_subparsers(dest="command")
    investigate = commands.add_parser("investigar", help="Iniciar investigação")
    investigate.add_argument("arquivo", type=Path)
    investigate.add_argument("--python-version", help="Versão Python confirmada, ex. 3.14")
    commands.add_parser("arquivo", help="Consultar informações do arquivo").add_argument("arquivo", type=Path)
    commands.add_parser("historico", help="Listar investigações")
    commands.add_parser("pesquisar", help="Pesquisar histórico").add_argument("termo")
    args = parser.parse_args(argv)
    console = Console(markup=False, highlight=False)
    try:
        if args.command is None:
            _menu(args.database, console)
        elif args.command == "investigar":
            _investigate(args.arquivo, args.python_version, args.database, console)
        elif args.command == "arquivo":
            _show_file(inspect_file(args.arquivo), console)
        elif args.command == "historico":
            _show_history(_repository(args.database).list_all(), console)
        else:
            _show_history(_repository(args.database).search(args.termo), console)
    except (ValueError, OSError, sqlite3.Error, InvestigationError) as error:
        console.print(Text(f"Erro: {error}", style="red"))
        return 1
    except (KeyboardInterrupt, EOFError):
        console.print("Operação cancelada.")
        return 130
    return 0
