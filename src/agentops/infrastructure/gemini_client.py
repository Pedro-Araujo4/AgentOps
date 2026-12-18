"""Integração do AgentOps com Gemini pelo adaptador do LlamaIndex."""

from google.genai.errors import APIError
from llama_index.llms.google_genai import GoogleGenAI

from agentops.application.config import Settings


class GeminiError(RuntimeError):
    """Falha de comunicação com o modelo, sem dados da requisição."""


def _translate_error(error: Exception) -> GeminiError:
    """Converte falhas externas em mensagens que podem ser exibidas ao usuário."""
    if isinstance(error, APIError):
        details = error.details if isinstance(error.details, dict) else {}
        payload = details.get("error", details)
        reasons = payload.get("details", []) if isinstance(payload, dict) else []
        invalid_key = any(
            isinstance(item, dict) and item.get("reason") == "API_KEY_INVALID"
            for item in (reasons if isinstance(reasons, list) else [])
        )
        if error.code in (401, 403) or invalid_key:
            return GeminiError("Acesso negado pelo Gemini. Confira a credencial e as permissões.")
        if error.code == 429:
            return GeminiError("Limite de uso ou cota do Gemini atingido. Tente mais tarde.")
        if error.code == 404:
            return GeminiError("Modelo não encontrado. Confira GEMINI_MODEL e sua disponibilidade.")
        if error.code >= 500:
            return GeminiError("Serviço Gemini indisponível no momento. Tente mais tarde.")
        return GeminiError("O Gemini recusou a solicitação. Confira a configuração do modelo.")
    return GeminiError("Não foi possível comunicar com o Gemini. Confira a conexão e a configuração.")


class GeminiClient:
    """Cliente síncrono para geração de texto via LlamaIndex."""

    def __init__(self, settings: Settings) -> None:
        try:
            self.llm = GoogleGenAI(
                model=settings.gemini_model,
                api_key=settings.google_api_key,
                max_retries=0,
                http_options={"timeout": 30_000, "retry_options": {"attempts": 1}},
            )
        except Exception as error:
            raise _translate_error(error) from None

    def complete(self, prompt: str, *, max_output_tokens: int | None = None) -> str:
        """Gera texto e rejeita respostas vazias."""
        if not prompt.strip():
            raise ValueError("O prompt não pode estar vazio.")
        if max_output_tokens is not None and max_output_tokens < 1:
            raise ValueError("max_output_tokens deve ser positivo.")

        options = (
            {"generation_config": {"max_output_tokens": max_output_tokens}}
            if max_output_tokens is not None
            else {}
        )
        try:
            response = self.llm.complete(prompt, **options)
            value = response.text.strip()
        except Exception as error:
            raise _translate_error(error) from None
        if not value:
            raise GeminiError("O Gemini retornou uma resposta vazia.")
        return value
