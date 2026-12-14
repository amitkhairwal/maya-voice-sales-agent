"""Postgres connection pool (asyncpg) and schema setup."""
import json
import logging
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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


def _clean_url(url: str) -> str:
    """Hosted Postgres links (Neon, Render) can carry options asyncpg does not know, like
    channel_binding, and may start with postgres://. Keep sslmode, drop the rest."""
    parts = urlsplit(url.replace("postgres://", "postgresql://", 1))
    query = [(k, v) for k, v in parse_qsl(parts.query) if k != "channel_binding"]
    return urlunsplit(parts._replace(query=urlencode(query)))


async def create_pool(url: str) -> asyncpg.Pool:
    url = _clean_url(url)
    conn = await asyncpg.connect(url)
    try:
        await conn.execute(SCHEMA)
    finally:
        await conn.close()
    # Neon's "-pooler" hosts sit behind PgBouncer, which breaks asyncpg's prepared-statement cache.
    extra = {"statement_cache_size": 0} if "-pooler." in url else {}
    return await asyncpg.create_pool(url, min_size=1, max_size=10, init=_init_conn, **extra)
