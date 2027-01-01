"""LaTeX templates: folders with manifest.json and a main .tex file, rendered from a profile."""

from hiremotion_api.templates.context import (
    PresetNotFoundError,
    RenderOptions,
    TemplateContext,
    build_context,
)
from hiremotion_api.templates.loader import (
    Template,
    TemplateLibrary,
    TemplateLoadError,
    TemplateNotFoundError,
)
from hiremotion_api.templates.manifest import Manifest, Preset
from hiremotion_api.templates.render import TemplateRenderError, render_template

__all__ = [
    "Manifest",
    "Preset",
    "PresetNotFoundError",
    "RenderOptions",
    "Template",
    "TemplateContext",
    "TemplateLibrary",
    "TemplateLoadError",
    "TemplateNotFoundError",
    "TemplateRenderError",
    "build_context",
    "render_template",
]
