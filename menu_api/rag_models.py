"""Small, separate contract for questions over cached menus."""

from datetime import date as Date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from menu_api.models import SummarizeRequest


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: Annotated[str, Field(min_length=3, max_length=500)]
    date: Date

    @field_validator("date", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return SummarizeRequest.calendar_date(value)


class MenuSource(BaseModel):
    id: str
    restaurant_name: str
    url: HttpUrl
    date: Date
    meal_name: str


class AskResponse(BaseModel):
    status: Literal["answered", "no_menus", "insufficient_context"]
    answer: str
    sources: list[MenuSource] = Field(default_factory=list)


class GeneratedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: Annotated[str, Field(min_length=1, max_length=3000)] | None
    source_ids: list[str] = Field(max_length=5)
