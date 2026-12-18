---
name: cleanup-git
description: Cleans up local git branches and worktrees across every repo in ~/code/ by deleting those whose pull requests are already merged or closed, plus stale branches with no PR. Use when the user says /cleanup-git, or asks to clean up branches, prune worktrees, or tidy up git across their repos.
disable-model-invocation: true
---

# cleanup-git

Sweeps every git repo under `~/code/`, deletes local branches whose PR is merged or
closed, removes the worktrees attached to them, and prunes worktree registrations
pointing at directories that no longer exist. Finishes with a report table.

## Run it

```bash
python3 ~/.cursor/skills/cleanup-git/scripts/cleanup_git.py
```

The script does the deleting and prints a JSON report on stdout. Do not delete
branches with ad-hoc `git branch -D` calls — the script keeps the restore log and
the safety checks in one place, and hand-rolled deletions bypass both.

Useful flags:

| Flag | Effect |
|---|---|
| `--dry-run` | Report what would be deleted, change nothing |
| `--repo NAME` | Limit to one repo, repeatable |
| `--stale-days N` | Age cutoff for PR-less branches (default 30) |
| `--min-worktree-age-days N` | Keep any worktree used within N days (default 7) |
| `--no-fetch` | Skip `git fetch --prune`, much faster but staler |
| `--root PATH` | Scan somewhere other than `~/code` |

A full run across ~55 repos takes a couple of minutes, mostly `git fetch`. Give the
command a generous timeout and let it run rather than killing and retrying it.

## Deletion rules

The script applies these, so you do not have to re-derive them — this section is here
so you can explain any given decision if asked.

A local branch is deleted when:
- Its most recent PR is **merged**, or
- Its most recent PR is **closed without merge**, or
- It has **no PR** and its last commit is **older than 30 days**

A local branch is kept when its PR is still open, or when it has no PR and has been
committed to within 30 days.

Never touched:
- The default branch, and anything named `master`, `main`, `develop`, or `trunk`
- Remote branches — deletions are local only, nothing is ever pushed
- Any worktree used within the last 7 days, or its branch, even if the PR is merged.
  "Used" is the newest of the worktree directory's creation/modified time and the
  mtime of its `HEAD`, `index`, and reflog. These show up in `kept`, not `skipped`,
  because nothing is blocking them except time. Do not list them as needing action.
- Any branch checked out in a worktree with uncommitted or untracked changes
- The branch currently checked out in a repo's main worktree, even if it qualifies.
  The script reports it as skipped so the user can switch off it and rerun.

Worktrees:
- A worktree whose branch is being deleted is removed first, but only if it is clean
  and has not been used in the last 7 days
- Registrations whose directory is already gone are pruned
- Detached-HEAD worktrees under `~/.cursor/worktrees/` are left alone unless their
  directory is missing. They have no branch, so no PR can be matched to them.

## Undoing a deletion

Every deleted branch is recorded before it goes, in
`~/code/.cleanup-git/restore-<timestamp>.tsv`, with its repo path, name, and SHA.
Restore one with:

```bash
git -C <repo_path> branch <branch> <sha>
```

Mention the restore log path in the report so the user knows the escape hatch exists.

## The report

Parse the JSON and present this table first, sorted by branches deleted descending.
Include only repos where something changed. Always include the worktree count and
disk space freed; the script measures each worktree with `du` just before removing it
and reports `size_bytes` per worktree and `worktree_bytes_freed` per repo and in
`totals`. Show sizes in MB below 1 GB and GB (1 GB = 1024 MB) above:

```markdown
| Repository | Branches deleted | Worktrees removed | Size freed |
|---|---|---|---|
| api-service | 13 | 7 | 16.2 GB |
| web-frontend | 2 | 0 | 0 |
| **Total** | **15** | **7** | **16.2 GB** |
```

Take the Total size from `totals.worktree_bytes_freed`, not by re-adding rounded
rows. If the dry-run flag was used, label the column "Size to free".

Then, briefly and in prose:
- Registrations pruned, if any; name the largest one or two worktrees by size
- Anything skipped that needs the user's attention — dirty worktrees and branches
  checked out in a main worktree are the two common cases. Name the repo and branch
  and say what is blocking it, since these are the only items requiring the user to
  act.
- Any repo with a non-empty `error` field, which usually means `gh` could not reach
  the host. Branches in those repos were left alone.
- The restore log path.

Skip the long per-branch list unless the user asks for it. They chose an automatic
run to avoid reading through it. If nothing was deleted anywhere, say so in one line
instead of printing an empty table.

## Requirements

`gh` must be authenticated for the host backing each repo's `origin`. The host can be github.com or GitHub Enterprise; `gh` picks the host up from the
remote, so run it from inside the repo (the script already does). If `gh auth status` shows the
host missing, tell the user rather than deleting branches on incomplete PR data —
without PR state, the age rule alone would delete branches that have open PRs.