"""The data a template sees, built from a profile.

Every item section, built-in or custom, becomes the same list of entries, so a
template can draw any section with one loop. Each entry keeps its original
fields in `extra` for templates that want them.
"""

from collections.abc import Iterable, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field

from hiremotion_api.models.profile import (
    AwardRead,
    BulletRead,
    CertificationRead,
    CustomSectionRead,
    EducationRead,
    ExperienceRead,
    Link,
    ProfileRead,
    ProjectRead,
    SkillRead,
    VolunteeringRead,
)
from hiremotion_api.templates.manifest import Labels, Manifest, SectionKey

DEFAULT_TITLES: dict[SectionKey, str] = {
    "summary": "Summary",
    "experience": "Experience",
    "projects": "Projects",
    "education": "Education",
    "skills": "Skills",
    "certifications": "Certifications",
    "awards": "Awards",
    "volunteering": "Volunteering",
}

# Kept out of `extra`: ids, bookkeeping, and fields every entry already has.
NOT_EXTRA = {
    "id",
    "created_at",
    "updated_at",
    "position",
    "profile_id",
    "section_id",
    "bullets",
    "tags",
}


class Entry(BaseModel):
    title: str
    subtitle: str | None = None
    location: str | None = None
    dates: str | None = Field(None, description="Formatted, e.g. 'May 2023 -- Present'")
    start: str | None = None
    end: str | None = None
    is_current: bool = False
    url: str | None = None
    description: str | None = None
    bullets: list[str] = []
    tags: list[str] = []
    extra: dict[str, Any] = Field(default_factory=dict, description="The original fields")


class SkillGroup(BaseModel):
    category: str | None
    skills: list[str]


class Section(BaseModel):
    key: str = Field(description="A built-in section key, or 'custom:<id>'")
    kind: Literal["entries", "skills", "text"]
    title: str
    entries: list[Entry] = []
    groups: list[SkillGroup] = []
    text: str | None = None


class Contact(BaseModel):
    full_name: str
    headline: str | None
    email: str | None
    phone: str | None
    location: str | None
    links: list[Link]


class RenderOptions(BaseModel):
    """Customize mode: reorder or hide sections by key."""

    order: list[str] = Field(default_factory=list, description="Keys first, in this order")
    hidden: set[str] = Field(default_factory=set)


class TemplateContext(BaseModel):
    profile: Contact
    sections: list[Section]

    def variables(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "sections": self.sections,
            "sections_by_key": {section.key: section for section in self.sections},
        }


def format_date(value: str | None, labels: Labels) -> str | None:
    """'2023-05' -> 'May 2023', '2023' -> '2023'."""
    if not value:
        return None
    year, _, month = value.partition("-")
    return f"{labels.months[int(month) - 1]} {year}" if month else year


def date_range(start: str | None, end: str | None, is_current: bool, labels: Labels) -> str | None:
    first = format_date(start, labels)
    last = labels.present if is_current else format_date(end, labels)
    if first and last and first != last:
        return f"{first}{labels.date_separator}{last}"
    return first or last


def joined(*parts: str | None) -> str | None:
    return ", ".join(part for part in parts if part) or None


def extra(item: BaseModel) -> dict[str, Any]:
    return item.model_dump(mode="json", exclude=NOT_EXTRA)


def bullets(items: Iterable[BulletRead]) -> list[str]:
    return [bullet.text for bullet in items]


def experience(item: ExperienceRead, labels: Labels) -> Entry:
    return Entry(
        title=item.title,
        subtitle=item.company,
        location=item.location,
        dates=date_range(item.start_date, item.end_date, item.is_current, labels),
        start=item.start_date,
        end=item.end_date,
        is_current=item.is_current,
        bullets=bullets(item.bullets),
        tags=item.tags,
        extra=extra(item),
    )


def project(item: ProjectRead, labels: Labels) -> Entry:
    return Entry(
        title=item.name,
        subtitle=item.role,
        dates=date_range(item.start_date, item.end_date, item.is_current, labels),
        start=item.start_date,
        end=item.end_date,
        is_current=item.is_current,
        url=item.url,
        bullets=bullets(item.bullets),
        tags=item.tags,
        extra=extra(item),
    )


def education(item: EducationRead, labels: Labels) -> Entry:
    return Entry(
        title=item.institution,
        subtitle=joined(item.degree, item.field_of_study),
        location=item.location,
        dates=date_range(item.start_date, item.end_date, item.is_current, labels),
        start=item.start_date,
        end=item.end_date,
        is_current=item.is_current,
        bullets=bullets(item.bullets),
        tags=item.tags,
        extra=extra(item),
    )


def certification(item: CertificationRead, labels: Labels) -> Entry:
    return Entry(
        title=item.name,
        subtitle=item.issuer,
        dates=format_date(item.issue_date, labels),
        start=item.issue_date,
        end=item.expiry_date,
        url=item.url,
        tags=item.tags,
        extra=extra(item),
    )


def award(item: AwardRead, labels: Labels) -> Entry:
    return Entry(
        title=item.title,
        subtitle=item.issuer,
        dates=format_date(item.date, labels),
        start=item.date,
        description=item.description,
        tags=item.tags,
        extra=extra(item),
    )


def volunteering(item: VolunteeringRead, labels: Labels) -> Entry:
    return Entry(
        title=item.role,
        subtitle=item.organization,
        location=item.location,
        dates=date_range(item.start_date, item.end_date, item.is_current, labels),
        start=item.start_date,
        end=item.end_date,
        is_current=item.is_current,
        bullets=bullets(item.bullets),
        tags=item.tags,
        extra=extra(item),
    )


def custom_section(section: CustomSectionRead, labels: Labels) -> Section:
    entries = [
        Entry(
            title=item.title,
            subtitle=item.subtitle,
            location=item.location,
            dates=date_range(item.start_date, item.end_date, item.is_current, labels),
            start=item.start_date,
            end=item.end_date,
            is_current=item.is_current,
            url=item.url,
            bullets=bullets(item.bullets),
            tags=item.tags,
            extra=extra(item),
        )
        for item in section.items
    ]
    return Section(key=f"custom:{section.id}", kind="entries", title=section.title, entries=entries)


def skill_groups(skills: Sequence[SkillRead]) -> list[SkillGroup]:
    groups: dict[str | None, list[str]] = {}
    for skill in skills:
        groups.setdefault(skill.category, []).append(skill.name)
    return [SkillGroup(category=category, skills=names) for category, names in groups.items()]


def built_in_sections(profile: ProfileRead, manifest: Manifest) -> dict[SectionKey, Section]:
    labels = manifest.labels

    def title(key: SectionKey) -> str:
        return manifest.section_titles.get(key) or DEFAULT_TITLES[key]

    def entries(key: SectionKey, items: list[Entry]) -> Section:
        return Section(key=key, kind="entries", title=title(key), entries=items)

    return {
        "summary": Section(
            key="summary", kind="text", title=title("summary"), text=profile.summary
        ),
        "experience": entries("experience", [experience(i, labels) for i in profile.experiences]),
        "projects": entries("projects", [project(i, labels) for i in profile.projects]),
        "education": entries("education", [education(i, labels) for i in profile.education]),
        "skills": Section(
            key="skills", kind="skills", title=title("skills"), groups=skill_groups(profile.skills)
        ),
        "certifications": entries(
            "certifications", [certification(i, labels) for i in profile.certifications]
        ),
        "awards": entries("awards", [award(i, labels) for i in profile.awards]),
        "volunteering": entries(
            "volunteering", [volunteering(i, labels) for i in profile.volunteering]
        ),
    }


def is_empty(section: Section) -> bool:
    return not (section.entries or section.groups or section.text)


def build_context(
    profile: ProfileRead, manifest: Manifest, options: RenderOptions | None = None
) -> TemplateContext:
    """The sections the template supports, in its order unless options reorder them.

    Empty and hidden sections are left out, so a template never prints an empty heading.
    """
    options = options or RenderOptions()
    built_in = built_in_sections(profile, manifest)
    ordered: list[Section] = []
    for key in manifest.supported_sections:
        if key == "custom":
            ordered.extend(custom_section(s, manifest.labels) for s in profile.custom_sections)
        else:
            ordered.append(built_in[key])

    rank = {key: index for index, key in enumerate(options.order)}
    ordered.sort(key=lambda section: rank.get(section.key, len(rank)))
    sections = [s for s in ordered if s.key not in options.hidden and not is_empty(s)]

    contact = Contact(
        full_name=profile.full_name,
        headline=profile.headline,
        email=profile.email,
        phone=profile.phone,
        location=profile.location,
        links=profile.links,
    )
    return TemplateContext(profile=contact, sections=sections)
