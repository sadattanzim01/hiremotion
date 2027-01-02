"""The starter templates in packages/templates render any profile without errors or leaks.

Compiling them is scripts/template_previews.py's job; this checks the rendered LaTeX.
"""

import re
from pathlib import Path
from typing import Any

import pytest

from hiremotion_api.models.profile import ProfileRead
from hiremotion_api.templates import (
    RenderOptions,
    Template,
    TemplateLibrary,
    build_context,
    render_template,
)
from hiremotion_api.templates.escape import latex_escape
from hiremotion_api.templates.sample import expand, load_sample_profile

TEMPLATES_DIR = Path(__file__).resolve().parents[3] / "packages" / "templates"
SAMPLE = TEMPLATES_DIR / "_sample" / "profile.json"
STARTERS = {"tech", "finance", "healthcare", "academic-cv", "general"}
BAD_URL = "javascript:alert(1)"
TAG = re.compile(r"<<|>>|<%|%>|<#|#>")
HREF_TARGET = re.compile(r"\\href\{([^}]*)\}")

EDGE_CASE: dict[str, Any] = {
    "full_name": "Zoë O'Brien-Ñúñez & Sons_{}",
    "headline": "R&D lead: 100% C# / C++ ~ $5M ^ budget #1",
    "email": "zoe+cv@example.com",
    "phone": "+1 555 0100",
    "location": "Montréal, QC",
    "summary": "Back\\slash, {braces}, 50% & more.",
    "links": [
        {"label": "Bad", "url": BAD_URL},
        {"label": "Site", "url": "https://example.com/a_b?x=1&y=%20#frag"},
    ],
    "experiences": [
        {
            "company": "Acme & Co.",
            "title": "Engineer #2",
            "start_date": "2020-01",
            "is_current": True,
            "bullets": ["Cut costs by 30% & time by $1M_{fast}.", "Used C#, F# and ~/bin."],
        }
    ],
    "projects": [{"name": "xss", "url": BAD_URL, "bullets": []}],
    "education": [{"institution": "École Polytechnique", "grade": "GPA 4.0/4.0", "bullets": []}],
    "skills": [{"name": "C#"}, {"name": "R&D", "category": "Misc_&_Other"}],
    "certifications": [
        {"name": "RN", "issuer": "Board", "credential_id": "RN-42_%", "expiry_date": "2030"}
    ],
    "awards": [{"title": "Prize", "description": "Top 1% of {all}."}],
    "volunteering": [{"organization": "Food Bank", "role": "Lead", "bullets": []}],
    "custom_sections": [
        {
            "title": "Patents & IP_Rights (50%)",
            "items": [
                {"title": "Widget #9", "url": BAD_URL, "bullets": ["Filed in 2024; granted 100%."]},
                {"title": "Only a title"},
            ],
        },
        {"title": "Empty section", "items": []},
        {
            "title": "Languages",
            "items": [{"title": "Français", "subtitle": "Natif"} for _ in range(8)],
        },
    ],
}


def starters() -> dict[str, Template]:
    found, _ = TemplateLibrary(TEMPLATES_DIR).scan()
    return {key: found[key] for key in sorted(STARTERS)}


def cases() -> list[tuple[str, str]]:
    return [
        (template_id, preset)
        for template_id, template in starters().items()
        for preset in template.manifest.presets
    ]


def profiles() -> dict[str, ProfileRead]:
    return {
        "sample": load_sample_profile(SAMPLE),
        "minimal": ProfileRead.model_validate(expand({"full_name": "Ada"})),
        "edge": ProfileRead.model_validate(expand(EDGE_CASE)),
    }


def render(template_id: str, preset: str, profile: ProfileRead) -> str:
    template = TemplateLibrary(TEMPLATES_DIR).get(template_id)
    context = build_context(profile, template.manifest, RenderOptions(preset=preset))
    tex = render_template(template, context).files[template.manifest.main]
    assert isinstance(tex, str)
    return tex


def test_all_templates_load_without_errors() -> None:
    found, errors = TemplateLibrary(TEMPLATES_DIR).scan()
    assert errors == []
    assert found.keys() >= STARTERS
    for template in found.values():
        assert template.manifest.presets, template.manifest.id
        assert template.manifest.options.get("accent_color") == "000000", template.manifest.id


@pytest.mark.parametrize(("template_id", "preset"), cases())
@pytest.mark.parametrize("profile_name", ["sample", "minimal", "edge"])
def test_every_preset_renders(template_id: str, preset: str, profile_name: str) -> None:
    profile = profiles()[profile_name]
    tex = render(template_id, preset, profile)
    assert not TAG.search(tex), TAG.search(tex)
    assert latex_escape(profile.full_name) in tex
    assert tex.rstrip().endswith(r"\end{document}")
    for target in HREF_TARGET.findall(tex):
        assert target.startswith(("https://", "http://", "mailto:")), target


@pytest.mark.parametrize(("template_id", "preset"), cases())
def test_custom_section_titles_appear(template_id: str, preset: str) -> None:
    for profile in (profiles()["sample"], profiles()["edge"]):
        tex = render(template_id, preset, profile)
        for section in profile.custom_sections:
            if section.items:
                assert latex_escape(section.title) in tex, section.title
    assert "Empty section" not in render(template_id, preset, profiles()["edge"])


@pytest.mark.parametrize(("template_id", "preset"), cases())
def test_bad_url_is_printed_but_never_linked(template_id: str, preset: str) -> None:
    tex = render(template_id, preset, profiles()["edge"])
    assert "javascript" not in "".join(HREF_TARGET.findall(tex))
    assert r"\href{https://example.com/a\_b" not in tex
    assert r"\href{https://example.com/a_b?x=1&y=\%20\#frag}" in tex


def test_starter_presets() -> None:
    found = starters()
    orders = {
        (key, preset_id): (preset.order, preset.show_summary)
        for key, template in found.items()
        for preset_id, preset in template.manifest.presets.items()
    }
    assert {key: t.manifest.default_preset for key, t in found.items()} == {
        "academic-cv": "cv",
        "finance": "student",
        "general": "new-grad",
        "healthcare": "clinical",
        "tech": "new-grad",
    }
    assert orders[("finance", "student")][0][:2] == ["education", "experience"]
    assert orders[("finance", "experienced")][0][:2] == ["experience", "education"]
    assert orders[("healthcare", "clinical")] == (
        [
            "summary",
            "certifications",
            "experience",
            "education",
            "skills",
            "volunteering",
            "awards",
            "custom",
        ],
        True,
    )
    assert orders[("healthcare", "new-grad")][0][1:3] == ["education", "certifications"]
    assert orders[("academic-cv", "cv")][0][3] == "custom"
    assert found["academic-cv"].manifest.page_limit is None
    for key in ("general", "tech"):
        for preset_id in ("new-grad", "experienced"):
            assert orders[(key, preset_id)][0][-1] == "skills"
    for key in ("finance", "general", "academic-cv"):
        assert not any(show for (k, _), (_, show) in orders.items() if k == key)
