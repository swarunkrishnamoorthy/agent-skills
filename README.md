# agent-skills

Personal skills for AI coding agents (Cursor, Claude Code). Each folder under `skills/` is one skill with a `SKILL.md`.

## Install

Copy or symlink a skill folder into your agent's skills directory:

```bash
ln -s "$PWD/skills/grill-me" ~/.cursor/skills/grill-me
```

`mytutor` expects to live at `~/mytutor`, and `myideas` expects an ideas repo at `~/myideas`. Edit the paths in each `SKILL.md` if you keep them elsewhere.

## Skills

| Skill | What it does |
|---|---|
| `myproject` | Keeps repo-local project plans under `.projects/` across chats |
| `myideas` | Captures, grills, researches, and plans personal ideas |
| `mytutor` | Guided-discovery tutor with saved topics and skill maps |
| `grill-me` | Interviews you about a plan before any code is written |
| `bigplan` | Builds a workstream and task tree for a large piece of work |
| `start-task` | Starts one task from a `bigplan` tree in a fresh session |
| `status-report` | Short status summary of the current task |
| `html-plan` | Writes an implementation plan as one interactive HTML page |
| `deck-review` | Shows open decisions as a deck of cards you answer one by one |
| `test-on-browser` | Drives a real browser and records a screen video |
| `make-explainer-video` | Builds narrated explainer videos with Manim and Kokoro |
| `md-to-google-doc` | Converts Markdown to a formatted Google Doc |
| `docs-markdown` | Formats Markdown tables so they paste cleanly into Google Docs |
| `fix-ci` | Diagnoses and fixes failing GitHub Actions checks |
| `repush` | Rebases a PR onto its base branch and pushes |
| `run-ci-checks` | Finds required CI checks and runs the local-safe ones |
| `review-pr` | Reviews a GitHub pull request |
| `cleanup-git` | Deletes merged local branches and their worktrees |
| `goodreads` | Maintains a reading list |
