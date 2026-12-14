"""Groq chat-completions client (OpenAI-compatible) with streaming + tool calls.

stream() yields ("text", str) chunks as they arrive, then at most one
("tool_calls", list) item. If the main model is rate-limited or produces a
broken tool call before any text was sent, it retries once on the fallback model.
"""
import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

log = logging.getLogger(__name__)
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class LLMError(Exception):
    pass


class _Retryable(LLMError):
    pass


class GroqClient:
    def __init__(self, http: httpx.AsyncClient, api_key: str, model: str, fallback_model: str,
                 extra_models: list[str] | None = None):
        self.http = http
        self.api_key = api_key
        self.model = model
        self.fallback_model = fallback_model
        self.models = list(dict.fromkeys([model, fallback_model, *(extra_models or [])]))
        # Per-model token budget from Groq's x-ratelimit-* headers: {model: (remaining, refill_at)}.
        self.budget: dict[str, tuple[int, float]] = {}

    def _remaining(self, model: str) -> int:
        remaining, refill_at = self.budget.get(model, (10**9, 0.0))
        return 10**9 if time.monotonic() >= refill_at else remaining

    def _order(self, need: int) -> list[str]:
        """Primary model first, unless its per-minute token budget cannot cover this request.

        Groq's free tier gives each model ~8,000 tokens per minute. Choosing a model
        that still has budget avoids a 429 and the wait it causes, mid-call.
        """
        models = list(self.models)
        if self._remaining(models[0]) < need:
            models.sort(key=self._remaining, reverse=True)
        return models

    def _record_budget(self, model: str, headers: httpx.Headers) -> None:
        try:
            remaining = int(headers["x-ratelimit-remaining-tokens"])
            reset = headers.get("x-ratelimit-reset-tokens", "0s")
            secs = sum(float(n) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[u]
                       for n, u in re.findall(r"([\d.]+)(ms|s|m|h)", reset))
            self.budget[model] = (remaining, time.monotonic() + secs)
        except (KeyError, ValueError):
            pass

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise LLMError("GROQ_API_KEY is not set in .env")
        return {"Authorization": f"Bearer {self.api_key}"}

    async def stream(
        self, messages: list[dict], tools: list[dict] | None = None,
        temperature: float = 0.3, max_tokens: int = 220,
    ) -> AsyncIterator[tuple[str, Any]]:
        # Rough token estimate (~4 characters per token), as Groq counts prompt + max_tokens.
        need = len(json.dumps(messages)) // 4 + (len(json.dumps(tools)) // 4 if tools else 0) + max_tokens
        for attempt in range(2):
            last_error: Exception | None = None
            for model in self._order(need):
                yielded = False
                try:
                    async for event in self._stream_once(model, messages, tools, temperature, max_tokens):
                        yielded = True
                        yield event
                    return
                except _Retryable as exc:
                    if yielded:
                        raise LLMError(str(exc)) from exc
                    log.warning("Groq %s failed (%s); trying fallback", model, str(exc)[:160])
                    last_error = exc
            # Every model is rate-limited. If Groq says the wait is short, wait once and retry.
            wait = re.search(r"try again in ([\d.]+)s", str(last_error))
            if attempt == 0 and wait and float(wait.group(1)) <= 8:
                await asyncio.sleep(float(wait.group(1)) + 0.3)
                continue
            break
        raise LLMError(f"All Groq models failed: {last_error}")

    async def _stream_once(self, model, messages, tools, temperature, max_tokens):
        payload: dict[str, Any] = {
            "model": model, "messages": messages, "stream": True,
            "temperature": temperature, "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if "gpt-oss" in model:
            # Reasoning models think before answering; keep it short for a live call.
            payload["reasoning_effort"] = "low"
        elif "qwen" in model:
            payload["reasoning_effort"] = "none"  # no hidden thinking: faster, fewer tokens
        try:
            async with self.http.stream(
                "POST", GROQ_URL, json=payload, headers=self._headers(),
                timeout=httpx.Timeout(30.0, connect=10.0),
            ) as resp:
                self._record_budget(model, resp.headers)
                if resp.status_code != 200:
                    body = (await resp.aread()).decode(errors="replace")[:400]
                    # 404 = model retired/unavailable: try the fallback model too.
                    if resp.status_code in (404, 429, 500, 502, 503) or (
                        resp.status_code == 400 and "tool_use_failed" in body
                    ):
                        raise _Retryable(f"HTTP {resp.status_code}: {body}")
                    raise LLMError(f"Groq HTTP {resp.status_code}: {body}")

                calls: dict[int, dict] = {}
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    if chunk.get("error"):
                        raise _Retryable(str(chunk["error"]))
                    choices = chunk.get("choices") or [{}]
                    delta = choices[0].get("delta") or {}
                    if delta.get("content"):
                        yield ("text", delta["content"])
                    for tc in delta.get("tool_calls") or []:
                        slot = calls.setdefault(
                            tc.get("index", 0),
                            {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                        )
                        if tc.get("id"):
                            slot["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        slot["function"]["name"] += fn.get("name") or ""
                        slot["function"]["arguments"] += fn.get("arguments") or ""
                if calls:
                    yield ("tool_calls", [calls[i] for i in sorted(calls)])
        except httpx.TimeoutException as exc:
            raise _Retryable(f"timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"network error: {exc}") from exc

    async def complete(self, messages: list[dict], max_tokens: int = 120, model: str | None = None) -> str:
        """Non-streaming call, used for short jobs like the call summary."""
        resp = await self.http.post(
            GROQ_URL,
            json={"model": model or self.fallback_model, "messages": messages,
                  "max_tokens": max_tokens, "temperature": 0.2},
            headers=self._headers(), timeout=20,
        )
        if resp.status_code != 200:
            raise LLMError(f"Groq HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()["choices"][0]["message"]["content"].strip()
