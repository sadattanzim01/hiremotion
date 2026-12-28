"""Finds template folders on disk and reads their manifests.

The folder is rescanned on every call, so edits show up without a restart. A
broken template is reported, never fatal.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from hiremotion_api.templates.manifest import Manifest

MANIFEST = "manifest.json"
PREVIEW = "preview.png"


class TemplateNotFoundError(LookupError):
    pass


class TemplateLoadError(BaseModel):
    folder: str
    message: str


@dataclass(frozen=True)
class Template:
    manifest: Manifest
    folder: Path


def describe(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc']) or 'manifest'}: {item['msg']}"
        for item in error.errors()
    )


def load_template(folder: Path) -> Template:
    """Raises ValueError with a readable reason when the folder is not a valid template."""
    manifest_path = folder / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError(f"{MANIFEST} is missing")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{MANIFEST} is not valid JSON: {exc}") from None
    try:
        manifest = Manifest.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"{MANIFEST} is invalid: {describe(exc)}") from None
    if manifest.id != folder.name:
        raise ValueError(f"id {manifest.id!r} does not match the folder name {folder.name!r}")
    main = folder / manifest.main
    if not main.is_file() or main.is_symlink():
        raise ValueError(f"main file {manifest.main!r} is missing")
    return Template(manifest=manifest, folder=folder)


class TemplateLibrary:
    def __init__(self, root: Path) -> None:
        self.root = root

    def scan(self) -> tuple[dict[str, Template], list[TemplateLoadError]]:
        if not self.root.is_dir():
            return {}, [TemplateLoadError(folder=".", message="templates folder not found")]
        templates: dict[str, Template] = {}
        errors: list[TemplateLoadError] = []
        for folder in sorted(self.root.iterdir()):
            if folder.name.startswith((".", "_")) or folder.is_symlink() or not folder.is_dir():
                continue
            try:
                template = load_template(folder)
            except ValueError as exc:
                errors.append(TemplateLoadError(folder=folder.name, message=str(exc)))
            else:
                templates[template.manifest.id] = template
        return templates, errors

    def get(self, template_id: str) -> Template:
        # Looked up among loaded manifests only: the id is never joined into a path.
        templates, _ = self.scan()
        try:
            return templates[template_id]
        except KeyError:
            raise TemplateNotFoundError(template_id) from None
