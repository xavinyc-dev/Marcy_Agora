# Marcy Agora: design

Status: the smaller scope and the look (mockup `final-marcy-agora-mockup`) were approved by the project owner on December 29, 2026. The owner has minor look changes to go over when the campus is built. Due Tuesday, January 5, 9 AM ET.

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

It takes the form of a click-to-explore campus: hallways of office doors that fill the screen. People decorate their own offices, visit each other's, and meet on a shared post board.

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
4. Fellows can organize group study. For now that is a Social post on the board; Study Rooms come after the interview.
5. It is appealing, clear, short on text, easy to use, and works on phones and computers.

**Measures of success:** offices set up, posts made, requests solved, and people helped, both within and across cohorts. Cross-cohort help matters most, because that is the gap the brief describes.

## Not in this version

Study Rooms, door styles, private messages, live chat, video calls, avatars that walk around, image uploads other than a profile picture, email or phone notifications, editing replies, unlocks, leaderboards, a Slack integration beyond profile links, and staff tools beyond removing content.

**What would make this a failure even if it works:** people outside The Marcy Lab School can get in, personal information is exposed, or it becomes a second Slack with nothing in it.

## What people see

### Campus (home, after login)

A black-and-white marble hallway that fills the whole screen, with chrome trim and soft white light. The menu floats inside the scene.

- **Doors** are smoked glass and line both walls, six to a hallway. Each opens someone's office. A nameplate shows their name and cohort. There are no door numbers. All doors share a few ready-made designs.
- **The Post Board** is projected onto black marble, centered at the end of every hallway with clear space around it. It features one open help request, then recent posts, with post categories, **View all posts** and **New post**.
- **Two passages**, one on each side of the board, lead around a corner to the next hallways. A lit sign above each says where it goes, and every hallway has a way back to the Main Hallway. In the mockup one leads to Study Rooms. Until Study Rooms are built, both lead to office hallways.
- **One elevator**, in a side-wall alcove past the last door on the right, opens search. A plant in the matching alcove keeps the hall balanced.
- **Your own office** is the first door. After it, hallways mix cohorts and offices from other cohorts come first. More hallways appear as people join.
- **Moving around:** click a nameplate, use the arrow keys, or on a phone tap **Left doors** and **Right doors** or drag. The elevator and the Search button jump straight to an office or post. Every place is a real link that works with a keyboard and has its own address.

**Search** covers people, skills, hobbies, cohorts and posts in one box. Results are grouped and show why each one matched. Before you type, it offers things to browse, such as cohorts, skills people can teach and hobbies.

### Office (profile)

- Profile picture, ideally a headshot, so people can match a face to a name. It appears wherever a person does: their office, search results, posts and replies. Optional; without one, the person's initials are shown.
- Name, role (fellow, alumni or staff), cohort for fellows and alumni, and a short intro. A fellow's role reads "SWE Fellow" or "DA Fellow", from their cohort (owner, December 31).
- **Helped count:** "Helped 5 people, 3 from other cohorts." It counts different people, so helping the same person twice counts once. It comes from solved help requests and can't be edited by hand. At zero, it is hidden. Staff have no cohort, so their office leaves out the "from other cohorts" part (owner, December 31).
- **"Ask me about..."**: one line that gives visitors an easy opener.
- **Contacts** beside the name: email, LinkedIn, GitHub and Slack, plus up to 6 more the person names, such as Discord, Instagram, Steam or a portfolio, each a username or a link (changed by the owner, December 31). Known social icons are drawn for names that match; others get a plain link icon. All are optional and only filled ones appear. The one they check most is marked. They don't count toward the 8 objects. The form says that everyone logged in can see them.
- One theme, black and white like the campus.
- **Up to 8 objects.** A person picks an interest or skill, chooses one of the drawn items that go with it, names it, and places it in a free spot. Gaming, for example, offers an arcade machine, a game controller, a custom PC and a chess set. A removed item can always be added back and looks the same.
- Items sit in fixed spots: the floor on the left, two wall spots, the bookshelf, the floor beside it, both sides of the desk, the computer screen and the window sill. Each spot holds one item, and only items that fit are offered.
- Each object has a name, a short note, an optional link and one type: **can teach**, **learning**, **working on** or **hobby or interest**.
- Interests reflect fellows' real lives: gaming, coding, data, music, art, photography, film and content creation, sports, skating, cooking, fashion, makeup, reading, travel and business. If nothing fits, **Something else** offers a framed icon, a neon sign with the person's own words, or a trophy.
- The owner's recent posts.

Every object means something. Decorating the office is how someone fills in their profile. Clicking an object opens its note. Object names appear on hover or keyboard focus, and **Show names** shows them all.

### Post Board

- Post types: **Ask for help**, **Share work**, **Share a resource**, **Social**.
- Each post has a title, body, topic, optional link, and the author's picture, name, cohort and role. The picture and name link to their office. Replies show the same author details.
- Topics: Coding, Data, Mock interviews, Career, Projects, Life and interests, Other.
- Filters: type, topic, and "from other cohorts."
- Replies are one level deep.
- On a help request, the author can mark it solved and choose who helped from the people who replied. They cannot choose themselves. This is what raises the helper's count.
- The author can also close a request without choosing a helper. Solved and closed requests take no new replies, move to a searchable **Archive**, and stay readable by everyone logged in.
- Authors can delete their own posts and replies. A post's author can also remove other people's replies on it. Staff can remove any post or reply. Deleting asks first, hides the row and records who removed it and when.
- Authors can edit their post's title, body, topic and link, but not its type. The original date stays and an "Edited" date appears. Solved and closed requests can't be edited. Removing a reply or post never takes away a helper's credit (owner, December 31).
- Titles hold 100 characters, posts 2,000 and replies 1,000. Longer text is refused and kept in the box, never cut.
- Sending the same post or reply twice within a minute saves it once.

## Connections (owner, December 31)

| Metric | Meaning | Status |
|---|---|---|
| **Helped** | Different people whose help requests you solved. Unchanged. | Built |
| **Connected with** | Different people you have talked with on a thread | Planned, only if time allows after the core experience and design |
| **Collaborated with** | People you did something with, possibly confirmed by both | Future |

Connected with: a connection is a reply by one person on another's post, and counts for both. All post types and topics. Each person counts once across every thread. Own replies and removed replies don't count. The cross-cohort part counts only when both cohorts are known. Hidden at zero.

Offices show no post totals, reply totals or leaderboards.

## Names

The header reads **Campus**, **My Office**, **Community Directory** and **Post Board**, and pages use the same names (owner, December 31). The mockup calls its elevator search "Directory"; settle that name in the campus phase.

## Themes (planned, not built)

Approved by the owner, December 31. Nothing here is built before the campus, and extra styles come after January 5.

| Setting | Controls | Stored in | Default |
|---|---|---|---|
| Site style | How you see the campus and pages | `users.site_theme` | Modern / Futuristic |
| Office style | A room's architecture | `users.office_theme` | Modern / Futuristic |
| Office atmosphere | Window view and lighting, chosen by the owner | `users.office_atmosphere` | City dusk |

- Inside someone's office the owner's style and atmosphere apply to the room. The header, forms and pop-up notes keep the viewer's site style. Visiting never changes a saved preference.
- The atmospheres are the mockup's room themes: City dusk, Golden hour, Daylight, Forest, Harbor and Terracotta.
- Candidate styles: Modern / Futuristic (the approved mockup, and the default), Classic (wood and warm brass), Minimalist, Art Deco, Industrial. Build in that order.
- One set of pages. A theme is a set of CSS variables plus its own artwork. No artwork is copied in without known usage rights.
- The server refuses unknown values when saving and shows the default for a missing or unknown stored value.
- Choosing individual walls, floors and furniture comes later than whole styles.
- Animation respects reduced motion, and every style keeps readable contrast.

## If we're ahead

- **Wave:** one click to say hi. The other person sees who waved and can wave back. One wave per person per day.
- **Extra office themes.**
- **What's new**, opened from the menu: waves, new replies to your posts, and help requests nobody has answered yet, oldest first.

## After the interview

### Door styles

People choose their door's finish, color, light and artwork from small sets.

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
- **Art** is CSS and SVG, with Lucide icons (free to use under the ISC license). Lucide has no company logos, so the social icons need another source whose terms allow it. The hallway's large surfaces are drawn once and then only moved, because redrawing them made the first mockup slow.
- **The Marcy logo** is approved for use (project owner, December 29).
- **Modules in `src/`:** `main.py` (starts the app), `db.py` (tables and connection), `auth.py`, and one module each for `offices` and `posts`. Rules such as "you can't choose yourself as the helper" live in functions that can be tested without a browser.

### Accounts, privacy and safety

- Everything except the login and sign-up pages requires login.
- Sign-up needs an invite code. Fellows, alumni and staff have different codes, so nobody can simply claim to be staff.
- Everyone gives a first and a last name, so people can tell who is who. Names use letters from any language, spaces, hyphens, apostrophes and periods. Extra spaces are removed and accents are saved one way. A name typed all in one case gets ordinary capitals; mixed capitals stay as typed.
- Fellows choose their cohort at sign-up and can't change it later, so cross-cohort counts stay honest.
- Repeated wrong passwords or invite codes are slowed down, so they can't be guessed quickly.
- A new password needs at least 8 characters, a capital letter, a number and a symbol. Common passwords and ones containing the person's name or email are refused.
- Passwords are stored hashed, never as plain text. Secrets and codes live in `.env`.
- People can edit or delete only their own things, and the server checks this.
- Every form carries a secret token, so another website can't send one as you.
- Each office text field has a length limit. Longer text is refused and shown again, never cut short.
- Profile pictures must be JPEG, PNG or WebP, up to 5 MB. The server checks that the file really is an image, then crops it square (the person can move and zoom a preview first; owner, January 1), shrinks it and saves a fresh copy, which removes hidden data such as location. Pictures are visible only after login, are never committed to the repo, and can be replaced or removed by their owner.
- Links must start with `http://` or `https://`. Links for a named platform must point to that platform's own site, so a LinkedIn icon can't open something else. User text is always escaped.
- The public repo and demo contain **made-up people only**.

**Before real fellows use it** (not needed for the January 5 demo): Marcy's permission, secure hosting with backups, email checks, password reset, invite codes that can be changed if they leak, a way to delete your account, a way for staff to remove someone who shouldn't have access, and simple community rules.

Known gaps from the accounts review, to fix before hosting:

- Sign-up and login blocking count per network address (5 wrong codes, 50 wrong logins), so people on one campus network can block each other. A hosting proxy that hides real addresses would make everyone share these limits; passing real addresses on is required before hosting.
- No account disabling, password change or recovery. Password-hash settings should be stronger and stored with each hash. No retention rule for removed content, failed tries or logs.

Fixed January 1 (security review):

- A try is counted before it is checked, so simultaneous guesses can't pass the limit. Login allows 5 wrong tries per email and address, 20 per email and 50 per address in 15 minutes.
- Logins are rows in a `sessions` table. Logout deletes the row, a login ends after 14 days, and a cookie from another database doesn't work.
- Weak `SECRET_KEY` and invite codes are refused at start. Requests over 1 MB are refused before forms are read; the picture upload address alone allows 6 MB.
- Security headers on pages, files and refusals (an unexpected server error is a bare message without them). `APP_ENV=production` makes the cookie HTTPS-only.

Edge cases noted for later:

- A forgotten password can't be reset. The owner wants this added.
- Email addresses aren't checked, so someone with a code could use another person's.
- Staff can't remove an abusive account or someone's picture, and there are no community rules yet. Staff removal of pictures waits for a separate talk about moderation (owner, January 1).
- A leaked invite code is changed in `.env`, followed by a restart. Accounts already made remain.
- Alumni type their cohort, so different spellings count as different cohorts. Settle before counting cross-cohort help.
- Two people can have the same name. Cohort and pictures tell them apart.
- All-capital initials such as TJ are saved as Tj at sign-up. Editing the name keeps the capitals as typed, so people can correct this.
- There is no filter for offensive words. Skipped for the demo; reconsider with real users.
- Accounts made before a rule was added aren't rechecked.
- The common-password list is short, so some guessable passwords pass. Scripts without capital letters can't meet the capital rule alone.
- Idea for after January 5: replace shared invite codes with a one-time link for each person's email, sent by staff. It needs hosting and Marcy's permission to use the email list.
- A few real names are refused: those needing an invisible joiner (some Persian and Sinhala names) or unusual punctuation, such as a middle dot or a special hyphen.
- Lookalike letters from other alphabets, heavily stacked accents and words like "Staff" in a name are still accepted. Stacked accents could overflow nameplates in the hallway.
- The name rules don't apply to the alumni cohort, which can still be invisible or misleading.

### Easy for everyone

Every object and social icon has a text label that screen readers and keyboard users get, text stands out clearly from its background, everything works with a keyboard, and animations respect the device's reduced-motion setting.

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
- staff can remove posts, and fellows can't remove other people's
- social links: blank ones are hidden, and links to the wrong site are rejected
- the helped count: repeat help counts once, and cross-cohort help is counted correctly
- profile pictures: fake or oversized files are rejected, and hidden data is removed

Then 2 or 3 fellows, at least one from another cohort, try it while we watch: find someone who can teach a skill, decorate an office, and post a request.

**Counting success:** a few short SQL queries, written by the project owner, count offices set up, posts, solved requests, and help within and across cohorts.

## Build order

| Piece | Work | Target |
|---|---|---|
| 1. Early version | Accounts, simple offices, Post Board, replies, solved requests, helped count, made-up people | Dec 29-30 |
| 2. Offices | Profile pictures, social icons and clickable objects, with one theme | Dec 31 |
| 3. Campus | Hallways, passages, projected board, elevator and search | Jan 1-2 |
| 4. Feedback | Fellows try it, then we fix what they find | Jan 2-3 |
| 5. Ship | README, `ai/` notes, build log, check on a fresh clone | Jan 4 |
| Submit | Post the GitHub link | Jan 5, 9 AM |

The project owner uses, reviews and explains each piece before the next one starts.

**If we're ahead**, in this order: Wave, extra office themes, What's new.

**If we fall behind:** offer fewer objects first, then simplify the hallway's movement and effects. Accounts, offices, profile pictures, the campus, the board and the helped count stay.

The submission is the GitHub repo, runnable from the README, with made-up demo accounts, screenshots and a short screen recording for anyone who doesn't run it. Hosting it online is a bonus to consider on Jan 3, not a requirement.

## Left to the builder

Exact colors, object set, page wording and table layout, within the rules above and the approved mockup, `final-marcy-agora-mockup`.
