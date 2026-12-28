import json
from pathlib import Path

import pytest

from hiremotion_api.templates import TemplateLibrary, TemplateNotFoundError
from templates_helpers import write_template


def errors_by_folder(library: TemplateLibrary) -> dict[str, str]:
    return {error.folder: error.message for error in library.scan()[1]}


def test_loads_a_valid_template(tmp_path: Path) -> None:
    write_template(tmp_path, page_limit=1, fonts=["Lato"], section_titles={"experience": "Work"})

    templates, errors = TemplateLibrary(tmp_path).scan()

    assert errors == []
    manifest = templates["generic"].manifest
    assert manifest.type == "resume"
    assert manifest.main == "template.tex"
    assert manifest.page_limit == 1
    assert manifest.section_titles == {"experience": "Work"}
    assert manifest.labels.present == "Present"


def test_broken_templates_are_reported_and_the_rest_still_load(tmp_path: Path) -> None:
    write_template(tmp_path, "good")
    write_template(tmp_path / "x", "inner").rename(tmp_path / "mismatch")
    write_template(tmp_path, "unknown-field", colour="red")
    write_template(tmp_path, "bad-version", version="v1")
    write_template(tmp_path, "no-main", main="other.tex").joinpath("other.tex").unlink()
    write_template(tmp_path, "not-tex", main="template.txt")
    (write_template(tmp_path, "bad-json") / "manifest.json").write_text("{", encoding="utf-8")
    (tmp_path / "no-manifest").mkdir()

    templates, _ = TemplateLibrary(tmp_path).scan()
    errors = errors_by_folder(TemplateLibrary(tmp_path))

    assert list(templates) == ["good"]
    assert "does not match the folder name 'mismatch'" in errors["mismatch"]
    assert "colour: Extra inputs are not permitted" in errors["unknown-field"]
    assert "version" in errors["bad-version"]
    assert "main file 'other.tex' is missing" in errors["no-main"]
    assert "main must be a .tex file" in errors["not-tex"]
    assert "not valid JSON" in errors["bad-json"]
    assert errors["no-manifest"] == "manifest.json is missing"


def test_rejects_duplicate_sections_and_bad_labels(tmp_path: Path) -> None:
    write_template(tmp_path, "dupes", supported_sections=["skills", "skills"])
    write_template(tmp_path, "months", labels={"months": ["Jan"]})

    errors = errors_by_folder(TemplateLibrary(tmp_path))

    assert "duplicates" in errors["dupes"]
    assert "12 names" in errors["months"]


def test_skips_hidden_folders_files_and_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "templates"
    write_template(root, "good")
    (root / ".git").mkdir()
    (root / "_drafts").mkdir()
    (root / "README.md").write_text("docs", encoding="utf-8")
    outside = write_template(tmp_path / "elsewhere", "linked")
    (root / "linked").symlink_to(outside, target_is_directory=True)

    templates, errors = TemplateLibrary(root).scan()

    assert list(templates) == ["good"]
    assert errors == []


def test_missing_root_is_an_error_not_a_crash(tmp_path: Path) -> None:
    templates, errors = TemplateLibrary(tmp_path / "missing").scan()

    assert templates == {}
    assert [error.message for error in errors] == ["templates folder not found"]


@pytest.mark.parametrize(
    "template_id",
    ["../generic", "generic/..", "..", "/etc/passwd", str(Path("/tmp")), "Generic", ""],
)
def test_get_only_matches_loaded_ids(tmp_path: Path, template_id: str) -> None:
    root = tmp_path / "templates"
    write_template(root)
    (tmp_path / "manifest.json").write_text(json.dumps({"id": "x"}), encoding="utf-8")
    library = TemplateLibrary(root)

    assert library.get("generic").manifest.id == "generic"
    with pytest.raises(TemplateNotFoundError):
        library.get(template_id)
