"""Postgres connection pool (asyncpg) and schema setup."""
import json
import logging
from pathlib import Path

import asyncpg

log = logging.getLogger(__name__)
SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


async def _init_conn(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
    try:
        # pgvector >= 0.8: keep scanning the HNSW index until enough rows pass the
        # WHERE filters, so filtered vector search does not silently drop matches.
        await conn.execute("SET hnsw.iterative_scan = strict_order")
    except asyncpg.PostgresError:
        pass


async def create_pool(url: str) -> asyncpg.Pool:
    conn = await asyncpg.connect(url)
    try:
        await conn.execute(SCHEMA)
    finally:
        await conn.close()
    return await asyncpg.create_pool(url, min_size=1, max_size=10, init=_init_conn)
