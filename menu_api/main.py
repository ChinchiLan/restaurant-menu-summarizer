"""Application factory and resource lifecycle. Run: python -m uvicorn menu_api.main:app."""

import logging
from contextlib import AsyncExitStack, asynccontextmanager

import httpx
from fastapi import FastAPI
from openai import AsyncOpenAI

from menu_api.api.handlers import register_error_handlers
from menu_api.api.questions import router as questions_router
from menu_api.api.routes import router
from menu_api.core.config import Settings
from menu_api.services.cache import MenuCache
from menu_api.services.llm import MenuLLM
from menu_api.services.menu import MenuService
from menu_api.services.rag import MenuRAG
from menu_api.services.scraper import Scraper


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.load()
    logging.getLogger("uvicorn.error.menu_api").setLevel(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Resources are opened on startup and closed on shutdown, including failed startup.
        async with AsyncExitStack() as stack:
            cache = MenuCache(settings.cache_path)
            stack.push_async_callback(cache.close)
            await cache.open()
            http = await stack.enter_async_context(
                httpx.AsyncClient(
                    timeout=10,
                    trust_env=False,
                    headers={"User-Agent": "RestaurantMenuSummarizer/2.0"},
                )
            )
            client = None
            if settings.openai_api_key:
                client = await stack.enter_async_context(
                    AsyncOpenAI(
                        api_key=settings.openai_api_key,
                        max_retries=0,
                        timeout=30,
                        http_client=httpx.AsyncClient(timeout=30, trust_env=False),
                    )
                )
            app.state.menu_service = MenuService(
                cache, Scraper(http, settings.max_page_bytes), MenuLLM(client, settings.model)
            )
            app.state.menu_rag = MenuRAG(cache, client, settings.model)
            yield

    app = FastAPI(
        title="Restaurant Menu Summarizer",
        version="2.0.0",
        lifespan=lifespan,
        description="Extract Czech daily menus into structured JSON. Prices are in Kč.",
    )
    app.state.settings = settings
    register_error_handlers(app)
    app.include_router(router)
    app.include_router(questions_router)
    return app


app = create_app()
