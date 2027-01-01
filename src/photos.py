"""Profile pictures: check an upload, re-save it, and keep one per person.

An uploaded file is never stored. It is opened as a picture, and a new JPEG is
drawn from its pixels, so nothing else hidden in the file comes along.
"""

import math
import sqlite3
import threading
import time
from io import BytesIO

from PIL import Image

MAX_FILE = 5 * 1024 * 1024
# A small file can unpack into an enormous picture, so its size in pixels is
# checked from the header, before its pixels are unpacked.
MAX_SIDE = 10_000
MAX_PIXELS = 50_000_000
SIZE = 512  # saved pictures are this wide and tall
MAX_ZOOM = 4
FORMATS = ("JPEG", "PNG", "WEBP")
# A "progressive" JPEG is drawn in passes, normally about ten. A file with
# thousands of them is small but very slow to read.
MAX_SCANS = 100
WAIT = 5  # seconds to wait for a turn before saying we're busy

WRONG_KIND = "Use a JPEG, PNG or WebP picture."
TOO_LARGE = (f"That picture has too many pixels. Use one under {MAX_SIDE:,} "
             "pixels on each side and 50 million in all.")
DAMAGED = "That file is damaged and couldn't be read. Try another picture."
BUSY = "The server is busy with another picture. Try again in a moment."

# How each camera note says to turn a stored picture to stand it upright.
TURNS = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
         4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
         6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
         8: Image.Transpose.ROTATE_90}

# A large picture takes a lot of memory to unpack, so they take turns.
_one_at_a_time = threading.Lock()


class Rejected(ValueError):
    """The upload can't be used. The message is for the person."""


def framing(x=None, y=None, zoom=None) -> tuple[float, float, float]:
    """Which square to keep, made safe whatever was sent.

    zoom 1 is the largest square that fits; 2 is half that size. x and y say
    where it sits in the room left over: 0 is left or top, 1 is right or
    bottom, 0.5 is the middle. static/crop.js uses the same rule.
    """
    def number(value, default, low, high):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return default
        return min(max(value, low), high) if math.isfinite(value) else default

    return (number(x, 0.5, 0, 1), number(y, 0.5, 0, 1),
            number(zoom, 1, 1, MAX_ZOOM))


def clean(data: bytes, x=None, y=None, zoom=None) -> bytes:
    """A new square JPEG made from the chosen part of an uploaded picture."""
    if not data:
        raise Rejected("Choose a picture to upload.")
    if len(data) > MAX_FILE:
        raise Rejected("That file is over 5 MB. Choose a smaller one.")
    # The two bytes that start each pass of a JPEG.
    if data.startswith(b"\xff\xd8") and data.count(b"\xff\xda") > MAX_SCANS:
        raise Rejected(DAMAGED)
    # Waiting uploads each hold a server thread, so they don't wait for long.
    if not _one_at_a_time.acquire(timeout=WAIT):
        raise Rejected(BUSY)
    try:
        try:
            # formats: only these three are ever tried, whatever the name says.
            with Image.open(BytesIO(data), formats=FORMATS) as image:
                width, height = image.size
                if (width > MAX_SIDE or height > MAX_SIDE
                        or width * height > MAX_PIXELS):
                    raise Rejected(TOO_LARGE)
                return _redraw(image, *framing(x, y, zoom))
        except Rejected:
            raise
        except Image.DecompressionBombError:
            raise Rejected(TOO_LARGE)
        except Image.UnidentifiedImageError:
            raise Rejected(WRONG_KIND)
        except Exception:
            # A hostile or broken file can fail in many ways inside Pillow.
            raise Rejected(DAMAGED)
    finally:
        _one_at_a_time.release()


def _orientation(image: Image.Image):
    """The camera's note on which way up it is. Bad notes mean upright.

    Only the EXIF note counts. Pillow would also look elsewhere, where browsers
    don't, and the saved picture must match the preview.
    """
    try:
        notes = Image.Exif()
        notes.load(image.info.get("exif", b""))
        return notes.get(0x0112)  # 0x0112: orientation
    except Exception:
        return None


def _as_stored(orientation, x, y):
    """x and y were chosen on the upright picture. Find the same spot on the
    picture as it is stored, which may be sideways or mirrored."""
    return {2: (1 - x, y), 3: (1 - x, 1 - y), 4: (x, 1 - y), 5: (y, x),
            6: (y, 1 - x), 7: (1 - y, 1 - x), 8: (1 - y, x)}.get(orientation,
                                                                 (x, y))


def _redraw(image: Image.Image, x: float, y: float, zoom: float) -> bytes:
    # For JPEGs, unpack at a smaller size, which saves a lot of memory. Zooming
    # in needs more of the detail, so ask for more.
    least = max(SIZE * 2, math.ceil(SIZE * zoom))
    image.draft("RGB", (least, least))
    image.load()
    orientation = _orientation(image)  # phones often store photos sideways
    x, y = _as_stored(orientation, x, y)
    picture = image
    if picture.mode.startswith("I"):  # 16-bit grey: bring it down to 8-bit
        clear_shade = picture.info.get("transparency")
        picture = picture.point(lambda value: value / 256).convert("L")
        if isinstance(clear_shade, int):  # the see-through shade shrinks too
            picture.info["transparency"] = clear_shade // 256
    see_through = "A" in picture.mode or "transparency" in picture.info
    picture = picture.convert("RGBA" if see_through else "RGB")
    # Cut out the chosen square and resize it. Turning it afterwards gives the
    # same result and never needs a second full-size copy in memory.
    side = min(picture.size) / zoom
    left = (picture.width - side) * x
    top = (picture.height - side) * y
    square = picture.resize((SIZE, SIZE), Image.Resampling.LANCZOS,
                            box=(left, top, left + side, top + side))
    if orientation in TURNS:
        square = square.transpose(TURNS[orientation])
    # A blank new picture has no notes attached: no location, camera or comment.
    fresh = Image.new("RGB", (SIZE, SIZE), "white")
    fresh.paste(square, mask=square if see_through else None)
    out = BytesIO()
    fresh.save(out, "JPEG", quality=85)
    return out.getvalue()


def save(conn: sqlite3.Connection, user_id: int, data: bytes,
         x=None, y=None, zoom=None) -> None:
    """Add or replace this person's picture. A bad upload changes nothing."""
    picture = clean(data, x, y, zoom)  # checked in full before the database is touched
    with conn:  # one statement: the old picture stays unless this one is saved
        conn.execute(
            "INSERT INTO photos (user_id, image, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT (user_id) DO UPDATE SET "
            "image = excluded.image, updated_at = excluded.updated_at",
            (user_id, picture, time.time()))


def remove(conn: sqlite3.Connection, user_id: int) -> None:
    with conn:
        conn.execute("DELETE FROM photos WHERE user_id = ?", (user_id,))


def get(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT image, updated_at FROM photos WHERE user_id = ?",
                        (user_id,)).fetchone()
