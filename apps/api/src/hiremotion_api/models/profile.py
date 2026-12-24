import uuid
from datetime import datetime
from typing import Any, TypedDict

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship, SQLModel

from hiremotion_api.models.base import JSONDocument, Ordered, PartialDate, TableBase, Tagged


class Link(TypedDict):
    label: str
    url: str


def children(order_by: str) -> dict[str, Any]:
    # The database cascades deletes; the ORM only drops removed rows.
    # selectin loads each level in one query, so reading a profile tree is never N+1.
    return {
        "order_by": order_by,
        "cascade": "all, delete-orphan",
        "passive_deletes": True,
        "lazy": "selectin",
    }


def profile_fk() -> Any:
    return Field(foreign_key="profiles.id", ondelete="CASCADE", index=True)


def parent_fk(table: str) -> Any:
    return Field(default=None, foreign_key=f"{table}.id", ondelete="CASCADE", index=True)


def current_has_no_end() -> CheckConstraint:
    return CheckConstraint("NOT (is_current AND end_date IS NOT NULL)", name="current_has_no_end")


def optional() -> Any:
    # For PATCH bodies: leaving the field out keeps it, and null is rejected.
    return Field(default=None)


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
    certifications: list["Certification"] = Relationship(
        sa_relationship_kwargs=children("Certification.position")
    )
    awards: list["Award"] = Relationship(sa_relationship_kwargs=children("Award.position"))
    volunteering: list["Volunteering"] = Relationship(
        sa_relationship_kwargs=children("Volunteering.position")
    )
    custom_sections: list["CustomSection"] = Relationship(
        sa_relationship_kwargs=children("CustomSection.position")
    )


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


class CertificationBase(Ordered, Tagged):
    name: str
    issuer: str | None = None
    issue_date: PartialDate | None = None
    expiry_date: PartialDate | None = None
    credential_id: str | None = None
    url: str | None = None


class Certification(CertificationBase, TableBase, table=True):
    __tablename__ = "certifications"

    profile_id: uuid.UUID = profile_fk()


class AwardBase(Ordered, Tagged):
    title: str
    issuer: str | None = None
    date: PartialDate | None = None
    description: str | None = None


class Award(AwardBase, TableBase, table=True):
    __tablename__ = "awards"

    profile_id: uuid.UUID = profile_fk()


class VolunteeringBase(Dated, Ordered, Tagged):
    organization: str
    role: str
    location: str | None = None


class Volunteering(VolunteeringBase, TableBase, table=True):
    __tablename__ = "volunteering"
    __table_args__ = (current_has_no_end(),)

    profile_id: uuid.UUID = profile_fk()
    bullets: list["Bullet"] = Relationship(sa_relationship_kwargs=children("Bullet.position"))


class CustomSectionBase(Ordered):
    title: str


class CustomSection(CustomSectionBase, TableBase, table=True):
    """A section the user names, such as Publications or Languages."""

    __tablename__ = "custom_sections"

    profile_id: uuid.UUID = profile_fk()
    items: list["CustomItem"] = Relationship(sa_relationship_kwargs=children("CustomItem.position"))


class CustomItemBase(Dated, Ordered, Tagged):
    title: str
    subtitle: str | None = None
    location: str | None = None
    url: str | None = None


class CustomItem(CustomItemBase, TableBase, table=True):
    __tablename__ = "custom_items"
    __table_args__ = (current_has_no_end(),)

    section_id: uuid.UUID = Field(foreign_key="custom_sections.id", ondelete="CASCADE", index=True)
    bullets: list["Bullet"] = Relationship(sa_relationship_kwargs=children("Bullet.position"))


class BulletBase(Ordered, Tagged):
    text: str


class Bullet(BulletBase, TableBase, table=True):
    __tablename__ = "bullets"
    # Exactly one parent. CAST makes the sum work on Postgres as well as SQLite.
    __table_args__ = (
        CheckConstraint(
            "CAST(experience_id IS NOT NULL AS INTEGER)"
            " + CAST(project_id IS NOT NULL AS INTEGER)"
            " + CAST(education_id IS NOT NULL AS INTEGER)"
            " + CAST(volunteering_id IS NOT NULL AS INTEGER)"
            " + CAST(custom_item_id IS NOT NULL AS INTEGER) = 1",
            name="one_parent",
        ),
    )

    experience_id: uuid.UUID | None = parent_fk("experiences")
    project_id: uuid.UUID | None = parent_fk("projects")
    education_id: uuid.UUID | None = parent_fk("education")
    volunteering_id: uuid.UUID | None = parent_fk("volunteering")
    custom_item_id: uuid.UUID | None = parent_fk("custom_items")


# API schemas. A create body without a position appends the item.


class ProfileCreate(ProfileBase):
    pass


class ExperienceCreate(ExperienceBase):
    pass


class ProjectCreate(ProjectBase):
    pass


class EducationCreate(EducationBase):
    pass


class SkillCreate(SkillBase):
    pass


class CertificationCreate(CertificationBase):
    pass


class AwardCreate(AwardBase):
    pass


class VolunteeringCreate(VolunteeringBase):
    pass


class CustomSectionCreate(CustomSectionBase):
    pass


class CustomItemCreate(CustomItemBase):
    pass


class BulletCreate(BulletBase):
    pass


class ReadBase(SQLModel):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class DatedUpdate(SQLModel):
    start_date: PartialDate | None = None
    end_date: PartialDate | None = None
    is_current: bool = optional()


class TagsUpdate(SQLModel):
    tags: list[str] = optional()


class ProfileUpdate(SQLModel):
    full_name: str = optional()
    headline: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    links: list[Link] = optional()


class ExperienceUpdate(DatedUpdate, TagsUpdate):
    company: str = optional()
    title: str = optional()
    location: str | None = None


class ProjectUpdate(DatedUpdate, TagsUpdate):
    name: str = optional()
    role: str | None = None
    url: str | None = None


class EducationUpdate(DatedUpdate, TagsUpdate):
    institution: str = optional()
    degree: str | None = None
    field_of_study: str | None = None
    location: str | None = None
    grade: str | None = None


class SkillUpdate(TagsUpdate):
    name: str = optional()
    category: str | None = None


class CertificationUpdate(TagsUpdate):
    name: str = optional()
    issuer: str | None = None
    issue_date: PartialDate | None = None
    expiry_date: PartialDate | None = None
    credential_id: str | None = None
    url: str | None = None


class AwardUpdate(TagsUpdate):
    title: str = optional()
    issuer: str | None = None
    date: PartialDate | None = None
    description: str | None = None


class VolunteeringUpdate(DatedUpdate, TagsUpdate):
    organization: str = optional()
    role: str = optional()
    location: str | None = None


class CustomSectionUpdate(SQLModel):
    title: str = optional()


class CustomItemUpdate(DatedUpdate, TagsUpdate):
    title: str = optional()
    subtitle: str | None = None
    location: str | None = None
    url: str | None = None


class BulletUpdate(TagsUpdate):
    text: str = optional()


class BulletRead(BulletBase, ReadBase):
    experience_id: uuid.UUID | None
    project_id: uuid.UUID | None
    education_id: uuid.UUID | None
    volunteering_id: uuid.UUID | None
    custom_item_id: uuid.UUID | None


class ExperienceRead(ExperienceBase, ReadBase):
    profile_id: uuid.UUID
    bullets: list[BulletRead]


class ProjectRead(ProjectBase, ReadBase):
    profile_id: uuid.UUID
    bullets: list[BulletRead]


class EducationRead(EducationBase, ReadBase):
    profile_id: uuid.UUID
    bullets: list[BulletRead]


class SkillRead(SkillBase, ReadBase):
    profile_id: uuid.UUID


class CertificationRead(CertificationBase, ReadBase):
    profile_id: uuid.UUID


class AwardRead(AwardBase, ReadBase):
    profile_id: uuid.UUID


class VolunteeringRead(VolunteeringBase, ReadBase):
    profile_id: uuid.UUID
    bullets: list[BulletRead]


class CustomItemRead(CustomItemBase, ReadBase):
    section_id: uuid.UUID
    bullets: list[BulletRead]


class CustomSectionRead(CustomSectionBase, ReadBase):
    profile_id: uuid.UUID
    items: list[CustomItemRead]


class ProfileSummary(ProfileBase, ReadBase):
    pass


class ProfileRead(ProfileBase, ReadBase):
    experiences: list[ExperienceRead]
    projects: list[ProjectRead]
    education: list[EducationRead]
    skills: list[SkillRead]
    certifications: list[CertificationRead]
    awards: list[AwardRead]
    volunteering: list[VolunteeringRead]
    custom_sections: list[CustomSectionRead]


class Order(SQLModel):
    """Every child id of one parent, in the new order."""

    ids: list[uuid.UUID]
