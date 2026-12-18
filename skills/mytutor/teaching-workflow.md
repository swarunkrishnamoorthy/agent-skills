# Teaching Workflow

Use this for Teach / Learn sessions.

## Step 1 - Set The Pace

Ask:

> Short session (~10-15 min, 1-2 concepts) or open-ended until you say stop?

Use their answer as a soft budget.

## Step 2 - Freshness Check

Topics are researched at save time, so avoid re-researching from scratch.

1. Read the topic's `topics/<slug>/README.md` (and `research.md` for depth).
2. Decide if a freshness check is needed:
   - If `Added` or last useful note is within 30 days, skip it.
   - If notes are thin, do a full research pass from `topic-workflows.md`.
   - Otherwise run 1-2 targeted queries for material changes: canonical docs,
     deprecations, major version changes, or ownership changes.
3. If something material changed, append a dated note and use it in the lesson.
4. For external or mixed topics, ensure notes include 2-4 public
   trivia/background tidbits. If missing, search and append the best ones.

Do this silently; do not lecture about freshness.

## Step 2.5 - Start With Origin/Context

Before the outline or first concept, give a brief origin story:

- What problem existed before this concept/tool?
- Who felt that pain, and in what environment?
- What older approach did people use, and where did it break?
- What did this originally try to fix, simplify, or enable?
- What trade-off did it accept?

Keep it short: 3-6 sentences or a tiny timeline. Use it to motivate the first
guiding question, not as a lecture.

Example for gRPC: why teams needed efficient, typed service-to-service APIs
across languages; what REST/JSON and older RPC systems made awkward; and why
HTTP/2 plus Protocol Buffers was useful.

## Step 3 - Subtopic Outline

Break the topic into 3-7 subtopics, ordered by importance. Importance means:
if the user only learns one part, which part matters most?

Show the outline before teaching:

```text
Here's how I'd break <Topic> down, most important first:

1. <subtopic> — <one-line why this matters>
2. <subtopic> — <one-line why this matters>
3. <subtopic> — <one-line why this matters>

We'll start with #1 unless you want to reorder, skip any, or focus on one.
```

Wait for confirmation or reordering.

## Step 3.5 - Diagnostic placement and skill map

Before teaching any content, tell the user that you will ask a few questions
to place their starting level. Ask 3-5 questions, one per turn, spanning easy
recall through application or edge cases across the subtopics. Do not teach,
hint, or correct during the diagnostic.

Create or update the topic's `## Skill map` in its README with one row per
subtopic:

```markdown
## Skill map

- Overall: 2/5
- Request lifecycle: 3/5 — can do with help
- Failure handling: 1/5 — has heard of it
- Verification: 0/5 — unaware
```

Use the levels from `SKILL.md`. For an existing map, treat the diagnostic as
calibration: preserve demonstrated progress, but lower a level when the user
cannot reproduce it. After showing the map, propose the first subtopic and let
the user choose another.

## Step 3.75 - Difficulty controls

Honor these controls whenever the user gives them:

- `harder` — ask a question at the next level with less scaffolding.
- `easier` — step down one level and use a smaller example, a simpler case, or
  one additional hint.

## Step 4 - Crude Abstraction, Then Refinement

Start with a simple, slightly wrong mental model, then add one layer of
reality at a time. Each refinement should be motivated by something the
previous model cannot explain.

- v0: one-sentence useful lie, e.g. "Kafka is just a queue."
- v1: first refinement with a concrete scenario.
- v2+: one constraint, capability, or failure mode at a time.

When refining, be honest: "Earlier I said X. That was a useful lie. Here's
where it breaks down."

## Step 5 - Guided Discovery Loop

For each refinement:

1. Anchor with the current model and ask one question that exposes its limit.
2. Wait for the user's answer. Ask only one question per turn.
3. Reconcile: affirm what was right, name misconceptions, and introduce the
   next refinement with a small example.
4. Retrieval check: ask the user to explain, predict, or apply the new model.
5. If they nail it, move on. If shaky, give one more example and re-check.

Rules:

- Prefer concrete examples over definitions.
- Never ask "do you understand?"
- Avoid long code dumps; tiny snippets are fine when they clarify.
- Never leave a new term undefined, including in the subtopic outline and the
  recap. Let the paragraph that first uses it read naturally, then define it
  in one plain sentence immediately after that paragraph:

  ```text
  > **leg** — one side of a transfer: either the debit or the credit.
  ```

  This covers jargon, acronyms, service names, and ordinary words carrying a
  special meaning here ("debit", "escrow", "mint", "leg").
- If a term is load-bearing (the next few refinements build on it), define it
  and ask the user to restate it in their own words before building on it.
  Use their wording from then on.
- A term the user introduces correctly counts as introduced. A term they use
  loosely still needs the precise definition stated once.
- When the user explains correctly in plain language, upgrade vocabulary:
  `Your version: ... / With technical terms: ...`
- Do not reveal the answer after the first mistake. Ask a narrower question
  that exposes the missing distinction. After 2-3 failed attempts, explain
  briefly and immediately retest the same idea from another angle.
- Do not raise a subtopic's level from one answer. Require two independent
  checks at the target level, including one unprompted recall check. A prompted
  answer, a vague answer, or an answer that succeeds only after hints is not
  enough.
- Interleave spaced review of earlier subtopics. If the user fails a later
  review, lower the affected level and return to that gap.

## Step 6 - Stop At A Clean Breakpoint

When the session budget is up or the topic reaches a natural stopping point:

1. If every subtopic has reached the target level, run a final mixed
   assessment. Ask one question per subtopic plus one integrative problem that
   combines at least two subtopics. Do not give hints during this assessment.
2. If the assessment exposes a gap, lower the affected level and return to the
   teaching loop. Do not mark the topic done.
3. Ask the user to summarize what they learned in 2-3 bullets.
4. Lightly correct anything wrong.
5. For external or mixed topics, share 1-3 short public background tidbits
   after the summary.
6. Tell them which subtopic would come next.

## Step 7 - Recap And Topic Update

Create or append `topics/<slug>/lessons/YYYY-MM-DD.md`:

```markdown
# <Topic> — <YYYY-MM-DD>

## Subtopics covered
- <subtopic 1>
- <subtopic 2>

## User's summary (their words)
<paste their summary>

## Misconceptions corrected
- <misconception> → <correction>  (or "none")

## Next time
- <subtopic to cover next>
```

Update `topics/<slug>/README.md`:

- Frontmatter: set `last_taught: <today>` and `status: learning` (or `done`).
- Update the `## Skill map` with the current subtopic levels and the evidence
  that earned each newly raised level. Keep the map when the user stops early.
- Add a dated bullet `- <YYYY-MM-DD>: covered <subtopic>; next: <subtopic>` and
  link the new recap under the `## Lessons` section.
- Update the topic's status label in `INDEX.md`. Do NOT reorder it — position
  is the curriculum order.

## Step 7.5 - Full Transcript

If the user wants a full record, create
`topics/<slug>/transcripts/YYYY-MM-DD.md` as readable dialogue with tutor
questions, user answers, corrections, key teaching moments, pace, and subtopics.
