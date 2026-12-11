import uuid

from fastapi import APIRouter, Response, status
from sqlmodel import col, select

from hiremotion_api.db import SessionDep
from hiremotion_api.models.profile import (
    Profile,
    ProfileCreate,
    ProfileRead,
    ProfileSummary,
    ProfileUpdate,
)
from hiremotion_api.routes.crud import NOT_FOUND, apply_patch, get_or_404

router = APIRouter(prefix="/profiles", tags=["profile"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_profile(body: ProfileCreate, session: SessionDep) -> ProfileRead:
    profile = Profile.model_validate(body)
    session.add(profile)
    session.commit()
    return ProfileRead.model_validate(profile)


@router.get("")
def list_profiles(session: SessionDep) -> list[ProfileSummary]:
    profiles = session.exec(select(Profile).order_by(col(Profile.created_at))).all()
    return [ProfileSummary.model_validate(profile) for profile in profiles]


@router.get("/{profile_id}", responses=NOT_FOUND)
def get_profile(profile_id: uuid.UUID, session: SessionDep) -> ProfileRead:
    return ProfileRead.model_validate(get_or_404(session, Profile, profile_id))


@router.patch("/{profile_id}", responses=NOT_FOUND)
def update_profile(profile_id: uuid.UUID, body: ProfileUpdate, session: SessionDep) -> ProfileRead:
    profile = get_or_404(session, Profile, profile_id)
    apply_patch(profile, body)
    session.commit()
    return ProfileRead.model_validate(profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_profile(profile_id: uuid.UUID, session: SessionDep) -> Response:
    session.delete(get_or_404(session, Profile, profile_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
