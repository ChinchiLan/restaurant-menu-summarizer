"""Authenticated menu questions; the existing summarize contract is unchanged."""

import asyncio

from fastapi import APIRouter, Depends, Request

from menu_api.api.auth import require_api_key
from menu_api.core.errors import AppError
from menu_api.rag_models import AskRequest, AskResponse

router = APIRouter()


@router.post("/api/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
async def ask_menu(payload: AskRequest, request: Request) -> AskResponse:
    try:
        return await asyncio.wait_for(
            request.app.state.menu_rag.ask(payload),
            timeout=request.app.state.settings.request_timeout,
        )
    except TimeoutError as exc:
        raise AppError("rag/timeout", "Menu question timed out. Please try again.", 504) from exc
