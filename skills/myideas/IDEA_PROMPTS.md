# Fleshing out a new idea

A short checklist `/myideas` (and I) work through **before** the prior-art sweep, so the idea — and its purpose — are sharp. Capture the raw idea first. Then a short `/grill-me` interview for clarity. Then the quiz. Don't let grill or quiz block capturing the raw idea. Update `idea.md` at each stage.

## Step 0 — capture the raw idea verbatim first

Write the idea down in the creator's own words _before_ grilling or quizzing, so nothing is lost or rephrased away. (This becomes the "Raw capture" in `idea.md`, and later the "Description" in the idea's `README.md`.)

## Step 1 — grill-me (clarity, one question at a time)

Follow the `/grill-me` skill's question flow, adapted for **idea clarity** (not an implementation plan):

- One focused question at a time, via `AskQuestion` / `AskUserQuestion`
- 2–4 concrete options; recommended option first
- Wait for the answer before the next question
- Keep it to **2–4 questions**, then stop
- After each answer, append it under `## Grill` in `idea.md`

Cover until these are clear: what the idea is, who it's for and the pain, what success looks like, what's in vs out, and the highest-impact shape/surface decision if still fuzzy. Skip code paths, contracts, tests, and rollout — those belong in `plan.md` later.

When the grill closes, summarize the decisions, commit `idea.md`, then go to the quiz.

## The 1-sentence purpose formula

If you can't fill this in, the idea isn't ready to plan yet:

> **For** _[who / which surface]_, **when** _[trigger / situation]_, **I want** _[capability]_ **so that** _[outcome / why it matters]_ — **today this is** _[painful how / impossible / manual]._

## Quiz — the essentials (pick the 3–5 that matter)

Skip anything already settled in Grill. After each answer, append it under `## Quiz answers` in `idea.md`.

**Purpose & problem** (always ask these unless grill already settled them)

- What's the actual pain, in one sentence? Who feels it?
- Who is the user of this idea — you, your team, the whole organization, external users?
- What does success look like? How would you know it worked?
- Why now? What's the cost of _not_ doing it?

**Scope & shape**

- What's the smallest useful version (MVP)?
- What's explicitly **out** of scope?
- Is this a _tool_, a _library/primitive_, a _doc/process_, or a _one-off_?

**Fit** (frames the prior-art sweep)

- What surface/stack does it touch — web, backend service, mobile, data? (Decides which frameworks are even candidates.)
- What's the closest existing thing, and why isn't it enough?
- Who owns the space — which team or channel?

**Feasibility & risk**

- What's the riskiest assumption — what kills this if it's wrong?
- Rough effort: hours, days, or a quarter?
- Any access / permissions / PII / cost / cardinality concerns?

## Then → the standard `/myideas` flow

1. Create `<idea-slug>/`, write `idea.md` (raw idea + status) immediately.
2. Grill-me → append answers to `idea.md`.
3. Quiz → append answers to `idea.md`, then write `README.md` with the purpose formula filled in.
4. Run a prior-art sweep → write `prior-art.md`.
5. **Decision:**
   - Prior art already solves it → park it with a `cheatsheet.md` (how to use the existing thing).
   - Real work on existing frameworks → write `plan.md`.
   - Genuinely novel → write `options.md` (build comparison) first, then `plan.md`.
6. `README.md` always summarizes idea → prior art → options/cheatsheet/plan, with links.

## Status lifecycle

`exploring → planned → building → shipped` (or `parked`, with a one-line reason). Revisit `parked`/`exploring` ideas periodically — the org changes and prior art goes stale.
