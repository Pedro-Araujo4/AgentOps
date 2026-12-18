"""Cria ou reconstrói o índice local da documentação Python."""

import argparse
from pathlib import Path

from agentops.application.config import ConfigurationError, load_settings
from agentops.infrastructure.python_corpus import CorpusError, load_python_corpus
from agentops.infrastructure.python_index import (
    DEFAULT_EMBEDDING_MODEL,
    PythonIndexError,
    build_python_index,
    create_gemini_embedding,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Reconstrói o índice existente.")
    args = parser.parse_args()
    try:
        corpus = load_python_corpus(ROOT / "docs" / "python" / "3.14")
        settings = load_settings(ROOT / ".env")
        model = create_gemini_embedding(settings.google_api_key)
        destination = ROOT / "data" / "indexes" / "python" / corpus.python_version
        build_python_index(corpus, destination, model, model_name=DEFAULT_EMBEDDING_MODEL,
                           rebuild=args.rebuild)
    except (ConfigurationError, CorpusError, PythonIndexError) as error:
        parser.exit(1, f"Falha no índice Python. {error}\n")
    except Exception:
        parser.exit(1, "Falha ao configurar a integração de embeddings Gemini.\n")
    print(f"Índice disponível em {destination}")


if __name__ == "__main__":
    main()
