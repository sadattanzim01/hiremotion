"""Routes for the items under a parent and the bullets under an item.

The item types share one shape, so one factory builds their routes. Most
items belong to a profile; custom items belong to a custom section.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from types import GenericAlias
from typing import Annotated, Any, cast

from fastapi import APIRouter, Path, Response, status
from sqlmodel import Session, SQLModel, col, select

from hiremotion_api.db import SessionDep
from hiremotion_api.models.base import TableBase
from hiremotion_api.models.profile import (
    Award,
    AwardCreate,
    AwardRead,
    AwardUpdate,
    Bullet,
    BulletCreate,
    BulletRead,
    BulletUpdate,
    Certification,
    CertificationCreate,
    CertificationRead,
    CertificationUpdate,
    CustomItem,
    CustomItemCreate,
    CustomItemRead,
    CustomItemUpdate,
    CustomSection,
    CustomSectionCreate,
    CustomSectionRead,
    CustomSectionUpdate,
    Education,
    EducationCreate,
    EducationRead,
    EducationUpdate,
    Experience,
    ExperienceCreate,
    ExperienceRead,
    ExperienceUpdate,
    Order,
    Profile,
    Project,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    Skill,
    SkillCreate,
    SkillRead,
    SkillUpdate,
    Volunteering,
    VolunteeringCreate,
    VolunteeringRead,
    VolunteeringUpdate,
)
from hiremotion_api.routes.crud import (
    NOT_FOUND,
    apply_order,
    apply_patch,
    check_dates,
    get_or_404,
    next_position,
)

type ItemTable = (
    Experience
    | Project
    | Education
    | Skill
    | Certification
    | Award
    | Volunteering
    | CustomSection
    | CustomItem
)


@dataclass(frozen=True)
class Parent:
    table: type[TableBase]
    fk: str  # the child's column, also the URL parameter
    path: str  # URL segment


PROFILE = Parent(Profile, "profile_id", "profiles")
CUSTOM_SECTION = Parent(CustomSection, "section_id", "custom-sections")


@dataclass(frozen=True)
class ItemKind:
    table: type[ItemTable]
    create: type[SQLModel]
    update: type[SQLModel]
    read: type[SQLModel]
    path: str  # URL segment under the parent
    one: str  # names operations: create_<one>, list_<many>
    many: str
    has_bullets: bool
    parent: Parent = PROFILE
    member_path: str | None = None  # URL segment of one item, if not path

    @property
    def member(self) -> str:
        return self.member_path or self.path


ITEM_KINDS = (
    ItemKind(
        Experience,
        ExperienceCreate,
        ExperienceUpdate,
        ExperienceRead,
        "experiences",
        "experience",
        "experiences",
        has_bullets=True,
    ),
    ItemKind(
        Project,
        ProjectCreate,
        ProjectUpdate,
        ProjectRead,
        "projects",
        "project",
        "projects",
        has_bullets=True,
    ),
    ItemKind(
        Education,
        EducationCreate,
        EducationUpdate,
        EducationRead,
        "education",
        "education",
        "education",
        has_bullets=True,
    ),
    ItemKind(
        Skill, SkillCreate, SkillUpdate, SkillRead, "skills", "skill", "skills", has_bullets=False
    ),
    ItemKind(
        Certification,
        CertificationCreate,
        CertificationUpdate,
        CertificationRead,
        "certifications",
        "certification",
        "certifications",
        has_bullets=False,
    ),
    ItemKind(
        Award, AwardCreate, AwardUpdate, AwardRead, "awards", "award", "awards", has_bullets=False
    ),
    ItemKind(
        Volunteering,
        VolunteeringCreate,
        VolunteeringUpdate,
        VolunteeringRead,
        "volunteering",
        "volunteering",
        "volunteering",
        has_bullets=True,
    ),
    ItemKind(
        CustomSection,
        CustomSectionCreate,
        CustomSectionUpdate,
        CustomSectionRead,
        "custom-sections",
        "custom_section",
        "custom_sections",
        has_bullets=False,
    ),
    ItemKind(
        CustomItem,
        CustomItemCreate,
        CustomItemUpdate,
        CustomItemRead,
        "items",
        "custom_item",
        "custom_items",
        has_bullets=True,
        parent=CUSTOM_SECTION,
        member_path="custom-items",
    ),
)


def annotate[F: Callable[..., Any]](handler: F, **annotations: Any) -> F:
    # Some types are only known here at runtime; FastAPI reads them from the annotations.
    handler.__annotations__.update(annotations)
    return handler


def list_of(model: type[SQLModel]) -> Any:
    return GenericAlias(list, (model,))


def item_router(kind: ItemKind) -> APIRouter:
    router = APIRouter(tags=["profile"], responses=NOT_FOUND)
    table = kind.table
    parent = kind.parent
    parent_column = col(getattr(table, parent.fk))
    # Handlers take parent_id; the URL names it after the parent, such as profile_id.
    parent_id_type = Annotated[uuid.UUID, Path(alias=parent.fk)]

    def items_of(session: Session, parent_id: uuid.UUID) -> list[ItemTable]:
        rows = session.exec(
            select(table).where(parent_column == parent_id).order_by(col(table.position))
        )
        # select() on a union of tables types its rows as plain SQLModel.
        return cast(list[ItemTable], list(rows.all()))

    def create(parent_id: uuid.UUID, body: SQLModel, session: SessionDep) -> SQLModel:
        get_or_404(session, parent.table, parent_id)
        extra: dict[str, Any] = {parent.fk: parent_id}
        if "position" not in body.model_fields_set:
            siblings = parent_column == parent_id
            extra["position"] = next_position(session, col(table.position), siblings)
        row = table.model_validate(body, update=extra)
        check_dates(row)
        session.add(row)
        session.commit()
        return kind.read.model_validate(row)

    def list_items(parent_id: uuid.UUID, session: SessionDep) -> list[SQLModel]:
        get_or_404(session, parent.table, parent_id)
        return [kind.read.model_validate(row) for row in items_of(session, parent_id)]

    def update(item_id: uuid.UUID, body: SQLModel, session: SessionDep) -> SQLModel:
        row = get_or_404(session, table, item_id)
        apply_patch(row, body)
        session.commit()
        return kind.read.model_validate(row)

    def delete(item_id: uuid.UUID, session: SessionDep) -> Response:
        session.delete(get_or_404(session, table, item_id))
        session.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    def reorder(parent_id: uuid.UUID, body: Order, session: SessionDep) -> list[SQLModel]:
        get_or_404(session, parent.table, parent_id)
        rows = apply_order(items_of(session, parent_id), body.ids)
        session.commit()
        return [kind.read.model_validate(row) for row in rows]

    collection = f"/{parent.path}/{{{parent.fk}}}/{kind.path}"
    member = f"/{kind.member}/{{item_id}}"
    router.add_api_route(
        collection,
        annotate(create, parent_id=parent_id_type, body=kind.create),
        methods=["POST"],
        name=f"create_{kind.one}",
        response_model=kind.read,
        status_code=status.HTTP_201_CREATED,
    )
    router.add_api_route(
        collection,
        annotate(list_items, parent_id=parent_id_type),
        methods=["GET"],
        name=f"list_{kind.many}",
        response_model=list_of(kind.read),
    )
    router.add_api_route(
        member,
        annotate(update, body=kind.update),
        methods=["PATCH"],
        name=f"update_{kind.one}",
        response_model=kind.read,
    )
    router.add_api_route(
        member,
        delete,
        methods=["DELETE"],
        name=f"delete_{kind.one}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    router.add_api_route(
        f"{collection}/order",
        annotate(reorder, parent_id=parent_id_type),
        methods=["PUT"],
        name=f"reorder_{kind.many}",
        response_model=list_of(kind.read),
    )
    if kind.has_bullets:
        router.include_router(bullet_router(kind))
    return router


def bullet_router(kind: ItemKind) -> APIRouter:
    router = APIRouter()
    table = kind.table
    parent_id = getattr(Bullet, f"{kind.one}_id")

    def bullets_of(session: Session, item_id: uuid.UUID) -> list[Bullet]:
        rows = session.exec(
            select(Bullet).where(col(parent_id) == item_id).order_by(col(Bullet.position))
        )
        return list(rows.all())

    def create(item_id: uuid.UUID, body: BulletCreate, session: SessionDep) -> BulletRead:
        get_or_404(session, table, item_id)
        extra: dict[str, Any] = {f"{kind.one}_id": item_id}
        if "position" not in body.model_fields_set:
            extra["position"] = next_position(
                session, col(Bullet.position), col(parent_id) == item_id
            )
        bullet = Bullet.model_validate(body, update=extra)
        session.add(bullet)
        session.commit()
        return BulletRead.model_validate(bullet)

    def reorder(item_id: uuid.UUID, body: Order, session: SessionDep) -> list[BulletRead]:
        get_or_404(session, table, item_id)
        bullets = apply_order(bullets_of(session, item_id), body.ids)
        session.commit()
        return [BulletRead.model_validate(bullet) for bullet in bullets]

    bullets = f"/{kind.member}/{{item_id}}/bullets"
    router.add_api_route(
        bullets,
        create,
        methods=["POST"],
        name=f"create_{kind.one}_bullet",
        status_code=status.HTTP_201_CREATED,
    )
    router.add_api_route(
        f"{bullets}/order", reorder, methods=["PUT"], name=f"reorder_{kind.one}_bullets"
    )
    return router


router = APIRouter(tags=["profile"], responses=NOT_FOUND)
for item_kind in ITEM_KINDS:
    router.include_router(item_router(item_kind))


@router.patch("/bullets/{bullet_id}")
def update_bullet(bullet_id: uuid.UUID, body: BulletUpdate, session: SessionDep) -> BulletRead:
    bullet = get_or_404(session, Bullet, bullet_id)
    apply_patch(bullet, body)
    session.commit()
    return BulletRead.model_validate(bullet)


@router.delete("/bullets/{bullet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bullet(bullet_id: uuid.UUID, session: SessionDep) -> Response:
    session.delete(get_or_404(session, Bullet, bullet_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
