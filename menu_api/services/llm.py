"""Async OpenAI adapter with bounded tool calls and validated output."""

import json
import logging
import math
import re
from datetime import date
from urllib.parse import urlsplit

from openai import AsyncOpenAI, OpenAIError
from pydantic import ValidationError

from menu_api.core.errors import AppError
from menu_api.core.retry import retry
from menu_api.models import MenuItem, Page, RawMenu
from menu_api.prompts import MENU_PROMPT, NAME_PROMPT

logger = logging.getLogger("uvicorn.error.menu_api.services.llm")


def normalize_price(raw: str | float | None) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        number = float(raw)
    else:
        # Accept a single Czech monetary value; don't silently turn ranges into prices.
        cleaned = re.sub(r"\s|Kč|CZK", "", raw, flags=re.IGNORECASE).removesuffix(",-")
        if not re.fullmatch(r"\d+(?:[,.]\d{1,2})?", cleaned):
            return None
        number = float(cleaned.replace(",", "."))
    return number if math.isfinite(number) and number >= 0 else None


PRICE_TOOL = {
    "type": "function",
    "function": {
        "name": "normalizePrice",
        "description": "Convert one Czech price string into a number; unknown becomes null.",
        "parameters": {
            "type": "object",
            "properties": {"raw": {"type": "string"}},
            "required": ["raw"],
            "additionalProperties": False,
        },
    },
}


class MenuLLM:
    def __init__(self, client: AsyncOpenAI | None, model: str):
        self.client = client
        self.model = model

    def require_client(self) -> AsyncOpenAI:
        if self.client is None:
            raise AppError("llm/apiKeyMissing", "Missing OPENAI_API_KEY. Set it in .env")
        return self.client

    async def extract_menu(self, page: Page, url: str, day: str, requested: date) -> list[MenuItem]:
        client = self.require_client()
        messages = [
            {"role": "system", "content": MENU_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "date": requested.isoformat(),
                        "day": day,
                        "url": url,
                        "text": page.text[:5000],
                        "html": page.html[:2500],
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        try:
            for _ in range(5):
                response = await retry(
                    lambda: client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        tools=[PRICE_TOOL],
                        tool_choice="auto",
                        response_format={"type": "json_object"},
                        temperature=0.1,
                    )
                )
                if not response.choices:
                    raise AppError("llm/invalidJson", "Empty model response", 502)
                message = response.choices[0].message
                messages.append(message.model_dump(exclude_none=True))
                if message.tool_calls:
                    for call in message.tool_calls:
                        if call.type != "function" or call.function.name != "normalizePrice":
                            raise AppError("llm/extractionFailed", "Unsupported model tool", 502)
                        args = json.loads(call.function.arguments)
                        if not isinstance(args, dict) or not isinstance(args.get("raw"), str):
                            raise AppError(
                                "llm/extractionFailed", "Invalid model tool arguments", 502
                            )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.id,
                                "content": json.dumps({"normalized": normalize_price(args["raw"])}),
                            }
                        )
                    continue
                if (
                    not message.content
                    or message.refusal
                    or response.choices[0].finish_reason != "stop"
                ):
                    raise AppError("llm/invalidJson", "Incomplete or refused model response", 502)
                try:
                    raw = RawMenu.model_validate_json(message.content)
                except ValidationError as exc:
                    raise AppError(
                        "menuSchema/invalidSchema", "Invalid menu returned from LLM", 502
                    ) from exc
                return [
                    MenuItem(
                        **{
                            **item.model_dump(),
                            "price": normalize_price(item.price),
                        }
                    )
                    for item in raw.items
                ]
            raise AppError("llm/extractionFailed", "Model tool iteration limit reached", 502)
        except json.JSONDecodeError as exc:
            raise AppError("llm/invalidJson", "Invalid JSON returned from LLM", 502) from exc
        except OpenAIError as exc:
            logger.warning("Model extraction failed (%s)", type(exc).__name__)
            raise AppError("llm/extractionFailed", "LLM extraction failed", 502) from exc

    async def restaurant_name(self, page: Page, url: str) -> str:
        fallback = (urlsplit(url).hostname or "unknown").removeprefix("www.").split(".")[0]
        try:
            client = self.require_client()
            response = await retry(
                lambda: client.chat.completions.create(
                    model=self.model,
                    temperature=0.1,
                    max_completion_tokens=50,
                    messages=[
                        {"role": "system", "content": NAME_PROMPT},
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "url": url,
                                    "text": page.text[:1500],
                                    "html": page.html[:2000],
                                },
                                ensure_ascii=False,
                            ),
                        },
                    ],
                )
            )
            name = (response.choices[0].message.content or "").strip()
            if 0 < len(name) < 100 and name.lower() not in {"unknown", "menu", "restaurant"}:
                return name
        except (OpenAIError, AppError, IndexError):
            logger.info("Restaurant name extraction unavailable; using hostname")
        return fallback
