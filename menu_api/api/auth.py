"""API-key authentication shared by protected routes."""

import secrets
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from menu_api.core.errors import AppError

api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)
bearer_header = HTTPBearer(auto_error=False)


async def require_api_key(
    request: Request,
    header_key: Annotated[str | None, Depends(api_key_header)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_header)],
) -> None:
    provided = header_key or (bearer.credentials if bearer else None)
    if not provided:
        raise AppError("auth/apiKeyMissing", "API key is required", 401)
    configured = request.app.state.settings.api_key
    if not configured:
        raise AppError("auth/notConfigured", "API key not configured on server")
    if not secrets.compare_digest(provided.encode(), configured.encode()):
        raise AppError("auth/unauthorized", "Invalid or missing API key", 401)
