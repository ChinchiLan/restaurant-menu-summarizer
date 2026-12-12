from datetime import date

import pytest

from menu_api.models import MenuItem, Preferences, RestaurantMenu
from menu_api.services.menu_rules import apply_preferences, has_daily_menu


@pytest.mark.parametrize(
    "html, expected",
    [
        ("<nav><a>Polední menu</a></nav><p>Polévka 45 Kč Řízek 145 Kč</p>", False),
        ("<h1>Denní menu</h1><p>Polévka 45 Kč Řízek 145 Kč</p>", True),
        ("<h1>Denní menu</h1><p>Čtvrtek</p>", True),
        ("<h1>Stálá nabídka</h1>", False),
    ],
)
def test_daily_menu_detection(html, expected):
    assert has_daily_menu("", html) is expected


def test_filters_preserve_unfiltered_menu():
    menu = RestaurantMenu(
        restaurant_name="Test",
        date=date(2026, 12, 10),
        day_of_week="Čtvrtek",
        daily_menu=True,
        menu_items=[
            MenuItem(name="Soup", category="polévka", price=100, allergens=[]),
            MenuItem(name="Unknown price", category="ostatní", allergens=[]),
            MenuItem(name="Unknown allergens", category="ostatní", price=80),
            MenuItem(name="Milk", category="nápoj", price=50, allergens=["7"]),
        ],
    )
    result = apply_preferences(menu, Preferences(price=100, allergens=[7]))
    assert [item.name for item in result.menu_items] == ["Soup"]
    assert result.recommendedMeal == "Soup"
    assert result.daily_menu is True
    result.menu_items[0].name = "Changed"
    assert menu.menu_items[0].name == "Soup"
    assert len(menu.menu_items) == 4
    assert menu.recommendedMeal is None
    assert apply_preferences(menu, None) == menu
