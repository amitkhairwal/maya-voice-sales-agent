"""Small database helpers used by the agent and the call session."""
from typing import Any

import asyncpg


async def create_call(pool: asyncpg.Pool, channel: str) -> int:
    return await pool.fetchval("INSERT INTO calls (channel) VALUES ($1) RETURNING id", channel)


async def save_progress(pool: asyncpg.Pool, call_id: int, transcript: list[dict], turns: int) -> None:
    await pool.execute(
        "UPDATE calls SET transcript = $2, turns = $3 WHERE id = $1", call_id, transcript, turns
    )


async def finish_call(
    pool: asyncpg.Pool, call_id: int, *, transcript: list[dict], turns: int, outcome: str,
    summary: str | None, avg_latency_ms: int | None,
) -> None:
    await pool.execute(
        """UPDATE calls SET ended_at = now(), transcript = $2, turns = $3, outcome = $4,
                  summary = $5, avg_latency_ms = $6 WHERE id = $1""",
        call_id, transcript, turns, outcome, summary, avg_latency_ms,
    )


async def set_caller(pool: asyncpg.Pool, call_id: int, name: str | None, phone: str | None) -> None:
    await pool.execute(
        "UPDATE calls SET caller_name = COALESCE($2, caller_name), caller_phone = COALESCE($3, caller_phone) WHERE id = $1",
        call_id, name, phone,
    )


async def insert_search(pool, call_id: int, query: str, filters: dict, count: int, ms: int) -> None:
    await pool.execute(
        "INSERT INTO searches (call_id, query, filters, result_count, ms) VALUES ($1, $2, $3, $4, $5)",
        call_id, query, filters, count, ms,
    )


async def insert_lead(pool, call_id: int, data: dict[str, Any]) -> int:
    return await pool.fetchval(
        """INSERT INTO leads (call_id, name, phone, budget_cr, bhk, locality, notes)
           VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING id""",
        call_id, data["name"], data.get("phone"), data.get("budget_cr"), data.get("bhk"),
        data.get("locality"), data.get("notes"),
    )


async def insert_handoff(pool, call_id: int, reason: str, name: str | None, phone: str | None) -> int:
    return await pool.fetchval(
        "INSERT INTO handoffs (call_id, reason, caller_name, caller_phone) VALUES ($1, $2, $3, $4) RETURNING id",
        call_id, reason, name, phone,
    )


async def insert_gap(pool, call_id: int, question: str) -> int:
    return await pool.fetchval(
        "INSERT INTO knowledge_gaps (call_id, question) VALUES ($1, $2) RETURNING id", call_id, question
    )


async def load_projects(pool) -> list[asyncpg.Record]:
    return await pool.fetch(
        """SELECT p.name, p.kind, p.locality, p.city, p.amenities, p.possession,
                  min(f.bhk) AS min_bhk, max(f.bhk) AS max_bhk,
                  min(f.price_cr) AS min_price, max(f.price_cr) AS max_price,
                  count(*) FILTER (WHERE f.status = 'available') AS available
           FROM projects p LEFT JOIN flats f ON f.project_id = p.id
           GROUP BY p.id ORDER BY p.city, p.name"""
    )


async def load_faq(pool) -> list[asyncpg.Record]:
    return await pool.fetch(
        "SELECT question, answer FROM knowledge_gaps WHERE status = 'answered' AND answer IS NOT NULL ORDER BY resolved_at DESC LIMIT 30"
    )
