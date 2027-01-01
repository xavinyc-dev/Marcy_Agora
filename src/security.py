"""Limits how big a request can be, and names the headers browsers obey."""

from starlette.responses import HTMLResponse, PlainTextResponse

# Far more than the longest form needs.
MAX_BODY = 1024 * 1024
TOO_BIG = "That was too much to send. Go back, shorten it and try again."
# Picture uploads, and only those, may be bigger: a 5 MB file and its wrapping.
UPLOAD_PATH = "/office/picture"
MAX_UPLOAD = 6 * 1024 * 1024
# A fixed page with a way back: phone photos are often this big.
UPLOAD_TOO_BIG = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Picture too large</title><link rel="stylesheet" href="/static/style.css">
</head><body><main>
<h1>That picture is too large</h1>
<p>Pictures can be up to 5 MB. Nothing was changed.</p>
<p><a href="/office/edit/picture">Choose a smaller picture</a></p>
</main></body></html>
"""

HEADERS = {
    # Don't guess what a file is; use the type we say.
    "X-Content-Type-Options": "nosniff",
    # Nobody may show our pages inside a frame on theirs.
    "X-Frame-Options": "DENY",
    # Other sites aren't told which of our pages a visitor came from.
    "Referrer-Policy": "same-origin",
    # Only load our own files, plus the two Google Fonts addresses. No script
    # from anywhere else, or typed into a page, can run.
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'none'"),
}
# Production only: tells the browser to use HTTPS for this site for a year.
HTTPS_ONLY = ("Strict-Transport-Security", "max-age=31536000")


class BodyLimit:
    """Refuses a request that is too big, before anything reads it as a form.

    The size a request claims (Content-Length) can be missing or false, so the
    bytes are counted as they arrive and reading stops at the limit.

    FastAPI has its own max_body_size, which counts while the form is being
    read. This one finishes checking before any of the app sees the request.
    """

    def __init__(self, app, max_bytes: int = MAX_BODY):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        most, message, kind = self.max_bytes, TOO_BIG, PlainTextResponse
        if scope.get("method") == "POST" and scope["path"] == UPLOAD_PATH:
            most, message, kind = MAX_UPLOAD, UPLOAD_TOO_BIG, HTMLResponse
        refuse = kind(message, status_code=413)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > most:
            return await refuse(scope, receive, send)

        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                # They gave up. Nobody will read this, but the layer outside
                # expects an answer and reports an error without one.
                gave_up = PlainTextResponse("", status_code=400)
                return await gave_up(scope, receive, send)
            body += message.get("body", b"")
            if len(body) > most:
                return await refuse(scope, receive, send)
            more = message.get("more_body", False)

        # Hand the app what was read, all in one piece.
        waiting = [{"type": "http.request", "body": bytes(body),
                    "more_body": False}]

        async def again():
            return waiting.pop() if waiting else await receive()

        await self.app(scope, again, send)
