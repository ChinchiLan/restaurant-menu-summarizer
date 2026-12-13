"""Menu detection and filtering rules, independent of HTTP, AI and database clients."""

import re

from bs4 import BeautifulSoup

from menu_api.models import Preferences, RestaurantMenu

DAYS = ("Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek", "Sobota", "Neděle")


def has_daily_menu(text: str, html: str | None = None) -> bool:
    # A heuristic, not proof: extraction still determines whether the requested day exists.
    keywords = ("polední menu", "denní menu", "menu dne", "obědové menu", "týdenní menu")
    if html is not None:
        soup = BeautifulSoup(html, "html.parser")
        for element in soup(["nav", "header", "footer", "script", "style", "noscript"]):
            element.decompose()
        # Ignore standalone menu links pointing elsewhere, not actual linked menu content.
        headings = ["h1", "h2", "h3", "h4", "h5", "h6"]
        for link in soup.find_all("a", href=True):
            href = link["href"].strip()
            label = " ".join(link.get_text(" ", strip=True).lower().split())
            if (
                href
                and not href.startswith("#")
                and label in keywords
                and not link.find_parent(headings)
                and not link.find(headings)
            ):
                link.decompose()
        text = " ".join((soup.body or soup).get_text(" ", strip=True).split())
    lower = text.lower()
    for keyword in keywords:
        for match in re.finditer(re.escape(keyword), lower):
            context = lower[max(0, match.start() - 400) : match.end() + 1200]
            weekday = any(day.lower() in context for day in DAYS)
            dated = bool(re.search(r"\d{1,2}\.\s*\d{1,2}\.", context))
            prices = len(re.findall(r"\d+(?:[,.]\d{1,2})?\s*(?:kč|czk|,-)", context))
            if weekday or dated or prices >= 2:
                return True
    return False


def apply_preferences(menu: RestaurantMenu, preferences: Preferences | None) -> RestaurantMenu:
    """Filter a copy of the menu, leaving the cached extraction unchanged."""
    if preferences is None:
        return menu.model_copy(update={"recommendedMeal": None}, deep=True)

    menu = menu.model_copy(deep=True)
    excluded = set(map(str, preferences.allergens or []))
    items = [
        item
        for item in menu.menu_items
        if (
            (
                preferences.price is None
                or (item.price is not None and item.price <= preferences.price)
            )
            and (
                not excluded
                or (item.allergens is not None and not excluded.intersection(item.allergens))
            )
        )
    ]
    return menu.model_copy(
        update={
            "menu_items": items,
            "recommendedMeal": items[0].name if items else None,
        },
    )
