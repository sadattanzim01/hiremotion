from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# packages/templates in a source checkout. Docker sets TEMPLATES_DIR instead.
REPO_TEMPLATES_DIR = Path(__file__).resolve().parents[4] / "packages" / "templates"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./hiremotion.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_backend: str = "local"
    files_dir: Path = Path("./data/files")
    templates_dir: Path = REPO_TEMPLATES_DIR
    # Compile jobs waiting, running or waiting to retry; more are refused with 503 queue_full.
    compile_queue_max: int = Field(50, ge=1)
    # Request limits, checked before a job is queued. Keep them within the sandbox's own.
    compile_max_files: int = Field(100, ge=1)
    compile_max_request_mb: int = Field(16, ge=1)
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        # Accept a comma-separated string from the environment.
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
