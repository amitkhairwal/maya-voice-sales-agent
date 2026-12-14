"""Tests against the seeded local database (run `python seed.py` first).

The Groq LLM is replaced by a scripted fake, so no API key is needed.
"""
import json

import httpx
import pytest

from app.agent import Agent, AppContext
from app.config import settings
from app.db import create_pool
from app.search import normalize_filters, search_inventory


@pytest.fixture
async def pool():
    try:
        p = await create_pool(settings.database_url)
    except Exception as exc:
        pytest.skip(f"database not available: {exc}")
    if not await p.fetchval("SELECT count(*) FROM flats"):
        pytest.skip("database not seeded")
    yield p
    await p.close()


async def test_filters_are_hard_facts(pool):
    found = await search_inventory(pool, "3 BHK in Gurgaon under 2 crore with a gym",
                                   normalize_filters(bhk=3, city="Gurgaon", max_price_cr=2, amenities=["gym"]))
    assert found["count"] > 0
    for r in found["results"]:
        assert r["bhk"] == 3 and r["city"] == "Gurgaon" and r["price_cr"] <= 2 and "gym" in r["amenities"]


async def test_vector_ranking_prefers_meaning(pool):
    found = await search_inventory(pool, "builder floor in Greater Kailash", {})
    assert found["results"][0]["project"] in {"Nestora GK Floors", "Nestora Saket Square"}


async def test_impossible_request_returns_zero_not_a_guess(pool):
    found = await search_inventory(pool, "5 BHK in Rohini", normalize_filters(bhk=5, locality="Rohini"))
    assert found["count"] == 0 and found["results"] == []


class FakeGroq:
    """Plays back scripted model turns: first a tool call, then a spoken answer."""

    def __init__(self, script):
        self.script = list(script)
        self.seen: list[list[dict]] = []

    async def stream(self, messages, tools=None, **_):
        self.seen.append([dict(m) for m in messages])
        for event in self.script.pop(0):
            yield event

    async def complete(self, messages, **_):
        return "summary"


async def test_agent_searches_then_answers_from_results(pool):
    tool_call = {"id": "call_1", "type": "function", "function": {
        "name": "search_inventory",
        "arguments": json.dumps({"query": "3 BHK on Golf Course Extension Road", "bhk": 3, "locality": "Golf Course Extension"})}}
    fake = FakeGroq([[("tool_calls", [tool_call])], [("text", "I found some. "), ("text", "Want details?")]])
    events = []

    async def sink(e):
        events.append(e)

    async with httpx.AsyncClient() as http:
        ctx = AppContext(pool=pool, http=http, groq=fake, settings=settings)
        call_id = await pool.fetchval("INSERT INTO calls (channel) VALUES ('test') RETURNING id")
        agent = Agent(ctx, call_id, on_event=sink)
        await agent.start()
        reply = "".join([c async for c in agent.respond("Any 3 BHK on Golf Course Extension Road?")])

    assert reply == "I found some. Want details?"
    search = next(e for e in events if e["type"] == "search")
    assert search["count"] > 0 and all(r["bhk"] == 3 for r in search["results"])
    # The second model call received the tool result, so the answer is grounded in it.
    tool_msg = fake.seen[1][-1]
    assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"])["matching_flats"] == search["count"]
    assert await pool.fetchval("SELECT count(*) FROM searches WHERE call_id = $1", call_id) == 1
    await pool.execute("DELETE FROM calls WHERE id = $1", call_id)


async def test_empty_model_reply_is_retried_then_falls_back(pool):
    async with httpx.AsyncClient() as http:
        ctx = AppContext(pool=pool, http=http, groq=FakeGroq([[], [("text", "Hello there.")]]), settings=settings)
        agent = Agent(ctx, 0)
        await agent.start()
        assert "".join([c async for c in agent.respond("hi")]) == "Hello there."

        ctx.groq = FakeGroq([[], []])
        assert "".join([c async for c in agent.respond("hi again")]) == "Sorry, could you say that once more?"
