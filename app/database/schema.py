"""
Database schema definition and migration support.
"""

SCHEMA_SQL = """
-- ── Users ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'operator',
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL,
    last_login    TEXT
);

-- ── Soldiers (master record) ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS soldiers (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    system_id        TEXT    UNIQUE NOT NULL,
    army_no          TEXT    NOT NULL,
    rank             TEXT    NOT NULL,
    name             TEXT    NOT NULL,
    fmn              TEXT,
    unit             TEXT,
    identity_card_no TEXT,
    mobile_no        TEXT,
    qr_code_path     TEXT,
    check_note       TEXT,
    created_at       TEXT    NOT NULL,
    updated_at       TEXT    NOT NULL,
    created_by       INTEGER,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- ── Visits ───────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS visits (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    soldier_id        INTEGER NOT NULL,
    reporting_date    TEXT    NOT NULL,
    reporting_time    TEXT    NOT NULL,
    despatch_date     TEXT,
    despatch_time     TEXT,
    stay_duration     TEXT,
    mode_of_dispatch  TEXT,
    bed_no            TEXT,
    remark            TEXT,
    expected_date     TEXT,
    direction         TEXT,
    move_type         TEXT,
    came_by           TEXT,
    entered_arrival   TEXT,
    entered_departure TEXT,
    created_at        TEXT    NOT NULL,
    created_by        INTEGER,
    FOREIGN KEY (soldier_id) REFERENCES soldiers(id),
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- ── Bookings: visits that are coming. Not a visit until they arrive ─────────
CREATE TABLE IF NOT EXISTS bookings (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    soldier_id        INTEGER NOT NULL,
    reporting_date    TEXT    NOT NULL,
    expected_date     TEXT,
    direction         TEXT,
    came_by           TEXT,
    move_type         TEXT,
    remark            TEXT,
    created_at        TEXT    NOT NULL,
    created_by        INTEGER,
    FOREIGN KEY (soldier_id) REFERENCES soldiers(id),
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- ── Audit Log ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER,
    username  TEXT,
    action    TEXT    NOT NULL,
    details   TEXT,
    timestamp TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- ── Indexes ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_soldiers_system_id  ON soldiers(system_id);
CREATE INDEX IF NOT EXISTS idx_soldiers_army_no    ON soldiers(army_no);
CREATE INDEX IF NOT EXISTS idx_visits_soldier_id   ON visits(soldier_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp     ON audit_log(timestamp);
"""
