"""The profile picture pages. The rules themselves are in photos.py."""

import sqlite3

from fastapi import Depends, FastAPI, File, Form, Path, Request, UploadFile
from fastapi.responses import RedirectResponse, Response

from src import photos
from src.web import LARGEST_ID, current_user, get_conn, not_found, page

PAGE = "/office/edit/picture"
# After a save, the next page shows one of these (never text from the address).
SAVED = {"picture": "Picture saved.", "removed": "Picture removed."}


def add_photo_routes(app: FastAPI) -> None:
    def picture_page(request, conn, user, status=200, errors=None, saved=""):
        return page(request, "edit_picture.html", status, user=user,
                    section="picture", errors=errors or {}, saved=saved,
                    photo=photos.get(conn, user["id"]) is not None)

    # Every change uses user["id"], from the session. No form says whose.

    @app.get(PAGE)
    def edit_picture(request: Request, saved: str = "",
                     user: sqlite3.Row = Depends(current_user),
                     conn: sqlite3.Connection = Depends(get_conn)):
        return picture_page(request, conn, user, saved=SAVED.get(saved, ""))

    @app.post("/office/picture")
    def upload(request: Request, picture: UploadFile | None = File(None),
               # Which part to keep. Text, so nonsense can't cause an error;
               # photos.framing() turns it into safe numbers.
               x: str = Form(""), y: str = Form(""), zoom: str = Form(""),
               user: sqlite3.Row = Depends(current_user),
               conn: sqlite3.Connection = Depends(get_conn)):
        # One byte past the limit is enough to know it is too big.
        data = picture.file.read(photos.MAX_FILE + 1) if picture else b""
        try:
            photos.save(conn, user["id"], data, x, y, zoom)
        except photos.Rejected as error:
            return picture_page(request, conn, user, 400,
                                errors={"picture": str(error)})
        return RedirectResponse(f"{PAGE}?saved=picture", status_code=303)

    @app.get("/office/picture/delete")
    def confirm_remove(request: Request,
                       user: sqlite3.Row = Depends(current_user)):
        return page(request, "picture_delete.html", user=user)

    @app.post("/office/picture/delete")
    def remove(user: sqlite3.Row = Depends(current_user),
               conn: sqlite3.Connection = Depends(get_conn)):
        photos.remove(conn, user["id"])
        return RedirectResponse(f"{PAGE}?saved=removed", status_code=303)

    # current_user: only someone logged in can fetch a picture.
    @app.get("/photos/{user_id}", dependencies=[Depends(current_user)])
    def picture(user_id: int = Path(ge=1, le=LARGEST_ID),
                conn: sqlite3.Connection = Depends(get_conn)):
        found = photos.get(conn, user_id)
        if found is None:
            raise not_found()
        return Response(found["image"], media_type="image/jpeg")
