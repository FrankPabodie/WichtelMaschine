"""SQLite-Anbindung: eine Verbindung pro Request, explizite Transaktionen."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS rounds (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    slug         TEXT    NOT NULL UNIQUE,
    name         TEXT    NOT NULL,
    budget       TEXT    NOT NULL DEFAULT '',
    event_date   TEXT    NOT NULL DEFAULT '',
    description  TEXT    NOT NULL DEFAULT '',
    drawn_at     TEXT,
    created_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS participants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id      INTEGER NOT NULL REFERENCES rounds(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    name_key      TEXT    NOT NULL,
    pin_hash      TEXT    NOT NULL,
    wishlist      TEXT    NOT NULL DEFAULT '',
    recipient_id  INTEGER REFERENCES participants(id) ON DELETE SET NULL,
    created_at    TEXT    NOT NULL,
    -- 1 = Einmal-PIN vom Organisator, muss beim nächsten Login ersetzt werden
    pin_must_change INTEGER NOT NULL DEFAULT 0,
    -- wird bei jeder PIN-Änderung erhöht und meldet damit alle anderen Geräte ab
    pin_version   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (round_id, name_key)
);

CREATE INDEX IF NOT EXISTS idx_participants_round ON participants(round_id);
"""


def _connect(path):
    # isolation_level=None: Autocommit, Transaktionen steuern wir selbst.
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = _connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction():
    """Schreibende Transaktion; BEGIN IMMEDIATE serialisiert parallele Schreiber."""
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Spalten, die nach der ersten Version dazugekommen sind: bestehende Datenbanken nachrüsten.
_ADDED_COLUMNS = {
    "participants": {
        "pin_must_change": "INTEGER NOT NULL DEFAULT 0",
        "pin_version": "INTEGER NOT NULL DEFAULT 0",
    },
}


def _migrate(conn):
    for table, columns in _ADDED_COLUMNS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for column, definition in columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_app(app):
    app.teardown_appcontext(close_db)
    conn = _connect(app.config["DATABASE"])
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        _migrate(conn)
    finally:
        conn.close()
