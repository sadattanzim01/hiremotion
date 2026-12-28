import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from hiremotion_api import __version__
from hiremotion_api.config import Settings, get_settings
from hiremotion_api.db import make_engine
from hiremotion_api.latex.queue import ArqCompileQueue
from hiremotion_api.routes import compile_jobs, health, profile_items, profiles, templates
from hiremotion_api.storage import make_storage
from hiremotion_api.templates import TemplateLibrary

log = logging.getLogger(__name__)


def operation_id(route: APIRoute) -> str:
    # The route function name, so generated client types read well. Must be unique.
    return route.name


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = make_engine(settings.database_url)
        for error in app.state.templates.scan()[1]:
            log.warning("template %s not loaded: %s", error.folder, error.message)
        yield
        app.state.engine.dispose()
        await app.state.compile_queue.close()

    app = FastAPI(
        title="HireMotion API",
        version=__version__,
        lifespan=lifespan,
        generate_unique_id_function=operation_id,
    )
    app.state.settings = settings
    app.state.storage = make_storage(settings)
    app.state.compile_queue = ArqCompileQueue(settings.redis_url, settings.compile_queue_max)
    app.state.templates = TemplateLibrary(settings.templates_dir)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(profiles.router)
    app.include_router(profile_items.router)
    app.include_router(compile_jobs.router)
    app.include_router(templates.router)
    return app


app = create_app()
