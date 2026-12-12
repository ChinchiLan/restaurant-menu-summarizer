"""Translate application and validation failures into stable JSON errors."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from menu_api.core.errors import AppError

logger = logging.getLogger("uvicorn.error.menu_api.handlers")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, error: AppError):
        return JSONResponse(status_code=error.status, content=error.body())

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, error: RequestValidationError):
        issue = error.errors()[0]
        path = issue.get("loc", ())
        field = path[1] if len(path) > 1 else None
        missing = issue["type"] == "missing" or issue.get("input") in ("", None)
        codes = {
            "url": (
                "urlEmpty" if missing else "invalidUrlFormat",
                "url must be a non-empty HTTP/HTTPS URL",
            ),
            "date": (
                "dateEmpty" if missing else "invalidDateFormat",
                "date must be a valid calendar date in YYYY-MM-DD format",
            ),
        }
        code, message = codes.get(field, ("invalidInput", "Invalid request body or preferences"))
        error = AppError(f"validation/{code}", message, 400)
        return JSONResponse(status_code=400, content=error.body())

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, error: Exception):
        # Never return exception messages, model data or API keys to callers.
        logger.error("Request failed (%s)", type(error).__name__)
        error = AppError("internal/unexpected", "Internal server error")
        return JSONResponse(status_code=500, content=error.body())
