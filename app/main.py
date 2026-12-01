"""FastAPI application entrypoint.

Run locally::

    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

or::

    python -m app.main
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.endpoints import health
from app.api.v1.router import router as v1_router
from app.config import get_settings
from app.exceptions import ClientNotFoundError, ExternalServiceError
from app.models.responses import ErrorResponse
from app.utils.logging import setup_logging

logger = logging.getLogger("clientflow.main")


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="AI-powered client onboarding & proposal automation backend.",
        debug=settings.debug,
    )

    app.include_router(health.router)
    app.include_router(v1_router, prefix=settings.api_v1_prefix)

    # --- Structured error handlers -------------------------------------
    @app.exception_handler(ClientNotFoundError)
    async def _client_not_found(_: Request, exc: ClientNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error={"code": "NOT_FOUND", "message": str(exc)},
                message="Client not found",
            ).model_dump(mode="json"),
        )

    @app.exception_handler(ExternalServiceError)
    async def _external_error(_: Request, exc: ExternalServiceError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error={"code": f"{exc.service.upper()}_ERROR", "message": exc.message},
                message=f"{exc.service} integration error",
            ).model_dump(mode="json"),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": jsonable_encoder(exc.errors()),
                },
                "message": "Request validation failed",
            },
        )

    @app.exception_handler(HTTPException)
    async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error={"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)},
                message=str(exc.detail),
            ).model_dump(mode="json"),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error={"code": "INTERNAL_ERROR", "message": "Internal server error"},
                message="Internal server error",
            ).model_dump(mode="json"),
        )

    return app


app = create_app()


def main() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=settings.app_env == "development" and settings.debug,
    )


if __name__ == "__main__":
    main()
