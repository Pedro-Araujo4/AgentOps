"""Contrato versionado dos dados de um relatório de investigação."""

from dataclasses import asdict, dataclass
import json
from typing import Any

from agentops.domain.investigation_result import Evidence

REPORT_SCHEMA_VERSION = 1


class InvalidReport(ValueError):
    """O relatório não respeita o contrato ou suas evidências são inválidas."""


def _text(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise InvalidReport("Texto obrigatório vazio ou inválido.")


def _line(value: object) -> None:
    if type(value) is not int or value < 1:
        raise InvalidReport("O número da linha deve ser um inteiro positivo.")


def _items(value: object, item_type: type) -> None:
    if not isinstance(value, tuple) or not all(isinstance(item, item_type) for item in value):
        raise InvalidReport("Coleção de dados inválida.")


@dataclass(frozen=True, slots=True)
class ReportFinding:
    """Observação acompanhada de trechos literais do log."""

    description: str
    evidence: tuple[Evidence, ...]

    def __post_init__(self) -> None:
        _text(self.description)
        _items(self.evidence, Evidence)
        if not self.evidence:
            raise InvalidReport("Uma observação deve possuir evidência.")
        for item in self.evidence:
            _line(item.line)
            _text(item.excerpt)


@dataclass(frozen=True, slots=True)
class ReportAssessment:
    """Explicação possível, com referências quando disponíveis."""

    description: str
    evidence_lines: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _text(self.description)
        _items(self.evidence_lines, int)
        for line in self.evidence_lines:
            _line(line)


@dataclass(frozen=True, slots=True)
class ReportSource:
    """Referência documental usada como contexto da investigação."""

    text: str
    source: str
    python_version: str
    url: str | None = None

    def __post_init__(self) -> None:
        for value in (self.text, self.source, self.python_version):
            _text(value)
        if self.url is not None:
            _text(self.url)


@dataclass(frozen=True, slots=True)
class InvestigationReport:
    """Dados do relatório, separados por grau de certeza."""

    source_path: str
    confirmed_errors: tuple[ReportFinding, ...] = ()
    observations: tuple[ReportFinding, ...] = ()
    probable_causes: tuple[ReportAssessment, ...] = ()
    hypotheses: tuple[ReportAssessment, ...] = ()
    recommendations: tuple[str, ...] = ()
    sources: tuple[ReportSource, ...] = ()
    limitations: tuple[str, ...] = ()
    schema_version: int = REPORT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != REPORT_SCHEMA_VERSION:
            raise InvalidReport("Versão do esquema de relatório não suportada.")
        _text(self.source_path)
        for value, item_type in (
            (self.confirmed_errors, ReportFinding), (self.observations, ReportFinding),
            (self.probable_causes, ReportAssessment), (self.hypotheses, ReportAssessment),
            (self.recommendations, str), (self.sources, ReportSource), (self.limitations, str),
        ):
            _items(value, item_type)
        for value in (*self.recommendations, *self.limitations):
            _text(value)

    def validate_evidence(self, log: str) -> None:
        """Confere referências contra o texto original, quando disponível."""
        lines = log.splitlines()
        for finding in (*self.confirmed_errors, *self.observations):
            for evidence in finding.evidence:
                if evidence.line > len(lines) or evidence.excerpt not in lines[evidence.line - 1]:
                    raise InvalidReport("A evidência não corresponde à linha do log.")
        for assessment in (*self.probable_causes, *self.hypotheses):
            if any(line > len(lines) for line in assessment.evidence_lines):
                raise InvalidReport("Referência de linha fora do log.")

    def to_dict(self) -> dict[str, Any]:
        """Retorna uma estrutura independente compatível com JSON."""
        return json.loads(json.dumps(asdict(self), ensure_ascii=False))

    @classmethod
    def from_dict(cls, data: object) -> "InvestigationReport":
        """Reconstrói e valida um relatório recebido como dados JSON."""
        try:
            if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
                raise InvalidReport("Campos do relatório inválidos.")

            def sequence(value: object) -> list[Any]:
                if not isinstance(value, list):
                    raise InvalidReport("Uma lista JSON era esperada.")
                return value

            def finding(value: Any) -> ReportFinding:
                if not isinstance(value, dict) or set(value) != {"description", "evidence"}:
                    raise InvalidReport("Observação inválida.")
                return ReportFinding(value["description"], tuple(
                    Evidence(**item) for item in sequence(value["evidence"])
                ))

            def assessment(value: Any) -> ReportAssessment:
                if not isinstance(value, dict) or set(value) != {"description", "evidence_lines"}:
                    raise InvalidReport("Explicação inválida.")
                return ReportAssessment(value["description"], tuple(sequence(value["evidence_lines"])))

            return cls(
                source_path=data["source_path"], schema_version=data["schema_version"],
                confirmed_errors=tuple(map(finding, sequence(data["confirmed_errors"]))),
                observations=tuple(map(finding, sequence(data["observations"]))),
                probable_causes=tuple(map(assessment, sequence(data["probable_causes"]))),
                hypotheses=tuple(map(assessment, sequence(data["hypotheses"]))),
                recommendations=tuple(sequence(data["recommendations"])),
                sources=tuple(ReportSource(**item) for item in sequence(data["sources"])),
                limitations=tuple(sequence(data["limitations"])),
            )
        except (TypeError, KeyError) as error:
            raise InvalidReport("Formato do relatório inválido.") from error
