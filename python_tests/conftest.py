"""All tests use temporary databases and mocked external services; no paid calls."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from menu_api.core.config import Settings
from menu_api.main import create_app
from menu_api.models import MenuItem
from menu_api.services.scraper import Page


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(api_key="test-key", cache_path=str(tmp_path / "cache.db")))
    with TestClient(app) as client:
        service = app.state.menu_service
        service.scraper.scrape = AsyncMock(
            return_value=Page(
                "<h1>Denní menu</h1><p>Čtvrtek 10.12.</p>",
                "Denní menu Čtvrtek 10.12. Polévka 45 Kč Řízek 145 Kč",
            )
        )
        service.llm.extract_menu = AsyncMock(
            return_value=[
                MenuItem(name="Vývar", price=45, allergens=["1", "3"], category="polévka"),
                MenuItem(name="Řízek", price=145, allergens=["1", "7"], category="hlavní jídlo"),
                MenuItem(name="Neznámé alergeny", price=100, allergens=None, category="ostatní"),
                MenuItem(name="Neznámá cena", price=None, allergens=[], category="ostatní"),
            ]
        )
        service.llm.restaurant_name = AsyncMock(return_value="U Lípy")
        yield client


@pytest.fixture
def payload():
    return {"url": "https://restaurant.example/menu", "date": "2026-12-10"}
