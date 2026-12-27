"""Pull the errors out of Tectonic's messages and the TeX log."""

import re

from hiremotion_api.latex.models import LatexError

MAX_ERRORS = 20

# "error: main.tex:5: Undefined control sequence"
LOCATED = re.compile(r"^error: (?P<file>[^\s:]+):(?P<line>\d+): (?P<message>.+)$")
# "error: !Emergency stop", for errors TeX can't place
UNLOCATED = re.compile(r"^error: !(?P<message>.+)$")
# The TeX log's "! Undefined control sequence." followed later by "l.5 \notacommand"
TEX_ERROR = re.compile(r"^! (?P<message>.+)$")
TEX_LINE = re.compile(r"^l\.(?P<line>\d+)\b")


def clean(message: str) -> str:
    # Tectonic repeats TeX's "!" in some messages, as in "! LaTeX Error: …".
    return message.lstrip("! ").strip()


def resolve(name: str, files: set[str]) -> str:
    # TeX names \input files without their .tex extension.
    if name not in files and f"{name}.tex" in files:
        return f"{name}.tex"
    return name


def from_output(output: str, files: set[str]) -> list[LatexError]:
    errors = []
    lines = output.splitlines()
    for index, line in enumerate(lines):
        if match := LOCATED.match(line):
            errors.append(
                LatexError(
                    file=resolve(match["file"], files),
                    line=int(match["line"]),
                    message=clean(match["message"]),
                )
            )
        elif match := UNLOCATED.match(line):
            message = clean(match["message"])
            following = lines[index + 1] if index + 1 < len(lines) else ""
            if following.startswith("***"):
                message = f"{message} {following.lstrip('* ').strip()}"
            errors.append(LatexError(message=message))
    return errors


def from_log(log: str) -> list[LatexError]:
    errors: list[LatexError] = []
    for line in log.splitlines():
        if match := TEX_ERROR.match(line):
            errors.append(LatexError(message=clean(match["message"])))
        elif (match := TEX_LINE.match(line)) and errors and errors[-1].line is None:
            errors[-1].line = int(match["line"])
    return errors


def parse_errors(output: str, log: str, files: set[str]) -> list[LatexError]:
    errors = from_output(output, files) or from_log(log)
    unique = list({(e.file, e.line, e.message): e for e in errors}.values())
    return unique[:MAX_ERRORS]
