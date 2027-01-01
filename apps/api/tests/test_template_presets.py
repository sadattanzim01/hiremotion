from pathlib import Path
from typing import Any

import pytest

from hiremotion_api.models.profile import ProfileRead
from hiremotion_api.templates import (
    PresetNotFoundError,
    RenderOptions,
    TemplateLibrary,
    build_context,
    render_template,
)
from templates_helpers import custom_section, item, make_profile, write_template

SECTIONS = ["summary", "experience", "education", "custom", "skills"]
KEYS_TEX = "<% for s in sections %><< s.title >>;<% endfor %>"
REPO_TEMPLATES = Path(__file__).resolve().parents[3] / "packages" / "templates"


def presets(**extra: Any) -> dict[str, Any]:
    return {
        "presets": {
            "new-grad": {"name": "New grad", "order": ["education", "experience"]},
            "experienced": {
                "name": "Experienced",
                "order": ["experience", "education", "skills"],
                "show_summary": False,
            },
        },
        "default_preset": "experienced",
        **extra,
    }


def profile() -> ProfileRead:
    return make_profile(
        summary="Hi",
        experiences=[item(company="A", title="Dev", bullets=[])],
        education=[item(institution="U", bullets=[])],
        skills=[item(name="Python", category=None)],
        custom_sections=[
            custom_section("Talks", {"title": "Keynote"}),
            custom_section("Languages", {"title": "French"}),
        ],
    )


def titles(
    root: Path, options: RenderOptions | None = None, data: ProfileRead | None = None
) -> list[str]:
    template = TemplateLibrary(root).get("generic")
    context = build_context(data or profile(), template.manifest, options)
    return [section.title for section in context.sections]


def load_error(root: Path, **manifest: Any) -> str:
    write_template(root, "t", supported_sections=SECTIONS, **manifest)
    _, errors = TemplateLibrary(root).scan()
    assert len(errors) == 1
    return errors[0].message


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_template(tmp_path, tex=KEYS_TEX, supported_sections=SECTIONS, **presets())
    return tmp_path


@pytest.mark.parametrize(
    ("manifest", "message"),
    [
        ({"presets": {"p": {"name": "P", "order": ["hobbies"]}}, "default_preset": "p"}, "order"),
        (
            {"presets": {"p": {"name": "P", "hidden": ["awards"]}}, "default_preset": "p"},
            "not in supported_sections: awards",
        ),
        (
            {"presets": {"p": {"name": "P", "order": ["skills", "skills"]}}, "default_preset": "p"},
            "order has duplicates: skills",
        ),
        (
            {
                "presets": {"p": {"name": "P", "hidden": ["custom", "custom"]}},
                "default_preset": "p",
            },
            "hidden has duplicates: custom",
        ),
        (
            {
                "presets": {"p": {"name": "P", "order": ["skills"], "hidden": ["skills"]}},
                "default_preset": "p",
            },
            "in both order and hidden: skills",
        ),
        ({"presets": {"p": {"name": "P"}}, "default_preset": "q"}, "'q' is not in presets"),
        ({"presets": {"p": {"name": "P"}}}, "default_preset is required"),
        ({"default_preset": "p"}, "'p' is not in presets"),
        ({"presets": {"Bad Id": {"name": "P"}}, "default_preset": "p"}, "presets"),
        ({"presets": {"p": {"name": "P", "colour": "red"}}, "default_preset": "p"}, "colour"),
        ({"options": {"accent": {"nested": 1}}}, "options"),
    ],
)
def test_invalid_presets_and_options_are_reported(
    tmp_path: Path, manifest: dict[str, Any], message: str
) -> None:
    assert message in load_error(tmp_path, **manifest)


def test_default_preset_is_used_when_none_is_chosen(root: Path) -> None:
    # show_summary false hides the summary; unlisted custom sections follow in profile order.
    assert titles(root) == ["Experience", "Education", "Skills", "Talks", "Languages"]


def test_a_chosen_preset_is_used(root: Path) -> None:
    assert titles(root, RenderOptions(preset="new-grad")) == [
        "Education",
        "Experience",
        "Summary",
        "Talks",
        "Languages",
        "Skills",
    ]


def test_unknown_preset_is_an_error(root: Path) -> None:
    with pytest.raises(PresetNotFoundError, match="no preset 'senior'"):
        titles(root, RenderOptions(preset="senior"))


def test_without_presets_the_supported_order_is_used(tmp_path: Path) -> None:
    write_template(tmp_path, tex=KEYS_TEX, supported_sections=SECTIONS)
    assert titles(tmp_path) == [
        "Summary",
        "Experience",
        "Education",
        "Talks",
        "Languages",
        "Skills",
    ]


def test_explicit_order_overrides_the_preset(root: Path) -> None:
    # The preset's show_summary still applies: only order was given.
    assert titles(root, RenderOptions(order=["skills", "custom"])) == [
        "Skills",
        "Talks",
        "Languages",
        "Experience",
        "Education",
    ]


def test_explicit_empty_order_falls_back_to_supported_order(root: Path) -> None:
    assert titles(root, RenderOptions(order=[])) == [
        "Experience",
        "Education",
        "Talks",
        "Languages",
        "Skills",
    ]


def test_explicit_hidden_replaces_preset_hidden_and_show_summary(root: Path) -> None:
    assert titles(root, RenderOptions(hidden={"custom", "education"})) == [
        "Experience",
        "Skills",
        "Summary",
    ]


def test_custom_placeholder_keeps_profile_order(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex=KEYS_TEX,
        supported_sections=SECTIONS,
        presets={"p": {"name": "P", "order": ["custom", "skills"]}},
        default_preset="p",
    )
    assert titles(tmp_path) == [
        "Talks",
        "Languages",
        "Skills",
        "Summary",
        "Experience",
        "Education",
    ]


def test_a_specific_custom_section_in_options_beats_the_placeholder(root: Path) -> None:
    data = profile()
    languages = data.custom_sections[1]
    options = RenderOptions(order=[f"custom:{languages.id}", "experience", "custom"], hidden=set())
    assert titles(root, options, data) == [
        "Languages",
        "Experience",
        "Talks",
        "Summary",
        "Education",
        "Skills",
    ]


def test_options_reach_the_template_escaped(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex=r"\definecolor{accent}{HTML}{<< options.accent_color >>}<< options.note >>",
        supported_sections=["skills"],
        options={"accent_color": "000000", "note": "50%"},
    )
    template = TemplateLibrary(tmp_path).get("generic")
    context = build_context(make_profile(), template.manifest)
    tex = render_template(template, context).files["template.tex"]
    assert tex == r"\definecolor{accent}{HTML}{000000}50\%"


def test_tech_presets_put_skills_last() -> None:
    manifest = TemplateLibrary(REPO_TEMPLATES).get("tech").manifest
    assert manifest.default_preset == "experienced"
    assert manifest.options["accent_color"] == "000000"
    for preset in manifest.presets.values():
        assert preset.order[-1] == "skills"
        assert not preset.show_summary
    assert manifest.presets["new-grad"].order[0] == "education"
    assert manifest.presets["experienced"].order[0] == "experience"
