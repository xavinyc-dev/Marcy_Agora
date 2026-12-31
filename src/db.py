"""The database: how to connect, and what tables exist."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,  -- for login only, never shown to others
    password_hash TEXT NOT NULL,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,  -- empty only for old one-word names
    role          TEXT NOT NULL CHECK (role IN ('fellow', 'alumni', 'staff')),
    cohort        TEXT,                  -- staff have none
    intro         TEXT NOT NULL DEFAULT '',
    ask_me        TEXT NOT NULL DEFAULT ''
);

-- Skills and interests. The same person can't list the same name twice.
CREATE TABLE IF NOT EXISTS office_items (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind      TEXT NOT NULL CHECK (kind IN
                  ('can teach', 'learning', 'working on', 'hobby or interest')),
    label     TEXT NOT NULL,  -- as the person typed it
    label_key TEXT NOT NULL,  -- for spotting duplicates: "Python" = "python"
    note      TEXT NOT NULL DEFAULT '',
    link      TEXT NOT NULL DEFAULT '',
    UNIQUE (user_id, label_key)
);

-- Ways to reach someone, one row per platform.
CREATE TABLE IF NOT EXISTS contacts (
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform TEXT NOT NULL CHECK (platform IN ('email', 'linkedin', 'github',
                 'slack', 'discord', 'instagram', 'steam', 'other')),
    value    TEXT NOT NULL,
    is_main  INTEGER NOT NULL DEFAULT 0 CHECK (is_main IN (0, 1)),
    PRIMARY KEY (user_id, platform)
);
-- At most one preferred contact per person.
CREATE UNIQUE INDEX IF NOT EXISTS one_main_contact
    ON contacts(user_id) WHERE is_main = 1;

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
    _split_names(conn)


def _split_names(conn: sqlite3.Connection) -> None:
    """Older databases have one `name` column. Split it at the first space."""
    # One transaction: if any step fails, the old table stays as it was.
    conn.execute("BEGIN IMMEDIATE")
    try:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(users)")]
        if "name" in columns:
            for column in ("first_name", "last_name"):
                conn.execute(
                    f"ALTER TABLE users ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            # instr() finds the first space, and is 0 when there is none.
            conn.execute("""
                UPDATE users SET
                    first_name = CASE WHEN instr(name, ' ') = 0 THEN name
                        ELSE substr(name, 1, instr(name, ' ') - 1) END,
                    last_name = CASE WHEN instr(name, ' ') = 0 THEN ''
                        ELSE trim(substr(name, instr(name, ' ') + 1)) END
            """)
            conn.execute("ALTER TABLE users DROP COLUMN name")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
