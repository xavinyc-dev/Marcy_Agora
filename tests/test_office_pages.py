"""The office pages, used the way a browser uses them."""

import pytest
from fastapi.testclient import TestClient

from src import offices
from tests.test_offices import add, log_in, profile


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes")


@pytest.fixture
def ben(make_user):
    return make_user("Ben Okafor", cohort="Telos")


ITEM = dict(kind="can teach", label="Python", note="", link="")


@pytest.mark.parametrize("path", [
    "/people", "/office/1", "/office/edit", "/office/edit/skills",
    "/office/edit/contacts", "/office/items/1/edit",
    "/office/items/1/delete"])
def test_pages_need_login(client, path):
    response = client.get(path)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", [
    "/office/edit", "/office/contacts", "/office/items", "/office/items/1",
    "/office/items/1/delete"])
def test_every_office_form_needs_the_token(client, ana, conn, path):
    """Another site can't change an office, even while you are logged in."""
    add(conn, ana)
    log_in(client)
    response = TestClient.post(client, path, data={**ITEM, **profile(first_name="X")})
    assert response.status_code == 403
    assert offices.get_office(conn, ana)["user"]["first_name"] == "Ana"
    assert [i["label"] for i in offices.get_office(conn, ana)["items"]] == ["Python"]


def test_edit_page_has_tokens_on_every_form(client, ana, conn):
    add(conn, ana)
    log_in(client)
    for path in ("/office/edit", "/office/edit/skills", "/office/edit/contacts",
                 "/office/items/1/edit", "/office/items/1/delete"):
        text = client.get(path).text
        assert text.count('method="post"') == text.count('name="csrf_token"') > 1


@pytest.mark.parametrize("path, action", [
    ("/office/edit", "/office/edit"),
    ("/office/edit/skills", "/office/items"),
    ("/office/edit/contacts", "/office/contacts"),
])
def test_each_edit_page_has_one_form_to_fill_in(client, ana, path, action):
    """Saving can't throw away typing in another form on the same page."""
    log_in(client)
    main = client.get(path).text.split("<main")[1]
    assert main.count("<form") == 1 and f'action="{action}"' in main
    for other in ("/office/edit", "/office/edit/skills", "/office/edit/contacts"):
        assert f'href="{other}"' in main


def test_forged_user_id_on_profile_and_contacts(client, conn, ana, ben):
    """Only the logged-in person's office changes."""
    log_in(client, "ben.okafor@example.com")
    forged = {"user_id": str(ana), "id": str(ana)}
    client.post("/office/edit", data={**profile(
        first_name="Benny", last_name="Okafor", intro="mine"), **forged})
    client.post("/office/contacts", data={
        "custom_name_1": "Discord", "custom_value_1": "ben", **forged})
    mine, theirs = offices.get_office(conn, ben), offices.get_office(conn, ana)
    assert (mine["user"]["first_name"], len(mine["contacts"])) == ("Benny", 1)
    assert (theirs["user"]["first_name"], theirs["user"]["intro"],
            theirs["contacts"]) == ("Ana", "", [])


def test_refused_contacts_keep_the_good_boxes_and_choice(client, ana):
    log_in(client)
    text = client.post("/office/contacts", data={
        "custom_name_1": "Discord", "custom_value_1": "ana_keeps",
        "github": "nope", "main": "custom-1"}).text
    assert 'value="ana_keeps"' in text and 'value="Discord"' in text
    assert 'value="custom-1" checked' in text


def test_preferred_contact_error_can_take_focus(client, ana):
    log_in(client)
    text = client.post("/office/contacts", data={"main": "email"}).text
    assert 'href="#main"' in text and '<fieldset id="main" tabindex="-1"' in text


def test_whole_journey_through_the_pages(client, conn, ana):
    """Edit the profile, add, change and delete a skill, and add a contact."""
    log_in(client)
    saved = client.post("/office/edit", data=profile(
        intro="I like maps.", ask_me="SQL"))
    assert saved.headers["location"] == "/office/edit?saved=profile"
    assert "Profile saved" in client.get(saved.headers["location"]).text

    added = client.post("/office/items", data=ITEM)
    assert added.headers["location"] == "/office/edit/skills?saved=added"
    client.post("/office/items/1", data={**ITEM, "label": "Data cleaning"})
    reached = client.post("/office/contacts", data={
        "custom_name_1": "Discord", "custom_value_1": "ana_r",
        "main": "custom-1"})
    assert reached.headers["location"] == "/office/edit/contacts?saved=contacts"
    text = client.get(f"/office/{ana}").text
    for expected in ("Ana Reyes", "I like maps.", "Ask me about", "SQL",
                     "Data cleaning", "Can teach", "ana_r", "Preferred"):
        assert expected in text
    assert 'href="ana_r"' not in text  # Discord is text, not a link

    client.post("/office/items/1/delete")
    assert "Data cleaning" not in client.get(f"/office/{ana}").text


def test_visitor_sees_no_private_email_or_blank_contacts(client, ana, ben):
    log_in(client, "ben.okafor@example.com")
    text = client.get(f"/office/{ana}").text
    assert "ana.reyes@example.com" not in text
    assert "Discord" not in text and "Ask me about" not in text
    assert "hasn't added any skills or interests yet" in text
    assert "/office/edit" not in text.split("<main")[1]


def test_contact_box_does_not_offer_the_login_email(client, ana):
    log_in(client)
    assert "ana.reyes@example.com" not in client.get("/office/edit/contacts").text


def test_cannot_change_someone_elses_item_through_the_page(client, conn, ana, ben):
    """A made-up user_id is ignored and the entry looks missing."""
    add(conn, ana)
    log_in(client, "ben.okafor@example.com")
    for response in (
            client.get("/office/items/1/edit"),
            client.get("/office/items/1/delete"),
            client.post("/office/items/1", data={**ITEM, "label": "Mine",
                                                 "user_id": str(ana)}),
            client.post("/office/items/1/delete", data={"user_id": str(ana)})):
        assert response.status_code == 404
    assert offices.get_office(conn, ana)["items"][0]["label"] == "Python"

    client.post("/office/items", data={**ITEM, "user_id": str(ana)})
    assert len(offices.get_office(conn, ana)["items"]) == 1
    assert len(offices.get_office(conn, ben)["items"]) == 1


@pytest.mark.parametrize("path", [
    "/office/999", "/office/abc", "/office/0", "/office/99999999999999999999",
    "/office/items/999/edit", "/office/items/abc/delete"])
def test_missing_records_show_a_friendly_page(client, ana, path):
    log_in(client)
    response = client.get(path)
    assert response.status_code == 404
    assert "Page not found" in response.text


@pytest.mark.parametrize("path, data, kept, message", [
    ("/office/edit", profile(intro="<b>mine</b> " + "x" * 300),
     "&lt;b&gt;mine&lt;/b&gt; " + "x" * 300, "The limit is 300"),
    ("/office/items", {**ITEM, "note": "y" * 301}, "y" * 301,
     "The limit is 300"),
    ("/office/items", {**ITEM, "label": "L" * 41}, "L" * 41,
     "The limit is 40"),
    ("/office/items/1", {**ITEM, "note": "z" * 301}, "z" * 301,
     "The limit is 300"),
    ("/office/contacts", {"github": "github.com/ana"}, "github.com/ana",
     "Start the link with https://"),
])
def test_refused_text_is_shown_again_with_a_reason(
        client, conn, ana, path, data, kept, message):
    """Nothing typed is lost or cut short, and nothing is saved."""
    add(conn, ana, "Kept")
    log_in(client)
    response = client.post(path, data=data)
    assert response.status_code == 400
    assert kept in response.text
    assert message in response.text
    assert "<title>Error:" in response.text
    assert 'role="alert"' in response.text
    assert 'aria-invalid="true"' in response.text
    office = offices.get_office(conn, ana)
    assert [(i["label"], i["note"]) for i in office["items"]] == [("Kept", "")]
    assert office["contacts"] == [] and office["user"]["intro"] == ""


def test_typed_html_is_shown_as_text(client, conn, ana):
    log_in(client)
    client.post("/office/edit", data=profile(intro="<script>x</script>"))
    client.post("/office/items", data={**ITEM, "label": "<i>R</i>"})
    text = client.get(f"/office/{ana}").text
    assert "<script>x" not in text and "<i>R</i>" not in text
    assert "&lt;script&gt;" in text


def test_full_office_hides_the_add_form(client, conn, ana):
    for number in range(8):
        add(conn, ana, f"Skill {number}")
    log_in(client)
    text = client.get("/office/edit/skills").text
    assert "all 8" in text and 'action="/office/items"' not in text
    # A form left open in another tab still keeps what was typed.
    refused = client.post("/office/items", data={**ITEM, "label": "Ninth idea"})
    assert refused.status_code == 400 and "Ninth idea" in refused.text


def test_people_lists_others_with_links(client, ana, ben):
    log_in(client)
    text = client.get("/people").text
    assert f'href="/office/{ben}"' in text and "Telos" in text
    assert "Ana Reyes" not in text.split("<main")[1]


def test_empty_people_page(client, ana):
    log_in(client)
    assert "No one else is here yet" in client.get("/people").text


def test_boxes_for_your_own_contacts_grow_up_to_six(client, conn, ana):
    """Filled boxes plus two empty ones, never more than six."""
    log_in(client)
    boxes = lambda: client.get("/office/edit/contacts").text.count('name="custom_name_')
    assert boxes() == 2
    offices.set_contacts(conn, ana, {}, [("Twitch", "a")])
    assert boxes() == 3
    offices.set_contacts(conn, ana, {}, [(f"G{n}", "a") for n in range(6)])
    assert boxes() == 6


def test_custom_contact_is_escaped_and_errors_sit_by_the_box(client, conn, ana):
    log_in(client)
    client.post("/office/contacts", data={
        "custom_name_1": "<b>x</b>", "custom_value_1": "<i>y</i>"})
    text = client.get(f"/office/{ana}").text
    assert "<b>x" not in text and "<i>y" not in text
    refused = client.post("/office/contacts", data={"custom_value_2": "orphan"})
    assert refused.status_code == 400 and 'value="orphan"' in refused.text
    assert 'href="#custom_name_2"' in refused.text


def test_preferring_a_contact_keeps_the_box_order(client, conn, ana):
    offices.set_contacts(conn, ana, {}, [("Twitch", "a"), ("Discord", "b")],
                         "custom-2")
    log_in(client)
    text = client.get("/office/edit/contacts").text
    assert text.index('value="Twitch"') < text.index('value="Discord"')
    assert 'value="custom-2" checked' in text


def test_custom_boxes_explain_their_rules(client, ana):
    log_in(client)
    text = client.get("/office/edit/contacts").text
    assert "Up to 30 characters" in text and "start it with https://" in text


@pytest.mark.parametrize("intro, ask_me", [("I like maps.", ""), ("", "SQL")])
def test_about_me_has_a_heading(client, conn, ana, intro, ask_me):
    """The introduction and "Ask me about" sit in a titled section."""
    offices.update_profile(conn, ana, **profile(intro=intro, ask_me=ask_me))
    log_in(client)
    text = client.get(f"/office/{ana}").text
    assert "<h2>About me</h2>" in text
    assert text.index("<h2>About me</h2>") < text.index(intro or ask_me)


def test_empty_about_me_is_left_out(client, ana):
    log_in(client)
    assert "About me" not in client.get(f"/office/{ana}").text
