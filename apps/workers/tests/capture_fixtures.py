"""Recapture tests/fixtures/sandbox from a running sandbox, after a Tectonic or bundle upgrade.

Usage: uv run python tests/capture_fixtures.py http://localhost:8080
"""

import json
import sys
from pathlib import Path

import httpx2

OUT = Path(__file__).parent / "fixtures" / "sandbox"


def document(body: str, preamble: str = "") -> str:
    return (
        f"\\documentclass{{article}}\n{preamble}\n\\begin{{document}}\n{body}\n\\end{{document}}\n"
    )


# One per kind of TeX error the log parser has to read.
CASES: dict[str, dict[str, str]] = {
    "undefined_command": {"main.tex": document("Hello\n\\notacommand\nWorld")},
    "missing_package": {"main.tex": document("x", preamble="\\usepackage{tikz}")},
    "missing_brace": {"main.tex": document("\\textbf{unclosed\n\n")},
    "input_error": {
        "main.tex": document("\\input{parts/body}"),
        "parts/body.tex": "Line one\n\\badcmd\n",
    },
    "missing_end": {"main.tex": "\\documentclass{article}\n\\begin{document}\nHello\n"},
    "env_mismatch": {"main.tex": document("\\begin{itemize}\n\\item a\n\\end{enumerate}")},
}


def main(base_url: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx2.Client(base_url=base_url, timeout=120) as client:
        for name, files in CASES.items():
            response = client.post("/compile", json={"main": "main.tex", "files": files})
            fixture = {"files": files, "status": response.status_code, "body": response.json()}
            path = OUT / f"{name}.json"
            path.write_text(json.dumps(fixture, indent=1, ensure_ascii=False) + "\n")
            print(f"{path.name}: {response.status_code}")


if __name__ == "__main__":
    main(sys.argv[1])
