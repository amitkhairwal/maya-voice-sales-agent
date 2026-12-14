"""REST endpoints for the sales dashboard."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api")


def _pool(request: Request):
    return request.app.state.ctx.pool


def _rows(records) -> list[dict]:
    out = []
    for r in records:
        d = dict(r)
        for k, v in d.items():
            if hasattr(v, "isoformat"):
                d[k] = v.isoformat()
            elif v.__class__.__name__ == "Decimal":
                d[k] = float(v)
        out.append(d)
    return out


@router.get("/summary")
async def summary(request: Request):
    """Sidebar badges and the Maya status card."""
    pool = _pool(request)
    row = await pool.fetchrow(
        """SELECT
             (SELECT count(*) FROM handoffs WHERE status = 'open') AS human_queue,
             (SELECT count(*) FROM knowledge_gaps WHERE status = 'open') AS knowledge_gaps,
             (SELECT count(*) FROM calls WHERE channel <> 'test' AND started_at::date = current_date) AS calls_today,
             (SELECT count(*) FROM leads WHERE status IN ('new', 'follow_up')) AS in_follow_up"""
    )
    return dict(row)


@router.get("/overview")
async def overview(request: Request):
    pool = _pool(request)
    kpis = await pool.fetchrow(
        """SELECT
             (SELECT count(*) FROM calls WHERE channel <> 'test' AND started_at > now() - interval '7 days') AS calls_7d,
             (SELECT count(*) FROM calls WHERE channel <> 'test' AND started_at::date = current_date) AS calls_today,
             (SELECT round(avg(avg_latency_ms)) FROM calls WHERE avg_latency_ms IS NOT NULL) AS avg_latency_ms,
             (SELECT count(*) FROM leads WHERE created_at > now() - interval '7 days') AS leads_7d,
             (SELECT count(*) FROM handoffs WHERE status = 'open') AS open_handoffs,
             (SELECT count(*) FROM knowledge_gaps WHERE status = 'open') AS open_gaps,
             (SELECT count(*) FROM flats WHERE status = 'available') AS available_flats,
             (SELECT count(*) FROM calls WHERE channel <> 'test' AND outcome IN ('answered', 'lead')) AS resolved_calls,
             (SELECT count(*) FROM calls WHERE channel <> 'test' AND outcome <> 'in_progress') AS finished_calls"""
    )
    recent = await pool.fetch(
        """SELECT id, started_at, caller_name, outcome, summary, turns, avg_latency_ms
           FROM calls WHERE channel <> 'test' ORDER BY started_at DESC LIMIT 6"""
    )
    queue = await pool.fetch(
        "SELECT id, reason, caller_name, created_at FROM handoffs WHERE status = 'open' ORDER BY created_at DESC LIMIT 4"
    )
    gaps = await pool.fetch(
        "SELECT id, question, created_at FROM knowledge_gaps WHERE status = 'open' ORDER BY created_at DESC LIMIT 4"
    )
    k = _rows([kpis])[0]
    k["resolution_rate"] = round(100 * k["resolved_calls"] / k["finished_calls"]) if k["finished_calls"] else None
    return {"kpis": k, "recent_calls": _rows(recent), "queue": _rows(queue), "gaps": _rows(gaps)}


# ---------- calls ----------
@router.get("/calls")
async def list_calls(request: Request, include_tests: bool = False):
    rows = await _pool(request).fetch(
        f"""SELECT id, channel, started_at, ended_at, caller_name, caller_phone, outcome, summary, turns,
                   avg_latency_ms, EXTRACT(EPOCH FROM (ended_at - started_at))::int AS duration_s
            FROM calls {'' if include_tests else "WHERE channel <> 'test'"}
            ORDER BY started_at DESC LIMIT 200"""
    )
    return _rows(rows)


@router.get("/calls/{call_id}")
async def get_call(call_id: int, request: Request):
    pool = _pool(request)
    call = await pool.fetchrow(
        "SELECT *, EXTRACT(EPOCH FROM (ended_at - started_at))::int AS duration_s FROM calls WHERE id = $1", call_id
    )
    if not call:
        raise HTTPException(404, "Call not found")
    searches = await pool.fetch(
        "SELECT query, filters, result_count, ms, created_at FROM searches WHERE call_id = $1 ORDER BY id", call_id
    )
    return {**_rows([call])[0], "searches": _rows(searches)}


# ---------- leads ----------
@router.get("/leads")
async def list_leads(request: Request):
    return _rows(await _pool(request).fetch("SELECT * FROM leads ORDER BY created_at DESC LIMIT 300"))


class LeadUpdate(BaseModel):
    status: Literal["new", "follow_up", "site_visit", "closed", "lost"]


@router.patch("/leads/{lead_id}")
async def update_lead(lead_id: int, body: LeadUpdate, request: Request):
    row = await _pool(request).fetchrow(
        "UPDATE leads SET status = $2 WHERE id = $1 RETURNING *", lead_id, body.status
    )
    if not row:
        raise HTTPException(404, "Lead not found")
    return _rows([row])[0]


# ---------- human queue ----------
@router.get("/handoffs")
async def list_handoffs(request: Request, status: str = "open"):
    rows = await _pool(request).fetch(
        """SELECT h.*, c.summary AS call_summary FROM handoffs h LEFT JOIN calls c ON c.id = h.call_id
           WHERE ($1 = 'all' OR h.status = $1) ORDER BY h.created_at DESC LIMIT 200""",
        status,
    )
    return _rows(rows)


@router.post("/handoffs/{handoff_id}/resolve")
async def resolve_handoff(handoff_id: int, request: Request):
    row = await _pool(request).fetchrow(
        "UPDATE handoffs SET status = 'resolved', resolved_at = now() WHERE id = $1 RETURNING *", handoff_id
    )
    if not row:
        raise HTTPException(404, "Not found")
    return _rows([row])[0]


# ---------- knowledge gaps ----------
@router.get("/gaps")
async def list_gaps(request: Request, status: str = "open"):
    rows = await _pool(request).fetch(
        "SELECT * FROM knowledge_gaps WHERE ($1 = 'all' OR status = $1) ORDER BY created_at DESC LIMIT 200", status
    )
    return _rows(rows)


class GapAnswer(BaseModel):
    answer: str = Field(min_length=2, max_length=1000)


@router.post("/gaps/{gap_id}/answer")
async def answer_gap(gap_id: int, body: GapAnswer, request: Request):
    """The team's answer goes into Maya's prompt for every new call."""
    row = await _pool(request).fetchrow(
        """UPDATE knowledge_gaps SET answer = $2, status = 'answered', resolved_at = now()
           WHERE id = $1 RETURNING *""",
        gap_id, body.answer.strip(),
    )
    if not row:
        raise HTTPException(404, "Not found")
    return _rows([row])[0]


# ---------- reports ----------
@router.get("/reports")
async def reports(request: Request):
    pool = _pool(request)
    per_day = await pool.fetch(
        """SELECT to_char(d, 'DD Mon') AS day,
                  count(c.id) AS calls,
                  count(c.id) FILTER (WHERE c.outcome = 'lead') AS leads,
                  round(avg(c.avg_latency_ms)) AS latency_ms
           FROM generate_series(current_date - 13, current_date, interval '1 day') d
           LEFT JOIN calls c ON c.started_at::date = d::date AND c.channel <> 'test'
           GROUP BY d ORDER BY d"""
    )
    outcomes = await pool.fetch(
        "SELECT outcome, count(*) AS n FROM calls WHERE channel <> 'test' AND outcome <> 'in_progress' GROUP BY outcome ORDER BY n DESC"
    )
    localities = await pool.fetch(
        """SELECT initcap(COALESCE(filters->>'locality', filters->>'city')) AS place, count(*) AS n
           FROM searches WHERE COALESCE(filters->>'locality', filters->>'city') IS NOT NULL
           GROUP BY 1 ORDER BY n DESC LIMIT 8"""
    )
    bhk = await pool.fetch(
        """SELECT (filters->>'bhk') || ' BHK' AS bhk, count(*) AS n FROM searches
           WHERE filters ? 'bhk' GROUP BY 1 ORDER BY 1"""
    )
    search_stats = await pool.fetchrow(
        "SELECT count(*) AS searches, round(avg(ms)) AS avg_ms, count(*) FILTER (WHERE result_count = 0) AS zero_results FROM searches"
    )
    return {
        "per_day": _rows(per_day), "outcomes": _rows(outcomes), "localities": _rows(localities),
        "bhk": _rows(bhk), "search": _rows([search_stats])[0],
    }


# ---------- inventory + settings ----------
@router.get("/inventory/stats")
async def inventory_stats(request: Request):
    rows = await _pool(request).fetch(
        """SELECT p.name, p.city, p.locality, count(*) FILTER (WHERE f.status = 'available') AS available,
                  count(*) AS total FROM projects p JOIN flats f ON f.project_id = p.id
           GROUP BY p.id ORDER BY p.city, p.name"""
    )
    return _rows(rows)


@router.get("/settings")
async def get_settings(request: Request):
    s = request.app.state.ctx.settings
    return {
        "agent_name": s.agent_name, "company_name": s.company_name,
        "groq_model": s.groq_model, "groq_fallback_model": s.groq_fallback_model,
        "stt_model": s.deepgram_stt_model, "stt_language": s.deepgram_language,
        "tts_model": s.deepgram_tts_model, "embedding_model": s.embedding_model,
        "deepgram_key_set": bool(s.deepgram_api_key), "groq_key_set": bool(s.groq_api_key),
    }
