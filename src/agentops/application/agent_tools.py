"""Ferramentas de leitura limitadas ao contexto de uma investigação."""

from dataclasses import asdict
import json

from agentops.application.documentation_query import (
    DocumentationQuery,
    DocumentationQueryError,
)
from agentops.application.error_analyzer import analyze_log


class AgentTools:
    """Expõe consultas ao log carregado e à documentação fornecida pela aplicação."""

    def __init__(self, context: str, documentation: DocumentationQuery | None = None) -> None:
        self._lines = context.splitlines()
        self._context = context
        self._documentation = documentation

    def get_log_excerpt(self, start_line: int, end_line: int) -> str:
        """Consulta até 100 linhas inclusivas do log atual, numeradas a partir de 1."""
        if (type(start_line) is not int or type(end_line) is not int
                or not 1 <= start_line <= end_line <= len(self._lines)
                or end_line - start_line + 1 > 100):
            raise ValueError("Informe um intervalo válido de até 100 linhas do log.")
        return json.dumps({"lines": [
            {"line": number, "text": self._lines[number - 1]}
            for number in range(start_line, end_line + 1)
        ]}, ensure_ascii=False)

    def analyze_current_log(self) -> str:
        """Identifica erros e tracebacks no log atual com referências às linhas."""
        return json.dumps(asdict(analyze_log(self._context)), ensure_ascii=False)

    def query_python_documentation(self, query: str) -> str:
        """Consulta trechos da documentação Python local usando uma pergunta curta."""
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("Informe uma consulta documental de até 500 caracteres.")
        if self._documentation is None:
            return json.dumps({"status": "unavailable", "excerpts": []})
        try:
            excerpts = self._documentation.query(query.strip())
        except DocumentationQueryError:
            return json.dumps({"status": "error", "excerpts": []})
        return json.dumps({
            "status": "ok", "excerpts": [asdict(item) for item in excerpts],
        }, ensure_ascii=False)
