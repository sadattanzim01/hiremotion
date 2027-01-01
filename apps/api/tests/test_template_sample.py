from pathlib import Path

from hiremotion_api.templates.sample import load_sample_profile

SAMPLE = Path(__file__).resolve().parents[3] / "packages" / "templates" / "_sample" / "profile.json"


def test_sample_profile_loads_with_every_section() -> None:
    profile = load_sample_profile(SAMPLE)
    assert profile.email
    for key in (
        "experiences",
        "projects",
        "education",
        "skills",
        "certifications",
        "awards",
        "volunteering",
    ):
        assert getattr(profile, key), key
    assert len(profile.custom_sections) >= 2


def test_bullets_and_positions_are_filled_in(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_text(
        '{"full_name": "A", "experiences": [{"company": "C", "title": "T", "bullets": ["x", "y"]},'
        ' {"company": "D", "title": "U", "bullets": []}],'
        ' "custom_sections": [{"title": "Talks", "items": [{"title": "One"}]}]}',
        encoding="utf-8",
    )
    profile = load_sample_profile(path)
    first, second = profile.experiences
    assert [b.text for b in first.bullets] == ["x", "y"]
    assert [b.position for b in first.bullets] == [0, 1]
    assert (first.position, second.position) == (0, 1)
    assert first.profile_id == profile.id
    section = profile.custom_sections[0]
    assert section.items[0].section_id == section.id
    assert section.items[0].bullets == []
