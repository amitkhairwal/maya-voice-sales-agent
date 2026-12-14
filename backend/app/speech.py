"""Deepgram helpers: the live speech-to-text URL and text-to-speech (Aura)."""
import re
from urllib.parse import urlencode

import httpx

from .config import Settings

# Words Deepgram should expect: place and project names it would otherwise mishear
# (without these, "Gurgaon" came back as "Goodground").
KEYTERMS = ["BHK", "Gurgaon", "Gurugram", "Delhi", "Dwarka", "Dwarka Expressway", "Sohna Road",
            "Golf Course Road", "Golf Course Extension Road", "New Gurgaon", "Vasant Kunj", "Saket",
            "Rohini", "Greater Kailash", "Nestora", "Skyline", "Aravali", "Meridian", "Greenwood",
            "Horizon", "crore", "lakh", "builder floor"]


class TTSError(Exception):
    pass


def stt_url(s: Settings) -> str:
    params = [
        ("model", s.deepgram_stt_model),
        ("language", s.deepgram_language),
        ("smart_format", "true"),
        ("interim_results", "true"),   # words appear while the caller talks
        ("endpointing", "300"),        # 300 ms of silence ends a phrase
        ("utterance_end_ms", "1000"),  # backup end-of-turn signal for noisy rooms
        ("vad_events", "true"),
    ]
    params += [("keyterm", k) for k in KEYTERMS]
    # The browser sends webm/opus; Deepgram reads the container header, so no encoding param.
    return "wss://api.deepgram.com/v1/listen?" + urlencode(params)


def clean_for_speech(text: str) -> str:
    """Make LLM text sound right when spoken: no markdown, rupee signs or 'Cr'."""
    text = re.sub(r"[*_#`>|]", "", text)
    text = text.replace("₹", "").replace("Rs.", "").replace("Rs ", "")
    text = re.sub(r"(\d)\s*Cr\b\.?", r"\1 crore", text)
    text = re.sub(r"(\d)\s*L\b", r"\1 lakh", text)
    text = re.sub(r"\bsq\.?\s*ft\b\.?", "square feet", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


async def synthesize(http: httpx.AsyncClient, s: Settings, text: str) -> bytes:
    resp = await http.post(
        "https://api.deepgram.com/v1/speak",
        params={"model": s.deepgram_tts_model, "encoding": "mp3"},
        headers={"Authorization": f"Token {s.deepgram_api_key}"},
        json={"text": clean_for_speech(text)},
        timeout=20,
    )
    if resp.status_code != 200:
        raise TTSError(f"Deepgram TTS HTTP {resp.status_code}: {resp.text[:200]}")
    return resp.content


class SentenceBuffer:
    """Collect streamed LLM tokens and release whole sentences for TTS.

    Speaking sentence by sentence means Maya starts talking after the first
    sentence is ready, instead of waiting for the full reply.
    """

    _boundary = re.compile(r"(?<=[.!?])\s+|\n+")
    _clause = re.compile(r"(?<=[,;:])\s+")

    def __init__(self) -> None:
        self.buf = ""
        self.first = True

    def push(self, chunk: str) -> list[str]:
        self.buf += chunk
        if self.first and len(self.buf) > 45:
            # Speak the first clause early ("Yes, we have two options,") so audio starts sooner.
            head = self._clause.split(self.buf, maxsplit=1)
            if len(head) == 2 and len(head[0]) >= 12:
                self.first = False
                self.buf = head[1]
                return [head[0].strip(), *self.push("")]
        parts = self._boundary.split(self.buf)
        self.buf = parts.pop()  # last part may be unfinished
        out = [p.strip() for p in parts if p.strip()]
        if out:
            self.first = False
        return out

    def flush(self) -> str | None:
        tail, self.buf = self.buf.strip(), ""
        return tail or None
