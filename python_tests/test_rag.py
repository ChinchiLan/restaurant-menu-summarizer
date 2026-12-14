import asyncio
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import APIConnectionError

from menu_api.core.errors import AppError
from menu_api.models import MenuItem, RestaurantMenu
from menu_api.rag_models import AskRequest
from menu_api.services.cache import MenuCache
from menu_api.services.rag import DIMENSIONS, MenuRAG, cosine


def vector(axis=0):
    result = [0.0] * DIMENSIONS
    result[axis] = 1.0
    return result


def completion(answer="Vývar costs 45 CZK [S1].", source_ids=None):
    content = json.dumps(
        {"answer": answer, "source_ids": ["S1"] if source_ids is None else source_ids}
    )
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop", message=SimpleNamespace(content=content, refusal=None)
            )
        ]
    )


def provider():
    async def embed(**kwargs):
        return SimpleNamespace(
            data=[
                SimpleNamespace(index=i, embedding=vector()) for i, _ in enumerate(kwargs["input"])
            ]
        )

    return SimpleNamespace(
        embeddings=SimpleNamespace(create=AsyncMock(side_effect=embed)),
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=AsyncMock(return_value=completion()))
        ),
    )


def saved_menu(name="Vývar", price=45):
    return RestaurantMenu(
        restaurant_name="U Lípy",
        date=date(2026, 12, 10),
        day_of_week="Čtvrtek",
        menu_items=[MenuItem(name=name, price=price, category="polévka", allergens=None)],
        daily_menu=True,
    )


@pytest.fixture
async def setup_rag(tmp_path):
    clock = ["2026-12-10"]
    cache = MenuCache(str(tmp_path / "rag.db"), clock=lambda: clock[0])
    await cache.open()
    ai = provider()
    rag = MenuRAG(cache, ai, "test-model")
    await cache.save("https://example.com/menu", "2026-12-10", saved_menu())
    try:
        yield rag, cache, ai, clock
    finally:
        await cache.close()


def question(day="2026-12-10"):
    return AskRequest(question="What soups are listed?", date=day)


def test_cosine_handles_similarity_and_zero_vectors():
    assert cosine(vector(), vector()) == 1
    assert cosine(vector(), vector(1)) == 0
    assert cosine([0.0], [1.0]) == 0
    assert cosine([1.0], [1.0, 0.0]) == 0


async def test_answer_uses_retrieved_context_and_server_owned_sources(setup_rag):
    rag, _, ai, _ = setup_rag
    result = await rag.ask(question())
    assert result.status == "answered"
    assert result.sources[0].meal_name == "Vývar"
    assert str(result.sources[0].url) == "https://example.com/menu"
    context = json.loads(ai.chat.completions.create.call_args.kwargs["messages"][1]["content"])
    assert "Vývar" in context["excerpts"][0]["text"]
    assert '"allergens": null' in context["excerpts"][0]["text"]


async def test_generic_soup_answer_preserves_complete_explanation_and_source(setup_rag):
    rag, cache, ai, _ = setup_rag
    menu = saved_menu(name="polévka dle denní nabídky", price=79)
    menu.menu_items[0].weight = "200 ml"
    await cache.save("https://example.com/menu", "2026-12-10", menu)
    explanation = (
        "U Lípy lists a 200 ml soup of the day for 79 CZK, "
        "but the saved menu does not name the specific soup."
    )
    ai.chat.completions.create.return_value = completion(explanation, ["S1"])
    result = await rag.ask(question())
    assert result.answer == explanation
    assert result.sources[0].meal_name == "polévka dle denní nabídky"
    context = json.loads(ai.chat.completions.create.call_args.kwargs["messages"][1]["content"])
    excerpt = json.loads(context["excerpts"][0]["text"])
    assert excerpt["price"] == 79 and excerpt["weight"] == "200 ml"


async def test_empty_or_wrong_date_never_calls_provider(setup_rag):
    rag, _, ai, _ = setup_rag
    result = await rag.ask(question("2026-12-11"))
    assert result.status == "no_menus"
    ai.embeddings.create.assert_not_awaited()
    ai.chat.completions.create.assert_not_awaited()


async def test_expired_data_is_not_retrieved(setup_rag):
    rag, _, ai, clock = setup_rag
    clock[0] = "2026-12-11"
    assert (await rag.ask(question())).status == "no_menus"
    ai.embeddings.create.assert_not_awaited()


async def test_vectors_reused_but_updated_content_is_embedded_again(setup_rag):
    rag, cache, ai, _ = setup_rag
    await rag.ask(question())
    await rag.ask(question())
    assert len(ai.embeddings.create.call_args_list[0].kwargs["input"]) == 2
    assert len(ai.embeddings.create.call_args_list[1].kwargs["input"]) == 1
    await cache.save("https://example.com/menu", "2026-12-10", saved_menu(price=60))
    await rag.ask(question())
    assert len(ai.embeddings.create.call_args_list[2].kwargs["input"]) == 2
    assert len(rag.vectors) == 1  # Old content is removed from the bounded in-memory index.


async def test_low_similarity_skips_answer_generation(setup_rag):
    rag, _, ai, _ = setup_rag
    ai.embeddings.create.side_effect = None
    ai.embeddings.create.return_value = SimpleNamespace(
        data=[
            SimpleNamespace(index=0, embedding=vector()),
            SimpleNamespace(index=1, embedding=vector(1)),
        ]
    )
    assert (await rag.ask(question())).status == "insufficient_context"
    ai.chat.completions.create.assert_not_awaited()


async def test_generation_only_receives_top_five_dishes(setup_rag):
    rag, cache, ai, _ = setup_rag
    menu = saved_menu()
    menu.menu_items = [MenuItem(name=f"Soup {i}", category="polévka") for i in range(7)]
    await cache.save("https://example.com/menu", "2026-12-10", menu)
    await rag.ask(question())
    data = json.loads(ai.chat.completions.create.call_args.kwargs["messages"][1]["content"])
    assert len(data["excerpts"]) == 5
    assert all(f"Soup {i}" not in str(data) for i in (5, 6))


@pytest.mark.parametrize(
    "answer,ids",
    [
        ("A made up source [S99].", ["S99"]),
        ("Unsupported answer.", []),
        ("Wrong inline reference [S99].", ["S1"]),
    ],
)
async def test_invalid_citations_are_rejected(setup_rag, answer, ids):
    rag, _, ai, _ = setup_rag
    ai.chat.completions.create.return_value = completion(answer, ids)
    with pytest.raises(AppError, match="cited menu answer"):
        await rag.ask(question())


@pytest.mark.parametrize(
    "answer",
    [
        "Soup is listed in the menu.",
        "Soup is listed [S1, S2].",
        "Soup is listed [s1] and [S2].",
    ],
)
async def test_valid_source_lists_accept_optional_or_grouped_inline_citations(setup_rag, answer):
    rag, cache, ai, _ = setup_rag
    menu = saved_menu()
    menu.menu_items.append(MenuItem(name="Tomato soup", category="polévka"))
    await cache.save("https://example.com/menu", "2026-12-10", menu)
    ai.chat.completions.create.return_value = completion(answer, ["S1", "S2"])
    result = await rag.ask(question())
    assert result.status == "answered"
    assert [source.id for source in result.sources] == ["S1", "S2"]


async def test_provider_can_abstain_without_sources(setup_rag):
    rag, _, ai, _ = setup_rag
    ai.chat.completions.create.return_value = completion(None, [])
    result = await rag.ask(question())
    assert result.status == "insufficient_context" and result.sources == []


@pytest.mark.parametrize("invalid", [[], [float("nan")] * DIMENSIONS, [0.0] * DIMENSIONS])
async def test_invalid_embedding_is_rejected(setup_rag, invalid):
    rag, _, ai, _ = setup_rag
    ai.embeddings.create.side_effect = None
    ai.embeddings.create.return_value = SimpleNamespace(
        data=[
            SimpleNamespace(index=0, embedding=invalid),
            SimpleNamespace(index=1, embedding=vector()),
        ]
    )
    with pytest.raises(AppError, match="embedding"):
        await rag.ask(question())
    ai.chat.completions.create.assert_not_awaited()


async def test_provider_failure_has_safe_error(setup_rag):
    rag, _, ai, _ = setup_rag
    ai.embeddings.create.side_effect = APIConnectionError(
        request=httpx.Request("POST", "https://api.openai.com")
    )
    with pytest.raises(AppError, match="unavailable") as error:
        await rag.ask(question())
    assert error.value.status == 502


async def test_no_client_only_fails_when_there_are_menus(setup_rag):
    rag, _, _, _ = setup_rag
    rag.client = None
    assert (await rag.ask(question("2026-12-11"))).status == "no_menus"
    with pytest.raises(AppError, match="OPENAI_API_KEY"):
        await rag.ask(question())


async def test_large_corpus_is_rejected_before_embedding(setup_rag):
    rag, cache, ai, _ = setup_rag
    menu = saved_menu()
    menu.menu_items *= 121
    await cache.save("https://example.com/menu", "2026-12-10", menu)
    with pytest.raises(AppError, match="120 dishes"):
        await rag.ask(question())
    ai.embeddings.create.assert_not_awaited()


def test_ask_authentication_and_empty_state(client):
    payload = {"question": "What soups are listed?", "date": "2026-12-10"}
    assert client.post("/api/ask", json=payload).status_code == 401
    response = client.post("/api/ask", json=payload, headers={"x-api-key": "test-key"})
    assert response.status_code == 200 and response.json()["status"] == "no_menus"


@pytest.mark.parametrize(
    "changes",
    [
        {"question": "  "},
        {"question": "x" * 501},
        {"date": "2026-02-30"},
        {"date": "tomorrow"},
        {"extra": "unsupported"},
    ],
)
def test_ask_validation(client, changes):
    payload = {"question": "What soups are listed?", "date": "2026-12-10", **changes}
    assert (
        client.post("/api/ask", json=payload, headers={"x-api-key": "test-key"}).status_code == 400
    )


def test_ask_uses_original_unfiltered_menu(client, payload):
    filtered = {**payload, "preferences": {"price": 50}}
    headers = {"x-api-key": "test-key"}
    assert client.post("/api/summarize", json=filtered, headers=headers).status_code == 200
    ai = provider()
    client.app.state.menu_rag.client = ai
    result = client.post(
        "/api/ask", json={"question": "What soups?", "date": payload["date"]}, headers=headers
    )
    assert result.status_code == 200
    assert any("Řízek" in text for text in ai.embeddings.create.call_args.kwargs["input"])


def test_question_deadline_is_enforced(client):
    async def slow(_):
        await asyncio.sleep(1)

    client.app.state.settings.request_timeout = 0.01
    client.app.state.menu_rag.ask = slow
    response = client.post(
        "/api/ask",
        json={"question": "What soups?", "date": "2026-12-10"},
        headers={"x-api-key": "test-key"},
    )
    assert response.status_code == 504
    assert response.json()["error"]["code"].endswith("rag/timeout")
