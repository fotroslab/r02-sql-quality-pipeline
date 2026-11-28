-- R02 SQL batch quality pipeline: local SQLite schema.
-- One batch commits in a single transaction or rolls back completely.
-- The Excel reconciliation workbook is a read-only report over these tables.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS batches (
    batch_id          TEXT PRIMARY KEY,
    source_file       TEXT NOT NULL,
    file_hash         TEXT NOT NULL,          -- SHA-256 of the source file bytes (fingerprint only)
    data_origin       TEXT NOT NULL,          -- REAL | SYNTHETIC_FIXTURE
    currency          TEXT NOT NULL DEFAULT 'GBP',
    status            TEXT NOT NULL,          -- COMMITTED | EMPTY | FAILED_SCHEMA | UNREADABLE_FILE | ROLLED_BACK
    received_at       TEXT NOT NULL,
    source_rows       INTEGER NOT NULL DEFAULT 0,
    accepted_new      INTEGER NOT NULL DEFAULT 0,
    corrected         INTEGER NOT NULL DEFAULT 0,
    duplicate_skipped INTEGER NOT NULL DEFAULT 0,
    rejected          INTEGER NOT NULL DEFAULT 0,
    conflicted        INTEGER NOT NULL DEFAULT 0,
    note              TEXT
);

CREATE TABLE IF NOT EXISTS accepted_records (
    logical_key     TEXT PRIMARY KEY,         -- business_key|stock_code|event_date|customer_id
    business_key    TEXT NOT NULL,            -- InvoiceNo (source business identifier)
    stock_code      TEXT NOT NULL,
    event_date      TEXT NOT NULL,            -- ISO 'YYYY-MM-DD HH:MM:SS'
    customer_id     TEXT,                     -- NULL for guest checkouts (flagged, not rejected)
    quantity        INTEGER NOT NULL,
    unit_price      REAL NOT NULL,
    signed_amount   REAL NOT NULL,            -- quantity * unit_price (returns are negative)
    currency        TEXT NOT NULL,
    description     TEXT,
    country         TEXT,
    revision        INTEGER NOT NULL DEFAULT 1,
    batch_id        TEXT NOT NULL REFERENCES batches (batch_id),
    source_row_id   INTEGER NOT NULL,
    quality_flags   TEXT,                     -- ';'-joined flags, e.g. CUSTOMER_MISSING;ZERO_PRICE
    created_at      TEXT NOT NULL
);
-- accepted_records holds the current version per logical key; the full
-- audit trail (NEW / SUPERSEDED / CORRECTION) lives in record_history.

CREATE TABLE IF NOT EXISTS record_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    logical_key   TEXT NOT NULL,
    batch_id      TEXT NOT NULL,
    source_row_id INTEGER NOT NULL,
    revision      INTEGER NOT NULL,
    quantity      INTEGER,
    unit_price    REAL,
    signed_amount REAL,
    change_type   TEXT NOT NULL,              -- NEW | CORRECTION | SUPERSEDED
    recorded_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rejected_records (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id      TEXT NOT NULL REFERENCES batches (batch_id),
    source_row_id INTEGER NOT NULL,
    business_key  TEXT,
    stock_code    TEXT,
    event_date    TEXT,
    reason_codes  TEXT NOT NULL,              -- ';'-joined; a multi-error row is counted once
    raw_row       TEXT,                       -- JSON of the raw source values
    recorded_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conflicted_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id         TEXT NOT NULL REFERENCES batches (batch_id),
    source_row_id    INTEGER NOT NULL,
    logical_key      TEXT NOT NULL,
    business_key     TEXT,
    stock_code       TEXT,
    incoming_payload TEXT,                    -- JSON
    stored_payload   TEXT,                    -- JSON
    reason           TEXT NOT NULL,           -- PAYLOAD_MISMATCH
    status           TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
    recorded_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lineage (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id      TEXT NOT NULL REFERENCES batches (batch_id),
    source_row_id INTEGER NOT NULL,
    logical_key   TEXT,
    disposition   TEXT NOT NULL,              -- ACCEPTED_NEW | CORRECTED | DUPLICATE_SKIPPED | REJECTED | CONFLICTED
    recorded_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quality_flags (
    batch_id  TEXT NOT NULL REFERENCES batches (batch_id),
    flag      TEXT NOT NULL,                  -- CUSTOMER_MISSING | ZERO_PRICE
    row_count INTEGER NOT NULL,
    PRIMARY KEY (batch_id, flag)
);

CREATE TABLE IF NOT EXISTS control_totals (
    batch_id                TEXT NOT NULL REFERENCES batches (batch_id),
    currency                TEXT NOT NULL,    -- allowed currency, or UNKNOWN for unlisted currencies
    source_parseable_total  REAL NOT NULL,    -- sum of parseable signed amounts in the source file
    accepted_total          REAL NOT NULL,
    corrected_total         REAL NOT NULL,
    duplicate_total         REAL NOT NULL,
    conflicted_total        REAL NOT NULL,
    rejected_total          REAL NOT NULL,
    reconciles              INTEGER NOT NULL, -- 1 when the disposition partition sums to the source total
    PRIMARY KEY (batch_id, currency)
);

CREATE INDEX IF NOT EXISTS idx_accepted_key ON accepted_records (logical_key);
CREATE INDEX IF NOT EXISTS idx_lineage_batch ON lineage (batch_id);
CREATE INDEX IF NOT EXISTS idx_rejected_batch ON rejected_records (batch_id);
CREATE INDEX IF NOT EXISTS idx_conflicted_batch ON conflicted_records (batch_id);
CREATE INDEX IF NOT EXISTS idx_history_key ON record_history (logical_key);

CREATE VIEW IF NOT EXISTS v_batch_summary AS
SELECT
    b.batch_id,
    b.source_file,
    b.data_origin,
    b.status,
    b.source_rows,
    b.accepted_new,
    b.corrected,
    b.duplicate_skipped,
    b.rejected,
    b.conflicted,
    (b.accepted_new + b.corrected + b.duplicate_skipped + b.rejected + b.conflicted) AS disposition_rows,
    CASE
        WHEN b.status = 'COMMITTED'
         AND b.source_rows = (b.accepted_new + b.corrected + b.duplicate_skipped + b.rejected + b.conflicted)
        THEN 1 ELSE 0
    END AS counts_match
FROM batches b;

CREATE VIEW IF NOT EXISTS v_reconciliation AS
SELECT
    batch_id,
    currency,
    source_parseable_total,
    accepted_total,
    corrected_total,
    duplicate_total,
    conflicted_total,
    rejected_total,
    (accepted_total + corrected_total + duplicate_total + conflicted_total + rejected_total) AS partition_total,
    reconciles
FROM control_totals;

CREATE VIEW IF NOT EXISTS v_disposition_totals AS
SELECT disposition, COUNT(*) AS rows
FROM lineage
GROUP BY disposition;

CREATE VIEW IF NOT EXISTS v_quality_flag_totals AS
SELECT flag, SUM(row_count) AS rows
FROM quality_flags
GROUP BY flag
ORDER BY rows DESC;
