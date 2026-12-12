-- CloudFence AI database schema (SQLite). Version 1.0.0

-- External execution epochs: live OUTSIDE the agent's restorable state.
CREATE TABLE IF NOT EXISTS epochs (
    agent_id   TEXT PRIMARY KEY,
    epoch      INTEGER NOT NULL CHECK (epoch >= 1),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS epoch_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id   TEXT NOT NULL,
    epoch      INTEGER NOT NULL,
    reason     TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Single-use authorizations. The nonce is the primary key.
CREATE TABLE IF NOT EXISTS authorizations (
    nonce       TEXT PRIMARY KEY,
    agent_id    TEXT NOT NULL,
    digest      TEXT NOT NULL,
    epoch       INTEGER NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('ISSUED','CONSUMED','REVOKED')),
    signature   TEXT NOT NULL,
    issued_at   TEXT NOT NULL,
    consumed_at TEXT
);

-- Transaction ledger. UNIQUE(agent_id, digest) is the database-level duplicate guard.
CREATE TABLE IF NOT EXISTS transactions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id       TEXT NOT NULL,
    digest         TEXT NOT NULL,
    schema_name    TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    canonical_json TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('NEW','PENDING','CONFIRMED','FAILED','UNKNOWN')),
    epoch          INTEGER NOT NULL,
    first_request_id TEXT,
    tx_ref         TEXT NOT NULL,
    attempts       INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    UNIQUE (agent_id, digest)
);

-- Every decision CloudFence makes (accepted AND blocked) is logged here.
CREATE TABLE IF NOT EXISTS attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id    TEXT,
    request_id  TEXT,
    digest      TEXT,
    epoch       INTEGER,
    decision    TEXT NOT NULL,
    reason      TEXT,
    latency_ms  REAL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS receipts (
    receipt_id TEXT PRIMARY KEY,
    tx_id      INTEGER NOT NULL,
    digest     TEXT NOT NULL,
    tx_ref     TEXT NOT NULL,
    payload    TEXT NOT NULL,
    signature  TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- MOCK CLOUD PROVIDER storage (simulates the external service).
-- Deliberately has NO uniqueness constraint, so duplicates CAN happen without CloudFence.
CREATE TABLE IF NOT EXISTS mock_cloud_resources (
    resource_id TEXT PRIMARY KEY,
    tx_ref      TEXT,
    request_id  TEXT,
    params      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mock_txref ON mock_cloud_resources(tx_ref);
CREATE INDEX IF NOT EXISTS idx_tx_status ON transactions(status);
