from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from hiremotion_api.templates import Manifest, TemplateLibrary, TemplateLoadError
from hiremotion_api.templates import TemplateNotFoundError as NotFound

router = APIRouter(prefix="/templates", tags=["templates"])


class TemplateList(BaseModel):
    templates: list[Manifest]
    errors: list[TemplateLoadError]


def get_library(request: Request) -> TemplateLibrary:
    library: TemplateLibrary = request.app.state.templates
    return library


LibraryDep = Annotated[TemplateLibrary, Depends(get_library)]


@router.get("")
def list_templates(library: LibraryDep) -> TemplateList:
    templates, errors = library.scan()
    return TemplateList(
        templates=[template.manifest for template in templates.values()], errors=errors
    )


@router.get("/{template_id}", responses={404: {"description": "Unknown template"}})
def read_template(template_id: str, library: LibraryDep) -> Manifest:
    try:
        return library.get(template_id).manifest
    except NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "template not found") from None
