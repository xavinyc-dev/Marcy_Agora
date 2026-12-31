# Marcy Agora

A private social campus where offices are profiles, for Marcy fellows, staff and alumni. An independent project: the owner must be able to explain and defend the code, so keep it small and readable.

## Read first
- Design: `docs/superpowers/specs/2026-12-28-marcy-agora-design.md`
- Build plan: `docs/superpowers/plans/2026-12-28-early-version.md` (milestones 1-5 are its tasks 1-5)
- Visual reference: `final-marcy-agora-mockup`, in `../mockup/` outside this repo. The look is locked. Never edit the mockups.

## Milestones
These rules override any skill that says to keep going without pausing.

1. Before building, explain what will be built, what it should do, files and tables, decisions and tradeoffs, and how it will be tested. Wait for approval.
2. Then build it without asking about routine choices.
3. Run the tests, then have the `opus-reviewer` agent review the milestone. Fix valid findings within scope and rerun tests. Review again if a fix was large.
4. Commit locally.
5. Report in plain language: what was built; what the reviewer checked and found, by severity (say so if nothing); what was fixed; tests passed or failed; the code and SQL to understand; how page, server and database connect; how to try it; 2-3 interview questions. Include the next milestone's proposal and wait.

Review and models:
- Use the `opus-reviewer` subagent for milestone reviews. Keep routine implementation on the main model. Recommend switching to Opus directly for difficult architecture, security or hallway problems.
- Give the reviewer the approved requirements, changed files and test results. Evaluate its findings before applying fixes.
- Keep the final review summary short. Highlight important findings, fixes, test results and what the owner should understand. Include unresolved issues honestly.

## Testing
- Write the failing test first and watch it fail. Run `pytest` before every commit.
- Tests use temporary databases, never the real one.
- For visual work, use UI/UX Pro Max for usability, accessibility and responsiveness without changing the look, and check desktop and phone widths.
- Say when something was not tested.

## Security
- Everything except login and sign-up requires login. The server checks ownership.
- Hash passwords. Keep secrets and invite codes in `.env`, never in Git. The repo is public.
- Fictional people only, in code, tests and demo data.
- Use SQL parameters (`?`), never string-built queries. Escape user text.
- The plan's Global Constraints apply in full.

## Git and scope
- Work on the `early-version` branch. Commit only completed, tested work.
- No push, merge into main, or destructive Git command without explicit approval.
- Ask before adding a dependency or plugin not in the plan.
- Ask before changing scope or design. If the plan has a real problem, explain it and propose a fix first.
- Study Rooms wait until after the interview. Until then both hallway passages lead to office hallways with accurate signs.
- Keep small visual notes for the hallway phase in `docs/superpowers/visual-notes.md`.

## Interview prep
- Explain new ideas for a beginner. Ask the owner to explain the code back and correct mistakes clearly.
- After each milestone, remind the owner to write notes in `ai/` in their own words. Don't write them for the owner.

## Commit messages
- Use Conventional Commits, e.g. `feat(offices): add editable fellow profiles`.
- For implementation commits, the body says what changed, why, how the key parts work, tradeoffs and how it was verified. Keep it proportional.
- Before committing, check the staged files for secrets, private data, databases and `.venv`, and run `pytest`. Record only results actually seen.
- One coherent change per commit, ideally one per milestone. No vague subjects.
- After each commit, explain it for a beginner: message and hash, key files, what it does, main decision, test results, code and SQL to understand, and a `git show` example.
