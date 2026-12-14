"""Separate SQLite cache, expiring on the next Prague calendar day."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import aiosqlite
from pydantic import ValidationError

from menu_api.models import RestaurantMenu


def today() -> str:
    return datetime.now(ZoneInfo("Europe/Prague")).date().isoformat()


class MenuCache:
    def __init__(self, filename: str, clock: Callable[[], str] = today):
        self.filename = filename
        self.clock = clock
        self.db: aiosqlite.Connection | None = None
        self.lock = asyncio.Lock()

    async def open(self) -> None:
        if self.filename != ":memory:":
            Path(self.filename).parent.mkdir(parents=True, exist_ok=True)
        self.db = await aiosqlite.connect(self.filename)
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS python_menu_cache (
                url TEXT NOT NULL, requested_date TEXT NOT NULL,
                cached_day TEXT NOT NULL, data TEXT NOT NULL,
                PRIMARY KEY (url, requested_date)
            )
        """)
        await self.db.execute(
            "DELETE FROM python_menu_cache WHERE cached_day != ?", (self.clock(),)
        )
        await self.db.commit()

    async def close(self) -> None:
        if self.db is not None:
            await self.db.close()
            self.db = None

    def connection(self) -> aiosqlite.Connection:
        if self.db is None:
            raise RuntimeError("Cache is not initialized")
        return self.db

    async def check_health(self) -> None:
        async with self.connection().execute("SELECT 1") as cursor:
            await cursor.fetchone()

    async def get(self, url: str, requested_date: str) -> RestaurantMenu | None:
        async with self.lock:
            db = self.connection()
            # Expiry is enforced on reads, even if the process stays alive across midnight.
            await db.execute("DELETE FROM python_menu_cache WHERE cached_day != ?", (self.clock(),))
            await db.commit()
            async with db.execute(
                "SELECT data FROM python_menu_cache WHERE url = ? AND requested_date = ?",
                (url, requested_date),
            ) as cursor:
                row = await cursor.fetchone()
            if row is None:
                return None
            try:
                menu = RestaurantMenu.model_validate_json(row[0])
                if menu.date.isoformat() != requested_date:
                    raise ValueError("Mismatched cache date")
                return menu
            except (ValidationError, ValueError):
                await db.execute(
                    "DELETE FROM python_menu_cache WHERE url = ? AND requested_date = ?",
                    (url, requested_date),
                )
                await db.commit()
                return None

    async def save(self, url: str, requested_date: str, menu: RestaurantMenu) -> None:
        async with self.lock:
            db = self.connection()
            await db.execute(
                "INSERT OR REPLACE INTO python_menu_cache VALUES (?, ?, ?, ?)",
                (url, requested_date, self.clock(), menu.model_dump_json()),
            )
            await db.commit()

    async def menus_for_date(self, requested_date: str) -> list[tuple[str, RestaurantMenu]]:
        """Only current, unfiltered extractions; expired menus never enter retrieval."""
        async with self.lock:
            async with self.connection().execute(
                "SELECT url, data FROM python_menu_cache "
                "WHERE requested_date = ? AND cached_day = ? ORDER BY url",
                (requested_date, self.clock()),
            ) as cursor:
                rows = await cursor.fetchall()
        menus = []
        for url, data in rows:
            try:
                menu = RestaurantMenu.model_validate_json(data)
            except ValidationError:
                continue
            if menu.date.isoformat() == requested_date and menu.daily_menu and menu.menu_items:
                menus.append((url, menu))
        return menus
