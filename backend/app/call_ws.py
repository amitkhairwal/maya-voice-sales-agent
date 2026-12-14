"""Live voice call over one WebSocket.

Browser -> server: binary webm/opus mic chunks; JSON {"type": "stop"}.
Server -> browser: JSON events (transcript, agent_text, search, lead, handoff,
gap, interrupt, agent_done, error, call_started, call_ended) and binary mp3 audio.

Pipeline:  mic -> Deepgram STT (streaming) -> end of turn -> Groq agent (streams
text, calls tools) -> sentence buffer -> Deepgram Aura TTS -> mp3 to browser.
"""
import asyncio
import contextlib
import json
import logging
import time

from fastapi import APIRouter, WebSocket
from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import InvalidStatus

from . import repo
from .agent import Agent, AppContext
from .speech import SentenceBuffer, TTSError, stt_url, synthesize

log = logging.getLogger(__name__)
router = APIRouter()
TURN_END = object()
# Said while the inventory search runs, so the caller never hears dead air.
# Synthesized once per server, then played instantly from memory.
FILLERS = ["Let me check that for you.", "One moment, let me look.", "Sure, checking now."]
_filler_audio: dict[str, bytes] = {}


class CallSession:
    def __init__(self, ws: WebSocket, ctx: AppContext, channel: str):
        self.ws = ws
        self.ctx = ctx
        self.channel = channel
        self.call_id = 0
        self.agent: Agent | None = None
        self.dg = None
        self.closed = False
        self.final_parts: list[str] = []
        self.transcript: list[dict] = []
        self.caller_turns = 0
        self.reply_task: asyncio.Task | None = None
        self.tts_q: asyncio.Queue = asyncio.Queue()
        self.generation = 0          # bumped on barge-in so stale audio is dropped
        self.turn_t0: float | None = None
        self.latencies: list[int] = []
        self.tts_warned = False
        self.turn_spoke = False      # has Maya said anything in the current turn?
        self.filler_i = 0

    # ---------- sending ----------
    async def send(self, msg: dict) -> None:
        if self.closed:
            return
        try:
            await self.ws.send_json(msg)
        except Exception:
            self.closed = True

    async def say(self, text: str, audio: bytes | None = None) -> None:
        """Show a sentence in the transcript and queue it for speech."""
        self.turn_spoke = True
        if self.transcript and self.transcript[-1]["role"] == "maya" and not self.transcript[-1].get("done"):
            self.transcript[-1]["text"] += " " + text
        else:
            self.transcript.append({"role": "maya", "text": text, "t": time.time()})
        await self.send({"type": "agent_text", "text": text})
        await self.tts_q.put((self.generation, text, audio))

    async def on_agent_event(self, event: dict) -> None:
        if event["type"] == "searching":
            if not self.turn_spoke:
                text = FILLERS[self.filler_i % len(FILLERS)]
                self.filler_i += 1
                await self.say(text, _filler_audio.get(text))
            return
        await self.send(event)

    async def warm_fillers(self) -> None:
        for text in FILLERS:
            if text not in _filler_audio:
                with contextlib.suppress(Exception):
                    _filler_audio[text] = await synthesize(self.ctx.http, self.ctx.settings, text)

    # ---------- main ----------
    async def run(self) -> None:
        s = self.ctx.settings
        self.call_id = await repo.create_call(self.ctx.pool, self.channel)
        self.agent = Agent(self.ctx, self.call_id, on_event=self.on_agent_event)
        asyncio.create_task(self.warm_fillers())
        await self.agent.start()
        tasks: list[asyncio.Task] = []
        try:
            async with ws_connect(
                stt_url(s), additional_headers={"Authorization": f"Token {s.deepgram_api_key}"},
                max_size=None, open_timeout=10,
            ) as dg:
                self.dg = dg
                await self.send({"type": "call_started", "call_id": self.call_id})
                await self.say(self.agent.greeting)
                await self.tts_q.put((self.generation, TURN_END, None))
                self.transcript[-1]["done"] = True
                tasks = [asyncio.create_task(self.pump_browser()),
                         asyncio.create_task(self.pump_deepgram()),
                         asyncio.create_task(self.tts_worker())]
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for t in done:
                    if t.exception():
                        raise t.exception()
        except InvalidStatus as exc:
            log.error("Deepgram refused the connection: %s", exc)
            await self.send({"type": "error", "message": "Deepgram refused the connection. Check DEEPGRAM_API_KEY in .env."})
        except Exception as exc:
            log.exception("Call %s failed", self.call_id)
            await self.send({"type": "error", "message": f"Call error: {exc}"})
        finally:
            for t in [*tasks, self.reply_task]:
                if t and not t.done():
                    t.cancel()
            await self.finish()

    async def finish(self) -> None:
        assert self.agent
        summary = await self.agent.summarize(self.transcript) if self.caller_turns else None
        avg = round(sum(self.latencies) / len(self.latencies)) if self.latencies else None
        await repo.finish_call(
            self.ctx.pool, self.call_id, transcript=self.transcript, turns=self.caller_turns,
            outcome=self.agent.outcome(self.caller_turns), summary=summary, avg_latency_ms=avg,
        )
        await self.send({"type": "call_ended", "call_id": self.call_id, "avg_latency_ms": avg})
        with contextlib.suppress(Exception):
            await self.ws.close()
        self.closed = True

    # ---------- browser -> Deepgram ----------
    async def pump_browser(self) -> None:
        while True:
            msg = await self.ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes"):
                await self.dg.send(msg["bytes"])
            elif msg.get("text"):
                data = json.loads(msg["text"])
                if data.get("type") == "stop":
                    with contextlib.suppress(Exception):
                        await self.dg.send(json.dumps({"type": "CloseStream"}))
                    return

    # ---------- Deepgram -> turns ----------
    async def pump_deepgram(self) -> None:
        async for raw in self.dg:
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "Results":
                alts = msg.get("channel", {}).get("alternatives") or [{}]
                text = (alts[0].get("transcript") or "").strip()
                if msg.get("is_final"):
                    if text:
                        self.final_parts.append(text)
                    if msg.get("speech_final"):
                        await self.end_of_turn()
                    elif text:
                        await self.send({"type": "transcript", "text": " ".join(self.final_parts), "final": False})
                elif text:
                    live = " ".join([*self.final_parts, text])
                    await self.send({"type": "transcript", "text": live, "final": False})
                    if len(live.split()) >= 2 and self.is_speaking():
                        await self.interrupt()
            elif kind == "UtteranceEnd":
                await self.end_of_turn()

    def is_speaking(self) -> bool:
        return bool((self.reply_task and not self.reply_task.done()) or not self.tts_q.empty())

    async def interrupt(self) -> None:
        """Caller talked over Maya: stop her reply and her audio."""
        self.generation += 1
        if self.reply_task and not self.reply_task.done():
            self.reply_task.cancel()
        while not self.tts_q.empty():
            self.tts_q.get_nowait()
        if self.transcript and self.transcript[-1]["role"] == "maya":
            self.transcript[-1]["done"] = True
        await self.send({"type": "interrupt"})

    async def end_of_turn(self) -> None:
        text = " ".join(self.final_parts).strip()
        self.final_parts = []
        if not text:
            return
        if self.is_speaking():
            await self.interrupt()
        self.caller_turns += 1
        self.transcript.append({"role": "caller", "text": text, "t": time.time()})
        await self.send({"type": "transcript", "text": text, "final": True})
        self.turn_t0 = time.perf_counter()
        self.turn_spoke = False
        self.reply_task = asyncio.create_task(self.handle_turn(text))

    async def handle_turn(self, text: str) -> None:
        assert self.agent
        buf = SentenceBuffer()
        try:
            async for chunk in self.agent.respond(text):
                for sentence in buf.push(chunk):
                    await self.say(sentence)
            tail = buf.flush()
            if tail:
                await self.say(tail)
        finally:
            if self.transcript and self.transcript[-1]["role"] == "maya":
                self.transcript[-1]["done"] = True
            await self.tts_q.put((self.generation, TURN_END, None))
            with contextlib.suppress(Exception):
                await repo.save_progress(self.ctx.pool, self.call_id, self.transcript, self.caller_turns)

    # ---------- TTS ----------
    async def tts_worker(self) -> None:
        while True:
            gen, item, audio = await self.tts_q.get()
            if gen != self.generation:
                continue
            if item is TURN_END:
                await self.send({"type": "agent_done"})
                continue
            try:
                if audio is None:
                    audio = await synthesize(self.ctx.http, self.ctx.settings, item)
            except TTSError as exc:
                log.error("%s", exc)
                if not self.tts_warned:
                    self.tts_warned = True
                    await self.send({"type": "error", "message": "Text-to-speech failed; showing text only. " + str(exc)})
                continue
            if gen != self.generation or self.closed:
                continue
            if self.turn_t0 is not None:
                self.latencies.append(round((time.perf_counter() - self.turn_t0) * 1000))
                log.info("call %s turn %s: first audio after %d ms", self.call_id, self.caller_turns, self.latencies[-1])
                await self.send({"type": "latency", "ms": self.latencies[-1]})
                self.turn_t0 = None
            try:
                await self.ws.send_bytes(audio)
            except Exception:
                self.closed = True
                return


@router.websocket("/ws/call")
async def call_ws(ws: WebSocket) -> None:
    await ws.accept()
    ctx: AppContext = ws.app.state.ctx
    s = ctx.settings
    missing = [k for k, v in (("DEEPGRAM_API_KEY", s.deepgram_api_key), ("GROQ_API_KEY", s.groq_api_key)) if not v]
    if missing:
        await ws.send_json({"type": "error", "message": f"Missing {', '.join(missing)} in .env. Add it and restart the backend."})
        await ws.close()
        return
    channel = ws.query_params.get("channel", "browser")
    await CallSession(ws, ctx, channel if channel in {"browser", "customer"} else "browser").run()
