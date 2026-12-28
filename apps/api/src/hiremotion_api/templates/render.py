"""Renders a template's main file with the profile context into a compile request."""

import base64
import traceback
from pathlib import Path, PurePosixPath

from jinja2 import StrictUndefined, TemplateError, TemplateSyntaxError
from jinja2.sandbox import SandboxedEnvironment

from hiremotion_api.latex.models import Base64File, CompileRequest, check_path
from hiremotion_api.templates.context import TemplateContext, format_date
from hiremotion_api.templates.escape import finalize, href, raw_filter, url_filter
from hiremotion_api.templates.loader import MANIFEST, PREVIEW, Template
from hiremotion_api.templates.manifest import Labels

# Sent to the sandbox as text; any other file is sent as base64.
TEXT_SUFFIXES = frozenset({".tex", ".cls", ".sty", ".bib", ".bst", ".cfg", ".clo", ".def", ".fd"})
SOURCE_NAME = "<template>"


class TemplateRenderError(Exception):
    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message if line is None else f"line {line}: {message}")
        self.message = message
        self.line = line


def make_environment(labels: Labels) -> SandboxedEnvironment:
    env = SandboxedEnvironment(
        block_start_string="<%",
        block_end_string="%>",
        variable_start_string="<<",
        variable_end_string=">>",
        comment_start_string="<#",
        comment_end_string="#>",
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=StrictUndefined,
        finalize=finalize,
        autoescape=False,
    )
    env.filters["raw"] = raw_filter
    env.filters["url"] = url_filter
    env.filters["date"] = lambda value: format_date(value, labels)
    env.globals["href"] = href
    return env


def error_line(exc: BaseException) -> int | None:
    if isinstance(exc, TemplateSyntaxError):
        return exc.lineno
    # Jinja rewrites tracebacks so template frames carry template line numbers.
    lines = [
        frame.lineno
        for frame in traceback.extract_tb(exc.__traceback__)
        if frame.filename == SOURCE_NAME
    ]
    return lines[-1] if lines else None


def render_source(source: str, context: TemplateContext, labels: Labels) -> str:
    env = make_environment(labels)
    try:
        return env.from_string(source).render(context.variables())
    except TemplateError as exc:
        raise TemplateRenderError(exc.message or type(exc).__name__, error_line(exc)) from exc


def support_files(template: Template) -> dict[str, str | Base64File]:
    """Every other file in the folder, except the manifest, preview and hidden files."""
    files: dict[str, str | Base64File] = {}
    for path in sorted(template.folder.rglob("*")):
        relative = PurePosixPath(path.relative_to(template.folder).as_posix())
        name = str(relative)
        if (
            path.is_symlink()
            or not path.is_file()
            or name in (MANIFEST, PREVIEW, template.manifest.main)
            or any(part.startswith(".") for part in relative.parts)
        ):
            continue
        check_path(name)
        files[name] = read_file(path)
    return files


def read_file(path: Path) -> str | Base64File:
    if path.suffix in TEXT_SUFFIXES:
        return path.read_text(encoding="utf-8")
    return Base64File(base64=base64.b64encode(path.read_bytes()).decode("ascii"))


def render_template(template: Template, context: TemplateContext) -> CompileRequest:
    manifest = template.manifest
    source = (template.folder / manifest.main).read_text(encoding="utf-8")
    tex = render_source(source, context, manifest.labels)
    try:
        files = support_files(template)
    except (ValueError, OSError, UnicodeDecodeError) as exc:
        raise TemplateRenderError(f"cannot read template files: {exc}") from exc
    return CompileRequest(main=manifest.main, files={manifest.main: tex, **files})
