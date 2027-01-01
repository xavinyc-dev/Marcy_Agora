# Visual notes

- Idea (owner, December 30): sign-up and login look like a reception area where people check in to the office, in the same theme as the `final-marcy-agora-mockup` hallway. Timing and layout not yet approved.
- Theme reference (owner, December 31): Classic means rich wood, warm brass, traditional lamps, paneling, a patterned runner and coffered ceiling lights. The plan is in the design under "Themes".

## Hallway implementation handoff

- Reference: `../mockup/final-marcy-agora-mockup.html` from the project root. Keep the mockup unchanged. Preserve its black-and-white marble, architectural proportions, Marcy Lab School ceiling motif, centered illuminated Post Board, office doors, passages and elevator directory.
- Aim for a premium futuristic corporate space with convincing depth, soft light falloff, contact shadows, restrained reflections and distinct materials. Plan short room transitions, clear interaction feedback and accessible navigation.
- Reuse the mockup's existing Canvas 2D drawing and texture/lighting code where practical. Canvas can produce a 3D-looking scene. It is not a full 3D engine.
- JavaScript handles scene drawing and interactions. CSS handles layout, styling and transitions. Use SVG for crisp logos or icons where useful. HTML/Jinja2 provide real content and accessible controls; FastAPI/Python and SQLite retain the existing data and permission rules.
- Evaluate Three.js only if a specific requirement needs full 3D geometry or camera movement. Explain the tradeoffs and request approval before adding application dependencies.
- Use Frontend Design for composition and visual polish, UI/UX Pro Max for usability and accessibility, and Superpowers for the existing planning workflow. Preserve the Opus review process.
- Check desktop and phone layouts, keyboard focus, reduced motion, browser back navigation and rendering performance. Compare browser screenshots with the mockup. Keep essential navigation usable without motion.
- Implement in stages after the core and profile-picture work. Additional themes and connection metrics remain deferred as recorded in the design.

## Hallway motion and performance requirements (owner, January 1)

The stack is HTML, CSS, plain JavaScript, Canvas, Jinja2 and FastAPI. No React, Tailwind, Framer Motion or Three.js, and no React-style state, `layoutId` or utility classes. Ask before adding any dependency.

**Motion**

- Animate `transform` and `opacity` for doors, camera turns and hallway changes. Animate `width`, `height`, `margin`, `top` or `left` only with a clear reason and a measurement showing it is acceptable.
- Pointer and drag input must not redraw the whole scene. Apply it once per frame (`requestAnimationFrame`) where measuring shows that helps.
- Define a few durations and easing curves once and reuse them. Starting values, from the mockup: press and fade 160 ms, look left or right 320 ms, door, elevator and board 480 ms, corner turn 760 ms, movement easing `cubic-bezier(.45,.05,.3,1)`.
- Buttons have a subtle pressed state and keep a visible keyboard focus.
- Use `IntersectionObserver` only where a particular interaction benefits.
- `prefers-reduced-motion` applies everywhere. Navigation and feedback work without decorative motion.

**Performance**

- 60 frames per second on desktop is a goal, not a promise. Measure in Firefox on desktop and on a phone-sized window or real phone, and record the device, browser and results.
- Test door entry, corner turns, dragging, resizing and image loading, plus slow loading, failed images and the phone list fallback.
- Report image transfer size and decoded memory where practical.
- Say what will be simplified if the scene stutters.

**Baseline** (mockup, January 1; Apple M5, macOS 26.7.5, headless Firefox 158, which likely draws without the graphics chip, so treat timings as comparisons only)

- Drawing the marble live takes about 0.9 s on each load.
- Saved as WebP, the surfaces are 479 KB (29 images), about 59 MB once decoded, and decode in about 65 ms.
- Saved images were as smooth as live canvases or smoother for door entry and dragging. At 1440 by 900, corner turns and dragging still stuttered with both; at 375 by 740 both were mostly at 60 fps.

## Hallway proposal (January 1, awaiting the owner's approval)

Not approved, and not built:

1. Draw the Canvas surfaces once and ship them as images. Names, controls and posts stay real HTML.
2. Nameplates show the person's picture or initials beside their name and cohort or role.
3. A few shared door designs, assigned the same way every time. (The design already says this.)
4. The elevator opens the Community Directory for now. **This differs from the design**, which has it open search as part of the campus; update the design only if approved.
