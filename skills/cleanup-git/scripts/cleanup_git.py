#!/usr/bin/env python3
"""Delete local git branches and worktrees whose pull requests are merged or closed.

Emits a JSON report on stdout. Every deleted branch is written to a restore log
first, so any deletion can be undone with `git branch <name> <sha>`.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

PROTECTED_BRANCHES = {"master", "main", "develop", "trunk"}


def run(args, cwd=None, timeout=120):
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s: {' '.join(args)}"
    except FileNotFoundError as exc:
        return 127, "", str(exc)


def git(repo, *args, timeout=120):
    return run(["git", "-C", str(repo), *args], timeout=timeout)


@dataclass
class Worktree:
    path: str
    head: str = ""
    branch: str = ""
    detached: bool = False
    prunable: bool = False
    is_main: bool = False


@dataclass
class Branch:
    name: str
    sha: str
    upstream: str
    track: str
    committed_at: int

    @property
    def upstream_gone(self):
        return "gone" in self.track


@dataclass
class RepoResult:
    repo: str
    path: str
    deleted: list = field(default_factory=list)
    worktrees_removed: list = field(default_factory=list)
    worktrees_pruned: int = 0
    kept: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    error: str = ""


def discover_repos(root: Path):
    repos = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if (entry / ".git").is_dir():
            repos.append(entry)
    return repos


def list_worktrees(repo: Path):
    rc, out, _ = git(repo, "worktree", "list", "--porcelain")
    if rc != 0:
        return []
    worktrees, current = [], None
    for line in out.splitlines():
        if line.startswith("worktree "):
            current = Worktree(path=line[len("worktree ") :])
            worktrees.append(current)
        elif current is None:
            continue
        elif line.startswith("HEAD "):
            current.head = line[len("HEAD ") :]
        elif line.startswith("branch "):
            current.branch = line[len("branch ") :].replace("refs/heads/", "", 1)
        elif line == "detached":
            current.detached = True
        elif line.startswith("prunable"):
            current.prunable = True
    if worktrees:
        worktrees[0].is_main = True
    return worktrees


def list_branches(repo: Path):
    fmt = "%(refname:short)\t%(objectname)\t%(upstream:short)\t%(upstream:track)\t%(committerdate:unix)"
    rc, out, _ = git(repo, "for-each-ref", "--format=" + fmt, "refs/heads/")
    if rc != 0:
        return []
    branches = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 5:
            continue
        name, sha, upstream, track, ts = parts
        branches.append(
            Branch(
                name=name,
                sha=sha,
                upstream=upstream,
                track=track,
                committed_at=int(ts or 0),
            )
        )
    return branches


def default_branch(repo: Path):
    rc, out, _ = git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if rc == 0 and out:
        return out.rsplit("/", 1)[-1]
    for candidate in ("master", "main"):
        rc, _, _ = git(repo, "rev-parse", "--verify", f"refs/remotes/origin/{candidate}")
        if rc == 0:
            return candidate
    rc, out, _ = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    return out if rc == 0 else "master"


def fetch_prs(repo: Path, candidates, timeout):
    """Map branch name -> PR info. Bulk list first, then targeted lookups for misses."""
    prs = {}
    if not shutil.which("gh"):
        return prs, "gh CLI not found"

    rc, out, err = run(
        [
            "gh", "pr", "list",
            "--state", "all",
            "--limit", "400",
            "--json", "number,headRefName,state,mergedAt,closedAt,url",
        ],
        cwd=str(repo),
        timeout=timeout,
    )
    if rc != 0:
        return prs, err.splitlines()[0] if err else "gh pr list failed"

    try:
        for pr in json.loads(out or "[]"):
            head = pr["headRefName"]
            if head not in prs or pr["number"] > prs[head]["number"]:
                prs[head] = pr
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        return prs, f"could not parse gh output: {exc}"

    missing = [b for b in candidates if b not in prs]
    if missing:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futures = {
                pool.submit(
                    run,
                    [
                        "gh", "pr", "list",
                        "--state", "all", "--head", name, "--limit", "10",
                        "--json", "number,headRefName,state,mergedAt,closedAt,url",
                    ],
                    str(repo),
                    timeout,
                ): name
                for name in missing
            }
            for future in concurrent.futures.as_completed(futures):
                name = futures[future]
                rc, out, _ = future.result()
                if rc != 0:
                    continue
                try:
                    found = json.loads(out or "[]")
                except json.JSONDecodeError:
                    continue
                for pr in found:
                    if pr["headRefName"] != name:
                        continue
                    if name not in prs or pr["number"] > prs[name]["number"]:
                        prs[name] = pr
    return prs, ""


def is_dirty(path):
    # --no-optional-locks keeps status from rewriting the index, which would
    # make every checked worktree look freshly used.
    rc, out, _ = run(["git", "--no-optional-locks", "-C", path, "status", "--porcelain"], timeout=90)
    return rc != 0 or bool(out)


def dir_size_bytes(path):
    rc, out, _ = run(["du", "-sk", path], timeout=600)
    if not out:
        return 0
    try:
        return int(out.split()[0]) * 1024
    except ValueError:
        return 0


def worktree_last_used(path):
    """Newest sign of life in a worktree: dir birth/mtime, HEAD, index, reflog."""
    stamps = []
    try:
        st = Path(path).stat()
        stamps += [st.st_mtime, getattr(st, "st_birthtime", 0)]
    except OSError:
        return 0
    rc, gitdir, _ = run(["git", "-C", path, "rev-parse", "--absolute-git-dir"], timeout=30)
    if rc == 0 and gitdir:
        for name in ("HEAD", "index", "logs/HEAD"):
            try:
                stamps.append((Path(gitdir) / name).stat().st_mtime)
            except OSError:
                pass
    return max(stamps)


def decide(branch: Branch, pr, stale_cutoff):
    """Return (action, reason) where action is 'delete' or 'keep'."""
    if pr:
        state = pr.get("state", "").upper()
        label = f"PR #{pr['number']}"
        if state == "MERGED":
            return "delete", f"{label} merged"
        if state == "CLOSED":
            return "delete", f"{label} closed without merge"
        return "keep", f"{label} still open"

    if branch.committed_at and branch.committed_at < stale_cutoff:
        age_days = int((time.time() - branch.committed_at) / 86400)
        suffix = ", upstream gone" if branch.upstream_gone else ""
        return "delete", f"no PR, last commit {age_days}d ago{suffix}"

    return "keep", "no PR, recently active"


def prune_worktrees(repo: Path, dry_run):
    """Drop worktree registrations whose directory no longer exists."""
    flags = ["worktree", "prune", "--verbose"]
    if dry_run:
        flags.append("--dry-run")
    _, out, _ = git(repo, *flags)
    return sum(1 for line in out.splitlines() if line.startswith("Removing"))


def process_repo(repo: Path, args):
    result = RepoResult(repo=repo.name, path=str(repo))
    result.worktrees_pruned = prune_worktrees(repo, args.dry_run)

    before = list_worktrees(repo)
    branches = list_branches(repo)
    default = default_branch(repo)

    checked_out = {}
    for wt in before:
        if wt.branch:
            checked_out[wt.branch] = wt

    candidates = [
        b for b in branches
        if b.name != default and b.name not in PROTECTED_BRANCHES
    ]

    if not candidates:
        return result

    if args.fetch:
        git(repo, "fetch", "--prune", "--quiet", "origin", timeout=args.timeout)
        branches = list_branches(repo)
        candidates = [
            b for b in branches
            if b.name != default and b.name not in PROTECTED_BRANCHES
        ]

    prs, pr_error = fetch_prs(repo, [b.name for b in candidates], args.timeout)
    if pr_error:
        result.error = pr_error

    stale_cutoff = time.time() - args.stale_days * 86400
    recent_cutoff = time.time() - args.min_worktree_age_days * 86400

    for branch in candidates:
        pr = prs.get(branch.name)
        action, reason = decide(branch, pr, stale_cutoff)

        if action == "keep":
            result.kept.append({"branch": branch.name, "reason": reason})
            continue

        # A branch with no PR and no upstream may be purely local work that was
        # never shared. Age alone decides, but never delete it if it is checked
        # out somewhere with uncommitted changes.
        wt = checked_out.get(branch.name)
        if wt and wt.is_main:
            result.skipped.append(
                {"branch": branch.name, "reason": f"{reason}; checked out in main worktree"}
            )
            continue

        if wt:
            used_at = worktree_last_used(wt.path)
            if used_at >= recent_cutoff:
                age_days = (time.time() - used_at) / 86400
                result.kept.append(
                    {
                        "branch": branch.name,
                        "reason": f"{reason}; worktree used {age_days:.1f}d ago "
                        f"(< {args.min_worktree_age_days}d)",
                    }
                )
                continue
            if is_dirty(wt.path):
                result.skipped.append(
                    {"branch": branch.name, "reason": f"{reason}; worktree has uncommitted changes"}
                )
                continue
            size_bytes = dir_size_bytes(wt.path)
            if not args.dry_run:
                rc, _, err = git(repo, "worktree", "remove", wt.path)
                if rc != 0:
                    result.skipped.append(
                        {"branch": branch.name, "reason": f"{reason}; worktree removal failed: {err}"}
                    )
                    continue
            result.worktrees_removed.append(
                {"path": wt.path, "branch": branch.name, "size_bytes": size_bytes}
            )

        if not args.dry_run:
            rc, _, err = git(repo, "branch", "-D", branch.name)
            if rc != 0:
                result.skipped.append(
                    {"branch": branch.name, "reason": f"{reason}; delete failed: {err}"}
                )
                continue

        result.deleted.append(
            {
                "branch": branch.name,
                "sha": branch.sha,
                "reason": reason,
                "pr": pr.get("url") if pr else None,
            }
        )

    result.worktrees_pruned += prune_worktrees(repo, args.dry_run)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path.home() / "code"))
    parser.add_argument("--repo", action="append", default=[],
                        help="Limit to named repos (repeatable).")
    parser.add_argument("--stale-days", type=int, default=30,
                        help="Delete PR-less branches whose last commit is older than this.")
    parser.add_argument("--min-worktree-age-days", type=float, default=7,
                        help="Never remove a worktree (or its branch) used more recently than this.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-fetch", dest="fetch", action="store_false", default=True)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    root = Path(args.root).expanduser()
    if not root.is_dir():
        print(json.dumps({"error": f"{root} is not a directory"}))
        return 1

    repos = discover_repos(root)
    if args.repo:
        wanted = set(args.repo)
        repos = [r for r in repos if r.name in wanted]

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(process_repo, repo, args): repo for repo in repos}
        for future in concurrent.futures.as_completed(futures):
            repo = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:  # noqa: BLE001 - one bad repo must not sink the run
                results.append(RepoResult(repo=repo.name, path=str(repo), error=str(exc)))

    results.sort(key=lambda r: (-len(r.deleted), r.repo))

    restore_log = ""
    deleted_total = sum(len(r.deleted) for r in results)
    if deleted_total and not args.dry_run:
        log_dir = root / ".cleanup-git"
        log_dir.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        log_path = log_dir / f"restore-{stamp}.tsv"
        with log_path.open("w") as handle:
            handle.write("# restore with: git -C <repo_path> branch <branch> <sha>\n")
            handle.write("repo_path\tbranch\tsha\treason\n")
            for result in results:
                for item in result.deleted:
                    handle.write(
                        f"{result.path}\t{item['branch']}\t{item['sha']}\t{item['reason']}\n"
                    )
        restore_log = str(log_path)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "dry_run": args.dry_run,
        "stale_days": args.stale_days,
        "min_worktree_age_days": args.min_worktree_age_days,
        "restore_log": restore_log,
        "totals": {
            "repos_scanned": len(results),
            "branches_deleted": deleted_total,
            "worktrees_removed": sum(len(r.worktrees_removed) for r in results),
            "worktrees_pruned": sum(r.worktrees_pruned for r in results),
            "worktree_bytes_freed": sum(
                w["size_bytes"] for r in results for w in r.worktrees_removed
            ),
            "branches_kept": sum(len(r.kept) for r in results),
            "branches_skipped": sum(len(r.skipped) for r in results),
        },
        "repos": [
            {
                "repo": r.repo,
                "path": r.path,
                "branches_deleted": len(r.deleted),
                "worktrees_removed": len(r.worktrees_removed),
                "worktrees_pruned": r.worktrees_pruned,
                "worktree_bytes_freed": sum(w["size_bytes"] for w in r.worktrees_removed),
                "deleted": r.deleted,
                "removed_worktrees": r.worktrees_removed,
                "kept": r.kept,
                "skipped": r.skipped,
                "error": r.error,
            }
            for r in results
        ],
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
