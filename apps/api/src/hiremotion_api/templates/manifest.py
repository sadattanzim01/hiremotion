"""manifest.json: what a template folder is and what it can render."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from hiremotion_api.latex.models import check_path

SectionKey = Literal[
    "summary",
    "experience",
    "projects",
    "education",
    "skills",
    "certifications",
    "awards",
    "volunteering",
    "custom",
]

TemplateId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]

DEFAULT_MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]


class Labels(BaseModel):
    """Words the renderer puts into dates, so a template can change or translate them."""

    model_config = ConfigDict(extra="forbid")

    present: str = "Present"
    months: list[str] = Field(default_factory=lambda: list(DEFAULT_MONTHS))
    date_separator: str = " -- "

    @field_validator("months")
    @classmethod
    def twelve_months(cls, months: list[str]) -> list[str]:
        if len(months) != 12:
            raise ValueError("months must have 12 names")
        return months


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: TemplateId = Field(description="Must match the template's folder name")
    name: str = Field(min_length=1)
    type: Literal["resume", "cover_letter"] = "resume"
    industry: str = Field(min_length=1)
    description: str | None = None
    author: str = Field(min_length=1)
    version: Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
    page_limit: int | None = Field(None, ge=1)
    supported_sections: list[SectionKey] = Field(
        min_length=1, description="Sections the template renders, in their default order"
    )
    fonts: list[str] = []
    main: str = Field("template.tex", description="The .tex file to render and compile")
    section_titles: dict[SectionKey, str] = Field(
        default_factory=dict, description="Headings for built-in sections; custom ones keep theirs"
    )
    labels: Labels = Field(default_factory=Labels)

    @field_validator("supported_sections")
    @classmethod
    def no_duplicates(cls, sections: list[SectionKey]) -> list[SectionKey]:
        if len(set(sections)) != len(sections):
            raise ValueError("supported_sections has duplicates")
        return sections

    @field_validator("main")
    @classmethod
    def main_is_tex(cls, main: str) -> str:
        check_path(main)
        if not main.endswith(".tex"):
            raise ValueError("main must be a .tex file")
        return main
