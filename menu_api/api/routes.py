"""Public health endpoint and authenticated menu extraction route."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from menu_api.api.auth import require_api_key
from menu_api.api.dependencies import get_service
from menu_api.core.errors import AppError
from menu_api.models import RestaurantMenu, SummarizeRequest
from menu_api.services.menu import MenuService

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    db = request.app.state.menu_service.cache.connection()
    async with db.execute("SELECT 1") as cursor:
        await cursor.fetchone()
    return {"status": "ok"}


@router.post(
    "/api/summarize",
    response_model=RestaurantMenu,
    dependencies=[Depends(require_api_key)],
    responses={
        400: {"description": "Invalid input"},
        401: {"description": "Unauthorized"},
        502: {"description": "Website or model failure"},
        504: {"description": "Processing timeout"},
    },
)
async def summarize(
    payload: SummarizeRequest,
    request: Request,
    service: Annotated[MenuService, Depends(get_service)],
) -> RestaurantMenu:
    try:
        return await asyncio.wait_for(
            service.summarize(payload),
            timeout=request.app.state.settings.request_timeout,
        )
    except TimeoutError as exc:
        raise AppError("request/timeout", "Request timeout", 504) from exc
