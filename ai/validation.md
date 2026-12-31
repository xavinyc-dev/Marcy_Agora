# AI Validation

## What the AI got wrong

| What the AI produced | What was wrong or risky | How I caught it | What I changed |
|---|---|---|---|
| **Security issue:** Signup and login with no length limits | Someone could make the database store huge text | Opus identified the missing input limits during review | Sonnet added the limits and tests under the workflow I approved |
| **Bug:** Name check that allowed invisible characters | Names could contain invisible or strange characters | Sonnet found some after I asked about edge cases, then an Opus review found more passing validation | I approved the name rules. Sonnet updated name validation and added tests |
| **Improvement I requested:** Names saved as typed | Users could enter names with unusual capitalization | I asked about data cleaning and normalization | Added more normalization during sign-up to add consistency to the names |
| **Bug:** Home page showed the role lowercased | It looked unfinished | I noticed it myself when testing | Made it so it is capitalized on the page only |
| **New requirement:** Only one name field | Sign-up should take the first and last name of the fellow so people can know who is who | I noticed it on the sign-up form | Sonnet added separate fields and migrated existing accounts |
| **Design regression:** Mockup without the hallway passages | The mockup lost the passages leading to the other hallways and study rooms after prompting | I noticed they were missing | I requested specific additions and features to be preserved from then on |
| **Security issue:** Weak password check | Common passwords disguised with symbols or numbers could still pass | Opus identified weaknesses in the checks themselves | Sonnet improved the checks in code and added regression tests |

## Deterministic tests

| Test (file::name) | Who wrote it | In my words: what it checks and why | Did it ever fail? |
|---|---|---|---|
| `tests/test_auth.py::test_password_is_hashed` | AI | Checks that the stored password is different from the original password given, helping protect the account data. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_wrong_password` | AI | Only the right email and password pair works, in order for users to log in with their stored email and password. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_duplicate_email_any_case` | AI | Ensures that the same email can't be used for two accounts. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_login_through_the_page` | AI | Ensures that a returning user gets a session and reaches home. | Yes, when the code was deliberately broken |
| `tests/test_auth.py::test_names_are_tidied` | AI | Ensures that names are saved consistently so they are easy to recognize, with normalized and clean data. | Yes, before the feature was written, and again for two bugs Opus found |


**How to run them:** `pytest` from the repo root. Latest reported run: 141 passed on December 31 (run by Claude).

## Inspection checks

| What I inspected | What I compared it to | What I found |
|---|---|---|
| **First version:** a full cycle of sign-up, home, logout, login, bad password, wrong code and other inputs, as if I were a real user | What I envisioned | The functionality was on par with what I envisioned and it all seemed to work |
| **Home page after signing up** | I expected to see my name, role and cohort formatted in a certain way | The role was lowercased, which led to more formatting for what the user can see |
| **Sign-up form** | My goal of fellows knowing who is who | It was missing first and last name and had only a name field. I want it to ask for both |
| **Hallway mockup** | My vision and design of what I would like the space to look like | A lot of revisions and ideas bouncing around were needed, as I found many gaps in the mockups, like missing passages, textures, details and lighting I did not feel satisfied with |

## What I haven't verified yet

**Built, but not verified:**
- The current version on a real phone.
- Screen-reader testing.
- Setup from a fresh clone.
- Many requests at the same time, like for password guesses.
- Secure hosting and HTTPS, and setbacks with many people sharing one Wi-Fi address on campus.
- Testing by other fellows.

**Not built yet:**
- Password reset and email ownership checks.
- Offices, the Post Board and the helped count.
- Run steps in the README.
