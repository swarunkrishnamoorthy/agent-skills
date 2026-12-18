#!/usr/bin/env python3
"""Manage local, repository-scoped project plans."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import quote


PROJECTS_DIR = ".projects"


def emit(status: str, **result: object) -> None:
    print(json.dumps({"status": status, "result": result}, indent=2))


def fail(message: str) -> None:
    print(json.dumps({"status": "error", "message": message}, indent=2))
    raise SystemExit(1)


def git_output(root: Path, *args: str) -> str | None:
    completed = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def resolve_root(explicit_root: str | None) -> Path:
    candidate = Path(explicit_root).expanduser().resolve() if explicit_root else Path.cwd().resolve()
    git_root = git_output(candidate, "rev-parse", "--show-toplevel")
    root = Path(git_root).resolve() if git_root else candidate
    if root == Path.home().resolve():
        fail("Refusing to create a project registry in the home directory; open a project workspace or pass --root.")
    return root


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    if not slug:
        fail("Project name must contain at least one letter or number.")
    return slug


def ensure_local_exclude(root: Path) -> None:
    exclude_path = git_output(root, "rev-parse", "--git-path", "info/exclude")
    if not exclude_path:
        return
    path = Path(exclude_path)
    if not path.is_absolute():
        path = root / path
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text() if path.exists() else ""
    entry = f"/{PROJECTS_DIR}/"
    if entry not in {line.strip() for line in existing.splitlines()}:
        separator = "" if not existing or existing.endswith("\n") else "\n"
        path.write_text(f"{existing}{separator}{entry}\n")


def project_dirs(projects_root: Path) -> list[Path]:
    if not projects_root.exists():
        return []
    return sorted(
        path
        for path in projects_root.iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )


def section_value(text: str, heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\s*$\n+(.*?)(?=^## |\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not match:
        return ""
    for line in match.group(1).splitlines():
        value = line.strip()
        if not value or value.startswith(("<!--", "|", "#")):
            continue
        value = re.sub(r"^[-*]\s+(?:\[[ xX]\]\s+)?", "", value)
        value = re.sub(r"^\d+\.\s+", "", value)
        if value:
            return value
    return ""


def metadata(project_dir: Path) -> dict[str, str]:
    readme = project_dir / "README.md"
    text = readme.read_text() if readme.exists() else ""
    title_match = re.search(r"^# (.+)$", text, flags=re.MULTILINE)
    status_match = re.search(r"^Status:\s*(\S+)", text, flags=re.MULTILINE)
    updated_match = re.search(r"^Updated:\s*(.+)$", text, flags=re.MULTILINE)
    return {
        "slug": project_dir.name,
        "name": title_match.group(1).strip() if title_match else project_dir.name,
        "status": status_match.group(1).strip() if status_match else "unknown",
        "updated": updated_match.group(1).strip() if updated_match else "",
        "goal": section_value(text, "Goal"),
        "next": section_value(text, "Next actions"),
        "path": str(project_dir),
    }


def markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def markdown_path(path: Path) -> str:
    return quote(str(path), safe="/")


def project_parked_content(name: str, project_dir: Path) -> str:
    return f"""# {name} - parked for later

Parent: [README.md]({markdown_path(project_dir / "README.md")})

Parked items do not affect active status or completion percentages.

| ID | Item | Reason | Resume when | Plan |
| --- | --- | --- | --- | --- |
| | _Nothing parked_ | | | |
"""


def refresh_index(root: Path) -> list[dict[str, str]]:
    projects_root = root / PROJECTS_DIR
    projects_root.mkdir(parents=True, exist_ok=True)
    items = [metadata(path) for path in project_dirs(projects_root)]
    lines = [
        "# Local projects",
        "",
        f"Workspace: `{root}`",
        "",
        "| Project | Status | Updated | Goal | Next |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in items:
        readme = Path(item["path"]) / "README.md"
        if not readme.is_file():
            fail(f"Project README missing: {readme}")
        lines.append(
            f"| [{markdown_cell(item['name'])}]({markdown_path(readme)}) "
            f"| {markdown_cell(item['status'])} "
            f"| {markdown_cell(item['updated'])} "
            f"| {markdown_cell(item['goal'])} "
            f"| {markdown_cell(item['next'])} |"
        )
    if not items:
        lines.append("| _No projects_ |  |  |  |  |")
    lines.extend(
        [
            "",
            "<!-- Generated by /myproject. Edit project files, then run /myproject refresh. -->",
            "",
        ]
    )
    (projects_root / "INDEX.md").write_text("\n".join(lines))
    return items


def resolve_project(root: Path, query: str) -> Path:
    projects_root = root / PROJECTS_DIR
    direct = projects_root / slugify(query)
    if direct.is_dir():
        return direct
    lowered = query.casefold()
    matches = [
        path
        for path in project_dirs(projects_root)
        if lowered in path.name.casefold()
        or lowered in metadata(path)["name"].casefold()
    ]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        fail(f"No project matches '{query}' in {projects_root}.")
    fail(f"Project name is ambiguous: {', '.join(path.name for path in matches)}")


def create_project(root: Path, name: str, goal: str) -> None:
    ensure_local_exclude(root)
    projects_root = root / PROJECTS_DIR
    slug = slugify(name)
    project_dir = projects_root / slug
    if project_dir.exists():
        fail(f"Project already exists: {project_dir}")
    project_dir.mkdir(parents=True)
    today = date.today().isoformat()
    safe_goal = goal.strip() or "[NEEDS CLARIFICATION]"

    (project_dir / "README.md").write_text(
        f"""# {name}

Status: active
Created: {today}
Updated: {today}

## Goal

{safe_goal}

## Workstreams

| ID | Workstream | Status | Plan |
| --- | --- | --- | --- |
| | _Not decomposed_ | todo | [Working plan]({markdown_path(project_dir / "plan.md")}) |

## Shared context

- **Repository:** `{root}`
- **Plan:** [plan.md]({markdown_path(project_dir / "plan.md")})
- **References:** [references.md]({markdown_path(project_dir / "references.md")})
- **Decisions:** [decisions.md]({markdown_path(project_dir / "decisions.md")})
- **Parked for later:** [parked-for-later.md]({markdown_path(project_dir / "parked-for-later.md")})

## Current state

Project created; scope and implementation plan have not been finalized.

## Next actions

- [ ] Refine scope and working plan.
- [ ] Add relevant code and document references.
- [ ] Decompose into workstreams with `/bigplan` if needed.

## Progress log

### {today} — Project created
- Status: active
- Did: Created the repository-local project workspace.
- Open / next: Refine the plan and references.
"""
    )
    (project_dir / "plan.md").write_text(
        f"""# {name} — working plan

Status: draft
Parent: [README.md]({markdown_path(project_dir / "README.md")})

## Scope

### In scope

- [NEEDS CLARIFICATION]

### Out of scope

- [NEEDS CLARIFICATION]

## Approach

[NEEDS CLARIFICATION]

## Milestones

1. Confirm scope and success criteria.
2. Investigate current behavior and relevant prior art.
3. Finalize implementation and verification steps.

## Risks

- [NEEDS CLARIFICATION]

## Open questions

- [NEEDS CLARIFICATION]
"""
    )
    (project_dir / "references.md").write_text(
        f"""# {name} — references

Parent: [README.md]({markdown_path(project_dir / "README.md")})

## Repository references

- [NEEDS CLARIFICATION]

## External references

- [NEEDS CLARIFICATION]
"""
    )
    (project_dir / "decisions.md").write_text(
        f"""# {name} — decisions

Parent: [README.md]({markdown_path(project_dir / "README.md")})

Record durable decisions and their rationale here.

## Decisions

_No decisions recorded._
"""
    )
    (project_dir / "parked-for-later.md").write_text(project_parked_content(name, project_dir))
    refresh_index(root)
    emit(
        "success",
        action="created",
        name=name,
        slug=slug,
        path=str(project_dir),
        files=sorted(path.name for path in project_dir.iterdir()),
    )


def list_projects(root: Path, include_archived: bool) -> None:
    ensure_local_exclude(root)
    items = refresh_index(root)
    if not include_archived:
        items = [item for item in items if item["status"] != "archived"]
    emit("success", workspace=str(root), projects=items)


def resume_project(root: Path, query: str) -> None:
    project_dir = resolve_project(root, query)
    item = metadata(project_dir)
    parked = project_dir / "parked-for-later.md"
    if not parked.exists():
        parked.write_text(project_parked_content(item["name"], project_dir))
    files = [
        str(path)
        for path in (
            project_dir / "README.md",
            project_dir / "plan.md",
            project_dir / "decisions.md",
            project_dir / "references.md",
            project_dir / "parked-for-later.md",
        )
        if path.exists()
    ]
    emit("success", action="resume", project=item, read_in_order=files)


def archive_project(root: Path, query: str) -> None:
    project_dir = resolve_project(root, query)
    readme = project_dir / "README.md"
    text = readme.read_text()
    today = date.today().isoformat()
    if re.search(r"^Status:", text, flags=re.MULTILINE):
        text = re.sub(r"^Status:.*$", "Status: archived", text, count=1, flags=re.MULTILINE)
    else:
        text = text.replace("\n", "\n\nStatus: archived\n", 1)
    if re.search(r"^Updated:", text, flags=re.MULTILINE):
        text = re.sub(r"^Updated:.*$", f"Updated: {today}", text, count=1, flags=re.MULTILINE)
    readme.write_text(text)
    refresh_index(root)
    emit("success", action="archived", path=str(project_dir))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", help="Workspace/repository root; defaults to the current Git root.")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="Create a local project.")
    create.add_argument("name")
    create.add_argument("--goal", default="")

    listing = commands.add_parser("list", help="List local projects.")
    listing.add_argument("--all", action="store_true", dest="include_archived")

    resume = commands.add_parser("resume", help="Resolve a project for resumption.")
    resume.add_argument("name")

    archive = commands.add_parser("archive", help="Archive a project without deleting it.")
    archive.add_argument("name")

    commands.add_parser("refresh", help="Regenerate the project index.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    root = resolve_root(args.root)
    if args.command == "create":
        create_project(root, args.name, args.goal)
    elif args.command == "list":
        list_projects(root, args.include_archived)
    elif args.command == "resume":
        resume_project(root, args.name)
    elif args.command == "archive":
        archive_project(root, args.name)
    elif args.command == "refresh":
        ensure_local_exclude(root)
        emit("success", workspace=str(root), projects=refresh_index(root))
    else:
        fail(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        fail(str(error))
