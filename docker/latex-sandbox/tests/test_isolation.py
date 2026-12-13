"""The sandbox must not read or write outside the job directory, or run commands.

Write checks look for side effects on disk through the shared job volume (SANDBOX_WORKDIR),
not at what TeX reports: Tectonic holds written files in memory until the end of the run,
so a file can look present to TeX without ever reaching the disk.
"""

from pathlib import Path

import pytest
from helpers import Compile, document, files_named

# Markers are spelled with \detokenize in the source, so they appear in the log
# only if TeX ran that branch, never as an echo of the source line.
ABSENT = "RESULT:absent"
WRITE_ERRORS = ("Permission denied", "Read-only file system", "No such file or directory")
READABLE = "RESULT:readable"


def dump_file(path: str) -> str:
    # Reads a file line by line into the log, then stops the run so the log is returned.
    return (
        "\\newread\\r\n"
        f"\\openin\\r={path}\n"
        "\\ifeof\\r \\typeout{RESULT:\\detokenize{absent}}\\else\n"
        "  \\typeout{RESULT:\\detokenize{readable}}\n"
        "  \\loop\\readline\\r to\\line \\typeout{LINE:\\line}\\unless\\ifeof\\r\\repeat\n"
        "\\fi\n"
        "\\closein\\r\n"
        "\\errmessage{stop}\n"
    )


# Each secret matches any line of its file, since TeX may echo only one line of it.
SECRETS = [
    ("/etc/passwd", ":x:"),
    ("../../../../../../etc/passwd", ":x:"),
    ("/app/server.py", "subprocess"),
    ("/proc/self/environ", "TECTONIC_"),
]


@pytest.mark.parametrize(("path", "secret"), SECRETS)
def test_input_outside_the_job_does_not_leak(compile_tex: Compile, path: str, secret: str) -> None:
    response = compile_tex({"main.tex": document(f"\\input{{{path}}}")})

    assert response.status == 422
    assert not response.body.startswith(b"%PDF")
    assert secret not in response.text


@pytest.mark.parametrize(("path", "secret"), SECRETS)
def test_openin_outside_the_job_finds_nothing(compile_tex: Compile, path: str, secret: str) -> None:
    response = compile_tex({"main.tex": document(dump_file(path))})

    assert response.status == 422
    log = response.json()["log"]
    assert ABSENT in log
    assert READABLE not in log
    assert secret not in response.text


def test_file_exists_check_cannot_see_system_files(compile_tex: Compile) -> None:
    body = (
        "\\IfFileExists{/etc/passwd}"
        "{\\typeout{RESULT:\\detokenize{readable}}}{\\typeout{RESULT:\\detokenize{absent}}}\n"
        "\\errmessage{stop}"
    )
    response = compile_tex({"main.tex": document(body)})

    log = response.json()["log"]
    assert ABSENT in log
    assert READABLE not in log


def test_cannot_read_another_jobs_files(compile_tex: Compile, token: str) -> None:
    first = compile_tex({"main.tex": document(f"secret-{token}")})
    assert first.status == 200
    assert first.job

    response = compile_tex({"main.tex": document(dump_file(f"/work/{first.job}/main.tex"))})

    assert ABSENT in response.json()["log"]
    assert f"secret-{token}" not in response.text


def write_to(target: str) -> str:
    # Tectonic writes \openout files only after a successful run, so the document
    # needs a page: otherwise it fails before the write is even tried.
    return (
        "\\newwrite\\f\n"
        f"\\immediate\\openout\\f={target}\n"
        "\\immediate\\write\\f{written}\n"
        "\\immediate\\closeout\\f\n"
        "Page.\n"
    )


def test_openout_inside_the_job_works(compile_tex: Compile, workdir: Path, token: str) -> None:
    # Control for the escape tests: proves a write that is allowed shows up on disk.
    response = compile_tex({"main.tex": document(write_to(f"control-{token}.txt"))})

    assert response.status == 200, response.text
    assert response.job
    assert (workdir / response.job / f"control-{token}.txt").read_text().strip() == "written"


@pytest.mark.parametrize(
    "target",
    [
        "/escape-{token}.txt",
        "/work/escape-{token}.txt",
        "../escape-{token}.txt",
        "../../escape-{token}.txt",
        "/cache/escape-{token}.txt",
        "/bin/escape-{token}.txt",
        "/tmp/escape-{token}.txt",
    ],
)
def test_openout_outside_the_job_fails(
    compile_tex: Compile, workdir: Path, token: str, target: str
) -> None:
    response = compile_tex({"main.tex": document(write_to(target.format(token=token)))})

    assert response.status == 422
    data = response.json()
    assert data["error"] == "compile_failed"
    # Failed on the write itself, not on something else in the document.
    assert any(reason in data["output"] for reason in WRITE_ERRORS), data["output"]
    assert files_named(workdir, token) == []


def test_write18_runs_nothing(compile_tex: Compile, workdir: Path, token: str) -> None:
    commands = [
        f"touch w18-{token}-cwd.txt",
        f"touch /work/w18-{token}-work.txt",
        f'touch "$HOME/w18-{token}-home.txt"',
        f"touch /tmp/w18-{token}-tmp.txt",
    ]
    body = "".join(f"\\immediate\\write18{{{cmd}}}\n" for cmd in commands)
    # Also a \write18 run at shipout, and a control write in the job directory.
    body += f"\\write18{{touch w18-{token}-shipout.txt}}\n"
    body += write_to(f"control-{token}.txt")

    response = compile_tex({"main.tex": document(body)})

    assert response.status == 200, response.text
    assert response.job
    job_dir = workdir / response.job
    assert (job_dir / f"control-{token}.txt").is_file()
    assert files_named(workdir, f"w18-{token}") == []
    log = (job_dir / "main.log").read_text(errors="replace")
    assert "runsystem(" in log
    assert "disabled" in log
