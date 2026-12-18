---
name: myideas
description: Capture, research, and plan the user's personal ideas in the private repo at ~/myideas. Runs only inside a Cursor-managed git worktree of that repo (never the primary checkout). Each idea gets its own directory with a raw-capture file (idea.md), a main hub doc (README.md), plus deep-dive files. When the user drops an idea, FIRST confirm the worktree, THEN log it verbatim to idea.md so nothing is lost, THEN run a short /grill-me interview (one question at a time) to get clarity and append answers to idea.md, THEN ask the IDEA_PROMPTS.md questionnaire and append those answers, THEN create the hub doc, run a prior-art sweep and record results + references, then discuss; once the user is happy, write an engineering plan. If there's no prior art, produce a comparison of options for building it with the frameworks the user's organization already uses (+ open-source tools if needed). The main doc always summarizes the idea, prior art, and options/cheatsheet/plan with links to the full files. Use when the user invokes /myideas, says "add an idea", "capture this idea", "new idea", or wants to research/plan a personal idea.
---

# My Ideas

Maintain the user's private idea repo. The canonical git remote/primary checkout is `~/myideas`. **All `/myideas` work happens only in a git worktree of that repo under `~/.cursor/worktrees/`** (Agents Window "run in worktree", `/worktree`, CLI `-w`, or created by the agent). Never write, commit, or serve from the primary checkout.

Each idea gets its own directory. The skill takes an idea from raw capture → grill-me → questionnaire → prior-art research → discussion → engineering plan, and keeps a **main hub doc** per idea that summarizes everything with links to the deep-dive files.

## Worktree preflight (mandatory — first action)

Before reading or writing any idea files, confirm the current workspace is a Cursor worktree of `myideas`. Run:

```bash
ROOT=$(git rev-parse --show-toplevel)
COMMON=$(git rev-parse --git-common-dir)
```

Pass only if **all** of these are true:

1. `$ROOT` is under `~/.cursor/worktrees/` (Cursor-managed; not `~/myideas` and not an ad-hoc sibling worktree).
2. `$COMMON` resolves to `~/myideas/.git` (this worktree belongs to the ideas repo).
3. `$ROOT` is not `~/myideas` (not the primary checkout).

**If any check fails**, do not write idea files where you are. Create a worktree of `~/myideas` at `~/.cursor/worktrees/myideas-<slug>`, call `move_agent_to_root` on it, and re-run the preflight before continuing. Keep the user's idea text in chat until the capture lands so it is not lost.

After a pass, treat `$ROOT` as the repo root for every path below (`<idea-slug>/`, `README.md`). Do not `cd ~/myideas` or write there.

## When invoked

Interpret the user's message as one of:

- **A new idea** (default) — text describing something they want to build/explore. Run the full workflow below — **always log it to `idea.md` first (never lose an idea), then grill-me, then the questionnaire, then continue.** If the user signals a hurry ("just capture this", "quick drop", "log it for later"), do step 1 only and stop — leave grill + quiz + sweep for later.
- **A follow-up on an existing idea** — "continue the <x> idea", "plan the <x> one", "I'm happy, build the plan". Resume at the right step for that idea's folder and keep its main doc current. If `idea.md` has no Grill section yet, start there.
- **A list/status request** — "list my ideas", "what ideas do I have". Read the repo README index and summarize.

If the intent is ambiguous, ask one short question before doing expensive work.

## Repo layout

```
$ROOT/   # Cursor worktree of ~/myideas
├── README.md              # repo-wide index table of all ideas + statuses
└── <idea-slug>/
    ├── idea.md            # RAW CAPTURE — written FIRST; grill + quiz answers appended at each stage
    ├── README.md          # MAIN HUB DOC — description + short summaries + links (written after the quiz)
    ├── prior-art.md       # prior-art sweep output + references
    ├── options.md         # build-options comparison (only when no prior art)
    ├── cheatsheet.md      # how-to (when the idea is already solved by an existing pattern)
    └── plan.md            # engineering plan (only after the user approves)
```

**`idea.md` is written first** — the moment the user drops an idea, before grill-me, the quiz, or any research — so a raw record always exists even if the session is interrupted. Append to it after each later stage (grill answers, quiz answers) so the file stays current. The per-idea **`README.md` is the main hub doc**, written after the quiz. It is a living overview: as each deep-dive file is written (prior-art, options, cheatsheet, plan), update the matching summary section in the main doc and link to the full file. Deep-dive files hold the detail; the main doc stays short and skimmable.

If the primary repo `~/myideas` does not exist, say so and stop — do not `git init` inside a worktree or invent a new location. (A private remote may already exist — if so, the user can push; do not create or push a remote unless the user explicitly asks.)

`<idea-slug>` = short kebab-case slug from the idea title (e.g. "batch tax webhook replay" → `batch-tax-webhook-replay`). Keep it unique; if it collides, append a short qualifier.

## Workflow for a new idea

- [ ] **1. Capture first — never lose an idea.** Create the folder `$ROOT/<idea-slug>/`, write **`idea.md`** with the idea **verbatim in the user's own words** (plus `Added: <YYYY-MM-DD>` and `Status: exploring`), and commit it immediately **in the worktree**. Do this before grill-me, the quiz, or any research, so a durable record exists even if the session is interrupted. If the user asked for a quick drop, stop here.
- [ ] **2. Grill-me — get clarity, one question at a time.** Follow the [Grill-me](#grill-me) section (same question flow as the `grill-me` skill, adapted for idea clarity rather than implementation). **This is a stop for user input.** After each answer, append it under `## Grill` in `idea.md`. When the grill is done, summarize the decisions in chat, commit, then go to the quiz.
- [ ] **3. Quiz to sharpen the idea.** Ask a few essentials (see the [Quiz](#quiz) section and `IDEA_PROMPTS.md` (bundled next to this skill)) — always the purpose/pain ones that grill-me did not already settle; add scope/fit/risk only if still fuzzy. Keep it to ~3–5 questions; skip anything already answered in Grill. Prefer the host's structured question tool (`AskQuestion` in Cursor, `AskUserQuestion` in Claude Code) for the choosy ones (surface/stack, tool-vs-library-vs-doc, effort size), free-text for purpose/pain. **This is a stop for user input.** After each answer, append it under `## Quiz answers` in `idea.md`. When the quiz is done, commit.
- [ ] **4. Write the main doc `<idea-slug>/README.md`** from the template below — capture the idea faithfully (use the user's own framing + grill + quiz answers; fill in the purpose formula), set date and `Status: exploring`. Leave the Prior art and Options/Cheatsheet/Plan summaries as `_TBD_` for now. Don't over-elaborate; this is their idea, not yours.
- [ ] **5. Run a prior-art sweep** on the idea (use the `find-prior-art` skill if installed). Search every source available: the user's code, internal docs and wikis, and public tools. If a key source is unavailable, STOP and tell the user rather than silently narrowing.
- [ ] **6. Write `prior-art.md`** — the sweep report in structure (options matrix, tradeoffs, open questions, gaps), with every reference kept as a clickable link or `repo/path`. This file is the durable record, so preserve the sources.
- [ ] **7. Branch on the finding:**
  - **If a solved pattern already exists** and the user wants to use it → write `cheatsheet.md` (a concise how-to for the existing pattern).
  - **If no prior art was found** → write `options.md` — a comparison of how to build the idea using **frameworks the organization already uses first**, adding open-source tools only where none of those fit. Use the options template below.
  - (Either may be deferred until after discussion — that's fine.)
- [ ] **8. Update the main doc** — fill in the Prior art summary and the Options/Cheatsheet/Plan summary, each with a link to the full file. Keep summaries to 2–4 lines.
- [ ] **9. Update the repo README index** row for this idea.
- [ ] **10. Commit** the new/changed files to the repo (see Committing).
- [ ] **11. Discuss with the user.** Summarize the prior-art findings (and options, if any) in chat and give a recommendation. Do **not** write `plan.md` yet — wait for the user to say they're happy / want to proceed.
- [ ] **12. On approval, write `plan.md`** — an engineering plan to build the idea, grounded in the chosen prior-art option or the selected build option. For a non-trivial plan, prefer a multi-perspective planning skill such as `deep-plan` if installed; otherwise write a clear step-by-step plan. Then update the main doc summary + link, set its status to `planned`, update the repo README, and commit.

Step 1 is immediate (never skip it). Steps 2, 3, and 11 are hard stops for user input; steps 4–10 can flow without stopping once grill + quiz are done.

## Grill-me

After capture, interview for **idea clarity** — not an implementation plan. Read and follow the question flow in the `grill-me` skill's `SKILL.md` (one focused question at a time, 2–4 concrete options, recommended option first, wait for the answer). Do not start the IDEA_PROMPTS quiz until this phase closes.

Keep it quick: **2–4 questions**, then stop. Pick the highest-impact unresolved decision each time. If the drop already makes the idea obvious, still ask 1–2 confirming questions rather than skipping the phase.

**Coverage (idea, not code):** continue until these are clear enough to quiz:

- What the idea actually is (one sentence)
- Who it's for and the pain
- What success looks like
- What's in vs out
- The highest-impact shape/surface decision, if still fuzzy

Skip implementation coverage from grill-me (code paths, contracts, tests, rollout). Those belong in `plan.md` later.

After each answer, append a bullet under `## Grill` in `idea.md` (do not wait until the phase ends — a mid-session interrupt should still leave the answers on disk). When coverage is enough:

- Summarize the decisions in chat
- Commit `idea.md`
- Move to the quiz

## Quiz

Ask ~3–5 of these — always the first two unless grill-me already settled them. Full checklist lives in `IDEA_PROMPTS.md` (bundled next to this skill).

**Purpose formula (fill this in):** _For [who/surface], when [trigger], I want [capability] so that [outcome] — today this is [painful how/impossible/manual]._

- **Pain & who:** What's the actual pain, in one sentence? Who feels it?
- **Success:** What does done/success look like? Why now?
- **Scope:** Smallest useful version (MVP)? What's explicitly out?
- **Shape:** Tool, library/primitive, doc/process, or one-off?
- **Fit:** What surface/stack — web, backend service, mobile, data? (Frames the sweep.) Closest existing thing, and why isn't it enough?
- **Risk:** Riskiest assumption? Rough effort (hours/days/quarter)? Access/PII/cost concerns?

**Whenever any deep-dive file changes, update the main doc** so its summaries and links never go stale.

## idea.md template (written at capture, then appended)

```markdown
# Idea: <Idea Title>

**Added:** <YYYY-MM-DD>
**Status:** exploring

## Raw capture (verbatim)

> <the user's words, unchanged>

## Grill

<!-- appended after each grill-me answer -->

## Quiz answers

<!-- appended after each quiz answer -->
```

Leave Grill / Quiz headings in place even if empty at capture time, so later stages have a home.

## Main doc template (`<idea-slug>/README.md`)

```markdown
# <Idea Title>

**Status:** exploring <!-- exploring → planned → building → shipped | parked -->
**Added:** <YYYY-MM-DD>

## Description

<the idea in the user's framing — problem, rough shape, why it matters. A few lines.>

**Purpose:** For <who/surface>, when <trigger>, I want <capability> so that <outcome> — today this is <painful how/impossible/manual>.

## Prior art

<2–4 line summary: what already exists in the organization / whether it's a solved capability / the closest pattern.>
→ Full report: [prior-art.md](prior-art.md)

## Options / cheatsheet / plan

<2–4 line summary of the recommended build option(s), the existing-pattern how-to, and/or the engineering plan — whichever exist. Use _TBD_ until there's something to summarize.>
→ [options.md](options.md) · [cheatsheet.md](cheatsheet.md) · [plan.md](plan.md) <!-- keep only the links that exist -->

## Notes

<optional: constraints, must-haves, open thoughts, decisions made>
```

## options.md template (used only when no prior art)

```markdown
# Build Options: <Idea Title>

No existing prior art found (see prior-art.md). Options for building it:

| Option | Approach   | Existing frameworks used | Open-source (only if needed)          | Effort | Key tradeoffs  |
| ------ | ---------- | ------------------------ | ------------------------------------- | ------ | -------------- |
| A      | <one line> | <in-house libs/services> | <OSS + why in-house doesn't cover it> | S/M/L  | + pros; − cons |

## Recommendation

<which option and why — favor the one leaning most on existing frameworks unless there's a clear reason to diverge>

## Open questions

- <what to confirm before building>
```

## Committing

Commit after each meaningful change with a single-line, substitution-free command. Stage the specific idea folder + repo README:

```
cd "$ROOT" && git add <idea-slug> README.md && git commit -q -m "<message>"
```

Example messages: `Add idea: <title>`, `Grill <title>`, `Quiz <title>`, `Add idea: <title> + prior art`, `Add build options for <title>`, `Add engineering plan for <title>`.

## Principles

- **Worktree only.** Every read, write, and commit is in a worktree of `~/myideas` under `~/.cursor/worktrees/`. If the session is on the primary checkout, create one there and move the agent into it.
- **Capture first, never lose an idea.** After the worktree check passes, `idea.md` is written verbatim the instant an idea is dropped, before grill-me, the quiz, or any research. A rough thought is always recoverable.
- **Then grill, then quiz, then research.** A short grill-me interview gets clarity; the questionnaire fills the purpose formula. Neither blocks the raw capture. Update `idea.md` at each of those stages.
- **One main doc per idea.** The per-idea `README.md` is the entry point — description + short summaries + links. It always exists and never goes stale.
- **Summaries in the hub, detail in the files.** Keep the main doc skimmable; push depth into prior-art.md / options.md / cheatsheet.md / plan.md.
- **Faithful capture.** Record the idea in the user's framing; don't inflate a rough thought into a spec.
- **Prior art before building.** Always run a prior-art sweep and preserve its references — reuse over reinvention.
- **Internal-first options.** When nothing exists, prefer frameworks the organization already uses; reach for open source only where those don't fit, and say why.
- **Discuss, then plan.** Never jump to an engineering plan before the user signs off.
- **Keep both indexes current.** The repo README table maps all ideas; each idea's main doc maps its own files.