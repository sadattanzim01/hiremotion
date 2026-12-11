import uuid
from typing import Any, TypedDict

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship, SQLModel

from hiremotion_api.models.base import JSONDocument, Ordered, PartialDate, TableBase, Tagged


class Link(TypedDict):
    label: str
    url: str


def children(order_by: str) -> dict[str, Any]:
    # The database cascades deletes; the ORM only drops removed rows.
    return {"order_by": order_by, "cascade": "all, delete-orphan", "passive_deletes": True}


def profile_fk() -> Any:
    return Field(foreign_key="profiles.id", ondelete="CASCADE", index=True)


def parent_fk(table: str) -> Any:
    return Field(default=None, foreign_key=f"{table}.id", ondelete="CASCADE", index=True)


def current_has_no_end() -> CheckConstraint:
    return CheckConstraint("NOT (is_current AND end_date IS NOT NULL)", name="current_has_no_end")


class Dated(SQLModel):
    start_date: PartialDate | None = None
    end_date: PartialDate | None = None
    is_current: bool = False


class ProfileBase(SQLModel):
    full_name: str
    headline: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    links: list[Link] = Field(default_factory=list, sa_type=JSONDocument, nullable=False)


class Profile(ProfileBase, TableBase, table=True):
    __tablename__ = "profiles"

    experiences: list["Experience"] = Relationship(
        sa_relationship_kwargs=children("Experience.position")
    )
    projects: list["Project"] = Relationship(sa_relationship_kwargs=children("Project.position"))
    education: list["Education"] = Relationship(
        sa_relationship_kwargs=children("Education.position")
    )
    skills: list["Skill"] = Relationship(sa_relationship_kwargs=children("Skill.position"))


class ExperienceBase(Dated, Ordered, Tagged):
    company: str
    title: str
    location: str | None = None


class Experience(ExperienceBase, TableBase, table=True):
    __tablename__ = "experiences"
    __table_args__ = (current_has_no_end(),)

    profile_id: uuid.UUID = profile_fk()
    bullets: list["Bullet"] = Relationship(sa_relationship_kwargs=children("Bullet.position"))


class ProjectBase(Dated, Ordered, Tagged):
    name: str
    role: str | None = None
    url: str | None = None


class Project(ProjectBase, TableBase, table=True):
    __tablename__ = "projects"
    __table_args__ = (current_has_no_end(),)

    profile_id: uuid.UUID = profile_fk()
    bullets: list["Bullet"] = Relationship(sa_relationship_kwargs=children("Bullet.position"))


class EducationBase(Dated, Ordered, Tagged):
    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    location: str | None = None
    grade: str | None = None


class Education(EducationBase, TableBase, table=True):
    __tablename__ = "education"
    __table_args__ = (current_has_no_end(),)

    profile_id: uuid.UUID = profile_fk()
    bullets: list["Bullet"] = Relationship(sa_relationship_kwargs=children("Bullet.position"))


class SkillBase(Ordered, Tagged):
    name: str
    category: str | None = None


class Skill(SkillBase, TableBase, table=True):
    __tablename__ = "skills"

    profile_id: uuid.UUID = profile_fk()


class BulletBase(Ordered, Tagged):
    text: str


class Bullet(BulletBase, TableBase, table=True):
    __tablename__ = "bullets"
    # Exactly one parent. CAST makes the sum work on Postgres as well as SQLite.
    __table_args__ = (
        CheckConstraint(
            "CAST(experience_id IS NOT NULL AS INTEGER)"
            " + CAST(project_id IS NOT NULL AS INTEGER)"
            " + CAST(education_id IS NOT NULL AS INTEGER) = 1",
            name="one_parent",
        ),
    )

    experience_id: uuid.UUID | None = parent_fk("experiences")
    project_id: uuid.UUID | None = parent_fk("projects")
    education_id: uuid.UUID | None = parent_fk("education")
