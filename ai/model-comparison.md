# AI Tool and Model Comparison

## What I compared

**The task I gave each one:** Each had a different job, not the same task. This is a limitation: it doesn't show that one is better than another at the same work.

| Tool / model | What I used it for | What worked | What didn't | Speed, cost or limits I noticed |
|---|---|---|---|---|
| ChatGPT | Project planning, prompt development, design feedback, technical explanation and documentation guidance | It helped me turn my hallway vision into appropriate Claude Code prompts to get what I wanted across, established the Sonnet/Opus workflow, and helped me understand the flow and technical aspects of the system | Some recommendations needed correction. It incorrectly said my Mermaid chart was missing the `G --> H` connection. I checked the actual file and pointed out that the connection was already there. ChatGPT checked again and corrected its recommendation | Speed and cost not measured |
| Claude Sonnet | Tasked to build the app in small approved steps | With milestones small and clearly planned, Sonnet can easily be used as the coding model, with balanced capability, speed and cost. It wrote tests and code, and explained all changes made | It missed length limits, left gaps in the password check, and gave outdated instructions at certain points | Speed and cost not measured |
| Claude Opus | Independent reviewer to get a fresh new look at what Sonnet built, to catch problems and anything needing fixing. It also did mockup and planning work | It's positioned as the stronger model for complex reasoning, so it hunts for what Sonnet and I miss. It found real gaps in the code Sonnet had already written and raised them for Sonnet to fix | It lost the hallway passages in the mockup. Two reviews of the same accounts code found different things | Speed and cost not measured. The configured reviewer had read-only tools, so it could not run tests or change files |

## What I chose and why

I chose GPT to help organize my ideas, develop prompts for Claude Code and understand more about the technical concepts I am implementing. I could discuss the design decisions and ask questions before authorizing changes to my application. I chose Sonnet as my main development model because I wanted each feature to be built according to the approved requirements and coding standards. I divided the project into milestones so I could review each feature, test its functionality, and request corrections before moving forward. I used Opus to provide an independent review of the implementation. Sonnet could write code, create tests, address findings and explain changes. Opus is there to review, so the code got a second look from a reviewer that hadn't written it. It assesses authentication, database integrity and security. It reviews issues that the initial implementation and tests missed, such as missing input limits, invisible name characters and weaknesses in the password checks. I retained control over requirements, design decisions, milestone approvals and publishing. Each model supported a different part of the workflow.

## When I'd choose differently

I would use Sonnet directly for small, well-defined changes. I would consider Opus for difficult security, database or architecture problems. I would use ChatGPT for planning, explaining unfamiliar concepts and reviewing options. For sensitive client information, I would first check which AI tools the organization permits.
