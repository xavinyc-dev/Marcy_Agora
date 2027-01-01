"""Profile pictures: what is accepted, what is stored and who can see it.

Every picture here is drawn by the test: plain shapes, no people.
"""

import struct
import zlib
from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image, ImageOps

from src import db, photos, posts, security, seed
from src.main import create_app

PASSWORD = "Sunflower-42!"


def picture(kind="JPEG", size=(80, 60), color=(200, 30, 30), mode="RGB", **save):
    out = BytesIO()
    Image.new(mode, size, color).save(out, kind, **save)
    return out.getvalue()


def opened(data):
    image = Image.open(BytesIO(data))
    image.load()
    return image


def claimed_png(width, height):
    """A tiny file whose header says it is an enormous picture."""
    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body)))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" * 10)) + chunk(b"IEND", b""))


# --- Checking and re-saving ---

@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize("size", [(900, 600), (60, 90)])
def test_each_format_becomes_a_square_512_jpeg(kind, size):
    saved = opened(photos.clean(picture(kind, size)))
    assert (saved.format, saved.mode, saved.size) == ("JPEG", "RGB", (512, 512))


def test_hidden_details_are_removed():
    exif = Image.Exif()
    exif[0x010E] = "secret-description"
    exif[0x8825] = {1: "N", 2: (40.0, 41.0, 21.0)}  # GPS
    data = picture(exif=exif, comment=b"secret-comment",
                   xmp=b"<x>secret-xmp</x>", icc_profile=b"secret-profile")
    assert b"secret" in data
    saved = photos.clean(data)
    assert b"secret" not in saved
    image = opened(saved)
    assert not dict(image.getexif())
    assert not {"exif", "comment", "xmp", "icc_profile"} & set(image.info)


def test_a_sideways_photo_is_turned_upright():
    # Stored wide (red left, blue right) and marked "turn me a quarter turn".
    image = Image.new("RGB", (80, 40), (220, 0, 0))
    image.paste((0, 0, 220), (40, 0, 80, 40))
    exif = Image.Exif()
    exif[0x0112] = 6
    out = BytesIO()
    image.save(out, "JPEG", exif=exif, quality=95)
    saved = opened(photos.clean(out.getvalue()))
    top, bottom = saved.getpixel((256, 40)), saved.getpixel((256, 470))
    assert top[0] > 180 and top[2] < 80
    assert bottom[2] > 180 and bottom[0] < 80


def test_see_through_areas_become_white():
    data = picture("PNG", mode="RGBA", color=(0, 0, 0, 0))
    assert opened(photos.clean(data)).getpixel((10, 10)) == (255, 255, 255)


def test_a_deep_grey_picture_keeps_its_shade():
    data = picture("PNG", mode="I;16", color=20_000)
    shade = opened(photos.clean(data)).getpixel((10, 10))[0]
    assert 70 < shade < 90


@pytest.mark.parametrize("data, message", [
    (b"", "Choose a picture"),
    (picture("GIF"), "JPEG, PNG or WebP"),
    (picture("BMP"), "JPEG, PNG or WebP"),
    (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "JPEG, PNG or WebP"),
    (b"not a picture, whatever its name says", "JPEG, PNG or WebP"),
    (picture("JPEG", (400, 400))[:300], "damaged"),
    (picture("PNG")[:40], "damaged|JPEG, PNG or WebP"),
    (b"x" * (photos.MAX_FILE + 1), "5 MB"),
    (picture("PNG", (photos.MAX_SIDE + 1, 2), mode="L", color=0), "pixels"),
    (picture("PNG", (8000, 7000), mode="1", color=0), "pixels"),
    (claimed_png(50_000, 50_000), "pixels"),
    (claimed_png(9_000, 9_000), "pixels"),
])
def test_unwanted_files_are_refused_with_a_reason(data, message):
    with pytest.raises(photos.Rejected, match=message):
        photos.clean(data)


# --- Saving ---

@pytest.fixture
def ana(make_user):
    return make_user("Ana Example")


@pytest.fixture
def ben(make_user):
    return make_user("Ben Sample", cohort="Telos")


def stored(conn, user_id):
    row = photos.get(conn, user_id)
    return row and opened(row["image"]).getpixel((256, 256))


def test_saving_replaces_and_removing_deletes(conn, ana):
    photos.save(conn, ana, picture(color=(200, 30, 30)))
    photos.save(conn, ana, picture(color=(30, 30, 200)))
    assert stored(conn, ana)[2] > 150
    assert conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 1
    photos.remove(conn, ana)
    photos.remove(conn, ana)  # twice is harmless
    assert photos.get(conn, ana) is None


def test_a_refused_picture_leaves_the_old_one(conn, ana):
    photos.save(conn, ana, picture())
    before = photos.get(conn, ana)["image"]
    with pytest.raises(photos.Rejected):
        photos.save(conn, ana, b"nonsense")
    assert photos.get(conn, ana)["image"] == before


def test_a_failed_write_leaves_the_old_one(conn, ana):
    photos.save(conn, ana, picture())
    before = photos.get(conn, ana)["image"]
    conn.execute("CREATE TRIGGER fail BEFORE UPDATE ON photos "
                 "BEGIN SELECT RAISE(ABORT, 'disk trouble'); END")
    with pytest.raises(Exception, match="disk trouble"):
        photos.save(conn, ana, picture(color=(0, 200, 0)))
    assert photos.get(conn, ana)["image"] == before


def test_a_picture_goes_when_its_account_does(conn, ana):
    photos.save(conn, ana, picture())
    with conn:
        conn.execute("DELETE FROM users WHERE id = ?", (ana,))
    assert conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 0


def test_an_older_database_gains_the_table_and_keeps_its_rows(
        conn, settings, ana):
    conn.execute("DROP TABLE photos")
    create_app(settings)
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    assert photos.get(conn, ana) is None
    photos.save(conn, ana, picture())


def test_a_demo_database_the_app_has_opened_still_seeds(settings, tmp_path):
    path = str(tmp_path / "demo.db")
    create_app(replace(settings, db_path=path))
    demo = db.connect(path)
    assert seed.seed(demo, settings)
    assert demo.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 0
    demo.close()


# --- The pages ---

def log_in(client, email):
    assert client.post("/login", data={"email": email,
                                       "password": PASSWORD}).status_code == 303


def upload(client, data, name="me.jpg", **fields):
    return client.post("/office/picture", data=fields,
                       files={"picture": (name, data, "image/jpeg")})


@pytest.fixture
def as_ana(client, ana):
    log_in(client, "ana.example@example.com")
    return client


def test_upload_replace_and_remove_through_the_pages(as_ana, conn, ana):
    response = upload(as_ana, picture())
    assert response.headers["location"] == "/office/edit/picture?saved=picture"
    assert "Picture saved." in as_ana.get(response.headers["location"]).text
    upload(as_ana, picture(color=(30, 30, 200)), "new.png")
    assert stored(conn, ana)[2] > 150

    asked = as_ana.get("/office/picture/delete")
    assert asked.status_code == 200 and photos.get(conn, ana)
    response = as_ana.post("/office/picture/delete")
    assert "Picture removed." in as_ana.get(response.headers["location"]).text
    assert photos.get(conn, ana) is None


def test_the_picture_is_served_with_safe_headers(as_ana, ana):
    upload(as_ana, picture())
    response = as_ana.get(f"/photos/{ana}")
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert opened(response.content).size == (512, 512)


@pytest.mark.parametrize("user_id", ["999", "abc", "99999999999999999999"])
def test_a_missing_picture_is_not_found(as_ana, user_id):
    assert as_ana.get(f"/photos/{user_id}").status_code == 404


def test_a_refused_upload_explains_itself_next_to_the_field(as_ana, conn, ana):
    upload(as_ana, picture())
    before = photos.get(conn, ana)["image"]
    response = upload(as_ana, b"<script>nonsense</script>", "<b>name</b>.jpg")
    assert response.status_code == 400
    assert 'id="picture-error"' in response.text
    assert 'aria-invalid="true"' in response.text
    assert "JPEG, PNG or WebP" in response.text
    assert "<b>name</b>" not in response.text
    assert photos.get(conn, ana)["image"] == before


def test_sending_no_file_asks_for_one(as_ana):
    response = upload(as_ana, b"", "")
    assert response.status_code == 400 and "Choose a picture" in response.text


def test_logged_out_visitors_cannot_see_or_change_pictures(client, conn, ana):
    photos.save(conn, ana, picture())
    for response in (client.get(f"/photos/{ana}"),
                     client.get("/office/edit/picture"),
                     client.get("/office/picture/delete"),
                     upload(client, picture(color=(0, 200, 0))),
                     client.post("/office/picture/delete")):
        assert response.headers["location"] == "/login"
    assert stored(conn, ana)[0] > 150


def test_the_owner_is_whoever_is_logged_in(client, conn, ana, ben):
    photos.save(conn, ana, picture())
    log_in(client, "ben.sample@example.com")
    upload(client, picture(color=(30, 30, 200)), user_id=str(ana))
    assert stored(conn, ana)[0] > 150 and stored(conn, ben)[2] > 150
    client.post("/office/picture/delete", data={"user_id": str(ana)})
    assert photos.get(conn, ana) and photos.get(conn, ben) is None


@pytest.mark.parametrize("token", ["", "wrong"])
def test_changes_without_the_form_token_are_refused(as_ana, conn, ana, token):
    photos.save(conn, ana, picture())
    assert upload(as_ana, picture(color=(0, 200, 0)),
                  csrf_token=token).status_code == 403
    assert as_ana.post("/office/picture/delete",
                       data={"csrf_token": token}).status_code == 403
    assert stored(conn, ana)[0] > 150


# --- Request sizes ---

def test_only_the_upload_address_takes_more_than_1_mb(as_ana):
    big = b"x" * (2 * security.MAX_BODY)
    assert upload(as_ana, big).status_code == 400  # read, then judged
    assert as_ana.post("/office/items", files={"f": ("a", big)}).status_code == 413
    assert as_ana.post("/office/picture/delete",
                       files={"f": ("a", big)}).status_code == 413


def test_over_6_mb_is_refused_before_it_is_read(as_ana):
    response = upload(as_ana, b"x" * security.MAX_UPLOAD)
    assert response.status_code == 413 and "5 MB" in response.text


# --- Showing them ---

def test_pictures_and_initials_appear_wherever_people_do(
        client, conn, ana, ben):
    help_id = posts.create_post(conn, ana, type="Ask for help", title="Joins",
                                body="Help", topic="Data")
    posts.add_reply(conn, help_id, ben, "Sure")
    done = posts.create_post(conn, ana, type="Ask for help", title="Done",
                             body="x", topic="Data")
    posts.add_reply(conn, done, ben, "Yes")
    posts.mark_solved(conn, done, ana, ben)
    log_in(client, "ben.sample@example.com")
    pages = [f"/office/{ana}", "/people", "/board", f"/posts/{help_id}",
             "/archive"]
    for url in pages:
        text = client.get(url).text
        assert f'src="/photos/{ana}"' not in text, url
        assert ">AE</span>" in text, url
    assert ">BS</span>" in client.get(f"/posts/{help_id}").text  # a reply

    photos.save(conn, ana, picture())
    photos.save(conn, ben, picture())
    for url in pages:
        assert f'src="/photos/{ana}"' in client.get(url).text, url
    assert f'src="/photos/{ben}"' in client.get(f"/posts/{help_id}").text
    assert 'alt="Picture of Ana Example"' in client.get(f"/office/{ana}").text
    assert 'alt=""' in client.get("/board").text  # the name is right beside it


# --- Unusual and hostile files ---

def test_a_second_upload_does_not_wait_forever(monkeypatch):
    monkeypatch.setattr(photos, "WAIT", 0.05)
    with photos._one_at_a_time:
        with pytest.raises(photos.Rejected, match="busy"):
            photos.clean(picture())
    photos.clean(picture())  # the turn was given back


def test_a_jpeg_made_of_endless_scans_is_refused():
    data = picture(progressive=True)
    assert photos.clean(data)  # an ordinary progressive JPEG is fine
    with pytest.raises(photos.Rejected, match="damaged"):
        photos.clean(data + b"\xff\xda" * (photos.MAX_SCANS + 1))


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_unreadable_camera_notes_do_not_spoil_a_picture(kind):
    data = picture(kind, exif=b"Exif\x00\x00not camera notes", dpi=(72, 72))
    assert opened(photos.clean(data)).size == (512, 512)


def test_a_see_through_shade_in_a_deep_grey_picture():
    clear = picture("PNG", mode="I;16", color=20_000, transparency=20_000)
    solid = picture("PNG", mode="I;16", color=40_000, transparency=20_000)
    assert opened(photos.clean(clear)).getpixel((10, 10)) == (255, 255, 255)
    assert 140 < opened(photos.clean(solid)).getpixel((10, 10))[0] < 170


def frames(kind):
    first, second = (Image.new("RGB", (60, 60), c) for c in ("red", "blue"))
    out = BytesIO()
    first.save(out, kind, save_all=True, append_images=[second])
    return out.getvalue()


@pytest.mark.parametrize("data", [
    picture("JPEG", mode="CMYK", color=(0, 255, 255, 0)),
    picture("PNG", mode="P", color=1),
    frames("WEBP"), frames("PNG"), frames("MPO"),
], ids=["cmyk", "palette", "animated-webp", "animated-png", "multi-jpeg"])
def test_other_kinds_of_the_three_formats_work(data):
    saved = opened(photos.clean(data))
    assert (saved.format, saved.size) == ("JPEG", (512, 512))
    assert getattr(saved, "n_frames", 1) == 1


@pytest.mark.parametrize("kind", ["PNG", "WEBP"])
def test_hidden_details_are_removed_from_png_and_webp(kind):
    exif = Image.Exif()
    exif[0x010E] = "secret-description"
    data = picture(kind, exif=exif, xmp=b"<x>secret-xmp</x>")
    saved = photos.clean(data)
    assert b"secret" not in saved and not dict(opened(saved).getexif())


def test_a_huge_upload_gets_a_way_back(as_ana):
    response = upload(as_ana, b"x" * security.MAX_UPLOAD)
    assert response.headers["content-type"].startswith("text/html")
    assert 'href="/office/edit/picture"' in response.text


def test_an_upload_of_unstated_length_is_limited_too(as_ana):
    def pieces():
        for _ in range(7):
            yield b"x" * (1024 * 1024)
    response = as_ana.post(
        "/office/picture", content=pieces(),
        headers={"content-type": "multipart/form-data; boundary=z"})
    assert response.status_code == 413


# --- Framing: which part of the picture is kept ---

RED, GREEN, BLUE, YELLOW = (220, 0, 0), (0, 200, 0), (0, 0, 220), (230, 230, 0)


def quarters(width=1200, height=800):
    """A picture with a different colour in each corner."""
    image = Image.new("RGB", (width, height))
    half_w, half_h = width // 2, height // 2
    for color, x, y in ((RED, 0, 0), (GREEN, half_w, 0),
                        (BLUE, 0, half_h), (YELLOW, half_w, half_h)):
        image.paste(color, (x, y, x + half_w, y + half_h))
    return image


def encoded(image, kind="PNG", **save):
    out = BytesIO()
    image.save(out, kind, **save)
    return out.getvalue()


def near(pixel, color):
    return all(abs(a - b) < 40 for a, b in zip(pixel, color))


@pytest.mark.parametrize("x, y, color", [
    (0, 0, RED), (1, 0, GREEN), (0, 1, BLUE), (1, 1, YELLOW)])
def test_zooming_into_a_corner_keeps_only_that_corner(x, y, color):
    data = encoded(quarters(), "JPEG", quality=95)
    saved = opened(photos.clean(data, x, y, 4))
    for point in ((20, 20), (490, 20), (20, 490), (490, 490)):
        assert near(saved.getpixel(point), color)


def test_moving_sideways_without_zoom():
    left = opened(photos.clean(encoded(quarters()), 0, 0.5, 1))
    right = opened(photos.clean(encoded(quarters()), 1, 0.5, 1))
    assert near(left.getpixel((300, 100)), RED)     # 800 px wide: 0 to 800
    assert near(right.getpixel((200, 100)), GREEN)  # 400 to 1200


@pytest.mark.parametrize("orientation", range(1, 9))
def test_framing_a_sideways_photo_follows_what_the_person_saw(orientation):
    exif = Image.Exif()
    exif[0x0112] = orientation
    data = encoded(quarters(), exif=exif)
    # What a browser shows: turned upright first, then framed.
    shown = ImageOps.exif_transpose(opened(data))
    side = min(shown.size) / 2
    left, top = (shown.width - side) * 0.9, (shown.height - side) * 0.15
    expected = shown.resize((512, 512), box=(left, top, left + side, top + side))
    saved = opened(photos.clean(data, 0.9, 0.15, 2))
    for point in ((30, 30), (480, 30), (30, 480), (480, 480), (256, 256)):
        assert near(saved.getpixel(point), expected.getpixel(point)), point


@pytest.mark.parametrize("given, used", [
    ((None, None, None), (0.5, 0.5, 1)),
    (("", "abc", "nan"), (0.5, 0.5, 1)),
    (("inf", "-inf", "inf"), (0.5, 0.5, 1)),
    (("-3", "7", "99"), (0, 1, photos.MAX_ZOOM)),
    (("0.25", "0.75", "0"), (0.25, 0.75, 1)),
])
def test_framing_numbers_are_never_trusted(given, used):
    assert photos.framing(*given) == used


def test_the_upload_page_uses_the_framing_sent(as_ana, conn, ana):
    upload(as_ana, encoded(quarters()), "q.png", x="1", y="1", zoom="4")
    assert near(stored(conn, ana), YELLOW)
    response = upload(as_ana, encoded(quarters()), "q.png",
                      x="junk", y="", zoom="1e999")
    assert response.status_code == 303


def test_the_page_offers_framing_controls(as_ana):
    text = as_ana.get("/office/edit/picture").text
    assert 'src="/static/crop.js"' in text
    for name in ("x", "y", "zoom"):
        assert f'name="{name}"' in text
    # Hidden until the script has a picture to show; no inline script or style.
    assert '<fieldset id="framing" hidden>' in text
    assert "<script>" not in text and "style=" not in text
    assert as_ana.get("/static/crop.js").status_code == 200


def test_zooming_into_a_large_jpeg_stays_sharp():
    # 2 px black and white stripes: unpack it too small and they turn grey.
    row = bytes(255 if (i // 2) % 2 else 0 for i in range(4096))
    image = Image.frombytes("L", (4096, 4096), row * 4096)
    saved = opened(photos.clean(encoded(image, "JPEG", quality=95), zoom=4))
    shades = [saved.getpixel((i, 256))[0] for i in range(100, 120)]
    assert max(shades) - min(shades) > 150


def test_only_the_camera_note_the_browser_reads_turns_a_picture():
    # Browsers ignore an orientation written as XMP, so the preview shows this
    # picture as stored. The server must agree.
    xmp = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf='
           b'"http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
           b'xmlns:tiff="http://ns.adobe.com/tiff/1.0/" tiff:Orientation="3"/>'
           b'</rdf:RDF></x:xmpmeta>')
    data = encoded(quarters(), "JPEG", quality=95, xmp=xmp)
    assert near(opened(photos.clean(data)).getpixel((20, 20)), RED)


def test_the_page_and_the_server_agree_on_the_most_zoom(as_ana):
    assert f'max="{photos.MAX_ZOOM}"' in as_ana.get("/office/edit/picture").text
