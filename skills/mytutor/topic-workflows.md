# Topic Workflows

Use this for Save / Add, Append note, List, Learn in order, and Pick + Teach.
Each topic is a directory `topics/<slug>/` (README.md hub + research.md +
references.md + lessons/); `INDEX.md` groups topics under `## <Category>`
headers, and order within a category is the learning order.

## Save / Add

"Save" and "Add" are interchangeable. Front-load research at save time so
Teach / Learn mode is fast.

1. Read `INDEX.md`. If the topic already exists by case-insensitive name,
   switch to Append note.
2. Classify the topic as internal (private to your organization), external, or
   mixed. If genuinely unclear, ask once.
3. Auto-research immediately:
   - Internal: search your organization's docs, wiki, and design-doc folders.
     Capture both the design-doc link and the canonical docs it points to.
   - External: use web search or public docs. Also collect 2-4 verified
     public trivia/background tidbits: origin stories, surprising constraints,
     naming history, early adoption stories, or why a weird design exists.
   - Mixed: do both. Keep trivia about public technology only, not internal
     company history.
4. Collect 3-5 relevant docs/wikis/pages with one-line descriptions. If an
   internal topic has no results, ask one clarifying question before giving up.
5. Pick a `<slug>` (kebab-case) and a category (see SKILL.md "Categories").
   Reuse an existing `## <Category>` in `INDEX.md` when one fits; only create a
   new category if >= 3-4 topics will live in it, otherwise use `Uncategorized`.
6. Create `topics/<slug>/`:
   - `research.md` — the long-form deep note (if research produced one).
   - `references.md` — `# References — <title>` then the doc links as bullets.
   - `README.md` — frontmatter (see SKILL.md) + `# <title>` + a one-liner,
     3-6 key-point bullets, and an unassessed skill map, then:

     ```markdown
     ## Skill map

     _Not assessed. The first teaching session will create the subtopic map._

     ## Deep dive

     Full research note: [research.md](research.md)

     ## References

     [references.md](references.md)

     ## Lessons

     _None yet._
     ```
7. Append the topic to the END of its category section in `INDEX.md` (the
   learning-order position), creating the `## <Category>` header if missing:
   `N. [<title>](topics/<slug>/README.md) — not-started`.
8. Confirm: `Saved <title> under <Category>. Queue is now N topics across
   C categories. Wrote research + M references.`

## Append Note

1. Read `INDEX.md`, find the topic, open `topics/<slug>/README.md`.
2. Add a dated bullet under the key-points list (or a `## Notes` section):
   `- <YYYY-MM-DD>: <note>`. Put longer material in `research.md` instead.
3. Do not reorder the topic in `INDEX.md` — order is the learning order.
4. Confirm: `Added note to <title>.`

## List

1. Read `INDEX.md`: `## ` headers are categories, numbered items are topics
   (with status / last-taught already inline).
2. Print grouped by category, in file order:

   ```text
   System Fundamentals
     1. HTTP (not-started)
     2. gRPC (learning, last taught 2026-05-07)
   Observability & Operability
     1. Metrics & PromQL (not-started)
   ```
3. If the user named a category ("list <category>"), print only that one.
4. Ask: "Which topic (or category) should we cover?"

## Learn in order

Use when the user wants to progress through a category sequentially
("learn <category> in order", "next in <category>").

1. Read `INDEX.md` and locate the `## <Category>` section.
2. Pick the next topic: the first topic in the category (top -> bottom) whose
   README `status` is `not-started` (or `last_taught: never`); if all have been
   taught, the one with the oldest `last_taught`.
3. Tell the user which topic you picked and its position (e.g. "3 of 16 in
   System Fundamentals"), then continue with `teaching-workflow.md`.
4. Step 7 of the teaching workflow updates the README frontmatter; do NOT
   reorder the topic — position is the curriculum order.

## Pick + Teach

1. Run List.
2. Wait for the user to pick.
3. Continue with `teaching-workflow.md`.
