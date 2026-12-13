import asyncio

import httpx
import pytest

from menu_api.core.errors import AppError
from menu_api.services.scraper import Page, Scraper

HEADERS = {"x-api-key": "test-key"}


def post(client, payload, headers=None):
    return client.post(
        "/api/summarize", json=payload, headers=HEADERS if headers is None else headers
    )


def test_extract_and_cache(client, payload):
    first = post(client, payload)
    assert first.status_code == 200
    data = first.json()
    assert data["restaurant_name"] == "U Lípy"
    assert data["day_of_week"] == "Čtvrtek"
    assert data["date"] == payload["date"]
    assert data["daily_menu"] is True
    assert data["recommendedMeal"] is None
    assert data["menu_items"][3]["price"] is None
    assert post(client, payload).json() == data
    service = client.app.state.menu_service
    service.scraper.scrape.assert_awaited_once()
    service.llm.extract_menu.assert_awaited_once()


def test_filter_does_not_poison_cache(client, payload):
    filtered = post(client, {**payload, "preferences": {"price": 120, "allergens": [7]}})
    assert filtered.status_code == 200
    assert [item["name"] for item in filtered.json()["menu_items"]] == ["Vývar"]
    assert filtered.json()["recommendedMeal"] == "Vývar"
    assert len(post(client, payload).json()["menu_items"]) == 4
    client.app.state.menu_service.llm.extract_menu.assert_awaited_once()


def test_allergen_filter_excludes_unknown_but_accepts_explicit_empty_list(client, payload):
    data = post(client, {**payload, "preferences": {"allergens": [7]}}).json()
    assert [item["name"] for item in data["menu_items"]] == ["Vývar", "Neznámá cena"]


@pytest.mark.parametrize(
    "headers,code",
    [
        ({}, "apiKeyMissing"),
        ({"x-api-key": "wrong"}, "unauthorized"),
        ({"Authorization": "Basic test-key"}, "apiKeyMissing"),
        ({"x-api-key": "wrong", "Authorization": "Bearer test-key"}, "unauthorized"),
    ],
)
def test_authentication(client, payload, headers, code):
    response = post(client, payload, headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"].endswith(code)
    client.app.state.menu_service.scraper.scrape.assert_not_awaited()


def test_bearer_authentication(client, payload):
    assert post(client, payload, {"Authorization": "Bearer test-key"}).status_code == 200


@pytest.mark.parametrize(
    "changes,removed,code",
    [
        ({}, "url", "urlEmpty"),
        ({}, "date", "dateEmpty"),
        ({"url": "https://"}, None, "invalidUrlFormat"),
        ({"url": "ftp://restaurant.cz"}, None, "invalidUrlFormat"),
        ({"url": "https://user:password@restaurant.cz"}, None, "invalidUrlFormat"),
        ({"date": "2026-02-30"}, None, "invalidDateFormat"),
        ({"date": "10.12.2026"}, None, "invalidDateFormat"),
        ({"date": 20261210}, None, "invalidDateFormat"),
        ({"preferences": {"price": -1}}, None, "invalidInput"),
        ({"preferences": {"allergens": [15]}}, None, "invalidInput"),
    ],
)
def test_validation(client, payload, changes, removed, code):
    body = {**payload, **changes}
    if removed:
        body.pop(removed)
    response = post(client, body)
    assert response.status_code == 400
    assert response.json()["error"]["code"].endswith(code)
    client.app.state.menu_service.scraper.scrape.assert_not_awaited()


def test_malformed_json(client):
    response = client.post(
        "/api/summarize",
        content="{oops",
        headers={
            **HEADERS,
            "content-type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_non_daily_page_skips_menu_extraction(client, payload):
    service = client.app.state.menu_service
    service.scraper.scrape.return_value = Page("<h1>Stálá nabídka</h1>", "Stálá nabídka 100 Kč")
    response = post(client, payload)
    assert response.status_code == 200
    assert response.json()["daily_menu"] is False
    assert response.json()["menu_items"] == []
    service.llm.extract_menu.assert_not_awaited()
    service.llm.restaurant_name.assert_not_awaited()


def test_daily_menu_navigation_link_does_not_trigger_ai(client, payload):
    service = client.app.state.menu_service
    html = """<html><body>
        <a href="/poledni-menu/">Polední menu</a>
        <main><h1>Stálá nabídka jídel</h1><p>Polévka 98 Kč</p><p>Steak 350 Kč</p></main>
        </body></html>"""
    service.scraper.scrape.return_value = Page(
        html, "Polední menu Stálá nabídka jídel Polévka 98 Kč Steak 350 Kč"
    )
    response = post(client, payload)
    assert response.status_code == 200
    assert response.json()["daily_menu"] is False
    service.llm.extract_menu.assert_not_awaited()
    service.llm.restaurant_name.assert_not_awaited()


def test_daily_menu_heading_still_triggers_extraction(client, payload):
    service = client.app.state.menu_service
    service.scraper.scrape.return_value = Page(
        "<main><h1>Denní menu</h1><p>Polévka 45 Kč Řízek 145 Kč</p></main>",
        "Denní menu Polévka 45 Kč Řízek 145 Kč",
    )
    response = post(client, payload)
    assert response.status_code == 200
    assert response.json()["daily_menu"] is True
    service.llm.extract_menu.assert_awaited_once()


def test_linked_cp1250_menu_is_extracted_and_cached(client, payload, monkeypatch):
    async def allow_test_url(url):
        pass

    monkeypatch.setattr("menu_api.services.scraper.validate_public_url", allow_test_url)
    html = (
        '<html><head><meta charset="windows-1250"></head><body><main>'
        '<h2><a href="#today">Denní menu</a></h2>'
        '<p id="today">Čtvrtek: <a href="/soup">Vývar 45 Kč</a></p>'
        '<p><a href="/main">Řízek 145 Kč</a></p></main></body></html>'
    )
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/html"}, content=html.encode("cp1250")
        )
    )

    async def scrape(url):
        async with httpx.AsyncClient(transport=transport) as http:
            return await Scraper(http).scrape(url)

    service = client.app.state.menu_service
    service.scraper.scrape.side_effect = scrape
    response = post(client, payload)
    assert response.status_code == 200
    assert response.json()["daily_menu"] is True
    assert response.json()["menu_items"]
    assert post(client, payload).json() == response.json()
    service.scraper.scrape.assert_awaited_once()
    service.llm.extract_menu.assert_awaited_once()
    page = service.llm.extract_menu.await_args.args[0]
    assert page.text == "Denní menu Čtvrtek: Vývar 45 Kč Řízek 145 Kč"


def test_empty_daily_menu(client, payload):
    client.app.state.menu_service.llm.extract_menu.return_value = []
    data = post(client, payload).json()
    assert data["daily_menu"] is False
    assert data["recommendedMeal"] is None


def test_unreadable_page_returns_error_without_ai_or_cache(client, payload, monkeypatch):
    async def allow_test_url(url):
        pass

    monkeypatch.setattr("menu_api.services.scraper.validate_public_url", allow_test_url)
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text='<html><body><div id="root"></div><script src="app.js"></script></body></html>',
        )
    )
    service = client.app.state.menu_service
    original_scraper = service.scraper

    async def scrape(url):
        async with httpx.AsyncClient(transport=transport) as http:
            return await Scraper(http).scrape(url)

    service.scraper.scrape.side_effect = scrape
    response = post(client, payload)
    assert response.status_code == 502
    assert response.json()["error"]["code"].endswith("scraper/noReadableContent")
    assert "could not be determined" in response.json()["error"]["message"]
    assert "daily_menu" not in response.json()
    service.llm.extract_menu.assert_not_awaited()
    service.llm.restaurant_name.assert_not_awaited()

    # A failed fetch must not become a cached 'no daily menu' result.
    service.scraper.scrape.side_effect = None
    assert post(client, payload).json()["daily_menu"] is True
    assert original_scraper.scrape.await_count == 2


@pytest.mark.parametrize("component", ["scraper", "llm"])
def test_upstream_errors_are_preserved(client, payload, component):
    service = client.app.state.menu_service
    operation = service.scraper.scrape if component == "scraper" else service.llm.extract_menu
    operation.side_effect = AppError("test/upstream", "Upstream unavailable", 502)
    response = post(client, payload)
    assert response.status_code == 502
    assert response.json()["error"]["message"] == "Upstream unavailable"


def test_timeout(client, payload):
    async def slow(*args):
        await asyncio.sleep(10)

    client.app.state.settings.request_timeout = 0.01
    client.app.state.menu_service.scraper.scrape.side_effect = slow
    response = post(client, payload)
    assert response.status_code == 504


def test_health_and_openapi(client):
    assert client.get("/health").json() == {"status": "ok"}
    schema = client.get("/openapi.json").json()
    assert "/api/summarize" in schema["paths"]
    assert client.get("/docs").status_code == 200
