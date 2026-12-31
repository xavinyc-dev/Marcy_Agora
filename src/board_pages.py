"""The Post Board pages. The rules themselves are in posts.py."""

import sqlite3

from fastapi import Depends, FastAPI, Path, Request
from fastapi.responses import RedirectResponse

from src import posts
from src.cleaning import Invalid
from src.config import POST_TYPES, TOPICS
from src.web import (LARGEST_ID, current_user, form_text, get_conn, not_found,
                     page)

# After a save, the next page shows one of these (never text from the address).
SAVED = {"deleted": "Post deleted.", "reply_deleted": "Reply deleted.",
         "reply_removed": "Reply removed.", "edited": "Changes saved."}
FIELDS = ("type", "title", "body", "topic", "link")


def add_board_routes(app: FastAPI) -> None:
    def redirect(address):
        # Redirect after saving, so reloading doesn't send the form again.
        return RedirectResponse(address, status_code=303)

    def compose_page(request, user, status=200, typed=None, errors=None):
        return page(request, "post_new.html", status, user=user,
                    typed=typed or {}, errors=errors or {},
                    types=POST_TYPES, topics=TOPICS, limits=posts)

    def post_page(request, conn, user, post_id, status=200, typed="",
                  errors=None, saved=""):
        post = posts.get_post(conn, post_id)
        if post is None:
            raise not_found()
        return page(request, "post.html", status, user=user, post=post,
                    typed=typed, errors=errors or {}, saved=saved, limits=posts)

    def too_late(request, user, status, heading, reason, kept):
        return page(request, "post_gone.html", status, user=user,
                    heading=heading, reason=reason, kept=kept)

    def edit_page(request, user, post, status=200, typed=None, errors=None):
        return page(request, "post_edit.html", status, user=user, post=post,
                    typed=typed or post, errors=errors or {}, topics=TOPICS,
                    limits=posts)

    def own_open_post(conn, user, post_id):
        post = posts.get_post(conn, post_id)
        if (post is None or post["author_id"] != user["id"]
                or post["closed_at"] is not None):
            raise not_found()
        return post

    def removable_post(conn, user, post_id):
        post = posts.get_post(conn, post_id)
        if post is None or (post["author_id"] != user["id"]
                            and user["role"] != "staff"):
            raise not_found()
        return post

    @app.get("/board")
    def board(request: Request, type: str = "", topic: str = "",
              other: str = "", saved: str = "",
              user: sqlite3.Row = Depends(current_user),
              conn: sqlite3.Connection = Depends(get_conn)):
        chosen = {
            "type": type if type in POST_TYPES else "",
            "topic": topic if topic in TOPICS else "",
            # Only someone with a cohort has "other" cohorts.
            "other": bool(other) and bool(user["cohort"]),
        }
        found = posts.list_posts(
            conn, user["id"], type=chosen["type"], topic=chosen["topic"],
            other_cohorts=chosen["other"])
        return page(request, "board.html", user=user, posts=found,
                    chosen=chosen, filtering=any(chosen.values()),
                    saved=SAVED.get(saved, ""), types=POST_TYPES, topics=TOPICS)

    @app.get("/board/new")
    def new_post(request: Request, user: sqlite3.Row = Depends(current_user)):
        return compose_page(request, user)

    @app.post("/board")
    def create(request: Request, typed: dict = Depends(form_text),
               user: sqlite3.Row = Depends(current_user),
               conn: sqlite3.Connection = Depends(get_conn)):
        values = {name: typed.get(name, "") for name in FIELDS}
        try:
            post_id = posts.create_post(conn, user["id"], **values)
        except Invalid as error:
            return compose_page(request, user, 400, values, error.errors)
        return redirect(f"/posts/{post_id}")

    @app.get("/posts/{post_id}")
    def show(request: Request, post_id: int = Path(ge=1, le=LARGEST_ID),
             saved: str = "", user: sqlite3.Row = Depends(current_user),
             conn: sqlite3.Connection = Depends(get_conn)):
        return post_page(request, conn, user, post_id,
                         saved=SAVED.get(saved, ""))

    @app.post("/posts/{post_id}/replies")
    def reply(request: Request, post_id: int = Path(ge=1, le=LARGEST_ID),
              typed: dict = Depends(form_text),
              user: sqlite3.Row = Depends(current_user),
              conn: sqlite3.Connection = Depends(get_conn)):
        body = typed.get("body", "")
        try:
            reply_id = posts.add_reply(conn, post_id, user["id"], body)
        except Invalid as error:
            return post_page(request, conn, user, post_id, 400, body,
                             error.errors)
        except posts.Gone:
            # Deleted while they were typing: give the words back.
            return too_late(request, user, 404, "Your reply wasn't sent",
                            "The post was deleted while you were writing.",
                            [("Your reply", body)])
        return redirect(f"/posts/{post_id}#reply-{reply_id}")

    @app.get("/posts/{post_id}/edit")
    def edit_form(request: Request,
                  post_id: int = Path(ge=1, le=LARGEST_ID),
                  user: sqlite3.Row = Depends(current_user),
                  conn: sqlite3.Connection = Depends(get_conn)):
        return edit_page(request, user, own_open_post(conn, user, post_id))

    @app.post("/posts/{post_id}/edit")
    def save_edit(request: Request,
                  post_id: int = Path(ge=1, le=LARGEST_ID),
                  typed: dict = Depends(form_text),
                  user: sqlite3.Row = Depends(current_user),
                  conn: sqlite3.Connection = Depends(get_conn)):
        values = {name: typed.get(name, "")
                  for name in ("title", "body", "topic", "link")}
        kept = [("Title", values["title"]), ("Post", values["body"]),
                ("Link", values["link"])]
        try:
            if not posts.update_post(conn, post_id, user["id"], **values):
                raise not_found()
        except Invalid as error:
            post = own_open_post(conn, user, post_id)
            return edit_page(request, user, post, 400, values, error.errors)
        except posts.Gone:
            return too_late(request, user, 404, "Your changes weren't saved",
                            "The post was deleted while you were editing.",
                            kept)
        except posts.Closed:
            return too_late(request, user, 409, "Your changes weren't saved",
                            "This request is closed and can no longer be edited.",
                            kept)
        return redirect(f"/posts/{post_id}?saved=edited")

    @app.get("/posts/{post_id}/delete")
    def confirm_post(request: Request,
                     post_id: int = Path(ge=1, le=LARGEST_ID),
                     user: sqlite3.Row = Depends(current_user),
                     conn: sqlite3.Connection = Depends(get_conn)):
        post = removable_post(conn, user, post_id)
        return page(request, "remove.html", user=user, what="post",
                    text=post["title"], action=f"/posts/{post_id}/delete",
                    back=f"/posts/{post_id}")

    @app.post("/posts/{post_id}/delete")
    def remove_post(post_id: int = Path(ge=1, le=LARGEST_ID),
                    user: sqlite3.Row = Depends(current_user),
                    conn: sqlite3.Connection = Depends(get_conn)):
        if not posts.delete_post(conn, post_id, user["id"]):
            raise not_found()
        return redirect("/board?saved=deleted")

    @app.get("/replies/{reply_id}/delete")
    def confirm_reply(request: Request,
                      reply_id: int = Path(ge=1, le=LARGEST_ID),
                      user: sqlite3.Row = Depends(current_user),
                      conn: sqlite3.Connection = Depends(get_conn)):
        found = posts.get_removable_reply(conn, reply_id, user["id"])
        if found is None:
            raise not_found()
        return page(request, "remove.html", user=user, what="reply",
                    verb="Delete" if found["author_id"] == user["id"] else "Remove",
                    text=found["body"], action=f"/replies/{reply_id}/delete",
                    back=f"/posts/{found['post_id']}")

    @app.post("/replies/{reply_id}/delete")
    def remove_reply(reply_id: int = Path(ge=1, le=LARGEST_ID),
                     user: sqlite3.Row = Depends(current_user),
                     conn: sqlite3.Connection = Depends(get_conn)):
        # Read first, to word the message; the delete checks permission again.
        found = posts.get_removable_reply(conn, reply_id, user["id"])
        removed = found is not None and found["author_id"] != user["id"]
        post_id = posts.delete_reply(conn, reply_id, user["id"])
        if post_id is None:
            raise not_found()
        done = "reply_removed" if removed else "reply_deleted"
        return redirect(f"/posts/{post_id}?saved={done}")
