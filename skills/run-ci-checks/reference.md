# Local CI manifest — reference

## File location

Default (gitignored): `.cursor/skills/local/run-ci-checks/local-ci-manifest.md` or `.cursor/skills/local/run-ci-checks/local-ci-manifest.json`.

## Staleness hash

Store the output of:

```bash
git log -1 --format=%H -- .github/workflows .github/repo.yml
```

If the repo uses another file for required checks (e.g. branch protection documented elsewhere), add that path to the command and document it in the manifest.

## Markdown manifest template

````markdown
# Local CI manifest

- **Updated:** <ISO-8601>
- **Repo root:** <path or implicit>
- **Workflows config hash:** <git log -1 ...>

## Required checks → local commands

| Required check name | Workflow / job                         | Local command(s) | Notes |
| ------------------- | -------------------------------------- | ---------------- | ----- |
| `build / build`     | `continuous_integration.yml` / `build` | `…`              |       |

## CI-only / skipped locally

- **Step or check:** … — **Reason:** …

## Ordered run list (local-safe)

```bash
# 1. install
# 2. lint / format check
# 3. typecheck
# 4. test
# 5. build
```
````

## Partial validation options

- E2E scoped: …

````

## JSON manifest shape (optional)

```json
{
  "updatedAt": "2026-03-20T12:00:00Z",
  "workflowsConfigHash": "<40-char sha>",
  "requiredChecks": [
    {
      "checkName": "build / build",
      "workflowFile": ".github/workflows/continuous_integration.yml",
      "jobId": "build",
      "localCommands": [{ "cwd": ".", "cmd": "pnpm install && pnpm run …" }],
      "notReproducibleLocally": null
    }
  ],
  "ciOnlySkipped": [{ "name": "Deploy preview", "reason": "secrets + hosted env" }],
  "orderedRun": ["…"]
}
````

Fields are illustrative; extend only when useful. Keep `localCommands` as arrays so multi-step jobs map cleanly.
