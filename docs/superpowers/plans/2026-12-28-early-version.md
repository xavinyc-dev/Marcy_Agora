# Marcy Agora Early Version Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** updated December 29 to match the approved look (`final-marcy-agora-mockup`) and smaller scope. Waiting for the owner's review. No app code until it is approved.

**Goal:** A fellow can sign up, fill in a simple office, ask for help, get a reply from another cohort, mark the request solved, and see the helper's count go up.

**Architecture:** One FastAPI app renders HTML pages with Jinja and stores data in SQLite. Route functions handle the page; plain functions in each module hold the rules, so rules can be tested without a browser.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, Jinja2, SQLite (standard library), pytest.

**Spec:** `docs/superpowers/specs/2026-12-28-marcy-agora-design.md` (this plan covers piece 1 only)

## Global Constraints

- Everything except login and sign-up requires login.
- Roles come only from the invite code: `fellow`, `alumni`, `staff`.
- Passwords are stored hashed. Secrets and invite codes live in `.env`.
- People can edit or delete only their own things, checked on the server.
- Links start with `http://` or `https://`. A named platform's link must use that platform's site or a subdomain of it. User text is always escaped.
- Only made-up people in the repo.
- Bad input shows a clear message and keeps what the person typed.
- Packages: `fastapi`, `uvicorn`, `jinja2`, `python-multipart`, `itsdangerous`, `python-dotenv`, and on Windows `tzdata` for time zones, and `pillow` for profile pictures (both approved December 31); for tests, `pytest` and `httpx`. Ask before adding any other.
- Pages in this piece are plain: black, white and gray, with Newsreader headings and Inter text, falling back to system fonts. Social icons and objects come in piece 2, the hallway in piece 3.
- The Marcy logo is approved for use. This piece doesn't need it.
- Work on a branch named `early-version`. Do not push.

## Decisions this plan makes

- **Cross-cohort** means both people have a cohort and the cohorts differ. Staff have none, so helping staff raises the total but not the cross-cohort number.
- After 5 wrong tries in 15 minutes, sign-in pauses for that email, and sign-up pauses for that network address, until the tries are 15 minutes old. *(Replaced January 1: see the security milestone.)*
- Full search comes with the campus in piece 3. This piece searches the archive only. Waves and What's new are built only if we're ahead.
- Contact details are a list, one row per platform, so adding a platform later doesn't change the table. This piece shows them as labeled links. Discord is a username, shown as text.
- Fellows pick from `COHORTS` in `src/config.py`. They are `Allagi` (SWE), `Telos` (SWE) and `Artemis` (Data). Alumni type theirs.
- Solving or closing a request is final. Staff can remove any post or reply. Deleted posts and replies are hidden, not erased, so a helper keeps their credit.

## Review Focus

1. Pressing "Mark solved" twice, or solving again with another helper: the first choice stands (Task 4).
2. A request deleted after it was solved: the helper keeps the credit (Task 4).
3. A title or other text containing HTML such as `<script>`: shown as text, never run (Task 3). Names refuse it.
4. Signing up with an email already used, in different capitals: a clear message, no second account (Task 1).
5. Blank or spaces-only post: a message, with the other fields still filled in (Task 3).

## Files

| File | Job |
|---|---|
| `src/config.py` | Settings, cohorts, topics |
| `src/db.py` | Tables and connection |
| `src/auth.py` | Sign-up, login, passwords |
| `src/offices.py` | Profile details, contact links and skills |
| `src/cleaning.py` | Tidying typed text (added December 31) |
| `src/csrf.py` | Stops other sites sending forms (added December 31) |
| `src/posts.py` | Posts, replies, solving, helped count |
| `src/board_pages.py` | The Post Board's routes (added December 31) |
| `src/web.py` | What every route uses: database, logged-in user, templates (added December 31) |
| `src/main.py` | Starts the app and connects the pages |
| `src/seed.py` | Made-up people and posts |
| `src/templates/`, `src/static/style.css` | Pages and styling |

---

### Task 1: Accounts

**Files:** Create `src/config.py`, `src/db.py`, `src/auth.py`, `src/main.py`, `src/templates/{base,login,signup,home,error}.html`, `src/static/style.css`, `tests/conftest.py`, `tests/test_auth.py`. Modify `requirements.txt`, `.env.example`. Delete the template's `src/example.py` and `tests/test_example.py`.

**Interfaces, produces:**
- `config.Settings(db_path: str, secret_key: str, fellow_code: str, alumni_code: str, staff_code: str)`, `config.load_settings() -> Settings`, `config.COHORTS: list[str]`
- `db.connect(path: str) -> sqlite3.Connection` (rows by name, foreign keys on), `db.init(conn) -> None`
- Table `users(id, email unique, password_hash, first_name, last_name, role, cohort, intro, ask_me)`; `email` is for login only and never shown to others
- `auth.hash_password(password: str) -> str` and `auth.check_password(password: str, stored: str) -> bool`, using `hashlib.scrypt` with a random salt per password
- `auth.sign_up(conn, settings, *, first_name, last_name, email, password, code, cohort) -> int` (user id; raises `ValueError` with a message for the page)
- `auth.log_in(conn, email, password) -> int | None`
- Table `failed_tries(key, tried_at)`; `auth.record_failure(conn, key: str, now: float) -> None`; `auth.is_blocked(conn, key: str, now: float) -> bool`. Keys are `login:<lowercase email>` and `code:<client address>`. Blocked requests get status 429 and a clear message. *(Replaced January 1 by `auth.reserve_try` and `auth.forgive`.)*
- `main.create_app(settings: Settings) -> FastAPI`; `main.current_user` dependency that redirects to `/login` when logged out
- Test fixtures `settings`, `conn`, `client`, and `make_user(name, role="fellow", cohort="Allagi") -> int`

- [ ] **Step 1:** Create the branch and `.venv`, update `requirements.txt`, install. `.env.example` lists `SECRET_KEY`, `FELLOW_CODE`, `ALUMNI_CODE`, `STAFF_CODE`; `load_settings` stops with a clear message if one is missing.
- [ ] **Step 2:** Write failing tests:
  - `test_home_requires_login`: `GET /` while logged out returns 303 to `/login`
  - `test_code_sets_role`: each code produces its own role
  - `test_wrong_code_rejected`: `ValueError`, and `users` is empty
  - `test_password_is_hashed`: stored value does not contain the password; two users with the same password have different hashes
  - `test_duplicate_email_any_case`: `Ana@x.org` then `ana@x.org` raises `ValueError`; one row remains
  - `test_short_password_rejected`: 7 characters rejected, 8 accepted
  - `test_unknown_cohort_rejected`: a fellow with cohort `"Nope"` raises `ValueError`
  - `test_wrong_password`: `log_in` returns `None`
  - `test_blocked_after_five_failures`: not blocked after 4, blocked after 5, not blocked 15 minutes later
  - `test_blocked_login_rejects_right_password`: after 5 wrong tries, the right password returns 429 and no session
  - `test_failed_signup_keeps_both_names`: the 400 page still contains the typed first and last names and not the password
- [ ] **Step 3:** Run `pytest tests/test_auth.py -v`. Expected: FAIL, modules missing.
- [ ] **Step 4:** Implement the interfaces and routes `GET/POST /signup`, `GET/POST /login`, `POST /logout`, `GET /`. Use Starlette `SessionMiddleware` with `same_site="lax"`; the session holds only the user id. *(Replaced January 1: the cookie now holds a session token.)*
- [ ] **Step 5:** Run `pytest -v`. Expected: all PASS.
- [ ] **Step 6:** Commit: `Add accounts with invite codes`.

### Task 2: Simple offices

**Files:** Create `src/offices.py`, `src/templates/{office,office_edit,people}.html`, `tests/test_offices.py`. Modify `src/db.py`, `src/main.py`.

**Interfaces:**
- Consumes: `connect`, `current_user`, `make_user`
- Produces: table `office_items(id, user_id, kind, label, note, link)`; `offices.KINDS = ("can teach", "learning", "working on", "hobby or interest")`; `offices.MAX_ITEMS = 8`
- Table `contacts(user_id, platform, value, is_main)`, one row per person and platform
- `offices.PLATFORMS: dict[str, str]`, platform to required site: `linkedin` `linkedin.com`, `github` `github.com`, `slack` `slack.com`, `instagram` `instagram.com`, `steam` `steamcommunity.com`; `email`, `discord` and `other` have `""`
- `offices.clean_link(url: str, host: str = "") -> str` (blank stays blank; raises `ValueError`)
- `offices.set_contacts(conn, user_id, values: dict[str, str], main: str = "") -> None` replaces the person's whole list; blanks are not stored. `email` must look like an email address, `discord` is plain text, and the rest go through `clean_link`. Raises `ValueError` and changes nothing if any value is bad or `main` is blank in `values`.
- `offices.get_office(conn, user_id) -> dict | None` (keys `user`, `contacts`, `items`; never includes the password hash or login email)
- `offices.update_profile(conn, user_id, *, first_name: str, last_name: str, intro: str, ask_me: str) -> None` (a blank first or last name raises `ValueError`, and a changed name must pass `auth.check_name`; `ask_me` shows as "Ask me about..." and is hidden when blank)
- `offices.add_item(conn, user_id, kind, label, note="", link="") -> int`; `offices.delete_item(conn, user_id, item_id) -> bool`
- `offices.list_people(conn, viewer_id) -> list[dict]`, other cohorts first, then by last name and first name

- [ ] **Step 1:** Write failing tests:
  - `test_unsafe_links_rejected`: `javascript:alert(1)`, `ftp://x.org` and `github.com/me` raise `ValueError`
  - `test_platform_link_host`: `https://marcy.slack.com/team/U1` and `https://www.linkedin.com/in/ana` accepted; `https://slack.com.evil.org/x`, `https://evilslack.com/x` and a GitHub link under `linkedin` rejected
  - `test_unknown_platform_rejected`: `myspace` raises `ValueError`
  - `test_bad_contact_changes_nothing`: one good and one bad value raises `ValueError`; the earlier list remains
  - `test_only_one_main_contact`: main `slack`, then main `email`: only `email` is marked
  - `test_discord_is_text`: the username appears on the page and not inside an `href`
  - `test_login_email_not_shown`: a visitor's view of an office with no contacts does not contain the owner's login email
  - `test_ask_me_shown_only_when_filled`
  - `test_ninth_item_rejected`: 8 saved, the 9th raises `ValueError`
  - `test_cannot_delete_someone_elses_item`: returns `False`, item remains
  - `test_blank_contacts_hidden`: an office with no Discord name does not contain "Discord"
  - `test_unknown_office_is_404`: friendly page with status 404
  - `test_people_puts_other_cohorts_first`
- [ ] **Step 2:** Run `pytest tests/test_offices.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement, with routes `GET /people`, `GET /office/{user_id}`, `GET/POST /office/edit`, `POST /office/items`, `POST /office/items/{item_id}/delete`. Edit routes always use the logged-in user's id, never one from the form.
- [ ] **Step 4:** Run `pytest -v`. Expected: all PASS.
- [ ] **Step 5:** Commit: `Add simple offices`.

**Approved additions (owner, December 31).** New forms, including Task 3's, must carry the token from `src/csrf.py`. Entries can be edited (`offices.update_item`, `get_item`, `GET /office/items/{item_id}/edit`, `POST /office/items/{item_id}`), deleting asks first, contacts save through `POST /office/contacts`, each form has its own page (`/office/edit`, `/office/edit/skills`, `/office/edit/contacts`) so saving one can't lose typing in another, (templates `edit_base`, `edit_about`, `edit_skills` and `edit_contacts`, replacing `office_edit`), and each person lists a name once. Limits: introduction 300, "Ask me about" 120, name 40, description 300, link 200, Discord 40. Over-long text is refused and shown again, never cut. The 8-entry limit and duplicate rule hold under simultaneous saves. Edited names keep their capitals.

**Contacts change (owner, December 31).** Replaces the fixed platform list above. Main four: email, LinkedIn, GitHub, Slack. Plus up to 6 the person names (name 30, username 40, link 200): `offices.set_contacts(conn, user_id, values, custom, main)`, where `custom` is (name, value) pairs and `main` is a key such as `email` or `custom-1`. Profile links on LinkedIn, GitHub, Instagram and Steam must be profile pages, also when the contact's name contains the site's name; Slack links must be on slack.com. No check can prove whose profile it is or what is on it.

**Usability changes (owner, December 31).** "Additional contact methods" wording and count; filled active tab; Edit as a button and Delete set apart, still confirmed; web links show readable text with the site (encoded if not plain English) while pointing where they did; logged-in pages are sent with `Cache-Control: no-store`.

### Task 3: Post Board

**Files:** Create `src/posts.py`, `src/templates/{board,post,post_new}.html`, `tests/test_posts.py`. Modify `src/config.py`, `src/db.py`, `src/main.py`, `src/templates/office.html`.

**Interfaces:**
- Consumes: `offices.clean_link`, `current_user`, `make_user`
- Produces: tables `posts(id, author_id, type, title, body, topic, link, created_at, deleted, closed_at, helper_id)` and `replies(id, post_id, author_id, body, created_at, deleted)`
- `config.POST_TYPES = ("Ask for help", "Share work", "Share a resource", "Social")`; `config.TOPICS = ("Coding", "Data", "Mock interviews", "Career", "Projects", "Life and interests", "Other")`
- `posts.create_post(conn, author_id, *, type, title, body, topic, link="") -> int`
- `posts.list_posts(conn, viewer_id, *, type="", topic="", other_cohorts=False, author_id=None, archived=False, search="") -> list[dict]`, newest first, with author name, role and cohort
- `posts.get_post(conn, post_id) -> dict | None` (includes `replies`)
- `posts.add_reply(conn, post_id, author_id, body) -> int` (raises `posts.Gone` for a missing or deleted post, `cleaning.Invalid`, a `ValueError`, for bad text)
- `posts.delete_post(conn, post_id, user_id) -> bool`; `posts.delete_reply(conn, reply_id, user_id) -> int | None` (the post's id). Both work for the author or staff only, and removing twice is harmless.

- [ ] **Step 1:** Write failing tests:
  - `test_post_shows_author_and_cohort`: the board page contains both
  - `test_filters`: type and topic each return only matching posts
  - `test_other_cohorts_filter`: an Allagi viewer sees Telos and Artemis posts, not their own cohort's or staff's
  - `test_blank_title_rejected_and_body_kept`: title `"   "` gives 400 and the page still contains the typed body
  - `test_html_is_escaped`: title `<script>x</script>` appears as `&lt;script&gt;`
  - `test_cannot_delete_someone_elses_post` and `test_cannot_delete_someone_elses_reply`: return `False`, content remains
  - `test_staff_can_remove_anything`: a staff member deletes a fellow's post and a fellow's reply
  - `test_cannot_reply_to_deleted_post`: raises `posts.Gone`
- [ ] **Step 2:** Run `pytest tests/test_posts.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement, with routes `GET /board`, `GET /board/new`, `POST /board`, `GET /posts/{post_id}`, `POST /posts/{post_id}/replies`, `POST /posts/{post_id}/delete`, `POST /replies/{reply_id}/delete`, plus `GET` on both delete addresses for an "are you sure?" page. Limits: title 100, post 2000, reply 1000 characters. The same post or reply sent again within 60 seconds is saved once. Hide the other-cohorts filter for staff. Show the owner's recent posts on their office.
- [ ] **Step 4:** Run `pytest -v`. Expected: all PASS.
- [ ] **Step 5:** Commit: `Add post board and replies`.

### Task 3b: Feedback on the board (approved December 31)

Consistent names in the header and headings; filters folded into a "Filter posts" section with larger posts and previews; post authors remove replies on their posts (`deleted_by`, `deleted_at`); authors edit their posts (`posts.update_post`, `edited_at`, `GET`/`POST /posts/{post_id}/edit`). One commit each, then review.

For Task 4: `posts.Closed` and the `closed_at` check for editing already exist.

### Task 4: Solved requests, the archive and the helped count

**Files:** Create `tests/test_helped.py`. Modify `src/posts.py`, `src/main.py`, `src/templates/{post,board,office}.html`.

**Interfaces, produces:**
- `posts.mark_solved(conn, post_id, asker_id, helper_id) -> None` (raises `ValueError`)
- `posts.close_request(conn, post_id, asker_id) -> None` (no helper; raises `ValueError`)
- `posts.helped_count(conn, user_id) -> dict` with keys `total` and `other_cohorts`, counting different askers

- [ ] **Step 1:** Write failing tests:
  - `test_solving_raises_count`: a Data fellow helps an SWE fellow: `{"total": 1, "other_cohorts": 1}`
  - `test_same_person_counts_once`: two solved requests from one asker give total 1
  - `test_same_cohort_help`: `{"total": 1, "other_cohorts": 0}`
  - `test_helping_staff`: `{"total": 1, "other_cohorts": 0}`
  - `test_cannot_choose_self`, `test_helper_must_have_replied`, `test_only_asker_can_solve`, `test_only_help_requests_can_be_solved`: each raises `ValueError`
  - `test_solving_twice_keeps_first_helper`: the second call raises `ValueError`; the helper is unchanged
  - `test_closing_gives_no_credit`: closing without a helper archives the request and changes no count
  - `test_closed_request_rejects_replies`: `add_reply` raises `ValueError` after solving and after closing
  - `test_closed_requests_move_to_archive`: gone from `list_posts`, present with `archived=True`, and found by a word in its title or body
  - `test_deleted_request_keeps_credit`: count is the same after the asker deletes the request
  - `test_removing_the_helpers_reply_keeps_credit`: the count is the same after the asker removes that reply
  - `test_zero_is_hidden`: a new fellow's office does not contain "Helped"
- [ ] **Step 2:** Run `pytest tests/test_helped.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement, with routes `POST /posts/{post_id}/solve`, `POST /posts/{post_id}/close` (with a `GET` "are you sure?" page) and `GET /archive`. Office wording: `Helped 5 people, 3 from other cohorts`, using `1 person` for one.
- [ ] **Step 4:** Run `pytest -v`. Expected: all PASS.
- [ ] **Step 5:** Commit: `Add solved requests, archive and helped count`.

### Order to submission (owner, December 31)

Milestone 4; then demo data and a basic README (Task 5); profile pictures; the hallway, using the mockup's drawing code; offices with clickable objects; elevator search and fellow feedback; final testing and submission. Profile pictures are a must. If time runs short, trim the hallway's movement effects first.

**Security milestone (owner, January 1):** before profile pictures. Added `src/security.py` and `src/sessions.py`, no new packages. Details in the design under "Accounts, privacy and safety".

**Before the hallway:** read `docs/superpowers/visual-notes.md`. It records the visual direction and the handoff from `final-marcy-agora-mockup` (owner, January 1).

**Milestone 5 (owner, January 1):** keep `httpx` for now; replacing it with `httpx2` only if a fresh install fails. The seed always writes `demo.db`; `seed.seed` returns the new password, or `None` if already seeded. This replaces the signature and file list in Task 5: the README was rewritten for setup and workflows, and `style.css` was not changed. The demo is built in memory and copied into `demo.db` in one transaction with a `demo_seed` marker table, so a partial run saves nothing; databases with data and no marker are refused.

### Task 5: Try it out

**Deferred on January 1, see above. Originally, before the fresh-clone check (owner, December 31):** replace `httpx` with a pinned `httpx2` in `requirements.txt`, after confirming the package's publisher and getting the owner's approval. Update the package list in Global Constraints, then run `pytest`. Why: Starlette isn't pinned, so a later version could drop `httpx` support and break the tests.

**Files:** Create `src/seed.py`, `tests/test_seed.py`. Modify `README.md` (How to Run only), `src/static/style.css`.

**Interfaces, produces:** `seed.seed(conn, settings) -> None`, run with `python -m src.seed`

- [ ] **Step 1:** Write failing test `test_seed_covers_everyone`: at least 8 people, all three cohorts and all three roles, one solved cross-cohort request, every email ending in `@example.com`; a second run adds nobody.
- [ ] **Step 2:** Run it. Expected: FAIL. Implement, then run `pytest -v`. Expected: all PASS.
- [ ] **Step 3:** Write the How to Run steps, ending with `uvicorn src.main:create_default_app --factory --reload` (`create_default_app() -> FastAPI` loads settings and calls `create_app`).
- [ ] **Step 4:** Follow those steps in a fresh copy. In the browser, check at desktop and phone width: sign up, edit an office, post a request, reply from another cohort's account, solve it, see the count rise, and find the request in the archive.
- [ ] **Step 5:** Commit: `Add demo data and run steps`.

### Stop here

The owner uses it, follows one click from page to database, breaks `helped_count` and watches a test fail, explains it back, and writes the `ai/` notes in their own words. Piece 2 gets its own plan.

**Profile pictures (owner, January 1):** one per person in a `photos` table (`user_id`, `image`, `updated_at`), stored as a re-saved 512 by 512 JPEG. Rules in `src/photos.py`, pages in `src/photo_pages.py`. JPEG, PNG or WebP, 5 MB, 10,000 pixels a side and 50 million in all; 6 MB for the upload request only. Owners replace or remove their own; staff removal is deferred.

Framing (owner, January 1): `static/crop.js` previews the chosen file and sends `x`, `y` and `zoom` (1 to 4); `photos.framing` makes them safe and the server does the crop. Only the cropped square is stored.
