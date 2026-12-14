"""Maya: the LLM agent. Holds the conversation, calls tools, streams the reply.

The same Agent drives a voice call (call_ws.py) and the text-only "Call testing"
page (routers/test_chat.py); only the input and output layers differ.
"""
import json
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

import asyncpg
import httpx

from . import repo
from .config import Settings
from .llm import GroqClient, LLMError
from .search import _num, normalize_filters, search_inventory

log = logging.getLogger(__name__)
EventSink = Callable[[dict], Awaitable[None]]
_PLAIN = str.maketrans({" ": " ", " ": " ", "‑": "-", "‐": "-"})

SYSTEM_PROMPT = """You are {agent}, a friendly sales assistant on the phone line of {company}, a real-estate developer with projects in Gurgaon and Delhi. You are speaking on a live voice call. Today is {today}.

HOW YOU SPEAK
- This is a phone call. Keep every reply short: at most 3 short sentences, about 50 words, warm and natural.
- No lists, markdown, emojis or symbols. Say prices in words like "1.9 crore".
- Mention at most 2 flats in one reply, each briefly (project, floor, price). Give more detail only when asked. Then ask one question, such as whether they want more options.
- If you need a tool, call it first and say nothing before it. Speak once, after the result. Never repeat yourself.
- Always reply in English only, even if the caller uses Hindi words.

FACTS AND HONESTY (most important)
- Availability, prices, sizes, floors, facing and parking must come ONLY from the search_inventory tool results in this call. Never guess and never use outside knowledge.
- Call search_inventory before answering any question about which flats are available or what they cost. Put the caller's own words in "query", and fill only the filters the caller actually said.
- If the search finds no flats, say so honestly and offer a close alternative (another locality, BHK or budget). No matching flat is not a knowledge gap.
- For anything not covered by the search results, the project list or the approved answers below (for example home loans, legal papers, payment plans, maintenance charges, exact dates), do NOT invent an answer. Call log_knowledge_gap with the question and tell the caller a team member will confirm it.
- If the caller asks for a human, is upset, wants to negotiate the price, or wants to book a flat or a site visit, you MUST call handoff_to_human (only saying it does nothing), then tell them a sales manager will call back shortly.

LEADS
- Once the caller shows interest, politely ask for their name and phone number one time, then call save_lead. Do not push if they refuse.

PROJECTS: {projects}. For amenities, possession dates or price ranges of a project, call get_projects.

APPROVED ANSWERS FROM THE SALES TEAM
{faq}"""

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_projects",
            "description": "Project overview: location, BHK and price range, possession, amenities.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_inventory",
            "description": "Search available flats. Use for any availability, price, size, floor, facing or parking question.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Caller's request in their words."},
                    "bhk": {"type": ["integer", "string"], "description": "Bedrooms, e.g. 3"},
                    "city": {"type": "string", "enum": ["Gurgaon", "Delhi"]},
                    "locality": {"type": "string", "description": "Area or road, e.g. Sohna Road."},
                    "min_price_cr": {"type": ["number", "string"]},
                    "max_price_cr": {"type": ["number", "string"], "description": "Crore. 90 lakh = 0.9."},
                    "facing": {"type": "string", "description": "e.g. north, south-east"},
                    "amenities": {"type": "array", "items": {"type": "string"}, "description": "e.g. gym, pool"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_lead",
            "description": "Save an interested caller as a lead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "phone": {"type": "string", "description": "Digits only"},
                    "budget_cr": {"type": ["number", "string"]},
                    "bhk": {"type": ["integer", "string"]},
                    "locality": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "handoff_to_human",
            "description": "Queue the caller for a human callback.",
            "parameters": {
                "type": "object",
                "properties": {"reason": {"type": "string"}},
                "required": ["reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_knowledge_gap",
            "description": "Record a question you cannot answer from your data.",
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string"}},
                "required": ["question"],
            },
        },
    },
]


@dataclass
class AppContext:
    pool: asyncpg.Pool
    http: httpx.AsyncClient
    groq: GroqClient
    settings: Settings


def _format_projects(rows) -> str:
    # One short line per project: this text is sent on every request, so it must stay small.
    lines = []
    for r in rows:
        price = ""
        if r["min_price"] is not None:
            price = f" | {r['min_bhk']}-{r['max_bhk']} BHK, {float(r['min_price']):g}-{float(r['max_price']):g} Cr"
        lines.append(f"- {r['name']} | {r['kind']} | {r['locality']}, {r['city']}{price} | {r['possession']} | {', '.join(r['amenities'])}")
    return "\n".join(lines) or "No projects loaded."


def _flat_line(r: dict) -> str:
    """A whole flat in ~30 tokens, instead of a JSON object of ~80."""
    floor = "ground floor" if r["floor"] == 0 else f"floor {r['floor']}"
    return (f"{r['project']} {r['tower']} {r['flat_no']}: {r['bhk']} BHK, {floor}, {r['facing']} facing, "
            f"{r['sqft']} sqft, {r['price_cr']:g} crore, {r['parking']} parking, {r['locality']}, {r['city']}, {r['possession']}")


class Agent:
    MAX_TOOL_ROUNDS = 4
    HISTORY_MESSAGES = 10   # recent messages sent to the model (plus the system prompt)
    FULL_TOOL_RESULTS = 2   # older search results are shortened to save tokens

    def __init__(self, ctx: AppContext, call_id: int, on_event: EventSink | None = None):
        self.ctx = ctx
        self.call_id = call_id
        self.on_event = on_event
        self.messages: list[dict[str, Any]] = []
        self.caller_name: str | None = None
        self.caller_phone: str | None = None
        self.lead_saved = False
        self.handed_off = False
        self.turn_tools: set[str] = set()

    @property
    def greeting(self) -> str:
        s = self.ctx.settings
        return f"Hi, this is {s.agent_name} from {s.company_name}. Are you looking for a home in Gurgaon or Delhi?"

    async def start(self) -> None:
        s = self.ctx.settings
        projects = await repo.load_projects(self.ctx.pool)
        faq = await repo.load_faq(self.ctx.pool)
        system = SYSTEM_PROMPT.format(
            agent=s.agent_name, company=s.company_name, today=date.today().strftime("%d %B %Y"),
            projects="; ".join(f"{r['name']} ({r['locality'].split(',')[0]}, {r['city']})" for r in projects),
            faq="\n".join(f"- Q: {r['question']} A: {r['answer']}" for r in faq) or "None yet.",
        )
        self.messages = [{"role": "system", "content": system},
                         {"role": "assistant", "content": self.greeting}]

    async def _emit(self, event: dict) -> None:
        if self.on_event:
            await self.on_event(event)

    async def respond(self, user_text: str) -> AsyncIterator[str]:
        """Yield Maya's reply text as it streams. Runs tools in between as needed."""
        self.messages.append({"role": "user", "content": user_text})
        self.turn_tools: set[str] = set()
        spoke = False          # any text yielded yet in this turn
        empty_retries = 0
        try:
            for _ in range(self.MAX_TOOL_ROUNDS + 1):
                text_parts: list[str] = []
                tool_calls: list[dict] | None = None
                async for kind, data in self.ctx.groq.stream(self._context(), tools=TOOLS):
                    if kind == "text":
                        # gpt-oss uses narrow no-break spaces and hyphens; TTS and the UI want plain ones.
                        data = data.translate(_PLAIN)
                        if spoke and not text_parts and not data[:1].isspace():
                            data = " " + data  # new round after a tool call: keep words apart
                        text_parts.append(data)
                        spoke = True
                        yield data
                    else:
                        tool_calls = data
                assistant: dict[str, Any] = {"role": "assistant"}
                if text_parts:
                    assistant["content"] = "".join(text_parts).strip()
                if not tool_calls:
                    if not spoke:
                        # The model occasionally returns nothing at all. Retry once, then fall back.
                        if empty_retries == 0:
                            empty_retries += 1
                            continue
                        fallback = "Sorry, could you say that once more?"
                        yield fallback
                        assistant["content"] = fallback
                    assistant.setdefault("content", "")
                    self.messages.append(assistant)
                    await self._ensure_handoff(user_text, assistant["content"])
                    return
                assistant["tool_calls"] = tool_calls
                results = []
                for call in tool_calls:
                    output = await self._run_tool(call["function"]["name"], call["function"]["arguments"])
                    results.append({"role": "tool", "tool_call_id": call["id"],
                                    "content": json.dumps(output, default=str)})
                # Append together, so a cancelled turn never leaves tool calls without results.
                self.messages.extend([assistant, *results])
                names = {c["function"]["name"] for c in tool_calls}
                if text_parts and "search_inventory" not in names:
                    # Maya already spoke and the tool only recorded something (lead, handoff,
                    # gap): another model call would just repeat her, so the turn ends here.
                    return
            yield "Let me get a sales manager to call you back with the details."
        except LLMError as exc:
            log.error("LLM failed: %s", exc)
            if not self.handed_off:
                await self._run_tool("handoff_to_human", json.dumps({"reason": "Maya had a technical problem"}))
            yield "Sorry, I'm having a technical problem. A sales manager will call you back shortly."

    async def _ensure_handoff(self, user_text: str, reply: str) -> None:
        """Safety net: Maya promised a human callback but the model skipped the tool."""
        if self.handed_off or self.turn_tools & {"save_lead", "log_knowledge_gap", "handoff_to_human"}:
            return
        promised = re.search(r"sales manager|connect you|transfer you|team member will call|call you back", reply, re.I)
        if promised:
            log.info("Model promised a handoff without calling the tool; recording it")
            await self._run_tool("handoff_to_human", json.dumps({"reason": f"Caller said: {user_text[:200]}"}))

    def _context(self) -> list[dict]:
        """What is sent to Groq: system prompt + recent history, old tool results shortened.

        Groq's free tier allows ~8,000 tokens per minute per model, so every request
        must stay small. The full history stays in self.messages.
        """
        recent = self.messages[1:][-self.HISTORY_MESSAGES:]
        while recent and recent[0]["role"] != "user":  # never start mid tool-call
            recent = recent[1:]
        tool_idx = [i for i, m in enumerate(recent) if m["role"] == "tool"]
        keep_full = set(tool_idx[-self.FULL_TOOL_RESULTS:])
        out = [self.messages[0]]
        for i, m in enumerate(recent):
            if m["role"] == "tool" and i not in keep_full:
                m = {**m, "content": "(older result omitted; search again if needed)"}
            out.append(m)
        return out

    async def _run_tool(self, name: str, raw_args: str) -> dict[str, Any]:
        self.turn_tools.add(name)
        try:
            args = json.loads(raw_args or "{}") or {}
        except json.JSONDecodeError:
            return {"error": "Arguments were not valid JSON. Try again."}
        pool = self.ctx.pool
        try:
            if name == "search_inventory":
                await self._emit({"type": "searching"})  # lets the voice call say "let me check"
                query = str(args.get("query") or "")
                filters = normalize_filters(**{k: args.get(k) for k in (
                    "bhk", "city", "locality", "min_price_cr", "max_price_cr", "facing", "amenities")})
                found = await search_inventory(pool, query, filters)
                await repo.insert_search(pool, self.call_id, query, filters, found["count"], found["ms"])
                await self._emit({"type": "search", "query": query, **found})
                # The UI shows up to 6 flats; the model gets the closest 4 to save tokens.
                return {"matching_flats": found["count"],
                        "closest_first": [_flat_line(r) for r in found["results"][:4]]}
            if name == "get_projects":
                return {"projects": _format_projects(await repo.load_projects(pool))}
            if name == "save_lead":
                lead = {
                    "name": str(args.get("name") or "").strip() or "Unknown caller",
                    "phone": str(args.get("phone") or "").strip() or None,
                    "budget_cr": _num(args.get("budget_cr")),
                    "bhk": int(_num(args.get("bhk")) or 0) or None,
                    "locality": args.get("locality") or None,
                    "notes": args.get("notes") or None,
                }
                lead_id = await repo.insert_lead(pool, self.call_id, lead)
                self.caller_name, self.caller_phone = lead["name"], lead["phone"]
                self.lead_saved = True
                await repo.set_caller(pool, self.call_id, lead["name"], lead["phone"])
                await self._emit({"type": "lead", "id": lead_id, **lead})
                return {"saved": True}
            if name == "handoff_to_human":
                reason = str(args.get("reason") or "Caller asked for a human")
                hid = await repo.insert_handoff(pool, self.call_id, reason, self.caller_name, self.caller_phone)
                self.handed_off = True
                await self._emit({"type": "handoff", "id": hid, "reason": reason})
                return {"queued": True, "note": "A sales manager will call back."}
            if name == "log_knowledge_gap":
                question = str(args.get("question") or "").strip()
                gid = await repo.insert_gap(pool, self.call_id, question)
                await self._emit({"type": "gap", "id": gid, "question": question})
                return {"logged": True, "note": "Tell the caller the team will confirm."}
        except Exception as exc:  # a tool failure must not kill the call
            log.exception("Tool %s failed", name)
            return {"error": f"{name} failed: {exc}"}
        return {"error": f"Unknown tool {name}"}

    async def summarize(self, transcript: list[dict]) -> str | None:
        if not transcript:
            return None
        lines = "\n".join(f"{t['role']}: {t['text']}" for t in transcript[-30:])
        try:
            return await self.ctx.groq.complete([
                {"role": "system", "content": "Summarize this real-estate sales call in one sentence of at most 25 words: what the caller wanted and what happened."},
                {"role": "user", "content": lines},
            ])
        except Exception as exc:
            log.warning("Summary failed: %s", exc)
            return None

    def outcome(self, caller_turns: int) -> str:
        if self.handed_off:
            return "handoff"
        if self.lead_saved:
            return "lead"
        return "answered" if caller_turns else "no_speech"
