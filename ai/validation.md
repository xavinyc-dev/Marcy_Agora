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
| **Improvement I requested:** Contact links opened on the same tab | Users left their office page when visiting an external website | I noticed it while reviewing the contact experience | I requested that external contact and skill links open in a new tab. Claude added the change and tests. |
| **Unclear wording:** “Your own” as the contact section heading | The heading was unclear about what users could add | I reviewed the interface and requested clearer wording | Claude renamed it “Additional contact methods” and added instructions. |
| **Usability issue:** Edit and Delete looked too similar | Users could confuse the two actions | I reviewed the office editing experience | Claude made Edit more prominent and separated Delete while keeping the confirmation step. |
| **Readability issue:** Long raw URLs displayed in contacts | Long links made the office harder to read | I reviewed how contact links appeared | Claude changed them to readable labels with the website domain. |
| **Privacy issue:** Logged-in pages could remain in browser history after logout | Someone using a shared computer could potentially see previously displayed information | Claude spotted it while preparing the usability proposal, and I approved the fix | Claude added Cache-Control: no-store and tested navigating back after logout. |

## Deterministic tests

| Test (file::name) | Who wrote it | In my words: what it checks and why | Did it ever fail? |
|---|---|---|---|
| `tests/test_auth.py::test_password_is_hashed` | AI | Checks that the stored password is different from the original password given, helping protect the account data. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_wrong_password` | AI | Only the right email and password pair works, in order for users to log in with their stored email and password. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_duplicate_email_any_case` | AI | Ensures that the same email can't be used for two accounts. | Not confirmed for this behavior. It failed when sign-up changed to separate name fields |
| `tests/test_auth.py::test_login_through_the_page` | AI | Ensures that a returning user gets a session and reaches home. | Yes, when the code was deliberately broken |
| `tests/test_auth.py::test_names_are_tidied` | AI | Ensures that names are saved consistently so they are easy to recognize, with normalized and clean data. | Yes, before the feature was written, and again for two bugs Opus found |
| `tests/test_usability.py::test_outside_links_open_in_a_new_tab` | AI | Checks that external office links open in a new tab and include protection through `noopener` `noreferrer`. | Yes, before the feature was implemented. |
| `tests/test_usability.py::test_shared_email_opens_a_new_message` | AI | Checks that a shared email uses a mailto: link. | No, not seen failing. Email links already worked when the test was added |


**How to run them:** `pytest` from the repo root. Latest reported run: 376 passed on December 31 (run by Claude).

## Inspection checks

| What I inspected | What I compared it to | What I found |
|---|---|---|
| **First version:** a full cycle of sign-up, home, logout, login, bad password, wrong code and other inputs, as if I were a real user | What I envisioned | The functionality was on par with what I envisioned and it all seemed to work |
| **Home page after signing up** | I expected to see my name, role and cohort formatted in a certain way | The role was lowercased, which led to more formatting for what the user can see |
| **Sign-up form** | My goal of fellows knowing who is who | It was missing first and last name and had only a name field. I want it to ask for both |
| **Hallway mockup** | My vision and design of what I would like the space to look like | A lot of revisions and ideas bouncing around were needed, as I found many gaps in the mockups, like missing passages, textures, details and lighting I did not feel satisfied with |
| **Office profile page** | My requirements for a professional, readable profile |The profile displayed the name, role, cohort, introduction, contacts and skills. |
| **Office editing page** | My expectation that fellows can update their information easily | The editing sections were separated into About you, Skills and interests, and Contact details. |
| **Contact links** | My expectation that users should go to a new tab when clicked | External links originally replaced the current page, so I requested new-tab behavior. |
| **Real phone testing** | Expected usability on a smaller screen | The pages looked good on my phone. I did not notice layout problems during my checks. |

## What I haven't verified yet

**Built, but not verified:**
- Screen-reader testing.
- Setup from a fresh clone.
- Many requests at the same time, like for password guesses.
- Secure hosting and HTTPS, and setbacks with many people sharing one Wi-Fi address on campus.
- Testing by other fellows.

**Not built yet:**
- Post Board.
- Solved requests and helped counts.
- Password reset and email ownership verification.
- Full hallway experience from the final mockup.
- Run steps in the README.
