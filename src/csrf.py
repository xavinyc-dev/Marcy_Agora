"""Stops other websites sending forms as you (cross-site request forgery).

Each visitor gets a random token, kept in their signed session cookie and
repeated in a hidden box in every form. Another site can make a browser send
a form here, but it can't read our pages, so it can't fill in that box.
"""

import hmac
import secrets

from fastapi import HTTPException, Request

OUT_OF_DATE = ("Your page was out of date, so nothing was saved. Go back and "
               "copy your text if it's still there, then open the page again.")


def token(request: Request) -> str:
    """This visitor's token, made the first time it is needed."""
    return request.session.setdefault("csrf", secrets.token_urlsafe(32))


async def check(request: Request) -> None:
    """Runs before every route. Every POST must carry the right token."""
    if request.method != "POST":
        return
    sent = (await request.form()).get("csrf_token")
    expected = request.session.get("csrf")
    # compare_digest takes the same time however much of a guess is right.
    if not expected or not isinstance(sent, str) or not hmac.compare_digest(
            sent.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail=OUT_OF_DATE)
