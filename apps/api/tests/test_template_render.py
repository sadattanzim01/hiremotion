import base64
from pathlib import Path
from typing import Any

import pytest

from hiremotion_api.latex.models import Base64File, CompileRequest
from hiremotion_api.models.profile import ProfileRead
from hiremotion_api.templates import (
    RenderOptions,
    TemplateLibrary,
    TemplateRenderError,
    build_context,
    render_template,
)
from templates_helpers import (
    GENERIC_TEX,
    bullet,
    custom_section,
    item,
    make_profile,
    write_template,
)


def render(
    root: Path,
    profile: ProfileRead,
    options: RenderOptions | None = None,
    template_id: str = "generic",
) -> str:
    template = TemplateLibrary(root).get(template_id)
    request = render_template(template, build_context(profile, template.manifest, options))
    tex = request.files[request.main]
    assert isinstance(tex, str)
    return tex


def with_bullets(**fields: Any) -> dict[str, Any]:
    return item(**{"bullets": [], **fields})


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_template(tmp_path)
    return tmp_path


def test_custom_sections_render_through_the_generic_loop(root: Path) -> None:
    profile = make_profile(
        custom_sections=[
            custom_section("Publications", {"title": "On Engines", "subtitle": "Journal"}),
            custom_section(
                "Languages & Tools",
                {"title": "French"},
                {"title": "Italian", "start_date": "2020-03", "end_date": "2021"},
                {"title": "Greek_1"},
            ),
            custom_section("Empty"),
        ]
    )

    tex = render(root, profile)

    assert "\\subsection*{Publications}\n\\entry{On Engines}{Journal}{}\n" in tex
    assert "\\subsection*{Languages \\& Tools}\n" in tex
    assert "\\entry{French}{}{}\n\\entry{Italian}{}{Mar 2020 -- 2021}\n\\entry{Greek\\_1}" in tex
    assert "Empty" not in tex
    assert tex.index("Publications") < tex.index("Languages")


def test_built_in_sections_use_the_same_entries_shape(root: Path) -> None:
    profile = make_profile(
        summary="Builds 100% of things",
        experiences=[
            with_bullets(
                company="Analytical Engines",
                title="Engineer",
                start_date="2023-05",
                is_current=True,
                bullets=[bullet("Cut costs by 30% & time")],
            )
        ],
        education=[
            with_bullets(
                institution="Uni",
                degree="BSc",
                field_of_study="Maths",
                grade="3.9 GPA",
                start_date="2019",
                end_date="2023",
            )
        ],
        skills=[
            item(name="Python", category="Languages"),
            item(name="LaTeX", category="Tools"),
            item(name="C#", category="Languages"),
        ],
    )

    tex = render(root, profile)

    assert "\\subsection*{Summary}\nBuilds 100\\% of things\n" in tex
    assert "\\entry{Engineer}{Analytical Engines}{May 2023 -- Present}\n" in tex
    assert "\\item Cut costs by 30\\% \\& time\n" in tex
    assert "\\entry{Uni}{BSc, Maths}{2019 -- 2023}\n" in tex
    assert "\\skills{Languages}{Python, C\\#}\n\\skills{Tools}{LaTeX}\n" in tex


def test_entries_carry_original_fields_in_extra(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex="<< sections_by_key.education.entries[0].extra.grade >>|"
        "<< sections_by_key.certifications.entries[0].extra.credential_id >>|"
        "<< sections_by_key.certifications.entries[0].extra.expiry_date >>",
        supported_sections=["education", "certifications"],
    )
    profile = make_profile(
        education=[with_bullets(institution="Uni", grade="3.9_GPA")],
        certifications=[item(name="AWS", credential_id="ID#1", issue_date="2024")],
    )

    assert render(tmp_path, profile) == "3.9\\_GPA|ID\\#1|"


def test_order_hidden_titles_and_labels(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex="<% for s in sections %><< s.key >>=<< s.title >>;<% endfor %>",
        supported_sections=["experience", "custom", "skills"],
        section_titles={"experience": "Work History"},
    )
    publications = custom_section("Publications", {"title": "Paper"})
    profile = make_profile(
        experiences=[with_bullets(company="A", title="B")],
        skills=[item(name="Python", category=None)],
        custom_sections=[publications],
    )
    custom_key = f"custom:{publications['id']}"

    assert render(tmp_path, profile) == (
        f"experience=Work History;{custom_key}=Publications;skills=Skills;"
    )
    options = RenderOptions(order=["skills", custom_key], hidden={"experience"})
    assert render(tmp_path, profile, options) == f"skills=Skills;{custom_key}=Publications;"


def test_unsupported_sections_are_left_out(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex="<% for s in sections %><< s.key >>;<% endfor %>",
        supported_sections=["skills"],
    )
    profile = make_profile(
        summary="Hi",
        skills=[item(name="Python", category=None)],
        custom_sections=[custom_section("Talks", {"title": "Keynote"})],
    )

    assert render(tmp_path, profile) == "skills;"


def test_labels_change_dates(tmp_path: Path) -> None:
    months = ["janv.", *[f"m{n}" for n in range(2, 13)]]
    write_template(
        tmp_path,
        tex="<< sections[0].entries[0].dates >>|<< '2020-01' | date >>",
        supported_sections=["experience"],
        labels={"present": "aujourd'hui", "months": months, "date_separator": " à "},
    )
    profile = make_profile(
        experiences=[with_bullets(company="A", title="B", start_date="2022-01", is_current=True)]
    )

    assert render(tmp_path, profile) == "janv. 2022 à aujourd'hui|janv. 2020"


def test_profile_text_cannot_inject_latex_or_template_code(tmp_path: Path) -> None:
    write_template(tmp_path, tex="<< profile.full_name >>|<< profile.headline >>")
    profile = make_profile(
        full_name=r"\input{/etc/passwd}\immediate\write18{rm -rf /}",
        headline="<< profile.__class__ >> <% raw %>",
    )

    assert render(tmp_path, profile) == (
        r"\textbackslash{}input\{/etc/passwd\}\textbackslash{}immediate"
        r"\textbackslash{}write18\{rm -rf /\}|<< profile.\_\_class\_\_ >> <\% raw \%>"
    )


def test_links_raw_and_latex_syntax_in_template_text(tmp_path: Path) -> None:
    write_template(
        tmp_path,
        tex="% a {comment} & 50%\n"
        "<% for l in profile.links %>\\item << href(l.url, l.label) >> << l.url | url >>\n"
        "<% endfor %>"
        "<< '\\\\textbf{x}' | raw >>\n",
    )
    profile = make_profile(
        links=[
            {"label": "Site_1", "url": "https://ex.com/a#b"},
            {"label": "Bad", "url": "javascript:alert(1)"},
        ]
    )

    assert render(tmp_path, profile) == (
        "% a {comment} & 50%\n"
        "\\item \\href{https://ex.com/a\\#b}{Site\\_1} https://ex.com/a\\#b\n"
        "\\item Bad javascript:alert(1)\n"
        "\\textbf{x}\n"
    )


def test_undefined_field_reports_the_line(tmp_path: Path) -> None:
    write_template(tmp_path, tex="line one\n\nx << profile.nmae >>\n")

    with pytest.raises(TemplateRenderError) as error:
        render(tmp_path, make_profile())

    assert error.value.line == 3
    assert "nmae" in error.value.message


def test_syntax_error_reports_the_line(tmp_path: Path) -> None:
    write_template(tmp_path, tex="ok\n<% for x in sections %>\nnever closed\n")

    with pytest.raises(TemplateRenderError) as error:
        render(tmp_path, make_profile())

    assert error.value.line is not None
    assert "endfor" in error.value.message


@pytest.mark.parametrize(
    "expression",
    [
        "profile.__class__",
        "profile.__class__.__mro__",
        "''.__class__.__mro__[1].__subclasses__()",
        "sections_by_key.__class__",
    ],
)
def test_sandbox_blocks_internals(tmp_path: Path, expression: str) -> None:
    write_template(tmp_path, tex=f"<< {expression} >>")

    with pytest.raises(TemplateRenderError, match="unsafe"):
        render(tmp_path, make_profile())


def test_compile_request_includes_support_files(tmp_path: Path) -> None:
    logo = b"\x89PNG\r\n\x1a\n\x00binary"
    write_template(
        tmp_path,
        files={
            "style.sty": "\\ProvidesPackage{style}\n",
            "fonts/Lato.otf": b"\x00\x01font",
            "logo.png": logo,
            "preview.png": b"preview",
            ".DS_Store": b"junk",
            ".git/config": "secret",
        },
    )
    template = TemplateLibrary(tmp_path).get("generic")

    request = render_template(template, build_context(make_profile(), template.manifest))

    assert isinstance(request, CompileRequest)
    assert request.main == "template.tex"
    assert sorted(request.files) == ["fonts/Lato.otf", "logo.png", "style.sty", "template.tex"]
    assert request.files["style.sty"] == "\\ProvidesPackage{style}\n"
    assert request.files["logo.png"] == Base64File(base64=base64.b64encode(logo).decode())


def test_support_files_skip_symlinks(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("secret", encoding="utf-8")
    folder = write_template(tmp_path / "templates")
    (folder / "leak.tex").symlink_to(secret)

    template = TemplateLibrary(tmp_path / "templates").get("generic")
    request = render_template(template, build_context(make_profile(), template.manifest))

    assert sorted(request.files) == ["template.tex"]


def test_generic_template_renders_an_empty_profile(root: Path) -> None:
    tex = render(root, make_profile())

    assert tex == (
        "\\documentclass{article}\n\\begin{document}\n\\section*{Ada Lovelace}\n\\end{document}\n"
    )
    assert GENERIC_TEX.startswith("\\documentclass")
