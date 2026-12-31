"""Starts the app and connects each page to the rules."""

import sqlite3
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Path as InPath, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from src import auth, csrf, db, offices
from src.config import COHORTS, Settings, load_settings

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")  # escapes user text
templates.env.globals["role_title"] = offices.role_title

BLOCKED = "Too many wrong tries. Please wait 15 minutes and try again."
CUSTOM = range(1, offices.MAX_CUSTOM + 1)
LARGEST_ID = 2**63 - 1  # the biggest number SQLite can hold
# After a save, the next page shows one of these (never text from the address).
SAVED = {"profile": "Profile saved.", "added": "Added to your office.",
         "item": "Changes saved.", "deleted": "Deleted.",
         "contacts": "Contact details saved."}


def get_conn(request: Request):
    """One database connection per request, closed afterwards."""
    conn = db.connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def current_user(request: Request,
                 conn: sqlite3.Connection = Depends(get_conn)) -> sqlite3.Row:
    """The logged-in person. Anyone else is sent to the login page."""
    user = conn.execute(
        "SELECT id, first_name, last_name, role, cohort FROM users "
        "WHERE id = ?",
        (request.session.get("user_id"),),
    ).fetchone()
    if user is None:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def page(request: Request, name: str, status: int = 200, **values):
    values["csrf_token"] = csrf.token(request)
    return templates.TemplateResponse(request, name, values, status_code=status)


def start_session(request: Request, user_id: int) -> RedirectResponse:
    request.session.clear()
    request.session["user_id"] = user_id  # the cookie is signed
    return RedirectResponse("/", status_code=303)


async def form_text(request: Request) -> dict[str, str]:
    """What was typed into the form, exactly as sent."""
    form = await request.form()
    return {name: value for name, value in form.items() if isinstance(value, str)}


def not_found():
    return HTTPException(status_code=404)


def create_app(settings: Settings) -> FastAPI:
    conn = db.connect(settings.db_path)
    db.init(conn)
    conn.close()

    # No automatic API pages: everything except login and sign-up needs login.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None,
                  dependencies=[Depends(csrf.check)])
    app.state.settings = settings
    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key,
                       same_site="lax")
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    @app.middleware("http")
    async def do_not_keep_pages(request: Request, call_next):
        # Without this, Back on a shared computer can show a page after logout.
        response = await call_next(request)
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
        # Only the numbers in an address are checked this way, e.g. /office/abc.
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
        key = f"code:{request.client.host}"
        if auth.is_blocked(conn, key, time.time()):
            return signup_page(request, 429, BLOCKED, **typed)
        try:
            # The code decides the role, and the role decides which box counts.
            role = auth.role_for(settings, code)
            user_id = auth.sign_up(
                conn, settings, first_name=first_name, last_name=last_name,
                email=email, password=password, code=code,
                cohort=alumni_cohort if role == "alumni" else cohort)
        except ValueError as error:
            if isinstance(error, auth.WrongCode):
                auth.record_failure(conn, key, time.time())
            return signup_page(request, 400, str(error), **typed)
        return start_session(request, user_id)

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
        key = f"login:{email.strip().lower()}"
        if auth.is_blocked(conn, key, time.time()):
            return page(request, "login.html", 429, error=BLOCKED, email=email)
        user_id = auth.log_in(conn, email, password)
        if user_id is None:
            auth.record_failure(conn, key, time.time())
            return page(request, "login.html", 400,
                        error="Wrong email or password.", email=email)
        return start_session(request, user_id)

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login", status_code=303)

    @app.get("/")
    def home(request: Request, user: sqlite3.Row = Depends(current_user)):
        return page(request, "home.html", user=user)

    add_office_routes(app)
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
        return page(request, "office.html", user=user, office=office)


def create_default_app() -> FastAPI:
    """Run with: uvicorn src.main:create_default_app --factory --reload"""
    return create_app(load_settings())
