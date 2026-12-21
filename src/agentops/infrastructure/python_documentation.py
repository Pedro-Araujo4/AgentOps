"""Recuperação somente de leitura da documentação Python indexada."""

from pathlib import Path

from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.schema import MetadataMode

from agentops.application.documentation_query import (
    DocumentationExcerpt,
    DocumentationQueryError,
)
from agentops.infrastructure.python_index import PythonIndexError, load_python_index


class PythonDocumentationQuery:
    """Consulta um índice existente e preserva as referências de cada trecho."""

    def __init__(
        self, directory: Path, embed_model: BaseEmbedding, *, model_name: str, top_k: int = 4,
    ) -> None:
        if type(top_k) is not int or top_k < 1:
            raise ValueError("A quantidade de trechos deve ser um inteiro positivo.")
        try:
            index = load_python_index(directory, embed_model, model_name=model_name)
            self._retriever = index.as_retriever(similarity_top_k=top_k)
        except PythonIndexError as error:
            raise DocumentationQueryError(str(error)) from error

    def query(self, question: str) -> tuple[DocumentationExcerpt, ...]:
        """Recupera os trechos mais semelhantes à pergunta."""
        if not isinstance(question, str) or not question.strip() or len(question) > 500:
            raise ValueError("Informe uma consulta documental de até 500 caracteres.")
        try:
            results = self._retriever.retrieve(question.strip())
            excerpts = []
            for result in results:
                node = result.node
                source = node.metadata.get("source")
                url = node.metadata.get("url")
                version = node.metadata.get("python_version")
                if not all(isinstance(value, str) and value.strip()
                           for value in (source, url, version)):
                    raise ValueError("Trecho sem referência documental completa.")
                excerpts.append(DocumentationExcerpt(
                    text=node.get_content(metadata_mode=MetadataMode.NONE),
                    source=source, python_version=version, url=url,
                ))
            return tuple(excerpts)
        except Exception as error:
            raise DocumentationQueryError(
                "Não foi possível recuperar os trechos da documentação."
            ) from error
