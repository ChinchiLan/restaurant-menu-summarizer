"""Application flow: cache -> scrape -> extract -> cache unfiltered -> filter."""

import asyncio
import logging
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from menu_api.models import RestaurantMenu, SummarizeRequest
from menu_api.services.cache import MenuCache
from menu_api.services.llm import MenuLLM
from menu_api.services.scraper import Scraper

logger = logging.getLogger("uvicorn.error.menu_api.services.menu")

DAYS = ("Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek", "Sobota", "Neděle")


def has_daily_menu(text: str, html: str | None = None) -> bool:
    # A heuristic, not proof: extraction still determines whether the requested day exists.
    if html is not None:
        soup = BeautifulSoup(html, "html.parser")
        # Links to a daily menu elsewhere are not evidence of one on this page.
        for element in soup(["nav", "header", "footer", "a", "script", "style", "noscript"]):
            element.decompose()
        text = " ".join((soup.body or soup).get_text(" ", strip=True).split())
    lower = text.lower()
    keywords = ("polední menu", "denní menu", "menu dne", "obědové menu", "týdenní menu")
    for keyword in keywords:
        for match in re.finditer(re.escape(keyword), lower):
            context = lower[max(0, match.start() - 400) : match.end() + 1200]
            weekday = any(day.lower() in context for day in DAYS)
            dated = bool(re.search(r"\d{1,2}\.\s*\d{1,2}\.", context))
            prices = len(re.findall(r"\d+(?:[,.]\d{1,2})?\s*(?:kč|czk|,-)", context))
            if weekday or dated or prices >= 2:
                return True
    return False


class MenuService:
    def __init__(self, cache: MenuCache, scraper: Scraper, llm: MenuLLM):
        self.cache = cache
        self.scraper = scraper
        self.llm = llm

    async def summarize(self, request: SummarizeRequest) -> RestaurantMenu:
        url, requested = str(request.url), request.date.isoformat()
        logger.info("Menu request: host=%s date=%s", urlsplit(url).hostname, requested)
        menu = await self.cache.get(url, requested)
        if menu is not None:
            logger.info(
                "Cache HIT: items=%d daily_menu=%s; scraper and AI skipped",
                len(menu.menu_items),
                menu.daily_menu,
            )
        if menu is None:
            logger.info("Cache MISS: downloading restaurant page")
            page = await self.scraper.scrape(url)
            day = DAYS[request.date.weekday()]
            detected = has_daily_menu(page.text, page.html)
            logger.info(
                "Daily-menu check: passed=%s text_chars=%d html_chars=%d",
                detected,
                len(page.text),
                len(page.html),
            )
            lower = page.text.lower()
            positions = [lower.find(word) for word in ("menu", "poledn", "oběd")]
            start = max(0, min((p for p in positions if p >= 0), default=0) - 100)
            logger.info(
                "Downloaded text near menu (max 800 chars): %r", page.text[start : start + 800]
            )
            if detected:
                logger.info(
                    "Starting AI extraction for %s (%s); "
                    "input limited to 5000 text / 2500 HTML chars",
                    requested,
                    day,
                )
                # TaskGroup cancels the other operation if extraction fails or is cancelled.
                try:
                    async with asyncio.TaskGroup() as group:
                        items_task = group.create_task(
                            self.llm.extract_menu(page, url, day, request.date)
                        )
                        name_task = group.create_task(self.llm.restaurant_name(page, url))
                except ExceptionGroup as errors:
                    # Preserve the extraction error rather than exposing the task-group wrapper.
                    raise errors.exceptions[0] from errors
                items, name = items_task.result(), name_task.result()
                logger.info("AI extraction returned %d items", len(items))
            else:
                logger.info("All AI calls SKIPPED: daily-menu check did not pass")
                name = (urlsplit(url).hostname or "unknown").removeprefix("www.").split(".")[0]
                items = []
            menu = RestaurantMenu(
                restaurant_name=name,
                date=request.date,
                day_of_week=day,
                menu_items=items,
                daily_menu=bool(items),
            )
            await self.cache.save(url, requested, menu)
            logger.info("Saved result to cache: items=%d", len(items))

        preferences = request.preferences
        if preferences is None:
            logger.info("Returning %d items; no preference filters", len(menu.menu_items))
            return menu.model_copy(update={"recommendedMeal": None}, deep=True)
        items = [
            item
            for item in menu.menu_items
            if (
                (
                    preferences.price is None
                    or (item.price is not None and item.price <= preferences.price)
                )
                and (
                    not preferences.allergens
                    or (
                        item.allergens is not None
                        and not set(map(str, preferences.allergens)).intersection(item.allergens)
                    )
                )
            )
        ]
        logger.info("Preference filters: %d items -> %d items", len(menu.menu_items), len(items))
        return menu.model_copy(
            update={
                "menu_items": items,
                "recommendedMeal": items[0].name if items else None,
            },
            deep=True,
        )
