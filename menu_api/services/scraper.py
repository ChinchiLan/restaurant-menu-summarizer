"""Fetch bounded HTML pages; check public destinations before each redirect."""

import asyncio
import ipaddress
import logging
import socket
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, UnicodeDammit

from menu_api.core.errors import AppError
from menu_api.core.retry import retry
from menu_api.models import Page

logger = logging.getLogger("uvicorn.error.menu_api.services.scraper")


def _is_public_address(value: str) -> bool:
    address = ipaddress.ip_address(value)
    # Older Python versions misclassify some IPv4-mapped IPv6 addresses (e.g. CGNAT).
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast


async def validate_public_url(url: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port not in {None, 80, 443}
    ):
        raise AppError("validation/invalidUrlFormat", "Use a public HTTP/HTTPS URL", 400)
    addresses = await asyncio.get_running_loop().getaddrinfo(
        parsed.hostname,
        parsed.port or (443 if parsed.scheme == "https" else 80),
        type=socket.SOCK_STREAM,
    )
    if not addresses or any(not _is_public_address(a[4][0]) for a in addresses):
        raise AppError("validation/unsafeUrl", "Private network URLs are not allowed", 400)


class Scraper:
    def __init__(self, client: httpx.AsyncClient, max_bytes: int = 2_000_000):
        self.client = client
        self.max_bytes = max_bytes

    async def scrape(self, url: str) -> Page:
        try:
            return await retry(lambda: self._fetch(url))
        except AppError:
            raise
        except (httpx.HTTPError, OSError, ValueError) as exc:
            raise AppError("scraper/fetchFailed", "Failed to fetch URL", 502) from exc

    async def _fetch(self, url: str) -> Page:
        for _ in range(6):
            await validate_public_url(url)
            async with self.client.stream("GET", url, follow_redirects=False) as response:
                logger.info(
                    "Scraper response: host=%s status=%d content_type=%s",
                    urlsplit(url).hostname,
                    response.status_code,
                    response.headers.get("content-type", "unknown"),
                )
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        break
                    url = urljoin(url, location)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "text/html").split(";")[0]
                if content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
                    raise AppError(
                        "scraper/unsupportedContent", "URL must return HTML or text", 502
                    )
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > self.max_bytes:
                        raise AppError("scraper/pageTooLarge", "Page exceeds size limit", 502)
                # Prefer an explicit HTTP charset, then BOM/meta declarations and detection.
                # response.encoding defaults to UTF-8 even when the header has no charset.
                decoded = UnicodeDammit(
                    bytes(body),
                    known_definite_encodings=(
                        [response.charset_encoding] if response.charset_encoding else []
                    ),
                    is_html=True,
                )
                html = decoded.unicode_markup or ""
                if not html.strip():
                    raise AppError("scraper/htmlEmpty", "Empty HTML response", 502)
                soup = BeautifulSoup(html, "html.parser")
                script_count = len(soup.find_all("script"))
                for element in soup(["script", "style", "noscript", "iframe"]):
                    element.decompose()
                text = " ".join((soup.body or soup).get_text(" ", strip=True).split())
                logger.info(
                    "Scraper downloaded %d bytes; extracted %d text chars; removed %d scripts "
                    "(JavaScript is not executed)",
                    len(body),
                    len(text),
                    script_count,
                )
                if not text:
                    raise AppError(
                        "scraper/noReadableContent",
                        "The page was downloaded, but no readable text could be extracted. "
                        "It may require JavaScript or contain an image/PDF menu. "
                        "Daily menu availability could not be determined.",
                        502,
                    )
                return Page(html, text)
        raise AppError("scraper/fetchFailed", "Too many or invalid redirects", 502)
