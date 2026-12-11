import uuid
from collections.abc import Sequence
from typing import Any, Protocol

from fastapi import HTTPException, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy import ColumnElement, func
from sqlmodel import Session, SQLModel, select

from hiremotion_api.models.base import TableBase
from hiremotion_api.models.profile import Dated

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Not found"}}


class OrderedRow(Protocol):
    id: uuid.UUID
    position: int


def invalid(field: str, message: str, value: Any) -> RequestValidationError:
    # Same shape as FastAPI's own 422s, so clients handle one error format.
    return RequestValidationError(
        [{"type": "value_error", "loc": ("body", field), "msg": message, "input": value}]
    )


def get_or_404[T: TableBase](session: Session, model: type[T], id: uuid.UUID) -> T:
    row = session.get(model, id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} not found")
    return row


def next_position(session: Session, position: Any, parent: ColumnElement[bool]) -> int:
    highest = session.exec(select(func.max(position)).where(parent)).one()
    return 0 if highest is None else int(highest) + 1


def check_dates(row: SQLModel) -> None:
    if isinstance(row, Dated) and row.is_current and row.end_date is not None:
        raise invalid("end_date", "a current item has no end date", row.end_date)


def apply_patch(row: SQLModel, body: SQLModel) -> None:
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    check_dates(row)


def apply_order[T: OrderedRow](rows: Sequence[T], ids: list[uuid.UUID]) -> list[T]:
    by_id = {row.id: row for row in rows}
    if len(ids) != len(set(ids)) or set(ids) != set(by_id):
        raise invalid("ids", "must list every child id exactly once", [str(i) for i in ids])
    for position, id in enumerate(ids):
        by_id[id].position = position
    return [by_id[id] for id in ids]
