# AI Workflow

I maintained responsibility for product direction, requirements, design approval, technical decisions, and quality assurance throughout Marcy Agora. I used AI tools to support planning, implementation, testing, and independent review. I established approval checkpoints so that changes remained aligned with the project's goals and agreed scope. I retained control over major decisions, security requirements, database changes, and publication.

**Contents:** [Workflow diagram](#workflow-diagram) · [Steps](#steps) · [Context I gave the AI](#context-i-gave-the-ai) · [Prompt examples](#prompt-examples) · [Where a person stayed in charge](#where-a-person-stayed-in-charge)

## Workflow diagram

**Blue:** me · **Orange:** AI · **Dashed gray:** planned

```mermaid
flowchart TD
    A["1. DEFINE<br/>Me: Identify the problem<br/>and intended users"]
    B["AI: Organize feedback<br/>and suggest concepts"]

    C["2. PLAN<br/>Me: Define requirements<br/>and choose the virtual campus"]
    D["AI: Create and revise<br/>visual mockups"]
    E{"Me: Does the design<br/>meet my requirements?"}
    F["Me: Approve V8<br/>and project scope"]
    G["AI: Prepare the design document<br/>and implementation plan"]

    H["Me: Establish development rules<br/>Sonnet, Opus and CLAUDE.md"]

    I{"3. BUILD<br/>Me: Approve the milestone?"}
    J["Sonnet: Implement<br/>the approved feature"]

    K["4. AUTOMATED TESTING<br/>Sonnet: Run tests<br/>and report results"]

    L["MANUAL USER TESTING<br/>Me: Use the application<br/>as a fellow"]
    L2["Me: Check forms, navigation,<br/>appearance and usability"]
    L3{"Me: Does the feature<br/>meet user requirements?"}

    M["5. REVIEW AND REVISE<br/>Opus: Independently review code"]
    W{"Do the review findings<br/>require fixes?"}
    N["Sonnet: Evaluate findings<br/>and fix valid issues"]
    O["Sonnet: Run tests again"]

    P{"Me: Accept the milestone?"}
    Q["Sonnet: Make a<br/>descriptive local commit"]
    R["Me: Record decisions,<br/>feedback and learning notes"]
    S{"More milestones?"}

    T["6. USER FEEDBACK<br/>Planned: Fellows test the app"]
    U["Me: Evaluate feedback<br/>and prioritize improvements"]
    V["7. DELIVERY<br/>Planned: Final verification<br/>and project delivery"]

    %% Define and plan
    A --> B
    B --> C
    C --> D
    D --> E
    E -->|"Changes needed"| D
    E -->|"Design accepted"| F
    F --> G
    G --> H

    %% Approve and build
    H --> I
    I -->|"Approved"| J
    J --> K

    %% Automated testing
    K --> L
    L --> L2
    L2 --> L3

    %% Manual testing
    L3 -->|"Issues found"| N
    L3 -->|"Requirements met"| M

    %% Independent review
    M --> W
    W -->|"Yes"| N
    W -->|"No"| P

    %% Fix and retest
    N --> O
    O --> L

    %% Final acceptance
    P -->|"Changes needed"| N
    P -->|"Accepted"| Q
    Q --> R
    R --> S

    %% Continue or deliver
    S -->|"Yes"| I
    S -->|"No"| T
    T --> U
    U --> V

    %% Colors
    classDef human fill:#dbeafe,stroke:#1d4ed8,color:#111
    classDef ai fill:#ffedd5,stroke:#c2410c,color:#111
    classDef planned fill:#f3f4f6,stroke:#6b7280,color:#111,stroke-dasharray:5 5

    class A,C,E,F,H,I,L,L2,L3,P,R,S,U human
    class B,D,G,J,K,M,W,N,O,Q ai
    class T,V planned
```

## Steps

### 1. Define the problem

**What I did**

Gathered what I'd heard from fellows in past conversations, plus my own experience. Wrote in my own words who this is for, what it is, why Slack and Discord aren't enough, and how I'll know it works.

**What the AI did**

Claude grouped my notes into themes and asked me questions about the problem.

**How I checked it**

Compared its version to what I meant, and added what was missing, clarifying the requirements

### 2. Plan

**What I did**

Turned down ideas like bingo, and chose a social virtual campus, with a post board, shared with all cohorts, staff and alumni where your office is your profile.

**What the AI did**

Suggested ideas, compared options and wrote the design doc.

Claude generated and revised the HTML mockups based on my feedback. Helped turn the approved visual design into a design document and implementation plan. GPT helped me refine prompts, compare design suggestions and help understand technical decisions.

**How I checked it**

Read the design doc, asked about anything I didn't understand, and asked for a gap check and reviews. Built and reviewed multiple mockups, requested changes to the layout, lighting, textures, office doors, Post Board, and directories. Requested a modern, futuristic corporate atmosphere inspired by the Marcy Lab School identity, including black-and-white marble, architectural lighting, personalized offices, a projected Post Board and an elevator-style search directory. I approved a final design and decided to postpone some features until ready.

I reviewed each mockup visually and gave feedback about proportions, navigation, lighting, and usability based on my vision. From the agreed on mockup we are preserving the features I wanted.

### 3. Build in small steps

**What I did**

I divided the project into milestones to keep the scope small, and have pausing points for testing, reflection and changes. Selected Sonnet for implementation and configured Opus for independent review. Approved accounts and authentication as the first milestone for fellows to sign up. Requested separate first and last names after reviewing the signup experience as well as data normalization and data cleaning.

**What the AI did**

Claude prepared the development environment, implemented accounts with FastAPI, Jinja2 and SQLite, and updated the database through migration when the name requirements changed.

**How I checked it**

I reviewed the milestone proposal, inspected the application and tested using it with example account and information, reviewed requested explanations of implementation and database changes before approving further work

### 4. Test

**What I did**

Required automated tests, isolated test databases and checks at desktop and phone widths, Reviewed the reported results and identified interface improvements

**What the AI did**

Claude wrote and ran pytest tests using HTTPX, checked valid and invalid account requests, tested migration and checked layout at different widths

**How I checked it**

I tested the application in my browser, checked the signup and login experience, reviewed the reported test results, and requested corrections when the interface did not match my expectations.

### 5. Review and revise

**What I did**

Required an independent review, evaluated reported findings, requested corrections and maintained control over scope and Git publishing.

**What the AI did**

Opus reviewed the code for security, correctness, SQL integrity and missing tests. Sonnet evaluated findings, implemented valid fixes, reran tests and created descriptive local commits.

**How I checked it**

Reviewed the findings, requested explanations of important changes and confirmed that further milestones would wait for approval until all is reviewed and logged

## Context I gave the AI

- Marcy project brief and interview template
- Approved mockup, design document and implementation plan
- CLAUDE.md with milestone approvals, testing rules, security requirements and Git restrictions
- Instructions to use Sonnet for implementation and Opus review for independent reviews
- My vision of the high-end office
- Reference images of ceiling lighting, black and white marble
- Screenshots of the mockups with feedback on changes
- Final mockup as visual reference

## Prompt examples

The following prompts are shortened summaries of my actual requests to Claude Code.

**Prompt 1:** "Prepare the existing Marcy Agora project for milestone-based development. Use Sonnet for implementation and configure a read-only Opus reviewer. Create or update CLAUDE.md with our approved workflow. Review the existing design and build plan, and wait for my approval before starting Milestone 1."


**What happened:** Claude prepared the project instructions and reviewer configuration. I established a workflow where I approve each milestone, Sonnet builds it, and Opus reviews it.

**Prompt 2:** "I want signup to ask for first and last names separately so fellows can identify each other. Explain how you will preserve existing accounts before changing the database. Test the change, request an Opus review"

**What happened:** Claude added separate name fields and migrated the existing database records. Opus reviewed the change, and Claude reported 46 passing tests after the fixes.

## Where a person stayed in charge

- **Product direction:** I identified the problem through my experience and conversations with fellows and selected the virtual campus concept.
- **Design approval:** I guided the visual direction, reviewed successive mockups and approved V8.
- **Scope management:** I prioritized accounts, offices and the Post Board, and deferred Study Rooms.
- **Technical decisions:** I reviewed the proposed architecture and required explanations of important database and security decisions.
- **AI coordination:** I assigned Sonnet to implementation and Opus to independent review. I used GPT for planning, prompt refinement and technical explanations.
- **Quality assurance:** I reviewed test results, tested the application as a user and requested improvements.
- **Security and privacy:** I established requirements for password protection, secret management and safe database changes.
- **Release control:** I required milestone approval, descriptive local commits and explicit permission before pushing or merging.
