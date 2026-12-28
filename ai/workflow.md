# AI Workflow
## My workflow


```mermaid
flowchart TD
    A["DEFINE<br/>Me: used my own experience and what<br/>other fellows told me to figure out the problem"] --> B["PLAN<br/>AI: brainstormed ideas based on my problem<br/>(help finder, bingo, guessing game, town)"]    
    B --> C{"Me: is this the one?"}
    C -->|"No: not interesting enough, or too much like Slack"| B
    C -->|"Yes: a virtual campus where<br/>your office is your profile"| D["AI: turned my idea into a design doc"]
    D --> E{"Me: Reviewed it, questioning decisions, taking away and adding to it"}
    E -->|"Wrote the purpose and goals in my own words,<br/>added headshots, helped count,<br/>hobbies, archived threads"| D 
    E -->|"Asked for another extensive review and gap check of the design"| F["AI: found gaps, like nothing to help fellows start a conversation"]
    F --> D
    E -.->|"Once I approve"| G["BUILD<br/>AI: builds one small piece"]   
    G -.-> H{"TEST AND REVIEW<br/>Me: use it, test it,<br/>explain it"}
    H -.->|"Wrong or unclear"| G
    H -.->|"Works: write notes, next piece"| G
    H -.->|"All pieces done"| I["Fellows try it, I fix<br/>what they find, then submit"]

    classDef me fill:#dbeafe,stroke:#1d4ed8,color:#111
    classDef ai fill:#ffedd5,stroke:#c2410c,color:#111
    classDef plan fill:#f3f4f6,stroke:#6b7280,color:#111,stroke-dasharray:5 5
    class A,C,E me
    class B,D,F ai
    class G,H,I plan
```


## Steps

| Step | What I did | What the AI did | How I checked it |
|---|---|---|---|
| 1. Define the problem | Gathered what I'd heard from fellows in past conversations, plus my own experience. Wrote in my own words who this is for, what it is, why Slack and Discord aren't enough, and how I'll know it works. | Grouped my notes into themes and asked me questions about the problem. | Compared its version to what I meant, and added what was missing: fellows don't know each other's interests, and starting a conversation is the hardest part. |
| 2. Plan | Turned down ideas like bingo, and chose a social virtual campus shared with all cohorts, staff and alumni where your office is your profile. Added headshots, a helped count, hobbies and archived help threads as additional features. | Suggested ideas, compared options and wrote the design doc. | Read the design doc, asked about anything I didn't understand, and asked for a gap check and reviews. It found a few gaps and that nothing helped fellows start a conversation. |
| 3. Build in small steps | Not started yet | | |
| 4. Test | Not started yet | | |
| 5. Review and revise | Not started yet | | |

## Context I gave the AI

> **DELETE THIS BOX:** What did you give the AI so it could do good work? Examples: a spec or README, the specific files it should change, sample data, an error message, rules like "don't add new libraries" or "one function at a time."

- [e.g., A one-page spec: the goal, the user, inputs, outputs, what's out of scope]
- [e.g., Only the two files it needed, not the whole repo]
- [e.g., A rule: "Ask before adding any new library"]

## Prompt examples

> **DELETE THIS BOX:** Paste 2–4 real prompts, shortened if needed, with one line on what happened. Pick at least one where the AI got it wrong. Never paste API keys or private data.

**Prompt 1:** "[e.g., Here's my spec and `src/matcher.py`. Write a function that matches a question to fellows who finished that module. Don't change other files.]"
**What happened:** [e.g., Worked, but it matched people to themselves. I added a check and a test.]

**Prompt 2:** "[...]"
**What happened:** [...]

## Where a person stayed in charge

> **DELETE THIS BOX:** Which decisions did you keep for yourself, and why? For example: what problem to solve, what to cut, anything touching private data, or approving any action the tool takes.

- [e.g., I chose the problem from user conversations, not from AI suggestions]
- [e.g., I reviewed every database change before running it]
