"""Point d'entrée de l'application FastAPI."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.api.ws import router as ws_router
from app.core.config import get_settings
from app.fhir.exceptions import (
    FhirConflictError,
    FhirNotFoundError,
    FhirUpstreamError,
    FhirValidationError,
)
from app.ws.manager import ConnectionManager


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
    """Gère le cycle de vie du client HTTPX partagé vers HAPI FHIR."""
    http_client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))
    application.state.fhir_http_client = http_client
    try:
        yield
    finally:
        await http_client.aclose()


def _register_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(FhirNotFoundError)
    async def _handle_not_found(_request: Request, exc: FhirNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @application.exception_handler(FhirValidationError)
    async def _handle_validation(_request: Request, exc: FhirValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(FhirConflictError)
    async def _handle_conflict(_request: Request, exc: FhirConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(FhirUpstreamError)
    async def _handle_upstream(_request: Request, exc: FhirUpstreamError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": str(exc)},
        )


def create_app() -> FastAPI:
    """Construit et configure l'instance FastAPI."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _register_exception_handlers(application)
    application.state.ws_manager = ConnectionManager()

    @application.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    application.include_router(api_v1_router)
    application.include_router(ws_router)
    return application


app = create_app()
