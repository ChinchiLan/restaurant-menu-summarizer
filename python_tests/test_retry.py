from unittest.mock import AsyncMock

import httpx
import pytest

from menu_api.core.retry import retry


@pytest.mark.parametrize("status,attempts", [(400, 1), (401, 1), (404, 1), (429, 3), (503, 3)])
async def test_only_transient_http_errors_are_retried(monkeypatch, status, attempts):
    monkeypatch.setattr("menu_api.core.retry.asyncio.sleep", AsyncMock())
    response = httpx.Response(status, request=httpx.Request("GET", "https://restaurant.cz"))
    operation = AsyncMock(
        side_effect=httpx.HTTPStatusError("failure", request=response.request, response=response)
    )
    with pytest.raises(httpx.HTTPStatusError):
        await retry(operation, retries=2)
    assert operation.await_count == attempts


async def test_transient_failure_then_success(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("menu_api.core.retry.asyncio.sleep", sleep)
    operation = AsyncMock(side_effect=[httpx.ConnectError("offline"), "success"])
    assert await retry(operation) == "success"
    sleep.assert_awaited_once_with(0.3)
