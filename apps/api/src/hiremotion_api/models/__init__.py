# Import every table model here so Alembic autogenerate sees it.
from hiremotion_api.models.profile import (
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

__all__ = [
    "Award",
    "Bullet",
    "Certification",
    "CustomItem",
    "CustomSection",
    "Education",
    "Experience",
    "Profile",
    "Project",
    "Skill",
    "Volunteering",
]
