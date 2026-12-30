"""The database: how to connect, and what tables exist."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,  -- for login only, never shown to others
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('fellow', 'alumni', 'staff')),
    cohort        TEXT,                  -- staff have none
    intro         TEXT NOT NULL DEFAULT '',
    ask_me        TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS failed_tries (
    key      TEXT NOT NULL,  -- 'login:<email>' or 'code:<network address>'
    tried_at REAL NOT NULL   -- seconds since 1970
);
"""


def connect(path: str) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open a connection on one thread and
    # use it on another. Each request still gets its own connection.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # read columns by name: row["email"]
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
