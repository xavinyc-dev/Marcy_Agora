"""Pieces every page route uses: the database, the logged-in user, templates."""

import sqlite3
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates

from src import csrf, db, offices

HERE = Path(__file__).parent
LARGEST_ID = 2**63 - 1  # the biggest number SQLite can hold


def eastern() -> tzinfo:
    """New York time. Windows has no time zone list built in, so there it is
    a fixed 5 hours behind UTC, which can be an hour out in summer."""
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5))


EASTERN = eastern()

templates = Jinja2Templates(directory=HERE / "templates")  # escapes user text
templates.env.globals["role_title"] = offices.role_title


def day(seconds: float) -> str:
    """A saved time as a date in New York, such as "Jan 5, 2027"."""
    when = datetime.fromtimestamp(seconds, EASTERN)
    return f"{when:%b} {when.day}, {when.year}"


templates.env.filters["day"] = day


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


async def form_text(request: Request) -> dict[str, str]:
    """What was typed into the form, exactly as sent."""
    form = await request.form()
    return {name: value for name, value in form.items() if isinstance(value, str)}


def not_found():
    return HTTPException(status_code=404)
