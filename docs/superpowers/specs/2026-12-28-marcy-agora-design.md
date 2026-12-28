# Marcy Agora: design

Status: draft, updated with the project owner's first review. Items marked *proposed* need the owner's yes. Due Tuesday, January 5, 9 AM ET.

## The problem

Marcy fellows want to connect across cohorts, but they can't tell who is who, how to reach them, or what others are interested in until they meet. The hardest part is starting that first conversation.

**Who it's for:** fellows first, plus staff and alumni. This is the first year with several cohorts at once: two Software Engineering (Allagi and Telos) and one Data Analytics (Artemis).

**Why not just Slack or Discord (project owner's reasons):** not everyone has Discord, usernames don't show who someone is, not everyone checks Slack often, and finding a particular fellow on Slack means digging through channels.

What we heard (from past conversations and the project owner's own experience; the build log should separate the two):

- Class times differ, and SWE and DA are often in the building on different days.
- On Discord it is hard to tell which username belongs to whom, or whether someone is there at all.
- Slack replies can be slow because people are not always on or notified.
- People tend to stay in their own groups.
- Fellows like to collaborate, help each other and compete.
- Alumni are hard to reach.
- When stuck, many fellows try AI or Google first. Help here must offer what those can't: a person.

## What we're building

A collaborative, social virtual space where everyone's office is their profile, and people can socialize, share and help each other across the whole program.

It takes the form of a click-to-explore campus. People decorate their own offices, visit each other's, and meet on a central post board and in study rooms.

**How it differs from Slack and Discord:** those are where people talk. This is how you find out who to talk to, and why.

| | Slack and Discord | Here |
|---|---|---|
| Finding someone | You need their name, username or channel | Browse by face, cohort, skill or hobby |
| Knowing someone | A short profile | An office they decorated themselves |
| Starting to talk | A cold message | Something in their office to ask about |
| Asking for help | Gets buried as new messages arrive | Stays open until solved, then is archived |
| Crossing cohorts | People tend to stay in their own channels | Other cohorts are shown first |
| Who it's for | Any team or community | Made for Marcy |

## Goals

The main goal: fellows and Marcy staff can find each other, find help and start conversations with less stress and anxiety.

1. People can show off their interests, hobbies, skills and socials in a space of their own.
2. Anyone can learn who someone is and how to reach them in under a minute.
3. A fellow can ask for help, get replies in a thread, and close it when they're done. The closed thread stays as an archive to look back on.
4. Fellows can organize and join group study sessions.
5. It is appealing, clear, short on text, easy to use, and works on phones and computers.

**Measures of success:** offices set up, posts made, requests solved, and people helped, both within and across cohorts. Cross-cohort help matters most, because that is the gap the brief describes.

## Not in this version

Private messages, live chat, video calls, avatars that walk around, image uploads other than a profile picture, email or phone notifications, editing posts after publishing, unlocks, leaderboards, a Slack integration beyond profile links, and staff tools beyond removing content.

**What would make this a failure even if it works:** people outside The Marcy Lab School can get in, personal information is exposed, or it becomes a second Slack with nothing in it.

## What people see

### Campus (home, after login)

An illustrated campus with clickable places: Post Board, Study Rooms, My Office, and hallways of offices. Hallways mix cohorts, and offices from other cohorts come first. Search by name, skill or interest, and filter by cohort or role. The layout becomes a simple stacked list on phones, and every place is a real link that works with a keyboard.

The campus also shows **what's new for you**: new replies to your posts, and help requests nobody has answered yet, oldest first.

### Office (profile)

- Profile picture, ideally a headshot, so people can match a face to a name. Optional; without one, the person's initials are shown.
- Name, role (fellow, alumni or staff), cohort for fellows and alumni, and a short intro.
- **Helped count:** "Helped 5 people, 3 from other cohorts." It counts different people, so helping the same person twice counts once. It comes from solved help requests and can't be edited by hand. At zero, it is hidden.
- **"Ask me about..."**: one line that gives visitors an easy opener.
- **Wave** (*proposed*): one click to say hi. The other person sees who waved on their campus page and can wave back. One wave per person per day.
- Contact: email, LinkedIn, GitHub, Slack profile link, Discord username, and which one they check most. All optional; blank ones are hidden. The form says that everyone logged in can see them.
- A theme, chosen from a small set.
- Up to 8 objects, chosen from a built-in set and placed in fixed spots. Each has a label, a short note, an optional link and one type: **can teach**, **learning**, **working on** or **hobby or interest**.
- Objects and themes reflect fellows' real lives: gaming, content creation, entrepreneurship, photography, skating, art, fashion, music, makeup, sports, cooking, reading, coding and data. If nothing fits, people can make their own object with any emoji and label.
- The owner's recent posts.

Every object means something. Decorating the office is how someone fills in their profile. Clicking an object opens its note.

### Post Board

- Post types: **Ask for help**, **Share work**, **Share a resource**, **Social**.
- Each post has a title, body, topic, optional link, and the author's picture, name, cohort and role. The picture and name link to their office. Replies show the same author details.
- Topics: Coding, Data, Mock interviews, Career, Projects, Life and interests, Other.
- Filters: type, topic, and "from other cohorts."
- Replies are one level deep.
- On a help request, the author can mark it solved and choose who helped from the people who replied. They cannot choose themselves. This is what raises the helper's count.
- The author can also close a request without choosing a helper. Solved and closed requests take no new replies, move to a searchable **Archive**, and stay readable by everyone logged in.
- Authors can delete their own posts and replies. Staff can remove any post or reply.

### Study Rooms

- Anyone can create a session: title, topic, description, start time, location or meeting link, and number of seats.
- Others can join or leave. A full session can't be joined. The host holds one seat.
- Meeting links are shown only to people who joined.
- Past sessions drop off the main list. Hosts can cancel.
- Times are shown in Eastern Time.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| Click to explore | Realistic in the time left and works on phones; less game-like | **Chosen by the project owner** |
| Walk a character around campus | More immersive, but movement and art take time from offices and help | Not now; could reuse the same data later |
| Live multiplayer world | Most exciting, but hardest to build and feels empty with few people online | No |

Earlier ideas set aside: a "free now" help finder, a directory, cohort bingo, a daily guessing game, and a town of skill swaps. The guessing game and unlocks are the best candidates for later.

## How it's made (Claude's proposals)

- **Python, FastAPI, Jinja templates, SQLite, and plain HTML, CSS and JavaScript.** This fits the template repo, has no separate frontend build, and is small enough to read and explain. React would suit richer interaction but adds a second toolchain.
- **Art** is CSS, SVG and emoji, so there are no assets to source or license.
- **Modules in `src/`:** `main.py` (starts the app), `db.py` (tables and connection), `auth.py`, and one module each for `offices`, `posts` and `rooms`. Rules such as "a full session can't be joined" live in functions that can be tested without a browser.

### Accounts, privacy and safety

- Everything except the login and sign-up pages requires login.
- Sign-up needs an invite code. Fellows, alumni and staff have different codes, so nobody can simply claim to be staff.
- Fellows choose their cohort at sign-up and can't change it later, so cross-cohort counts stay honest.
- Repeated wrong passwords or invite codes are slowed down, so they can't be guessed quickly.
- Passwords are stored hashed, never as plain text. Secrets and codes live in `.env`.
- People can edit or delete only their own things, and the server checks this.
- Profile pictures must be JPEG, PNG or WebP, up to 5 MB. The server checks that the file really is an image, then crops it square, shrinks it and saves a fresh copy, which removes hidden data such as location. Pictures are visible only after login, are never committed to the repo, and can be replaced or removed by their owner.
- Links must start with `http://` or `https://`. Slack links must point to a `slack.com` address. User text is always escaped.
- The public repo and demo contain **made-up people only**.

**Before real fellows use it** (not needed for the January 5 demo): Marcy's permission, secure hosting with backups, email checks, password reset, invite codes that can be changed if they leak, a way to delete your account, a way for staff to remove someone who shouldn't have access, and simple community rules.

### Easy for everyone

Every object has a text label as well as its picture, text stands out clearly from its background, everything works with a keyboard, and animations respect the device's reduced-motion setting.

### When things go wrong

Bad or missing input shows a clear message and keeps what the person typed. Missing pages show a friendly not-found page. Empty places suggest a first action.

## Testing

Automated tests cover:

- login is required, and invite codes assign the right role
- people can't edit or delete each other's content
- unsafe links are rejected
- the 8-object limit
- filters, especially "from other cohorts"
- closed requests move to the archive and reject new replies
- marking a request solved, including rejecting yourself as helper
- full, past and cancelled sessions, and hidden meeting links
- staff can remove posts, and fellows can't remove other people's
- new replies and unanswered requests appear on the campus
- the helped count: repeat help counts once, and cross-cohort help is counted correctly
- profile pictures: fake or oversized files are rejected, and hidden data is removed

Then 2 or 3 fellows, at least one from another cohort, try it while we watch: find someone who can teach a skill, decorate an office, and post a request.

**Counting success:** a few short SQL queries, written by the project owner, count offices set up, posts, solved requests, and help within and across cohorts.

## Build order

| Piece | Work | Target |
|---|---|---|
| 1. Early version | Accounts, simple offices, Post Board, replies, solved requests, helped count, made-up people | Dec 28-29 |
| 2. Offices | Profile pictures, themes and clickable objects | Dec 30 |
| 3. Campus | Illustrated campus, search and what's new | Dec 31 |
| 4. Study Rooms | Group sessions | Jan 1 |
| 5. Feedback | Fellows try it, then we fix what they find | Jan 2-3 |
| 6. Ship | README, `ai/` notes, build log, check on a fresh clone | Jan 4 |
| Submit | Post the GitHub link | Jan 5, 9 AM |

The project owner uses, reviews and explains each piece before the next one starts.

**If we fall behind:** Study Rooms become a "Study session" post type on the board. Next to go is profile picture upload, leaving initials. Offices, the campus, the board and the helped count stay.

The submission is the GitHub repo, runnable from the README, with made-up demo accounts, screenshots and a short screen recording for anyone who doesn't run it. Hosting it online is a bonus to consider on Jan 3, not a requirement.

## Left to the builder

Exact colors, themes, object set, page wording and table layout, within the rules above.
