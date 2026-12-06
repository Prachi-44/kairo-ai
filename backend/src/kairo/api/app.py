from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from kairo import __version__
from kairo.api.routes import router
from kairo.config import Settings
from kairo.exceptions import KairoError
from kairo.logging_config import configure_logging
from kairo.services import build_services

logger = logging.getLogger(__name__)

_STATUS_BY_CODE = {
    "not_found": 404,
    "repository_not_approved": 403,
    "llm_not_configured": 503,
    "stage_not_implemented": 501,
    "harbor_error": 502,
    "repository_error": 502,
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)
    app = FastAPI(title="KAIRO", version=__version__)
    app.state.services = build_services(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(KairoError)
    async def _handle(_: Request, exc: KairoError) -> JSONResponse:
        status = _STATUS_BY_CODE.get(exc.code, 400)
        logger.info("request failed: %s (%s)", exc.message, exc.code)
        return JSONResponse(status_code=status, content={"error": exc.code, "message": exc.message})

    app.include_router(router, prefix="/api")
    return app


def app_factory() -> FastAPI:  # uvicorn --factory kairo.api.app:app_factory
    return create_app()
