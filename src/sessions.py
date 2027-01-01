"""Who is logged in.

The browser's cookie holds a long random token. The database holds a hash of
it, the account and an end time. A cookie only works while that row exists,
so logging out ends it, even for a copy, and another database never had it.
"""

import hashlib
import secrets
import sqlite3
import time

LIFETIME = 14 * 24 * 60 * 60  # seconds from logging in; using it adds no time


def _hash(token: str) -> str:
    # A fast hash is enough: the token is too random to guess. Storing only the
    # hash means a copy of the database doesn't hold working logins.
    return hashlib.sha256(token.encode()).hexdigest()


def create(conn: sqlite3.Connection, user_id: int,
           now: float | None = None) -> str:
    """Start a login and return its token."""
    now = time.time() if now is None else now
    token = secrets.token_urlsafe(32)
    with conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) "
            "VALUES (?, ?, ?)", (_hash(token), user_id, now + LIFETIME))
    return token


def delete(conn: sqlite3.Connection, token: str | None) -> None:
    if isinstance(token, str):
        with conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?",
                         (_hash(token),))


def user(conn: sqlite3.Connection, token: str | None,
         now: float | None = None) -> sqlite3.Row | None:
    """The account this token is logged in to, or None."""
    if not isinstance(token, str):
        return None
    return conn.execute(
        "SELECT users.id, first_name, last_name, role, cohort FROM sessions "
        "JOIN users ON users.id = sessions.user_id "
        "WHERE token_hash = ? AND expires_at > ?",
        (_hash(token), time.time() if now is None else now)).fetchone()
