"""FastAPI application entrypoint for the Bryggeriet API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from bryggeriet_api.auth.router import router as auth_router
from bryggeriet_api.brews.router import router as brews_router
from bryggeriet_api.recipes.router import router as recipes_router
from bryggeriet_api.settings import get_settings

__version__ = "0.1.0"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan handler. Placeholder for future DB pool init."""
    yield


settings = get_settings()

app = FastAPI(
    title="Bryggeriet API",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _healthz_payload() -> dict[str, Any]:
    return {"status": "ok", "service": "bryggeriet-api"}


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    """Liveness probe."""
    return _healthz_payload()


@app.get("/api/healthz")
async def api_healthz() -> dict[str, Any]:
    """Liveness probe alias for Vercel's /api/* routing."""
    return _healthz_payload()


app.include_router(auth_router)
app.include_router(recipes_router)
app.include_router(brews_router)
