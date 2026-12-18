"""Carregamento e validação central das configurações da aplicação."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values


class ConfigurationError(ValueError):
    """Indica que uma configuração obrigatória está ausente ou inválida."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Configurações necessárias para executar a aplicação."""

    google_api_key: str = field(repr=False)
    gemini_model: str = "gemini-3.5-flash-lite"


def load_settings(
    env_file: Path = Path(".env"),
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Carrega configurações do arquivo dotenv e do ambiente do processo.

    Variáveis do processo têm precedência sobre valores do arquivo. A chave
    não é incluída em mensagens de erro para evitar exposição acidental.
    """
    process_environment = os.environ if environ is None else environ
    file_values = dotenv_values(env_file)
    raw_api_key = process_environment.get("GOOGLE_API_KEY")
    if raw_api_key is None:
        raw_api_key = file_values.get("GOOGLE_API_KEY")

    if raw_api_key is None or not raw_api_key.strip():
        raise ConfigurationError(
            "Configuração ausente ou inválida: GOOGLE_API_KEY. "
            "Defina a variável de ambiente ou preencha-a no arquivo .env."
        )

    raw_model = process_environment.get("GEMINI_MODEL")
    if raw_model is None:
        raw_model = file_values.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if raw_model is None or not raw_model.strip():
        raise ConfigurationError("Configuração inválida: GEMINI_MODEL deve ter um nome.")

    return Settings(google_api_key=raw_api_key.strip(), gemini_model=raw_model.strip())
