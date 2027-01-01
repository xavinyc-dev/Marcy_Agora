"""Starts the app and connects each page to the rules."""

import sqlite3
import time

from fastapi import Depends, FastAPI, Form, HTTPException, Path as InPath, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from src import auth, csrf, db, offices, posts, security, sessions
from src.board_pages import add_board_routes
from src.photo_pages import add_photo_routes
from src.config import COHORTS, Settings, load_settings
from src.web import (HERE, LARGEST_ID, current_user, form_text, get_conn,
                     not_found, page)

BLOCKED = "Too many wrong tries. Please wait 15 minutes and try again."
CUSTOM = range(1, offices.MAX_CUSTOM + 1)
# After a save, the next page shows one of these (never text from the address).
SAVED = {"profile": "Profile saved.", "added": "Added to your office.",
         "item": "Changes saved.", "deleted": "Deleted.",
         "contacts": "Contact details saved."}


def start_session(conn: sqlite3.Connection, request: Request,
                  user_id: int) -> RedirectResponse:
    sessions.delete(conn, request.session.get("token"))  # any earlier login
    request.session.clear()
    request.session["token"] = sessions.create(conn, user_id)
    return RedirectResponse("/", status_code=303)


def client_address(request: Request) -> str:
    """Where a request came from, for limiting guesses."""
    return request.client.host if request.client else "unknown"


def create_app(settings: Settings) -> FastAPI:
    conn = db.connect(settings.db_path)
    db.init(conn)
    conn.close()

    # No automatic API pages: everything except login and sign-up needs login.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None,
                  dependencies=[Depends(csrf.check)])
    app.state.settings = settings
    # The last one added runs first: headers, then the size limit, then cookies.
    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key,
                       same_site="lax", max_age=sessions.LIFETIME,
                       https_only=settings.production)
    app.add_middleware(security.BodyLimit)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    @app.middleware("http")
    async def add_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(security.HEADERS)
        if settings.production:
            response.headers.update(dict([security.HTTPS_ONLY]))
        # Without this, Back on a shared computer can show a page after logout.
        if not request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(StarletteHTTPException)
    def show_error(request: Request, error: StarletteHTTPException):
        if error.status_code == 303:
            return RedirectResponse(error.headers["Location"], status_code=303)
        title = "Page not found" if error.status_code == 404 else "Something went wrong"
        message = error.detail if error.status_code == 403 else ""
        return page(request, "error.html", error.status_code,
                    title=title, message=message)

    @app.exception_handler(RequestValidationError)
    def bad_address(request: Request, error: RequestValidationError):
        # For a bad number in an address, e.g. /office/abc. A hand-made upload
        # that sends text instead of a file ends up here too.
        return page(request, "error.html", 404, title="Page not found")

    def signup_page(request, status=200, error="", **typed):
        return page(request, "signup.html", status,
                    error=error, typed=typed, cohorts=COHORTS)

    @app.get("/signup")
    def signup_form(request: Request):
        return signup_page(request)

    @app.post("/signup")
    def signup(request: Request, first_name: str = Form(""),
               last_name: str = Form(""), email: str = Form(""),
               password: str = Form(""), code: str = Form(""),
               cohort: str = Form(""), alumni_cohort: str = Form(""),
               conn: sqlite3.Connection = Depends(get_conn)):
        typed = dict(first_name=first_name, last_name=last_name, email=email,
                     cohort=cohort, alumni_cohort=alumni_cohort)
        tries = auth.reserve_try(
            conn, {f"code:{client_address(request)}": auth.MAX_TRIES}, time.time())
        if tries is None:
            return signup_page(request, 429, BLOCKED, **typed)
        try:
            # The code decides the role, and the role decides which box counts.
            role = auth.role_for(settings, code)
            auth.forgive(conn, tries)  # only wrong codes count
            user_id = auth.sign_up(
                conn, settings, first_name=first_name, last_name=last_name,
                email=email, password=password, code=code,
                cohort=alumni_cohort if role == "alumni" else cohort)
        except ValueError as error:
            return signup_page(request, 400, str(error), **typed)
        return start_session(conn, request, user_id)

    @app.get("/login")
    def login_form(request: Request):
        return page(request, "login.html", error="", email="")

    @app.post("/login")
    def login(request: Request, email: str = Form(""), password: str = Form(""),
              conn: sqlite3.Connection = Depends(get_conn)):
        # Refused before counting, so a huge "email" is never stored.
        if len(email.strip()) > auth.MAX_EMAIL:
            return page(request, "login.html", 400,
                        error="Wrong email or password.", email="")
        limits = auth.login_limits(email.strip().lower(), client_address(request))
        tries = auth.reserve_try(conn, limits, time.time())
        if tries is None:
            return page(request, "login.html", 429, error=BLOCKED, email=email)
        user_id = auth.log_in(conn, email, password)
        if user_id is None:
            return page(request, "login.html", 400,
                        error="Wrong email or password.", email=email)
        auth.forgive(conn, tries)
        return start_session(conn, request, user_id)

    @app.post("/logout")
    def logout(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        sessions.delete(conn, request.session.get("token"))
        request.session.clear()
        return RedirectResponse("/login", status_code=303)

    @app.get("/")
    def home(request: Request, user: sqlite3.Row = Depends(current_user)):
        return page(request, "home.html", user=user)

    add_office_routes(app)
    add_board_routes(app)
    add_photo_routes(app)
    return app


def add_office_routes(app: FastAPI) -> None:
    """Offices and People. Changes always use the logged-in person's id."""

    def edit_page(section, request, conn, user, status=200, *, errors=None,
                  typed=None, saved=""):
        """One edit page per form, so saving one can't lose another's typing.

        A refused form is filled with what was typed.
        """
        office = offices.get_office(conn, user["id"])
        contacts = contact_boxes(office["contacts"])
        current = {"about": office["user"], "skills": {}, "contacts": contacts}
        refused = typed is not None
        typed = typed if refused else current[section]
        # The person's own boxes: the filled ones and two empty, up to the limit.
        filled = max((n for n in CUSTOM if typed.get(f"custom_name_{n}")
                      or typed.get(f"custom_value_{n}")), default=0)
        boxes = range(1, min(filled + 2, offices.MAX_CUSTOM) + 1)
        used = sum(c["platform"] == "custom" for c in office["contacts"])
        return page(
            request, f"edit_{section}.html", status, user=user, office=office,
            section=section,
            typed=typed, refused=refused, errors=errors or {}, saved=saved,
            boxes=boxes, used=used, kinds=offices.KINDS, platforms=offices.MAIN_CONTACTS,
            max_items=offices.MAX_ITEMS, limits=offices)

    def contact_boxes(contacts):
        """Saved contacts, under the names of the form's boxes."""
        boxes, number = {"main": ""}, 0
        # Saved order, so choosing a preferred one doesn't move the boxes.
        for contact in sorted(contacts, key=lambda c: c["position"]):
            key = contact["platform"]
            if key == "custom":
                number += 1
                key = f"custom-{number}"
                boxes[f"custom_name_{number}"] = contact["label"]
                boxes[f"custom_value_{number}"] = contact["value"]
            else:
                boxes[key] = contact["value"]
            if contact["is_main"]:
                boxes["main"] = key
        return boxes

    def item_page(request, user, item_id, item, status=200, errors=None):
        return page(request, "item_form.html", status, user=user,
                    item_id=item_id, item=item, errors=errors or {},
                    kinds=offices.KINDS, limits=offices)

    def own_item(conn, user, item_id):
        item = offices.get_item(conn, user["id"], item_id)
        if item is None:  # missing and "someone else's" look the same
            raise not_found()
        return item

    def item_values(typed):
        return {name: typed.get(name, "")
                for name in ("kind", "label", "note", "link")}

    def saved(path, what):
        # Redirect after saving, so reloading doesn't send the form again.
        return RedirectResponse(f"{path}?saved={what}", status_code=303)

    @app.get("/people")
    def people(request: Request, user: sqlite3.Row = Depends(current_user),
               conn: sqlite3.Connection = Depends(get_conn)):
        return page(request, "people.html", user=user,
                    people=offices.list_people(conn, user["id"]))

    # "/office/edit" comes before "/office/{user_id}", which would catch it.
    @app.get("/office/edit")
    def edit_office(request: Request, saved: str = "",
                    user: sqlite3.Row = Depends(current_user),
                    conn: sqlite3.Connection = Depends(get_conn)):
        return edit_page("about", request, conn, user, saved=SAVED.get(saved, ""))

    @app.get("/office/edit/skills")
    def edit_skills(request: Request, saved: str = "",
                    user: sqlite3.Row = Depends(current_user),
                    conn: sqlite3.Connection = Depends(get_conn)):
        return edit_page("skills", request, conn, user,
                         saved=SAVED.get(saved, ""))

    @app.get("/office/edit/contacts")
    def edit_contacts(request: Request, saved: str = "",
                      user: sqlite3.Row = Depends(current_user),
                      conn: sqlite3.Connection = Depends(get_conn)):
        return edit_page("contacts", request, conn, user,
                         saved=SAVED.get(saved, ""))

    @app.post("/office/edit")
    def save_profile(request: Request, typed: dict = Depends(form_text),
                     user: sqlite3.Row = Depends(current_user),
                     conn: sqlite3.Connection = Depends(get_conn)):
        values = {name: typed.get(name, "")
                  for name in ("first_name", "last_name", "intro", "ask_me")}
        try:
            offices.update_profile(conn, user["id"], **values)
        except offices.Invalid as error:
            return edit_page("about", request, conn, user, 400,
                             errors=error.errors, typed=values)
        return saved("/office/edit", "profile")

    @app.post("/office/contacts")
    def save_contacts(request: Request, typed: dict = Depends(form_text),
                      user: sqlite3.Row = Depends(current_user),
                      conn: sqlite3.Connection = Depends(get_conn)):
        values = {name: typed.get(name, "") for name in offices.MAIN_CONTACTS}
        custom = [(typed.get(f"custom_name_{n}", ""),
                   typed.get(f"custom_value_{n}", "")) for n in CUSTOM]
        main = typed.get("main", "")
        try:
            offices.set_contacts(conn, user["id"], values, custom, main)
        except offices.Invalid as error:
            boxes = {**values, "main": main}
            for number, (name, value) in zip(CUSTOM, custom):
                boxes[f"custom_name_{number}"] = name
                boxes[f"custom_value_{number}"] = value
            return edit_page("contacts", request, conn, user, 400,
                             errors=error.errors, typed=boxes)
        return saved("/office/edit/contacts", "contacts")

    @app.post("/office/items")
    def add_item(request: Request, typed: dict = Depends(form_text),
                 user: sqlite3.Row = Depends(current_user),
                 conn: sqlite3.Connection = Depends(get_conn)):
        values = item_values(typed)
        try:
            offices.add_item(conn, user["id"], **values)
        except offices.Invalid as error:
            return edit_page("skills", request, conn, user, 400,
                             errors=error.errors, typed=values)
        return saved("/office/edit/skills", "added")

    @app.get("/office/items/{item_id}/edit")
    def edit_item(request: Request, item_id: int = InPath(ge=1, le=LARGEST_ID),
                  user: sqlite3.Row = Depends(current_user),
                  conn: sqlite3.Connection = Depends(get_conn)):
        return item_page(request, user, item_id, own_item(conn, user, item_id))

    @app.post("/office/items/{item_id}")
    def save_item(request: Request, item_id: int = InPath(ge=1, le=LARGEST_ID),
                  typed: dict = Depends(form_text),
                  user: sqlite3.Row = Depends(current_user),
                  conn: sqlite3.Connection = Depends(get_conn)):
        values = item_values(typed)
        try:
            found = offices.update_item(conn, user["id"], item_id, **values)
        except offices.Invalid as error:
            return item_page(request, user, item_id, values, 400, error.errors)
        if not found:
            raise not_found()
        return saved("/office/edit/skills", "item")

    @app.get("/office/items/{item_id}/delete")
    def confirm_delete(request: Request,
                       item_id: int = InPath(ge=1, le=LARGEST_ID),
                       user: sqlite3.Row = Depends(current_user),
                       conn: sqlite3.Connection = Depends(get_conn)):
        return page(request, "item_delete.html", user=user,
                    item=own_item(conn, user, item_id))

    @app.post("/office/items/{item_id}/delete")
    def delete_item(item_id: int = InPath(ge=1, le=LARGEST_ID),
                    user: sqlite3.Row = Depends(current_user),
                    conn: sqlite3.Connection = Depends(get_conn)):
        if not offices.delete_item(conn, user["id"], item_id):
            raise not_found()
        return saved("/office/edit/skills", "deleted")

    @app.get("/office/{user_id}")
    def view_office(request: Request, user_id: int = InPath(ge=1, le=LARGEST_ID),
                    user: sqlite3.Row = Depends(current_user),
                    conn: sqlite3.Connection = Depends(get_conn)):
        office = offices.get_office(conn, user_id)
        if office is None:
            raise not_found()
        recent = posts.list_posts(conn, user["id"], author_id=user_id, limit=5,
                                  archived=None)
        return page(request, "office.html", user=user, office=office,
                    recent=recent,
                    helped=posts.helped_count(conn, user_id))


def create_default_app() -> FastAPI:
    """Run with: uvicorn src.main:create_default_app --factory --reload"""
    return create_app(load_settings())
