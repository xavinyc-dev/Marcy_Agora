"""Starts the app and connects each page to the rules."""

import sqlite3
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from src import auth, csrf, db
from src.config import COHORTS, Settings, load_settings

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")  # escapes user text

BLOCKED = "Too many wrong tries. Please wait 15 minutes and try again."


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
    request.session["user_id"] = user_id  # the cookie holds only this, signed
    return RedirectResponse("/", status_code=303)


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

    @app.exception_handler(StarletteHTTPException)
    def show_error(request: Request, error: StarletteHTTPException):
        if error.status_code == 303:
            return RedirectResponse(error.headers["Location"], status_code=303)
        title = "Page not found" if error.status_code == 404 else "Something went wrong"
        message = error.detail if error.status_code == 403 else ""
        return page(request, "error.html", error.status_code,
                    title=title, message=message)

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

    return app


def create_default_app() -> FastAPI:
    """Run with: uvicorn src.main:create_default_app --factory --reload"""
    return create_app(load_settings())
