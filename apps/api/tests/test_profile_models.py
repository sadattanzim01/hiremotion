import uuid
from datetime import UTC
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from hiremotion_api.models import (
    Award,
    Bullet,
    Certification,
    CustomItem,
    CustomSection,
    Education,
    Experience,
    Profile,
    Project,
    Skill,
    Volunteering,
)


def make_profile() -> Profile:
    return Profile(full_name="Ada Lovelace")


def add_experience(session: Session, profile: Profile, **fields: Any) -> Experience:
    experience = Experience(profile_id=profile.id, company="Acme", title="Engineer", **fields)
    session.add(experience)
    session.flush()
    return experience


def test_json_fields_and_timestamps_round_trip(engine: Engine) -> None:
    profile = make_profile()
    profile.links = [{"label": "GitHub", "url": "https://github.com/ada"}]
    with Session(engine) as session:
        session.add(profile)
        session.flush()
        session.add(Skill(profile_id=profile.id, name="Python", tags=["backend", "data"]))
        session.commit()
        profile_id = profile.id

    with Session(engine) as session:
        loaded = session.get_one(Profile, profile_id)
        assert loaded.links == [{"label": "GitHub", "url": "https://github.com/ada"}]
        assert loaded.skills[0].tags == ["backend", "data"]
        assert loaded.created_at.tzinfo == UTC


def test_updated_at_changes_on_update(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.commit()
        before = profile.updated_at

        profile.headline = "Engineer"
        session.commit()
        assert profile.updated_at > before
        assert profile.created_at < profile.updated_at


def test_children_load_in_position_order(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        for position, company in [(2, "C"), (0, "A"), (1, "B")]:
            session.add(
                Experience(profile_id=profile.id, company=company, title="T", position=position)
            )
        session.commit()
        profile_id = profile.id

    with Session(engine) as session:
        loaded = session.get_one(Profile, profile_id)
        assert [e.company for e in loaded.experiences] == ["A", "B", "C"]


def test_deleting_a_profile_deletes_everything_under_it(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        experience = add_experience(session, profile)
        project = Project(profile_id=profile.id, name="Engine")
        education = Education(profile_id=profile.id, institution="Uni")
        volunteering = Volunteering(profile_id=profile.id, organization="Club", role="Tutor")
        session.add_all(
            [
                project,
                education,
                volunteering,
                Skill(profile_id=profile.id, name="Maths"),
                Certification(profile_id=profile.id, name="AWS"),
                Award(profile_id=profile.id, title="Prize"),
            ]
        )
        session.flush()
        session.add_all(
            [
                Bullet(experience_id=experience.id, text="a"),
                Bullet(project_id=project.id, text="b"),
                Bullet(education_id=education.id, text="c"),
                Bullet(volunteering_id=volunteering.id, text="d"),
            ]
        )
        section = CustomSection(profile_id=profile.id, title="Publications")
        session.add(section)
        session.flush()
        custom_item = CustomItem(section_id=section.id, title="Paper")
        session.add(custom_item)
        session.flush()
        session.add(Bullet(custom_item_id=custom_item.id, text="e"))
        session.commit()
        profile_id = profile.id

    with Session(engine) as session:
        session.delete(session.get_one(Profile, profile_id))
        session.commit()

    with Session(engine) as session:
        for model in (
            Experience,
            Project,
            Education,
            Skill,
            Certification,
            Award,
            Volunteering,
            CustomSection,
            CustomItem,
            Bullet,
        ):
            assert session.exec(select(model)).all() == []


def test_deleting_an_item_deletes_its_bullets(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        kept = add_experience(session, profile)
        dropped = add_experience(session, profile)
        session.add_all(
            [Bullet(experience_id=kept.id, text="kept"), Bullet(experience_id=dropped.id, text="x")]
        )
        session.commit()

        session.delete(dropped)
        session.commit()
        assert [b.text for b in session.exec(select(Bullet)).all()] == ["kept"]


@pytest.mark.parametrize(
    "parents",
    [(), ("experience", "project"), ("experience", "volunteering"), ("project", "custom_item")],
)
def test_bullet_needs_exactly_one_parent(engine: Engine, parents: tuple[str, ...]) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        experience = add_experience(session, profile)
        project = Project(profile_id=profile.id, name="Engine")
        volunteering = Volunteering(profile_id=profile.id, organization="Club", role="Tutor")
        section = CustomSection(profile_id=profile.id, title="Publications")
        session.add_all([project, volunteering, section])
        session.flush()
        custom_item = CustomItem(section_id=section.id, title="Paper")
        session.add(custom_item)
        session.flush()
        ids = {
            "experience": experience.id,
            "project": project.id,
            "volunteering": volunteering.id,
            "custom_item": custom_item.id,
        }

        bullet = Bullet(text="orphan")
        for parent in parents:
            setattr(bullet, f"{parent}_id", ids[parent])
        session.add(bullet)
        with pytest.raises(IntegrityError, match="one_parent"):
            session.flush()


def test_deleting_a_custom_section_deletes_its_items_and_bullets(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        kept, dropped = (CustomSection(profile_id=profile.id, title=t) for t in ("Kept", "Gone"))
        session.add_all([kept, dropped])
        session.flush()
        items = [CustomItem(section_id=s.id, title=s.title) for s in (kept, dropped)]
        session.add_all(items)
        session.flush()
        session.add_all([Bullet(custom_item_id=i.id, text=i.title) for i in items])
        session.commit()

        session.delete(dropped)
        session.commit()
        assert [i.title for i in session.exec(select(CustomItem)).all()] == ["Kept"]
        assert [b.text for b in session.exec(select(Bullet)).all()] == ["Kept"]


def test_bullet_parent_must_exist(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(Bullet(experience_id=uuid.uuid4(), text="dangling"))
        with pytest.raises(IntegrityError):
            session.flush()


def test_current_item_has_no_end_date(engine: Engine) -> None:
    with Session(engine) as session:
        profile = make_profile()
        session.add(profile)
        session.flush()
        with pytest.raises(IntegrityError, match="current_has_no_end"):
            add_experience(session, profile, start_date="2024-01", end_date="2025", is_current=True)
