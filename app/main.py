"""Точка сборки FastAPI-приложения FinGame."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import STATIC_DIR, settings
from .database import Base, engine
from .routers import api, auth, expenses, exports, pages, pet


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="FinGame — дневник трат с питомцем",
        description=(
            "Веб-приложение: дневной лимит трат, история расходов, "
            "аналитика на pandas/numpy/matplotlib и тамагочи, который "
            "радуется, когда ты в лимите, и грустит при перерасходе."
        ),
        version="2.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        same_site="lax",
        max_age=settings.session_max_age,
    )
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.middleware("http")
    async def no_stale_assets(request, call_next):
        """HTML и статика всегда перепроверяются браузером (защита от старого кэша CSS)."""
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        elif content_type.startswith("text/html"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    application.include_router(pages.router)
    application.include_router(auth.router)
    application.include_router(expenses.router)
    application.include_router(pet.router)
    application.include_router(exports.router)
    application.include_router(api.router)
    return application


app = create_app()
