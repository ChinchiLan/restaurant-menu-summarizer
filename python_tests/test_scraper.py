import asyncio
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


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "::1",
        "100.64.0.1",
        "fd00::1",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
        "::ffff:169.254.169.254",
        "::ffff:100.64.0.1",
        "::ffff:192.168.1.1",
        "224.0.0.1",
        "ff02::1",
    ],
)
async def test_private_dns_addresses_are_rejected(monkeypatch, address):
    loop = asyncio.get_running_loop()
    monkeypatch.setattr(
        loop,
        "getaddrinfo",
        AsyncMock(
            return_value=[
                dns_record(address),
            ]
        ),
    )
    with pytest.raises(AppError) as error:
        await validate_public_url("https://restaurant.cz")
    assert error.value.code.endswith("unsafeUrl")


def dns_record(address):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    target = (address, 80, 0, 0) if family == socket.AF_INET6 else (address, 80)
    return (family, socket.SOCK_STREAM, 6, "", target)


@pytest.mark.parametrize("address", ["8.8.8.8", "2606:4700:4700::1111", "::ffff:8.8.8.8"])
async def test_public_dns_addresses_are_allowed(monkeypatch, address):
    monkeypatch.setattr(
        asyncio.get_running_loop(), "getaddrinfo", AsyncMock(return_value=[dns_record(address)])
    )
    await validate_public_url("https://restaurant.example/menu")


async def test_one_private_address_rejects_mixed_dns_results(monkeypatch):
    monkeypatch.setattr(
        asyncio.get_running_loop(),
        "getaddrinfo",
        AsyncMock(return_value=[dns_record("8.8.8.8"), dns_record("::ffff:100.64.0.1")]),
    )
    with pytest.raises(AppError, match="Private network URLs"):
        await validate_public_url("https://restaurant.example/menu")


async def test_mapped_private_redirect_is_blocked_before_fetch(monkeypatch):
    monkeypatch.setattr(
        asyncio.get_running_loop(),
        "getaddrinfo",
        AsyncMock(side_effect=[[dns_record("8.8.8.8")], [dns_record("::ffff:100.64.0.1")]]),
    )
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://[::ffff:100.64.0.1]/menu"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AppError) as error:
            await Scraper(client).scrape("https://restaurant.example/menu")
    assert error.value.code.endswith("unsafeUrl")
    assert seen == ["https://restaurant.example/menu"]


@pytest.mark.parametrize(
    "encoding,meta,content_type",
    [
        ("cp1250", '<meta charset="windows-1250">', "text/html"),
        (
            "cp1250",
            '<meta http-equiv="Content-Type" content="text/html; charset=windows-1250">',
            "text/html",
        ),
        ("cp1250", '<meta charset="utf-8">', "text/html; charset=windows-1250"),
        ("utf-8", '<meta charset="windows-1250">', "text/html; charset=utf-8"),
        ("utf-8-sig", "", "text/html"),
        ("utf-16", "", "text/html"),
        ("utf-8", "", "text/html"),
        ("utf-8", '<meta charset="invalid-encoding">', "text/html"),
    ],
)
async def test_page_encoding_preserves_czech_text(public_url, encoding, meta, content_type):
    html = (
        f"<html><head>{meta}</head><body>"
        "<h1>Denní menu</h1><p>Čtvrtek: Řízek 145 Kč</p></body></html>"
    )
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, headers={"content-type": content_type}, content=html.encode(encoding)
        )
    )
    async with httpx.AsyncClient(transport=transport) as client:
        page = await Scraper(client).scrape("https://restaurant.example/menu")
    assert page.text == "Denní menu Čtvrtek: Řízek 145 Kč"
    assert "<h1>Denní menu</h1>" in page.html
    assert "\ufffd" not in page.html
