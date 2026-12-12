from datetime import date

import pytest

from menu_api.models import RestaurantMenu
from menu_api.services.cache import MenuCache


@pytest.fixture
def menu():
    return RestaurantMenu(
        restaurant_name="U Lípy",
        date=date(2026, 12, 10),
        day_of_week="Čtvrtek",
        menu_items=[],
        daily_menu=False,
    )


async def test_cache_expires_at_prague_day_boundary(tmp_path, menu):
    clock = ["2026-12-10"]
    cache = MenuCache(str(tmp_path / "cache.db"), clock=lambda: clock[0])
    await cache.open()
    try:
        await cache.save("https://example.com", "2026-12-10", menu)
        assert await cache.get("https://example.com", "2026-12-10") == menu
        assert await cache.get("https://example.com", "2026-12-11") is None
        clock[0] = "2026-12-11"
        assert await cache.get("https://example.com", "2026-12-10") is None
    finally:
        await cache.close()


async def test_cache_survives_restart(tmp_path, menu):
    filename = str(tmp_path / "cache.db")
    first = MenuCache(filename, clock=lambda: "2026-12-10")
    await first.open()
    await first.save("https://example.com", "2026-12-10", menu)
    await first.close()
    second = MenuCache(filename, clock=lambda: "2026-12-10")
    await second.open()
    try:
        assert await second.get("https://example.com", "2026-12-10") == menu
    finally:
        await second.close()


@pytest.mark.parametrize("data", ["{broken", '{"menu_items": []}'])
async def test_corrupted_cache_is_removed(tmp_path, data):
    cache = MenuCache(str(tmp_path / "cache.db"), clock=lambda: "2026-12-10")
    await cache.open()
    try:
        db = cache.connection()
        await db.execute(
            "INSERT INTO python_menu_cache VALUES (?, ?, ?, ?)",
            (
                "https://example.com",
                "2026-12-10",
                "2026-12-10",
                data,
            ),
        )
        await db.commit()
        assert await cache.get("https://example.com", "2026-12-10") is None
        async with db.execute("SELECT count(*) FROM python_menu_cache") as cursor:
            assert (await cursor.fetchone())[0] == 0
    finally:
        await cache.close()
