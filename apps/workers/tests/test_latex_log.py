import json
from pathlib import Path
from typing import Any

import pytest
from hiremotion_api.latex.models import LatexError

from hiremotion_workers.latex_log import parse_errors

FIXTURES = Path(__file__).parent / "fixtures" / "sandbox"


def fixture(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text())
    return data


UNDEFINED = "Undefined control sequence"
MISMATCH = "LaTeX Error: \\begin{itemize} on input line 4 ended by \\end{enumerate}."


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("undefined_command", [("main.tex", 5, UNDEFINED)]),
        ("missing_package", [("main.tex", 3, "LaTeX Error: File `tikz.sty' not found.")]),
        ("missing_brace", [(None, None, "File ended while scanning use of \\textbf")]),
        ("input_error", [("parts/body.tex", 2, UNDEFINED)]),
        ("missing_end", [(None, None, "Emergency stop (job aborted, no legal \\end found)")]),
        ("env_mismatch", [("main.tex", 6, MISMATCH)]),
    ],
)
def test_parses_real_sandbox_output(
    name: str, expected: list[tuple[str | None, int | None, str]]
) -> None:
    data = fixture(name)
    assert data["status"] == 422
    body = data["body"]
    errors = parse_errors(body["output"], body["log"], set(data["files"]))
    assert errors == [LatexError(file=f, line=n, message=m) for f, n, m in expected]


def test_falls_back_to_the_tex_log() -> None:
    body = fixture("undefined_command")["body"]
    assert parse_errors("", body["log"], {"main.tex"}) == [
        LatexError(line=5, message="Undefined control sequence.")
    ]


def test_nothing_to_parse() -> None:
    assert parse_errors("", "", {"main.tex"}) == []


def test_duplicates_are_dropped_and_the_list_is_capped() -> None:
    lines = [f"error: main.tex:{n}: Undefined control sequence" for n in range(30)]
    output = "\n".join([*lines, lines[0]])
    errors = parse_errors(output, "", {"main.tex"})
    assert len(errors) == 20
    assert errors[0].line == 0
