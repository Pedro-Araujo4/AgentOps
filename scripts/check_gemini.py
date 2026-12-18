"""Verificação explícita da comunicação com Gemini usando uma mensagem fixa."""

from agentops.application.config import ConfigurationError, load_settings
from agentops.infrastructure.gemini_client import GeminiClient, GeminiError


def main() -> int:
    try:
        client = GeminiClient(load_settings())
        client.complete("Responda apenas com a palavra OK.", max_output_tokens=256)
    except (ConfigurationError, GeminiError) as error:
        print(f"Falha na comunicação com Gemini: {error}")
        return 1
    print("Comunicação com Gemini confirmada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
