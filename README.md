# Marcy Agora

A private social campus for Marcy fellows, staff and alumni, where your office is your profile.

**Marcy Agora is a personal fellowship project. It is not an official Marcy Lab School product.**

Built so far: accounts, offices with profile pictures, a Community Directory and a Post Board. The hallway from the approved design and campus-wide search are not built yet. Every person in the demo data and tests is made up.

## What you can do

1. **Sign up** with an invite code. The code decides whether you are a fellow, alumni or staff.
2. **Set up My Office:** a picture you can move and zoom before uploading, an introduction, an "Ask me about" line, contacts, and up to 8 skills and interests.
3. **Browse the Community Directory** to find people, with other cohorts listed first.
4. **Use the Post Board:** ask for help, share work or a resource, or post something social, and reply.
5. **Finish a help request:** on your own open request, choose who helped and press **Mark solved**, or close it without a helper. It moves to the Archive, and the helper's office shows how many people they have helped.

---

## Stakeholder & Business Problem

> **DELETE THIS BOX:** Lead with people, not tools. In 3–5 sentences: who has the problem, what it costs them (time, money, missed help, outages, errors), and how you know. If you talked to real users or a stakeholder, say who (role, not name) and what they told you. Building a product? Name the **end user**: the people who use it directly or are affected by it. Doing an analysis? Name the **stakeholder** and the decision your analysis supports.

**Who it's for:** [The stakeholder or end user, e.g., "fellows in the newest cohort who need help with setup"]

**The problem:** [What's hard or broken for them today, in plain words]

**Why it matters:** [The cost of the problem: time, money, risk, missed opportunities]

**What I learned from users or stakeholders:** [Who you talked to (roles), what they said, and what you changed because of it. If you didn't talk to anyone, write the two questions you would ask them.]

---

## Methodology

> **DELETE THIS BOX:** How you built the product or ran the analysis, step by step. An interviewer should be able to follow your process without reading code. Include the decisions you made and the alternatives you didn't choose.

**Approach:** [In 2–3 sentences, how the project works, from input to result]

**Steps:**
1. [e.g., Talked to 4 fellows from two cohorts and picked one problem]
2. [e.g., Wrote a short spec, then asked AI for a plan before any code]
3. [e.g., Built the smallest version: posting a question and matching it to someone]
4. [e.g., Tested it, found what the AI got wrong, fixed it]

**Tools and data:**
| Tool, library or data source | What I used it for |
|---|---|
| [e.g., Python, FastAPI / pandas, Tableau] | [e.g., the API / cleaning and analysis] |
| [e.g., Claude Sonnet] | [e.g., planning, first drafts of functions and tests] |
| [Data source, if any] | [Where it came from and how big it is] |

**Key decisions and trade-offs:**
| Decision | What I chose | What I didn't choose, and why |
|---|---|---|
| [e.g., What to build first] | [e.g., Question matching] | [e.g., Chat and events: users asked for help most] |
| [e.g., Storage] | [e.g., SQLite] | [e.g., Postgres: more setup than this size needs] |

---

## Takeaways

> **DELETE THIS BOX:** What the stakeholder or end user gets out of this, what it can't do yet, and what's next. For a **product**: what it lets people do now, and any result (people used it, time saved, questions answered). For an **analysis**: your top findings in plain words, what you recommend, and how confident you are. Use a number wherever you honestly can.

- **Stakeholder / End User Impact**
  - [Finding or outcome 1, with a number if you have one, e.g., "Matched 12 questions to fellows in other cohorts in the first week"]
  - [Finding or outcome 2]
  - [Recommendation or next action for them]
  - [How you know: tests, results or user feedback. See [Testing & Verification](#testing--verification).]
- **Limitations**
  - [What it doesn't do yet]
  - [What you haven't tested or verified]
  - [What you suspect but haven't confirmed, e.g., "may slow down past a few hundred users; not load-tested"]
- **Next Steps**
  - [The first thing you'd do next, and why that first]
  - [The second thing]

---

## How to Run

**Requirements:** Git and Python 3.11 or newer (check with `python3 --version`). Tested only with Python 3.14 on macOS, not on Windows or Linux.

### 1. Get the code and install

The app is on the `early-version` branch until it is merged into `main`.

```bash
git clone -b early-version https://github.com/xavinyc-dev/Marcy_Agora.git
cd Marcy_Agora

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
# On Windows, type "py" wherever these steps say "python3".

pip install -r requirements.txt
```

### 2. Add your settings

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Open `.env` and fill in all four values. `SECRET_KEY` signs the login cookie; make one with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

The app refuses to start with short or repetitive values: `SECRET_KEY` needs at least 32 characters, and each invite code at least 12, not mostly the same one. That check is basic, so use the generators rather than words of your own. `python -c "import secrets; print(secrets.token_urlsafe(16))"` makes a code.

`FELLOW_CODE`, `ALUMNI_CODE` and `STAFF_CODE` are the invite codes. Choose three different ones. Never commit `.env`.

### 3a. Try the demo

```bash
python -m src.seed
DB_PATH=demo.db uvicorn src.main:create_default_app --factory --reload
```

In Windows PowerShell, use `$env:DB_PATH="demo.db"` and then run the `uvicorn` command on its own line. The setting lasts until you close the window or run `Remove-Item Env:DB_PATH`.

The first command makes eight invented people with posts and replies, and **prints one password for all of them. It is shown only once.** Open <http://127.0.0.1:8000> and log in as `juniper.vale@example.com`, who has helped people, or `priya.lantern@example.com`, who has an open help request.

The demo is saved all at once, so an interrupted run leaves no partial data: just run it again. To start over, or if you never saw the password, stop the demo server, rename `demo.db` to a name you haven't used yet, then run `python -m src.seed` again:

```bash
mv -i demo.db demo-old.db        # -i asks before replacing a file. Windows: ren demo.db demo-old.db
```

### 3b. Or start with an empty app

```bash
uvicorn src.main:create_default_app --factory --reload
```

This uses `agora.db` unless you set `DB_PATH`. Open <http://127.0.0.1:8000> and sign up with one of your invite codes.

Each database keeps its own logins, so switching between the demo and your own asks you to log in again.

### Production mode

This project runs locally. **Do not host it with real people's information yet** (see below). For a hosted demo with made-up data, set `APP_ENV=production` in the host's settings and serve the app over HTTPS without `--reload`. The login cookie is then sent only over HTTPS, and browsers are told to keep using HTTPS. Leave it unset locally, or you can't stay logged in over `http://`.

### Security: what is done and what is not

Done: hashed passwords, limits on guessing, logins that end on the server at logout, form tokens, request size limits, security headers, and checked, re-saved profile pictures that only people who are logged in can see. A login lasts 14 days at most.

Not done, and needed before real use:

- Password reset, account recovery, changing a password and email checks.
- Staff removing someone else's picture. An owner can replace or remove their own; for anything else, whoever runs the app has to delete the row from `photos`.
- Disabling or deleting an account, and ending all of one person's logins.
- Stronger password-hash settings, stored with each hash so old passwords keep working.
- A retention rule for removed posts and replies (hidden, not erased), failed-login records and server logs.
- Removing a picture deletes its row, but its bytes can stay in unused space in the database file until it is reused.
- Hosting: connection and time limits, a memory check with the largest allowed pictures, HTTPS, a proxy that passes on visitors' real addresses (without them, everyone shares one address, so a few wrong tries by anyone can block sign-up and login for all), private storage, encrypted backups with a tested restore, and deleting rows from `sessions` after a restore.
- People on one network, such as a campus, share an address: 50 wrong logins from it in 15 minutes pause login for all of them (5 wrong invite codes pause sign-up). People already logged in are not affected.
- No limit on how many accounts a leaked invite code can make, or on how much one account can post.
- Marcy's permission and community rules.

### 4. Run the tests

```bash
pytest
```

The tests use temporary databases. One `StarletteDeprecationWarning` about `httpx` is expected; it does not fail any test.

Profile pictures accept JPEG, PNG or WebP up to 5 MB. Pictures made on a wide-colour screen may look slightly less vivid, because colour profiles are removed with the other hidden details.

---

## Testing & Verification

> **DELETE THIS BOX:** Interviewers will ask "How do you know it works?" Answer it here. It's fine if AI helped you write tests, **as long as you can explain each one**: what it checks, why that matters, and what would break if the code were wrong. List your most important checks below and put the full detail in [`ai/validation.md`](ai/validation.md).
>
> - **SWE:** test functions and endpoints with normal input, bad input and edge cases (empty, missing, duplicate, very large).
> - **DA:** test your data and results: row counts, no unexpected missing values, valid ranges, no duplicate IDs, totals that match the source, a hand-checked calculation.

| What I checked | How (test or inspection) | Why it matters |
|---|---|---|
| [e.g., Empty input returns an error, not a crash] | [Test: `tests/test_app.py::test_empty_input`] | [Users will submit blank forms] |
| [e.g., No duplicate fellow IDs after cleaning] | [Test: `tests/test_data.py::test_no_duplicate_ids`] | [Duplicates would double-count people] |
| [e.g., Summary numbers match the raw file for one day] | [Inspection: compared by hand] | [Proves the grouping logic is right] |

**What isn't tested yet:** [Be honest. Interviewers respect this.]

---

## AI Use Throughout the Project

> **DELETE THIS BOX:** A short summary here; the detail lives in the [`ai/`](ai/) folder. Interviewers want to see that you **directed** the AI, **checked** what it produced and can **explain** the result. Name your tools and models.

**Tools and models:** [e.g., Claude Code with Sonnet for building; Opus for planning; ChatGPT for a second opinion on one bug]

**How I worked with AI:** [2–3 sentences. Full workflow: [`ai/workflow.md`](ai/workflow.md)]

**Why these tools:** [1–2 sentences. Full comparison: [`ai/model-comparison.md`](ai/model-comparison.md)]

**What AI got wrong, and how I caught it:** [One specific example. More in [`ai/validation.md`](ai/validation.md)]

**What I wrote or decided myself:** [The parts you own: the problem, the design, key decisions, specific code or analysis]

---

## Repo Structure

```
Marcy_Agora/
├── README.md
├── LICENSE
├── requirements.txt       # Python packages
├── .env.example           # Names of the settings, no real values
├── .gitignore
├── CLAUDE.md              # Rules the AI follows on this project
├── .claude/agents/        # The independent reviewer
├── pytest.ini
├── ai/                    # How AI was used, compared and checked
├── docs/superpowers/      # Design, build plan and visual notes
├── src/
│   ├── main.py            # Starts the app; sign-up, login and office pages
│   ├── board_pages.py     # Post Board pages
│   ├── web.py             # What every page uses: database, user, templates
│   ├── db.py              # Tables and connection
│   ├── auth.py            # Accounts and passwords
│   ├── offices.py         # Profiles, contacts and skills
│   ├── photos.py          # Checks, re-saves and stores profile pictures
│   ├── photo_pages.py     # Picture upload, removal and viewing pages
│   ├── posts.py           # Posts, replies, solving and the helped count
│   ├── cleaning.py        # Tidies typed text
│   ├── csrf.py            # Stops other sites sending forms
│   ├── sessions.py        # Who is logged in
│   ├── security.py        # Request size limit and security headers
│   ├── config.py          # Settings, cohorts and topics
│   ├── seed.py            # Made-up demo data
│   ├── templates/         # HTML pages
│   └── static/            # Styling
└── tests/                 # pytest
```

---

## Author

**[YOUR NAME]** · [LinkedIn URL] · [Portfolio URL, optional]

Built as part of The Marcy Lab School Fellowship. Licensed under the [MIT License](LICENSE).
