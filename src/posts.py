"""The Post Board: posts, replies, removing them and solving help requests.

Deleting hides a row instead of erasing it, so that later a person who helped
keeps the credit even if the request is removed.
"""

import sqlite3
import time

from src.cleaning import Invalid, one_line, paragraphs, too_long
from src.config import POST_TYPES, TOPICS
from src.db import one_step
from src.offices import clean_link, cohort_key, link_site

MAX_TITLE = 100
MAX_BODY = 2000
MAX_REPLY = 1000
REPEAT_SECONDS = 60  # the same thing sent again this soon is a double click


class Gone(Exception):
    """The post doesn't exist, or has been deleted."""


class Closed(ValueError):
    """A solved or closed request stays as it was."""


# The author details shown beside every post and reply.
_AUTHOR = ("users.first_name, users.last_name, users.role, users.cohort, "
           "(SELECT updated_at FROM photos WHERE user_id = users.id) AS photo")


# --- Writing ---

def _clean_post(title: str, body: str, topic: str,
                link: str) -> tuple[str, str, str, dict[str, str]]:
    """Tidied title, body and link, with any problems. New and edited posts
    follow the same rules."""
    title, body = one_line(title), paragraphs(body)
    errors = {}
    if not title:
        errors["title"] = "Please enter a title."
    elif problem := too_long("title", title, MAX_TITLE):
        errors["title"] = problem
    if not body:
        errors["body"] = "Please write your post."
    elif problem := too_long("post", body, MAX_BODY):
        errors["body"] = problem
    if topic not in TOPICS:
        errors["topic"] = "Choose a topic from the list."
    try:
        link = clean_link(link)
    except ValueError as error:
        errors["link"] = str(error)
    return title, body, link, errors


def create_post(conn: sqlite3.Connection, author_id: int, *, type: str,
                title: str, body: str, topic: str, link: str = "",
                now: float | None = None) -> int:
    title, body, link, errors = _clean_post(title, body, topic, link)
    if type not in POST_TYPES:
        errors = {"type": "Choose a post type from the list.", **errors}
    if errors:
        raise Invalid(errors)

    now = time.time() if now is None else now
    # Looking for a repeat and saving are one step, so two clicks save once.
    with one_step(conn):
        repeat = conn.execute(
            "SELECT id FROM posts WHERE author_id = ? AND type = ? AND title = ? "
            "AND body = ? AND topic = ? AND link = ? AND deleted = 0 "
            "AND created_at > ?",
            (author_id, type, title, body, topic, link, now - REPEAT_SECONDS),
        ).fetchone()
        if repeat:
            return repeat["id"]
        return conn.execute(
            "INSERT INTO posts "
            "(author_id, type, title, body, topic, link, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (author_id, type, title, body, topic, link, now)).lastrowid


def update_post(conn: sqlite3.Connection, post_id: int, user_id: int, *,
                title: str, body: str, topic: str, link: str = "",
                now: float | None = None) -> bool:
    """Change your own post. False if it isn't yours. The type never changes."""
    title, body, link, errors = _clean_post(title, body, topic, link)
    with one_step(conn):
        post = conn.execute("SELECT * FROM posts WHERE id = ? AND deleted = 0",
                            (post_id,)).fetchone()
        if post is None:
            raise Gone()
        if post["author_id"] != user_id:  # checked before anything is reported
            return False
        if post["closed_at"] is not None:
            raise Closed()
        if errors:
            raise Invalid(errors)
        new = (title, body, topic, link)
        if new != (post["title"], post["body"], post["topic"], post["link"]):
            conn.execute(
                "UPDATE posts SET title = ?, body = ?, topic = ?, link = ?, "
                "edited_at = ? WHERE id = ?",
                (*new, time.time() if now is None else now, post_id))
    return True


def add_reply(conn: sqlite3.Connection, post_id: int, author_id: int,
              body: str, now: float | None = None) -> int:
    body = paragraphs(body)
    now = time.time() if now is None else now
    with one_step(conn):
        # Checked inside the same step, so it can't be deleted in between.
        post = conn.execute(
            "SELECT closed_at FROM posts WHERE id = ? AND deleted = 0",
            (post_id,)).fetchone()
        if post is None:
            raise Gone()
        if post["closed_at"] is not None:
            raise Closed()
        if not body:
            raise Invalid({"body": "Please write your reply."})
        if problem := too_long("reply", body, MAX_REPLY):
            raise Invalid({"body": problem})
        repeat = conn.execute(
            "SELECT id FROM replies WHERE post_id = ? AND author_id = ? "
            "AND body = ? AND deleted = 0 AND created_at > ?",
            (post_id, author_id, body, now - REPEAT_SECONDS)).fetchone()
        if repeat:
            return repeat["id"]
        return conn.execute(
            "INSERT INTO replies (post_id, author_id, body, created_at) "
            "VALUES (?, ?, ?, ?)",
            (post_id, author_id, body, now)).lastrowid


# --- Solving and closing ---

def _open_request(conn: sqlite3.Connection, post_id: int, asker_id: int) -> None:
    """Stop unless this is the asker's own help request and it is still open."""
    post = conn.execute("SELECT author_id, type, closed_at FROM posts "
                        "WHERE id = ? AND deleted = 0", (post_id,)).fetchone()
    if post is None:
        raise Gone()
    if post["author_id"] != asker_id:
        raise ValueError("Only the person who asked can do this.")
    if post["type"] != "Ask for help":
        raise ValueError("Only a help request can be solved or closed.")
    if post["closed_at"] is not None:
        raise Closed()


def mark_solved(conn: sqlite3.Connection, post_id: int, asker_id: int,
                helper_id: int, now: float | None = None) -> None:
    """Close a request and credit the person who helped. This is final."""
    with one_step(conn):  # so two clicks can't choose two helpers
        _open_request(conn, post_id, asker_id)
        if helper_id == asker_id:
            raise ValueError("You can't choose yourself as the helper.")
        if not conn.execute(
                "SELECT 1 FROM replies WHERE post_id = ? AND author_id = ? "
                "AND deleted = 0", (post_id, helper_id)).fetchone():
            raise ValueError("Choose someone who has replied to this request.")
        conn.execute(
            "UPDATE posts SET closed_at = ?, helper_id = ? WHERE id = ?",
            (time.time() if now is None else now, helper_id, post_id))


def close_request(conn: sqlite3.Connection, post_id: int, asker_id: int,
                  now: float | None = None) -> None:
    """Close a request without crediting anyone. This is final."""
    with one_step(conn):
        _open_request(conn, post_id, asker_id)
        conn.execute("UPDATE posts SET closed_at = ? WHERE id = ?",
                     (time.time() if now is None else now, post_id))


def helped_count(conn: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """How many different people this person has helped. Requests removed
    later still count, so the credit can't be taken away."""
    helper = conn.execute("SELECT cohort FROM users WHERE id = ?",
                          (user_id,)).fetchone()
    mine = cohort_key(helper["cohort"] if helper else None)
    askers = conn.execute(
        "SELECT DISTINCT users.id, users.cohort FROM posts "
        "JOIN users ON users.id = posts.author_id WHERE posts.helper_id = ?",
        (user_id,)).fetchall()
    # "Other cohort" needs a cohort on both sides: staff have none.
    others = [a for a in askers if mine and cohort_key(a["cohort"])
              and cohort_key(a["cohort"]) != mine]
    return {"total": len(askers), "other_cohorts": len(others)}


# --- Removing ---

# The role and post ownership are read from the database here, never taken
# from the request. Authors may remove their own things and staff anything.
_MAY_REMOVE = ("(author_id = :user OR EXISTS "
               "(SELECT 1 FROM users WHERE id = :user AND role = 'staff'))")
# A reply may also be removed by whoever wrote the post it is on.
_MAY_REMOVE_REPLY = (
    f"({_MAY_REMOVE} OR EXISTS (SELECT 1 FROM posts WHERE posts.id = "
    "replies.post_id AND posts.author_id = :user))")
# A reply on a deleted post is already out of reach, so it can't be removed.
_ON_VISIBLE_POST = ("EXISTS (SELECT 1 FROM posts WHERE posts.id = "
                    "replies.post_id AND posts.deleted = 0)")
# Who removed it and when, written only the first time. The CASE sees the row
# as it was before this update, so pressing twice changes nothing.
_REMOVE = ("SET deleted = 1, "
           "deleted_by = CASE WHEN deleted = 1 THEN deleted_by ELSE :user END, "
           "deleted_at = CASE WHEN deleted = 1 THEN deleted_at ELSE :now END")


# Removing something already removed counts as done, so that pressing Delete
# twice doesn't look like a failure.
def delete_post(conn: sqlite3.Connection, post_id: int, user_id: int,
                now: float | None = None) -> bool:
    values = {"id": post_id, "user": user_id,
              "now": time.time() if now is None else now}
    with conn:
        cursor = conn.execute(
            f"UPDATE posts {_REMOVE} WHERE id = :id AND {_MAY_REMOVE}", values)
    return cursor.rowcount == 1


def delete_reply(conn: sqlite3.Connection, reply_id: int, user_id: int,
                 now: float | None = None) -> int | None:
    """The id of the post the reply was on, or None if it wasn't allowed."""
    values = {"id": reply_id, "user": user_id,
              "now": time.time() if now is None else now}
    with conn:
        rows = conn.execute(
            f"UPDATE replies {_REMOVE} WHERE id = :id AND {_MAY_REMOVE_REPLY} "
            f"AND {_ON_VISIBLE_POST} RETURNING post_id", values).fetchall()
    return rows[0]["post_id"] if rows else None


def get_removable_reply(conn: sqlite3.Connection, reply_id: int,
                        user_id: int) -> sqlite3.Row | None:
    """A visible reply this person may remove, for the "are you sure?" page."""
    return conn.execute(
        "SELECT id, post_id, author_id, body FROM replies WHERE id = :id "
        f"AND deleted = 0 AND {_MAY_REMOVE_REPLY} AND {_ON_VISIBLE_POST}",
        {"id": reply_id, "user": user_id}).fetchone()


# --- Reading ---

def list_posts(conn: sqlite3.Connection, viewer_id: int, *, type: str = "",
               topic: str = "", other_cohorts: bool = False,
               author_id: int | None = None,
               limit: int | None = None, archived: bool | None = False,
               search: str = "") -> list[dict]:
    """Visible posts, newest first. Blank filters are ignored. archived:
    False is the board, True the archive (last closed first), None both."""
    where, values = ["posts.deleted = 0"], []
    if archived is not None:
        where.append(f"posts.closed_at IS {'NOT ' if archived else ''}NULL")
    order = "posts.closed_at" if archived else "posts.created_at"
    for column, value in (("posts.type", type), ("posts.topic", topic),
                          ("posts.author_id", author_id)):
        if value:
            where.append(f"{column} = ?")  # column names are ours, not typed
            values.append(value)
    rows = conn.execute(
        f"SELECT posts.*, {_AUTHOR}, (SELECT COUNT(*) FROM replies "
        "WHERE post_id = posts.id AND deleted = 0) AS reply_count "
        "FROM posts JOIN users ON users.id = posts.author_id "
        f"WHERE {' AND '.join(where)} ORDER BY {order} DESC, posts.id DESC",
        values).fetchall()
    found = [dict(row) for row in rows]
    if other_cohorts:
        viewer = conn.execute("SELECT cohort FROM users WHERE id = ?",
                              (viewer_id,)).fetchone()
        mine = cohort_key(viewer["cohort"] if viewer else None)
        # Both need a cohort: staff have none.
        found = [p for p in found if mine and cohort_key(p["cohort"])
                 and cohort_key(p["cohort"]) != mine]
    words = search.casefold().split()
    if words:  # every word must be somewhere in the title or the text
        found = [p for p in found if all(
            word in f"{p['title']} {p['body']}".casefold() for word in words)]
    return found[:limit]


def get_post(conn: sqlite3.Connection, post_id: int) -> dict | None:
    """One visible post with its visible replies, oldest reply first."""
    row = conn.execute(
        f"SELECT posts.*, {_AUTHOR} FROM posts "
        "JOIN users ON users.id = posts.author_id "
        "WHERE posts.id = ? AND posts.deleted = 0", (post_id,)).fetchone()
    if row is None:
        return None
    replies = conn.execute(
        f"SELECT replies.*, {_AUTHOR} FROM replies "
        "JOIN users ON users.id = replies.author_id "
        "WHERE post_id = ? AND deleted = 0 ORDER BY created_at, replies.id",
        (post_id,)).fetchall()
    post = dict(row, replies=[dict(reply) for reply in replies])
    post["site"] = link_site(post["link"]) if post["link"] else ""
    post["helper"] = None
    if post["helper_id"]:
        post["helper"] = dict(conn.execute(
            f"SELECT users.id, {_AUTHOR} FROM users WHERE id = ?",
            (post["helper_id"],)).fetchone())
    return post
