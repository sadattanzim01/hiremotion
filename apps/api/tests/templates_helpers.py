"""Profiles and template folders for the template tests."""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hiremotion_api.models.profile import ProfileRead

NOW = datetime(2026, 1, 1, tzinfo=UTC)
PROFILE_ID = uuid.uuid4()

GENERIC_TEX = r"""\documentclass{article}
<# One loop for every section, whatever its name. #>
\begin{document}
\section*{<< profile.full_name >>}
<% for section in sections %>
\subsection*{<< section.title >>}
<% if section.kind == "entries" %>
<% for entry in section.entries %>
\entry{<< entry.title >>}{<< entry.subtitle >>}{<< entry.dates >>}
<% for bullet in entry.bullets %>
\item << bullet >>
<% endfor %>
<% endfor %>
<% elif section.kind == "skills" %>
<% for group in section.groups %>
\skills{<< group.category >>}{<< group.skills | join(", ") >>}
<% endfor %>
<% else %>
<< section.text >>
<% endif %>
<% endfor %>
\end{document}
"""


def read_base(**fields: Any) -> dict[str, Any]:
    return {"id": uuid.uuid4(), "created_at": NOW, "updated_at": NOW, "tags": [], **fields}


def item(**fields: Any) -> dict[str, Any]:
    """A profile item; sections with bullets need bullets=[] or a list of bullet()."""
    return read_base(profile_id=PROFILE_ID, **fields)


def bullet(text: str) -> dict[str, Any]:
    return read_base(
        text=text,
        experience_id=None,
        project_id=None,
        education_id=None,
        volunteering_id=None,
        custom_item_id=None,
    )


def custom_section(title: str, *items: dict[str, Any]) -> dict[str, Any]:
    section_id = uuid.uuid4()
    return read_base(
        id=section_id,
        profile_id=PROFILE_ID,
        title=title,
        items=[read_base(section_id=section_id, bullets=[], **item) for item in items],
    )


def make_profile(**fields: Any) -> ProfileRead:
    data: dict[str, Any] = {
        "full_name": "Ada Lovelace",
        "links": [],
        "experiences": [],
        "projects": [],
        "education": [],
        "skills": [],
        "certifications": [],
        "awards": [],
        "volunteering": [],
        "custom_sections": [],
        **fields,
    }
    return ProfileRead.model_validate(read_base(id=PROFILE_ID, **data))


def write_template(
    root: Path,
    template_id: str = "generic",
    tex: str = GENERIC_TEX,
    files: dict[str, str | bytes] | None = None,
    **manifest: Any,
) -> Path:
    folder = root / template_id
    folder.mkdir(parents=True)
    data = {
        "id": template_id,
        "name": "Generic",
        "industry": "general",
        "author": "HireMotion",
        "version": "1.0.0",
        "supported_sections": [
            "summary",
            "experience",
            "projects",
            "education",
            "skills",
            "certifications",
            "awards",
            "volunteering",
            "custom",
        ],
        **manifest,
    }
    (folder / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
    (folder / data.get("main", "template.tex")).write_text(tex, encoding="utf-8")
    for name, content in (files or {}).items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    return folder
