"""Compile requests and results, shared by the API and the LaTeX worker."""

import base64
import binascii
import re
import uuid
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

# Storage folder for compiled PDFs. The worker's cleanup only ever deletes under it.
COMPILES_PREFIX = "compiles"

# Same path rules as the sandbox: relative "/"-separated segments, no "." or "..".
PATH_SEGMENT = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
MAX_PATH_LENGTH = 255


def check_path(path: str) -> str:
    if len(path) > MAX_PATH_LENGTH or any(
        part in (".", "..") or not PATH_SEGMENT.match(part) for part in path.split("/")
    ):
        raise ValueError(
            f"invalid file path {path!r}: use relative paths of letters, digits, '.', '-' "
            "and '_', without '.' or '..' segments"
        )
    return path


class Base64File(BaseModel):
    """A binary file, such as an image."""

    model_config = ConfigDict(extra="forbid")

    base64: str

    @field_validator("base64")
    @classmethod
    def check_base64(cls, value: str) -> str:
        try:
            base64.b64decode(value, validate=True)
        except binascii.Error as exc:
            raise ValueError("invalid base64") from exc
        return value


class CompileRequest(BaseModel):
    """The sandbox's own request format: text files as strings, binary files as base64."""

    model_config = ConfigDict(extra="forbid")

    main: str = "main.tex"
    files: dict[str, str | Base64File] = Field(min_length=1)

    @field_validator("files")
    @classmethod
    def check_files(cls, files: dict[str, str | Base64File]) -> dict[str, str | Base64File]:
        for path in files:
            check_path(path)
            for parent in PurePosixPath(path).parents:
                if str(parent) in files:
                    raise ValueError(f"{str(parent)!r} is both a file and a folder")
        return files

    @model_validator(mode="after")
    def check_main(self) -> "CompileRequest":
        check_path(self.main)
        if self.main not in self.files or not self.main.endswith(".tex"):
            raise ValueError("main must name a .tex file in files")
        return self


class ErrorCode(StrEnum):
    compile_failed = "compile_failed"
    timeout = "timeout"
    output_too_large = "output_too_large"
    too_large = "too_large"
    busy = "busy"
    sandbox_unavailable = "sandbox_unavailable"
    internal = "internal"


class LatexError(BaseModel):
    """One error from the TeX output, located when the log says where."""

    file: str | None = None
    line: int | None = None
    message: str


class CompileError(BaseModel):
    code: ErrorCode
    message: str
    errors: list[LatexError] = []
    log: str = Field("", description="Tail of the TeX log")
    output: str = Field("", description="Tail of Tectonic's own messages")


class CompileSucceeded(BaseModel):
    """What the worker stores as the job result. Holds a storage key, never the PDF."""

    status: Literal["succeeded"] = "succeeded"
    pdf_key: str
    sandbox_version: str
    cached: bool = False


class CompileFailed(BaseModel):
    status: Literal["failed"] = "failed"
    error: CompileError


CompileOutcome = Annotated[CompileSucceeded | CompileFailed, Field(discriminator="status")]
outcome_adapter: TypeAdapter[CompileSucceeded | CompileFailed] = TypeAdapter(CompileOutcome)


class CompileJobRead(BaseModel):
    id: uuid.UUID
    status: Literal["queued", "running", "succeeded", "failed"]
    error: CompileError | None = None
    pdf_url: str | None = Field(None, description="Set once the job has succeeded")
