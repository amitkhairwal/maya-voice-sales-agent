"""Text-only "Call testing": talk to the same agent by typing (no microphone, no Deepgram)."""
import uuid
from collections import OrderedDict

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import repo
from ..agent import Agent

router = APIRouter(prefix="/api/test")
_sessions: "OrderedDict[str, tuple[Agent, list[dict]]]" = OrderedDict()
MAX_SESSIONS = 50


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = None


@router.post("/chat")
async def chat(body: ChatIn, request: Request):
    ctx = request.app.state.ctx
    if not ctx.settings.groq_api_key:
        raise HTTPException(400, "GROQ_API_KEY is missing in .env. Add it and restart the backend.")

    events: list[dict] = []

    async def collect(event: dict) -> None:
        events.append(event)

    sid = body.session_id
    if not sid or sid not in _sessions:
        sid = uuid.uuid4().hex
        call_id = await repo.create_call(ctx.pool, "test")
        agent = Agent(ctx, call_id)
        await agent.start()
        transcript = [{"role": "maya", "text": agent.greeting}]
        _sessions[sid] = (agent, transcript)
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    agent, transcript = _sessions[sid]
    agent.on_event = collect

    reply = "".join([chunk async for chunk in agent.respond(body.message)]).strip()
    transcript += [{"role": "caller", "text": body.message}, {"role": "maya", "text": reply}]
    turns = sum(1 for t in transcript if t["role"] == "caller")
    await repo.finish_call(ctx.pool, agent.call_id, transcript=transcript, turns=turns,
                           outcome=agent.outcome(turns), summary=None, avg_latency_ms=None)
    return {"session_id": sid, "call_id": agent.call_id, "reply": reply,
            "greeting": agent.greeting, "events": events}
