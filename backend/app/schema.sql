-- Runs on every backend start; every statement is idempotent.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS projects (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    kind        TEXT NOT NULL,              -- apartment | builder floor
    city        TEXT NOT NULL,              -- Gurgaon | Delhi
    locality    TEXT NOT NULL,
    amenities   TEXT[] NOT NULL DEFAULT '{}',
    possession  TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS flats (
    id          SERIAL PRIMARY KEY,
    project_id  INT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tower       TEXT NOT NULL,
    flat_no     TEXT NOT NULL,
    bhk         INT NOT NULL,
    floor       INT NOT NULL,
    facing      TEXT NOT NULL,
    sqft        INT NOT NULL,
    price_cr    NUMERIC(6, 2) NOT NULL,
    parking     INT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'available',   -- available | booked
    description TEXT NOT NULL,                       -- the text that gets embedded
    embedding   vector(384),
    UNIQUE (project_id, tower, flat_no)
);

-- Structured filters first, then vector similarity orders what is left.
CREATE INDEX IF NOT EXISTS flats_filter_idx ON flats (status, bhk, price_cr);
-- HNSW index for similarity search at scale (search.py enables iterative scans
-- so filtered queries still return enough rows).
CREATE INDEX IF NOT EXISTS flats_embedding_idx ON flats USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS calls (
    id             SERIAL PRIMARY KEY,
    channel        TEXT NOT NULL DEFAULT 'browser',    -- browser | test
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at       TIMESTAMPTZ,
    caller_name    TEXT,
    caller_phone   TEXT,
    outcome        TEXT NOT NULL DEFAULT 'in_progress', -- in_progress | answered | lead | handoff | no_speech
    summary        TEXT,
    transcript     JSONB NOT NULL DEFAULT '[]',
    turns          INT NOT NULL DEFAULT 0,
    avg_latency_ms INT
);

CREATE TABLE IF NOT EXISTS leads (
    id         SERIAL PRIMARY KEY,
    call_id    INT REFERENCES calls(id) ON DELETE SET NULL,
    name       TEXT NOT NULL,
    phone      TEXT,
    budget_cr  NUMERIC(6, 2),
    bhk        INT,
    locality   TEXT,
    notes      TEXT,
    status     TEXT NOT NULL DEFAULT 'new',   -- new | follow_up | site_visit | closed | lost
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS handoffs (
    id           SERIAL PRIMARY KEY,
    call_id      INT REFERENCES calls(id) ON DELETE SET NULL,
    reason       TEXT NOT NULL,
    caller_name  TEXT,
    caller_phone TEXT,
    status       TEXT NOT NULL DEFAULT 'open',   -- open | resolved
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS knowledge_gaps (
    id          SERIAL PRIMARY KEY,
    call_id     INT REFERENCES calls(id) ON DELETE SET NULL,
    question    TEXT NOT NULL,
    answer      TEXT,                          -- filled by the team; then fed to Maya
    status      TEXT NOT NULL DEFAULT 'open',  -- open | answered
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS searches (
    id           SERIAL PRIMARY KEY,
    call_id      INT REFERENCES calls(id) ON DELETE SET NULL,
    query        TEXT NOT NULL,
    filters      JSONB NOT NULL DEFAULT '{}',
    result_count INT NOT NULL,
    ms           INT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
