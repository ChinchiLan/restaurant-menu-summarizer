"""Pydantic models validate both client input and model output at runtime."""

import re
from dataclasses import dataclass
from datetime import date as Date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

Category = Literal["polévka", "hlavní jídlo", "příloha", "dezert", "nápoj", "ostatní"]
Name = Annotated[str, Field(min_length=1, max_length=500)]
Allergen = Annotated[str, Field(pattern=r"^(?:[1-9]|1[0-4])$")]


@dataclass(frozen=True)
class Page:
    html: str
    text: str


class Preferences(BaseModel):
    price: float | None = Field(default=None, gt=0, allow_inf_nan=False, strict=True)
    allergens: list[Annotated[int, Field(strict=True, ge=1, le=14)]] | None = None


class SummarizeRequest(BaseModel):
    url: HttpUrl
    date: Date
    preferences: Preferences | None = None

    @field_validator("url", mode="before")
    @classmethod
    def clean_url(cls, value):
        if not isinstance(value, str):
            raise ValueError("url must be an HTTP/HTTPS string")
        value = value.strip()
        if len(value) > 2048:
            raise ValueError("url is too long")
        return value

    @field_validator("url")
    @classmethod
    def no_credentials(cls, value):
        if value.username or value.password:
            raise ValueError("URL credentials are not allowed")
        return value

    @field_validator("date", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
            raise ValueError("date must be in YYYY-MM-DD format")
        return value.strip()


class RawMenuItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name
    category: Category
    price: str | float | None = None
    allergens: list[Allergen] | None = None
    weight: str | None = None


class RawMenu(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[RawMenuItem]


class MenuItem(BaseModel):
    name: Name
    category: Category
    price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    allergens: list[Allergen] | None = None
    weight: str | None = None


class RestaurantMenu(BaseModel):
    restaurant_name: str
    date: Date
    day_of_week: str
    menu_items: list[MenuItem]
    daily_menu: bool
    recommendedMeal: str | None = None
