from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from hiremotion_api import __version__
from hiremotion_api.db import SessionDep

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]
    version: str


@router.get("")
def liveness() -> Health:
    return Health(status="ok", version=__version__)


@router.get("/ready", responses={503: {"description": "Database unreachable"}})
def readiness(session: SessionDep) -> Health:
    try:
        session.connection().execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "database unreachable") from exc
    return Health(status="ok", version=__version__)
