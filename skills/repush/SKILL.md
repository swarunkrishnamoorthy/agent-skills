---
name: repush
description: >-
  Bring the current branch's PR up to date and push it: fetch the latest base
  branch, rebase the PR onto it, resolve merge conflicts, run checks, and
  force-push safely. With "/repush and fix" it also addresses the PR's open
  review comments. Use when the user says "/repush", "/repush and fix", "rebase
  my PR on master", "pull master and repush", "update my PR branch", or "fix
  merge conflicts and push". Auto-detects github.com vs GitHub Enterprise.
  Not for creating PRs or fixing CI (use fix-ci for that).
---

# Repush

Update the current branch's PR to the latest base branch, then push it. Two modes:

- `/repush`: fetch, rebase, resolve conflicts, check, push, then re-request BuilderAI's review if it is a reviewer.
- `/repush and fix`: the same, plus address the PR's open review comments. Treat any extra words after `/repush` that mention fixing, comments, or feedback as this mode.

## Never do these

- Never plain `git push --force`. Use `--force-with-lease` with the exact commit you last saw.
- Never push to or rebase `master` / `main`. Stop if the current branch is one of them.
- Never resolve a conflict with a blanket `-X ours` / `-X theirs`, and never drop one side of a conflict without saying so.
- Never use `--no-verify`, skip hooks, or amend/squash commits unless asked.
- Never post, reply to, resolve, or submit PR comments. Draft them only (see step 8).
- Never mark the PR ready, merge it, or delete branches.

## Steps

### 1. Detect the host and find the PR

```bash
ORIGIN_URL=$(git remote get-url origin)
if echo "$ORIGIN_URL" | grep -q '://'; then
  GH_HOSTNAME=$(echo "$ORIGIN_URL" | sed -E 's|.*://([^/]+).*|\1|' | sed 's/:.*//')
else
  GH_HOSTNAME=$(echo "$ORIGIN_URL" | sed -E 's|.*@([^:]+):.*|\1|')
fi
BRANCH=$(git branch --show-current)
```

Prefix every `gh` call with `GH_HOST="$GH_HOSTNAME"`. Get the PR number, `baseRefName`, and author with `gh pr list --head "$BRANCH" --json number,baseRefName,author,url`.

`gh pr view` and `gh pr list` can fail on GHE with an HTTP 421 from GraphQL. When that happens, use the REST API instead: `gh api repos/$OWNER/$REPO/pulls --jq '.[] | select(.head.ref=="'$BRANCH'")'`.

Stop and tell the user if there is no open PR, the branch is `master`/`main`, or the PR author is someone else.

### 2. Check the working tree

- If tracked files have uncommitted changes, stop and ask whether to commit or stash them. Do not stash on your own.
- Untracked files are fine.

### 3. Fetch and save a way back

```bash
git fetch origin
ORIG=$(git rev-parse HEAD)
REMOTE_BEFORE=$(git rev-parse "origin/$BRANCH")
```

Tell the user `ORIG` so they can undo with `git reset --hard $ORIG`.

If `git rev-list HEAD..origin/$BRANCH` is not empty, someone else pushed to the branch. Stop and ask before going on, because a rebase would drop their commits from your push.

### 4. Pick what to rebase onto

- Base is the default branch: rebase onto `origin/<base>`.
- Base is another branch (a stacked PR) that still exists: rebase onto `origin/<base>`.
- Base branch is gone or already merged: the PR's own commits are only the ones listed by `gh pr view --json commits` (or `gh api repos/$OWNER/$REPO/pulls/$N/commits`). Rebase just those with `git rebase --onto origin/<default> <first PR commit>^`.

A quick test: if `git rev-list --count origin/<base>..HEAD` is bigger than the PR's commit count, the branch carries commits that belong to a parent PR, so use `--onto`.

Plain `git rebase` drops merge commits from earlier "merge master into branch" syncs and replays only the real commits. That is expected.

### 5. Rebase and resolve conflicts

Run the rebase. On each conflict:

1. Read the conflicted file and both sides. During a rebase, "ours" is the new base and "theirs" is your PR commit. They are swapped from what most people expect.
2. Find out why the base side changed with `git log origin/<base> -p -- <file>`, then keep both intents.
3. Lockfiles and generated files: take the base version, then regenerate with the repo's install or generate command. Do not hand-merge them.
4. If both sides changed the same logic in ways you cannot reconcile with confidence, stop and ask the user. Show the file, the two versions, and your best guess as a short numbered list of options.
5. Check there are no leftover markers (`git diff --check`), then `git add` and `GIT_EDITOR=true git rebase --continue`.

Use `git rebase --skip` only when a commit became empty because the base already has the same change. If the rebase goes wrong and cannot be recovered, run `git rebase --abort` and report.

### 6. Check before pushing

- After any conflict resolution, run the repo's checks for the touched areas. Prefer the `run-ci-checks` skill; otherwise use the commands in `AGENTS.md` or the README (tests, type-check, lint, formatter).
- After a clean rebase, run the affected tests if they take under about 2 minutes.
- Fix failures caused by the rebase. If a check fails the same way on the base branch, say so and ask before pushing.
- Review only the comments you added or changed while resolving conflicts, using the comment rules. Do not re-audit the rest of the PR.

### 7. Push

```bash
git push --force-with-lease="$BRANCH:$REMOTE_BEFORE" origin "$BRANCH"
```

If the lease is rejected, someone pushed after your fetch. Fetch again and go back to step 3.

After pushing, run `/pr-create` (the user's rule requires it after every push to a PR branch). With a PR already open, it skips creation and refreshes the title, body, and test plan. It leaves any title or Why text the user edited alone.

Then ask BuilderAI to review again, but only if it is already a reviewer on the PR:

```bash
gh api repos/$OWNER/$REPO/pulls/$N --jq '.requested_reviewers[].login'
gh api repos/$OWNER/$REPO/pulls/$N/reviews --jq '.[].user.login'
```

- BuilderAI counts as a reviewer when the login `BuilderAI` (match case-insensitively) is in either list. It shows up in the second list once it has reviewed, even if its approval was later dismissed.
- If it is a reviewer, request the re-review. This is a review request, not a comment, so it does not break the draft-comments rule:

```bash
gh api -X POST repos/$OWNER/$REPO/pulls/$N/requested_reviewers -f 'reviewers[]=BuilderAI'
```

- If it is not a reviewer, do nothing. Never add BuilderAI to a PR that did not already have it.
- If the request fails, report the error and carry on. Do not retry in a loop.

Check for PRs stacked on this branch with `gh pr list --base "$BRANCH"`. If any exist, tell the user they now need their own `/repush`. Do not rebase them yourself.

### 8. Fix mode: address review comments

Do this after the rebase and before the push, so the fixes land on the latest code and go out in the same push. If a comment needs the user's decision, push what is done and list the open questions.

Collect the feedback:

```bash
gh api repos/$OWNER/$REPO/pulls/$N/comments --paginate   # line comments: id, path, line, body, user, in_reply_to_id, html_url
gh api repos/$OWNER/$REPO/pulls/$N/reviews --paginate    # review summaries and state
gh api repos/$OWNER/$REPO/issues/$N/comments --paginate  # general PR comments
```

Which comments are still open:

- Try GraphQL `reviewThreads { isResolved }` first. Skip resolved threads.
- If GraphQL fails (HTTP 421), treat a thread as handled when its last comment is from the PR author. Say you used that guess.
- Ignore the author's own top-level comments and pure status messages from bots. A bot comment that points at specific code is treated like any other comment, but check it before acting on it.

For each open comment, pick one:

1. **Clear and small:** make the change. Touch only what the comment asks, and follow the code rules.
2. **A question:** draft an answer from the code. Change nothing.
3. **Unclear, a real trade-off, or large in scope:** change nothing. Give a short numbered list of options with a one-line pro and con each, and wait for the user to pick.

Put the code changes in one new commit (for example `<ticket>: Address review comments`). Do not amend the rebased commits.

Replies are drafts only:

- Never use `POST .../comments/{id}/replies` or `gh pr comment`. They publish immediately.
- Write each reply in chat, one or two lines, with a link to the comment. Use "Done." when the change is done.
- Only if GraphQL works on the host, you may add the reply to a pending review and leave it pending. Never submit it.

## Final report

Use numbered bullets:

1. Base used and the old and new head commits (`ORIG` and the new SHA).
2. Conflicts resolved: file and how, in one line each, plus anything you asked the user about.
3. Checks run and their result.
4. Push result and a clickable PR link.
5. Whether BuilderAI was re-requested, or why not (not a reviewer, or the request failed).
6. Fix mode only: comments changed (with the commit), questions drafted, and the ones waiting on the user.
