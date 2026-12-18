---
name: myproject
description: Manage persistent, repository-local project plans across agent conversations. Use when the user invokes /myproject or asks to create, list, resume, update, or archive a project in the current workspace. On create, always run /grill-me first to clarify goal and scope before scaffolding.
---

# Repository projects

Store project context under `<repo>/.projects/`. The directory is local to the
checkout and excluded through Git's local `info/exclude`; do not add it to the
repository's `.gitignore`.

## Repository selection

Choose the repository root in this order:

1. Use the repository or directory the user explicitly names.
2. Otherwise, use the current workspace when it is an existing project
   repository.
3. If the session starts from the home directory, an empty window, or another
   non-project workspace, ask the user which repository to use.

## Script

Use the first script that exists:

1. `~/.cursor/skills/myproject/scripts/project.py`
2. `~/.claude/skills/myproject/scripts/project.py`

Run it from the intended repository or pass `--root <path>`. Never create a
project from the home directory. Commands return JSON.

Use absolute local paths for links between `.projects/` documents. After
creating or refreshing a project, verify that its Markdown links point to the
intended files and that the index links to the project's README.

```shell
python3 <script> create "<name>" --goal "<goal>"
python3 <script> list
python3 <script> resume "<name>"
python3 <script> archive "<name>"
python3 <script> refresh
```

## Presenting project names

Whenever any `/myproject` command result includes a project and you show its
name in chat, make the display name a markdown link to that project's
`README.md`.

- Target is `<path>/README.md`, where `path` is the project directory from the
  script JSON (not the slug alone).
- Link the human name (`name`). Keep the slug as plain text if you also show it.
- Do this for `list`, `create`, `resume`, `archive`, and `refresh`.
- Example:
  `[Search Index Rebuild](/Users/me/code/my-repo/.projects/search-index-rebuild/README.md)`

## Create

When the user runs `/myproject create <name>`:

1. Confirm the workspace/repository root. If it is unclear, ask.
2. **Before scaffolding**, run `/grill-me` (read and follow
   `~/.claude/skills/grill-me/SKILL.md`, or `~/.cursor/skills/grill-me/SKILL.md`
   if present). Interview until goal, scope, and approach are clear enough to
   write a durable project plan. Do not run `create` until the user approves
   the grill-me summary.
3. Derive the project goal from the approved grill-me outcome (do not invent
   a goal that was not agreed).
4. Run `create` with that goal. It scaffolds:
   - `README.md` — status, goal, shared context, current state, and next actions
   - `plan.md` — scope, approach, milestones, risks, and open questions
   - `references.md` — links and code references
   - `decisions.md` — durable decisions and rationale
   - `parked-for-later.md` — deferred project items and workstreams
5. Fill project files from the grill-me decisions. Do not invent technical
   facts. Mark remaining uncertainty `[NEEDS CLARIFICATION]`. Capture durable
   choices in `decisions.md`.
6. If the plan needs workstreams/tasks/subtasks, run `/bigplan` against the new
   project directory after showing the proposed split and getting confirmation.

`list`, `resume`, `archive`, and `refresh` do **not** run `/grill-me`.

## List

Run `list`, then present active projects with status, goal, and next action.
Use `list --all` only when archived projects are requested.
Link each project name to its `README.md` as in Presenting project names.

## Resume

When the user runs `/myproject resume <name>` or refers to a known project:

1. Run `resume` to resolve the project.
2. If `parked-for-later.md` is missing, create the empty template below without
   moving or reclassifying existing work.
3. Read, in order: `README.md`, `plan.md`, `decisions.md`, and
   `references.md`, then `parked-for-later.md`.
4. Read only the active workstream/task files linked from those documents.
5. Begin with:
   `Resuming project: [name](<path>/README.md) — <current state>. Next: <next action>.`
6. Continue the requested work. Do not require the user to paste prior context.

For a specific task in a `/bigplan` tree, use `/start-task <task path>` so the
session inherits project and workstream context.

## Update

Keep files current during work:

- Record non-obvious choices in `decisions.md`.
- Update the active task's progress log after meaningful progress.
- Move deferred project items or whole workstreams to
  `parked-for-later.md`; preserve their stable IDs and links.
- Update project `README.md` current state and next actions before switching
  projects or ending a substantial session.
- Run `refresh` after status changes so `.projects/INDEX.md` stays current.

Project files are the source of truth across conversations. Chat history and
`agent-memory` may supplement them, but must not contain the only copy of a
decision or plan.

## Parked for later

Every project has `<project>/parked-for-later.md`. It stores project-level items
and workstreams that are intentionally outside the active completion scope.
Use this table:

```markdown
# <Project> - parked for later

Parent: [README.md](/absolute/path/to/README.md)

Parked items do not affect active status or completion percentages.

| ID  | Item             | Reason | Resume when | Plan |
| --- | ---------------- | ------ | ----------- | ---- |
|     | _Nothing parked_ |        |             |      |
```

When parking an item:

- require an explicit user decision; do not infer a scope change from inactivity;
- remove it from active status and completion calculations;
- preserve its stable ID, plan file, history, and dependencies;
- record why it was parked and the concrete condition for reconsidering it;
- keep the source plan file instead of deleting it.

`/bigplan` owns workstream-level parked files and task-level parked sections.
`/bigplan refresh` reconciles parked-file facts and parent status across the
hierarchy.

## Archive

Run `archive <name>` after confirming the project is finished or intentionally
stopped. Archiving changes its status but preserves all files. Never delete a
project unless the user explicitly requests deletion.

## Guardrails

- `.projects/` is local to one checkout. It does not automatically appear in
  another clone or Git worktree.
- Never store credentials, tokens, private keys, or raw secrets.
- Never overwrite non-template content without reading it first.
- Keep stable repository conventions in `AGENTS.md` or `CLAUDE.md`, not in a
  project plan.
