import socket
from unittest.mock import AsyncMock

import httpx
import pytest

from menu_api.core.errors import AppError
from menu_api.services.scraper import Scraper, validate_public_url


@pytest.fixture
def public_url(monkeypatch):
    validator = AsyncMock()
    monkeypatch.setattr("menu_api.services.scraper.validate_public_url", validator)
    return validator


async def test_scraper_removes_scripts_and_styles(public_url):
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text="""
        <html><body><h1>Denní menu</h1><p>Řízek 145 Kč</p>
        <script>ignore me</script><style>ignore me too</style></body></html>
    """,
        )
    )
    async with httpx.AsyncClient(transport=transport) as client:
        page = await Scraper(client).scrape("https://restaurant.cz")
    assert page.text == "Denní menu Řízek 145 Kč"
    assert "<h1>" in page.html


async def test_redirect_destination_is_revalidated(public_url):
    public_url.side_effect = [None, AppError("validation/unsafeUrl", "Blocked", 400)]
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://127.0.0.1/secret"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AppError) as error:
            await Scraper(client).scrape("https://restaurant.cz")
    assert error.value.status == 400
    assert len(seen) == 1
    assert public_url.await_count == 2


@pytest.mark.parametrize(
    "body,headers,limit,code",
    [
        (" ", {}, 100, "htmlEmpty"),
        ("x" * 101, {}, 100, "pageTooLarge"),
        ("image data", {"content-type": "image/png"}, 100, "unsupportedContent"),
        (
            '<html><body><div id="root"></div><script src="app.js"></script></body></html>',
            {},
            1000,
            "noReadableContent",
        ),
        (
            '<html><head><title>Restaurant</title></head><body><img src="menu.png"></body></html>',
            {},
            1000,
            "noReadableContent",
        ),
    ],
)
async def test_invalid_pages(public_url, body, headers, limit, code):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body, headers=headers))
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(AppError) as error:
            await Scraper(client, max_bytes=limit).scrape("https://restaurant.cz")
    assert error.value.code.endswith(code)


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1"])
async def test_private_dns_addresses_are_rejected(monkeypatch, address):
    import asyncio

    loop = asyncio.get_running_loop()
    monkeypatch.setattr(
        loop,
        "getaddrinfo",
        AsyncMock(
            return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 80)),
            ]
        ),
    )
    with pytest.raises(AppError) as error:
        await validate_public_url("https://restaurant.cz")
    assert error.value.code.endswith("unsafeUrl")
