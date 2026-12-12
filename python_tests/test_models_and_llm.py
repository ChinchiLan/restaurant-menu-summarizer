"""Also runnable with stdlib unittest when the web/test dependencies aren't installed."""

import json
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

from openai.types.chat import ChatCompletionMessage
from pydantic import ValidationError

from menu_api.core.errors import AppError
from menu_api.models import Page, RawMenu, SummarizeRequest
from menu_api.services.llm import MenuLLM, normalize_price


class PriceTests(unittest.TestCase):
    def test_czech_prices_and_unknown_values(self):
        cases = [
            ("145,-", 145),
            ("145 Kč", 145),
            ("145,50", 145.5),
            ("145.50", 145.5),
            ("145 CZK", 145),
            ("1 250 Kč", 1250),
            ("1\u00a0250,50 Kč", 1250.5),
            (45, 45),
            (0, 0),
            (None, None),
            ("", None),
            ("dle váhy", None),
            ("100-150 Kč", None),
            (-50, None),
            ("-50 Kč", None),
            (float("inf"), None),
            (float("nan"), None),
            (True, None),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_price(raw), expected)


class ModelTests(unittest.TestCase):
    def test_strict_calendar_date_and_url(self):
        request = SummarizeRequest(url=" https://restaurant.cz/menu ", date="2024-02-29")
        self.assertEqual(request.date, date(2024, 2, 29))
        for invalid in ["2026-02-29", "2026-02-30", "2026-12-10T00:00:00", "10.12.2026", 20261210]:
            with self.subTest(date=invalid), self.assertRaises(ValidationError):
                SummarizeRequest(url="https://restaurant.cz", date=invalid)
        for invalid in ["ftp://restaurant.cz", "https://", "hello", "https://u:p@restaurant.cz"]:
            with self.subTest(url=invalid), self.assertRaises(ValidationError):
                SummarizeRequest(url=invalid, date="2026-12-10")

    def test_invalid_model_output_is_rejected(self):
        for item in [
            {"name": "", "category": "polévka"},
            {"name": "Soup", "category": "imaginary"},
            {"name": "Soup", "category": "polévka", "allergens": ["15"]},
            {"name": "Soup", "category": "polévka", "extra": "unexpected"},
        ]:
            with self.subTest(item=item), self.assertRaises(ValidationError):
                RawMenu.model_validate({"items": [item]})


def completion(content=None, tool_calls=None, finish_reason="stop"):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=ChatCompletionMessage(
                    role="assistant", content=content, tool_calls=tool_calls
                ),
                finish_reason=finish_reason,
            )
        ]
    )


class LLMTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.create = AsyncMock()
        client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))
        )
        self.llm = MenuLLM(client, "test-model")
        self.page = Page("<h1>Denní menu</h1>", "Denní menu Čtvrtek")

    async def extract(self):
        return await self.llm.extract_menu(
            self.page,
            "https://restaurant.cz/menu",
            "Čtvrtek",
            date(2026, 12, 10),
        )

    async def test_real_sdk_message_tool_roundtrip(self):
        self.create.side_effect = [
            completion(
                tool_calls=[
                    {
                        "id": "call_price",
                        "type": "function",
                        "function": {
                            "name": "normalizePrice",
                            "arguments": '{"raw": "145,50 Kč"}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            ),
            completion(
                json.dumps(
                    {
                        "items": [
                            {
                                "name": "Řízek",
                                "category": "hlavní jídlo",
                                "price": "145,50 Kč",
                                "allergens": ["1", "3"],
                            }
                        ]
                    }
                )
            ),
        ]
        items = await self.extract()
        self.assertEqual(items[0].price, 145.5)
        messages = self.create.call_args.kwargs["messages"]
        tool_message = next(m for m in messages if m["role"] == "tool")
        self.assertEqual(json.loads(tool_message["content"]), {"normalized": 145.5})
        self.assertIn("2026-12-10", messages[1]["content"])

    async def test_missing_price_stays_unknown(self):
        self.create.return_value = completion('{"items":[{"name":"Soup","category":"polévka"}]}')
        self.assertIsNone((await self.extract())[0].price)

    async def test_invalid_json_and_schema(self):
        for content in ["not JSON", '{"items":null}', '{"items":[{"name":"Soup"}]}']:
            with self.subTest(content=content):
                self.create.return_value = completion(content)
                with self.assertRaises(AppError) as raised:
                    await self.extract()
                self.assertEqual(raised.exception.status, 502)

    async def test_truncated_output_rejected(self):
        self.create.return_value = completion('{"items":[]}', finish_reason="length")
        with self.assertRaises(AppError):
            await self.extract()

    async def test_tool_loop_is_bounded(self):
        self.create.return_value = completion(
            tool_calls=[
                {
                    "id": "call_price",
                    "type": "function",
                    "function": {
                        "name": "normalizePrice",
                        "arguments": '{"raw": "45 Kč"}',
                    },
                }
            ],
            finish_reason="tool_calls",
        )
        with self.assertRaises(AppError) as raised:
            await self.extract()
        self.assertIn("iteration limit", raised.exception.message)
        self.assertEqual(self.create.await_count, 5)

    async def test_invalid_tool_is_rejected(self):
        self.create.return_value = completion(
            tool_calls=[
                {
                    "id": "call_other",
                    "type": "function",
                    "function": {
                        "name": "deleteEverything",
                        "arguments": "{}",
                    },
                }
            ]
        )
        with self.assertRaises(AppError):
            await self.extract()

    async def test_name_falls_back_to_hostname(self):
        self.create.return_value = completion("unknown")
        name = await self.llm.restaurant_name(self.page, "https://www.restaurant.cz/menu")
        self.assertEqual(name, "restaurant")

    async def test_missing_key_has_clear_error(self):
        llm = MenuLLM(None, "test-model")
        with self.assertRaises(AppError) as raised:
            await llm.extract_menu(
                self.page, "https://restaurant.cz", "Čtvrtek", date(2026, 12, 10)
            )
        self.assertTrue(raised.exception.code.endswith("apiKeyMissing"))


if __name__ == "__main__":
    unittest.main()
