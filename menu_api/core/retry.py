"""Retry only transient failures, never invalid input or invalid model JSON."""

import asyncio
from collections.abc import Awaitable, Callable

import httpx
from openai import APIConnectionError, APIStatusError


async def retry[T](operation: Callable[[], Awaitable[T]], retries: int = 3) -> T:
    for attempt in range(retries + 1):
        try:
            return await operation()
        except (
            httpx.TransportError,
            httpx.HTTPStatusError,
            APIConnectionError,
            APIStatusError,
        ) as exc:
            status = getattr(exc, "status_code", None)
            if isinstance(exc, httpx.HTTPStatusError):
                status = exc.response.status_code
            if attempt == retries or (status is not None and status != 429 and status < 500):
                raise
            await asyncio.sleep(0.3 * 2**attempt)
    raise AssertionError("unreachable")
