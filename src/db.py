"""The database: how to connect, and what tables exist."""

import sqlite3
from contextlib import contextmanager

# Ways to reach someone: the main four, plus a few the person names.
# Kept apart from SCHEMA because upgrading an old database needs them too.
CONTACTS_TABLE = """
CREATE TABLE IF NOT EXISTS contacts (
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform  TEXT NOT NULL CHECK (platform IN
                  ('email', 'linkedin', 'github', 'slack', 'custom')),
    label     TEXT NOT NULL,  -- the name shown, e.g. "Discord"
    label_key TEXT NOT NULL,  -- so one name can't be listed twice
    value     TEXT NOT NULL,
    is_main   INTEGER NOT NULL DEFAULT 0 CHECK (is_main IN (0, 1)),
    PRIMARY KEY (user_id, label_key)
)
"""
# At most one preferred contact per person.
CONTACTS_INDEX = """
CREATE UNIQUE INDEX IF NOT EXISTS one_main_contact
    ON contacts(user_id) WHERE is_main = 1
"""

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

""" + CONTACTS_TABLE + """;
""" + CONTACTS_INDEX + """;

-- Posts on the board. Deleted ones are hidden, not erased.
CREATE TABLE IF NOT EXISTS posts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    author_id  INTEGER NOT NULL REFERENCES users(id),
    type       TEXT NOT NULL CHECK (type IN
                   ('Ask for help', 'Share work', 'Share a resource', 'Social')),
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    topic      TEXT NOT NULL CHECK (topic IN ('Coding', 'Data',
                   'Mock interviews', 'Career', 'Projects',
                   'Life and interests', 'Other')),
    link       TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,  -- seconds since 1970
    deleted    INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    closed_at  REAL,                              -- set when solved or closed
    helper_id  INTEGER REFERENCES users(id)       -- who solved it
);

CREATE TABLE IF NOT EXISTS replies (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id    INTEGER NOT NULL REFERENCES posts(id),
    author_id  INTEGER NOT NULL REFERENCES users(id),
    body       TEXT NOT NULL,
    created_at REAL NOT NULL,
    deleted    INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1))
);
CREATE INDEX IF NOT EXISTS replies_by_post ON replies(post_id);

-- One row per login. Logging out deletes it.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,  -- never the token itself
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at REAL NOT NULL      -- seconds since 1970
);

-- One profile picture per person, already checked and re-saved as a JPEG.
CREATE TABLE IF NOT EXISTS photos (
    user_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    image      BLOB NOT NULL,
    updated_at REAL NOT NULL  -- seconds since 1970
);

CREATE TABLE IF NOT EXISTS failed_tries (
    key      TEXT NOT NULL,  -- what is limited, e.g. 'email:<email>'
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


@contextmanager
def one_step(conn: sqlite3.Connection):
    """Read and write with nobody else writing in between."""
    conn.execute("BEGIN IMMEDIATE")  # other writers wait until we finish
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


# Columns added after a table already existed: (table, (name, definition)).
ADDED_COLUMNS = [
    ("posts", ("edited_at", "REAL")),
    ("posts", ("deleted_by", "INTEGER REFERENCES users(id)")),
    ("posts", ("deleted_at", "REAL")),
    ("replies", ("deleted_by", "INTEGER REFERENCES users(id)")),
    ("replies", ("deleted_at", "REAL")),
]


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    _split_names(conn)
    _rebuild_contacts(conn)
    _add_columns(conn)


def _add_columns(conn: sqlite3.Connection) -> None:
    """Add any missing column, empty, without touching the rows."""
    with one_step(conn):
        for table, (name, definition) in ADDED_COLUMNS:
            columns = [row["name"] for row in
                       conn.execute(f"PRAGMA table_info({table})")]
            if name not in columns:
                conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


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


def _rebuild_contacts(conn: sqlite3.Connection) -> None:
    """The first contacts table only allowed fixed platforms. Keep every row."""
    # SQLite can't change a CHECK rule, so copy the rows into a new table.
    conn.execute("BEGIN IMMEDIATE")
    try:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(contacts)")]
        if "label" not in columns:
            conn.execute("ALTER TABLE contacts RENAME TO contacts_old")
            conn.execute("DROP INDEX IF EXISTS one_main_contact")
            conn.execute(CONTACTS_TABLE)
            conn.execute(CONTACTS_INDEX)
            conn.execute("""
                INSERT INTO contacts
                    (user_id, platform, label, label_key, value, is_main)
                SELECT user_id,
                    CASE WHEN platform IN ('email', 'linkedin', 'github', 'slack')
                        THEN platform ELSE 'custom' END,
                    name, lower(name), value, is_main
                FROM (SELECT rowid AS position, *, CASE platform
                          WHEN 'email' THEN 'Email'
                          WHEN 'linkedin' THEN 'LinkedIn'
                          WHEN 'github' THEN 'GitHub'
                          WHEN 'slack' THEN 'Slack'
                          WHEN 'discord' THEN 'Discord'
                          WHEN 'instagram' THEN 'Instagram'
                          WHEN 'steam' THEN 'Steam'
                          ELSE 'Other link' END AS name
                      FROM contacts_old)
                ORDER BY position
            """)
            conn.execute("DROP TABLE contacts_old")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
