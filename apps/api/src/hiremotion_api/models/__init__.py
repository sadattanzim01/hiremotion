# Import every table model here so Alembic autogenerate sees it.
from hiremotion_api.models.profile import Bullet, Education, Experience, Profile, Project, Skill

__all__ = ["Bullet", "Education", "Experience", "Profile", "Project", "Skill"]
