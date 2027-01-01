"""Sample profiles in a short JSON form, for template previews and compile checks.

The file uses ProfileRead's field names but leaves out ids, timestamps and
positions, and bullets are plain strings. Those are filled in here.
"""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hiremotion_api.models.profile import ProfileRead

SAMPLE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
ITEM_LISTS = (
    "experiences",
    "projects",
    "education",
    "skills",
    "certifications",
    "awards",
    "volunteering",
)
BULLET_PARENTS = (
    "experience_id",
    "project_id",
    "education_id",
    "volunteering_id",
    "custom_item_id",
)


def stamp(data: dict[str, Any], position: int = 0, **fields: Any) -> dict[str, Any]:
    return {
        "id": uuid.uuid4(),
        "created_at": SAMPLE_TIME,
        "updated_at": SAMPLE_TIME,
        "position": position,
        **fields,
        **data,
    }


def bullets(texts: list[str]) -> list[dict[str, Any]]:
    return [
        stamp({"text": text}, i, **dict.fromkeys(BULLET_PARENTS)) for i, text in enumerate(texts)
    ]


def item(data: dict[str, Any], position: int, **fields: Any) -> dict[str, Any]:
    data = dict(data)
    if "bullets" in data:
        data["bullets"] = bullets(data["bullets"])
    return stamp(data, position, **fields)


def expand(data: dict[str, Any]) -> dict[str, Any]:
    profile = stamp({key: value for key, value in data.items() if key not in ITEM_LISTS})
    profile_id = profile["id"]
    for key in ITEM_LISTS:
        profile[key] = [
            item(entry, i, profile_id=profile_id) for i, entry in enumerate(data.get(key, []))
        ]
    sections = []
    for i, section in enumerate(data.get("custom_sections", [])):
        section_id = uuid.uuid4()
        items = [
            item({"bullets": [], **entry}, j, section_id=section_id)
            for j, entry in enumerate(section.get("items", []))
        ]
        sections.append(stamp({**section, "items": items}, i, id=section_id, profile_id=profile_id))
    profile["custom_sections"] = sections
    return profile


def load_sample_profile(path: Path) -> ProfileRead:
    data = json.loads(path.read_text(encoding="utf-8"))
    return ProfileRead.model_validate(expand(data))
