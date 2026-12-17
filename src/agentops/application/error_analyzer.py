"""Análise determinística de erros explícitos em logs Python."""

from dataclasses import dataclass
import builtins
import re


@dataclass(frozen=True, slots=True)
class TracebackFrame:
    """Referência a um frame Python extraído do traceback."""

    file_path: str
    line_number: int
    function_name: str | None
    source_line: int


@dataclass(frozen=True, slots=True)
class TracebackInfo:
    """Traceback encontrado no log, com linhas de origem 1-based."""

    start_line: int
    end_line: int
    exception_type: str | None
    message: str | None
    text: str
    frames: tuple[TracebackFrame, ...]


@dataclass(frozen=True, slots=True)
class ExplicitError:
    """Mensagem de erro explícita reconhecida fora de um traceback."""

    line_number: int
    marker: str
    message: str
    text: str


@dataclass(frozen=True, slots=True)
class LogAnalysis:
    """Resultado da análise, mantendo as evidências e linhas do log."""

    tracebacks: tuple[TracebackInfo, ...]
    errors: tuple[ExplicitError, ...]


_TRACEBACK_START = re.compile(r"^Traceback \(most recent call last\):\s*$")
_FRAME = re.compile(
    r'^\s*File "(?P<path>.+?)", line (?P<line>\d+)'
    r'(?:, in (?P<function>.+))?\s*$'
)
_EXCEPTION = re.compile(
    r"^(?P<type>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)"
    r"(?::\s*(?P<message>.*))?$"
)
_ERROR_MARKER = re.compile(
    r"\b(?P<marker>ERROR|ERRO|FATAL|CRITICAL)\b\s*[:\-]?\s*(?P<message>.*)",
    re.IGNORECASE,
)


def analyze_log(content: str) -> LogAnalysis:
    """Localiza tracebacks Python e mensagens com marcadores explícitos.

    As referências de linha começam em 1 e os trechos retornados preservam
    exatamente o texto recebido. A função não acessa arquivos nem serviços.
    """
    lines = content.splitlines()
    tracebacks: list[TracebackInfo] = []
    traceback_line_numbers: set[int] = set()
    index = 0

    while index < len(lines):
        if not _TRACEBACK_START.match(lines[index]):
            index += 1
            continue

        start = index
        cursor = index + 1
        frames: list[TracebackFrame] = []
        terminal_index: int | None = None
        exception_type: str | None = None
        message: str | None = None

        while cursor < len(lines):
            line = lines[cursor]
            if _TRACEBACK_START.match(line):
                break

            frame_match = _FRAME.match(line)
            if frame_match:
                frames.append(
                    TracebackFrame(
                        file_path=frame_match.group("path"),
                        line_number=int(frame_match.group("line")),
                        function_name=frame_match.group("function"),
                        source_line=cursor + 1,
                    )
                )
            exception_match = _EXCEPTION.match(line.strip())
            if exception_match and _looks_like_exception(exception_match.group("type")):
                exception_type = exception_match.group("type")
                message = exception_match.group("message") or ""
                terminal_index = cursor
                break
            if line and not line[0].isspace():
                # A traceback body is made of frames, indented source snippets,
                # and its exception line. Stop before unrelated log records.
                break
            cursor += 1

        if terminal_index is None:
            # Keep an incomplete traceback as evidence instead of discarding it.
            end = max(start, cursor - 1)
        else:
            end = terminal_index
        tracebacks.append(
            TracebackInfo(
                start_line=start + 1,
                end_line=end + 1,
                exception_type=exception_type,
                message=message,
                text="\n".join(lines[start : end + 1]),
                frames=tuple(frames),
            )
        )
        traceback_line_numbers.update(range(start + 1, end + 2))
        index = max(end + 1, start + 1)

    errors: list[ExplicitError] = []
    for line_number, line in enumerate(lines, start=1):
        if line_number in traceback_line_numbers:
            continue
        match = _ERROR_MARKER.search(line)
        if match:
            errors.append(
                ExplicitError(
                    line_number=line_number,
                    marker=match.group("marker"),
                    message=match.group("message").strip(),
                    text=line,
                )
            )

    return LogAnalysis(tracebacks=tuple(tracebacks), errors=tuple(errors))


def _looks_like_exception(type_name: str) -> bool:
    """Avoid treating ordinary records such as ``INFO: ready`` as exceptions."""
    short_name = type_name.rsplit(".", maxsplit=1)[-1]
    builtin_type = getattr(builtins, short_name, None)
    return (
        short_name.endswith(("Error", "Exception", "Warning"))
        or (isinstance(builtin_type, type) and issubclass(builtin_type, BaseException))
    )
