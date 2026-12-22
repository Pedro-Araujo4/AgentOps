"""Gravação de relatórios Markdown em arquivos locais novos."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from agentops.application.markdown_report import render_markdown
from agentops.domain.report import InvestigationReport


def save_markdown_report(
    report: InvestigationReport, directory: Path = Path("reports"),
) -> Path:
    """Salva o relatório sem sobrescrever arquivos e retorna seu caminho.

    Erros de acesso ao sistema de arquivos são propagados ao chamador.
    """
    content = render_markdown(report)
    directory.mkdir(parents=True, exist_ok=True)
    for _ in range(5):
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        path = directory / f"investigation-{timestamp}-{uuid4().hex}.md"
        try:
            stream = path.open("x", encoding="utf-8", newline="\n")
        except FileExistsError:
            continue
        with stream:
            stream.write(content)
        return path
    raise FileExistsError("Não foi possível criar um nome único para o relatório.")
