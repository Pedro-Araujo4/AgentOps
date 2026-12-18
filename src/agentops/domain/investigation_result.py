"""Resultado estruturado de uma investigação de log."""

from dataclasses import dataclass
import json


class InvalidInvestigationResult(ValueError):
    """A resposta do agente não corresponde ao formato ou às evidências."""


@dataclass(frozen=True, slots=True)
class Evidence:
    """Trecho literal de uma linha do contexto recebido."""

    line: int
    excerpt: str


@dataclass(frozen=True, slots=True)
class Fact:
    """Observação apoiada por uma referência ao log."""

    description: str
    evidence: Evidence


@dataclass(frozen=True, slots=True)
class InvestigationResult:
    """Separa observações de explicações com diferentes níveis de certeza."""

    facts: tuple[Fact, ...]
    probable_causes: tuple[str, ...]
    hypotheses: tuple[str, ...]


def parse_investigation_result(response: str, context: str) -> InvestigationResult:
    """Valida o JSON e confere se cada trecho citado existe na linha indicada."""
    try:
        data = json.loads(response)
    except (ValueError, TypeError) as error:
        raise InvalidInvestigationResult("O agente não retornou JSON válido.") from error
    if not isinstance(data, dict) or set(data) != {"facts", "probable_causes", "hypotheses"}:
        raise InvalidInvestigationResult("O resultado deve conter facts, probable_causes e hypotheses.")

    lines = context.splitlines()
    facts: list[Fact] = []
    if not isinstance(data["facts"], list):
        raise InvalidInvestigationResult("facts deve ser uma lista.")
    for item in data["facts"]:
        if not isinstance(item, dict) or set(item) != {"description", "evidence"}:
            raise InvalidInvestigationResult("Cada fato deve conter description e evidence.")
        description = _required_text(item["description"])
        evidence = item["evidence"]
        if not isinstance(evidence, dict) or set(evidence) != {"line", "excerpt"}:
            raise InvalidInvestigationResult("Cada evidência deve conter line e excerpt.")
        line = evidence["line"]
        excerpt = _required_text(evidence["excerpt"])
        if type(line) is not int or not 1 <= line <= len(lines) or excerpt not in lines[line - 1]:
            raise InvalidInvestigationResult("A evidência não corresponde à linha do log.")
        facts.append(Fact(description, Evidence(line, excerpt)))

    return InvestigationResult(
        facts=tuple(facts),
        probable_causes=_text_list(data["probable_causes"]),
        hypotheses=_text_list(data["hypotheses"]),
    )


def _required_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidInvestigationResult("O resultado contém texto vazio ou inválido.")
    return value


def _text_list(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise InvalidInvestigationResult("Causas e hipóteses devem ser listas de texto.")
    return tuple(_required_text(item) for item in value)
