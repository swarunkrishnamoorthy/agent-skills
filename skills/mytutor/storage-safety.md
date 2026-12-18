# Storage Safety

Use this before editing `INDEX.md`, a topic `README.md`, or `SKILL.md`.

## Paths

- Skill source: `~/mytutor/SKILL.md`
- Index: `~/mytutor/INDEX.md`
- Per topic: `~/mytutor/topics/<slug>/`
  - `README.md` (hub + frontmatter), `research.md`, `references.md`
  - `lessons/YYYY-MM-DD.md`, `transcripts/YYYY-MM-DD.md`

## Safety Rules

The Read tool has previously returned stale content for large index/skill
files, which caused clobbers. So:

1. Before editing `INDEX.md` or `SKILL.md`, read the current file from disk
   with Shell if unsure it's current: `cat <path>`.
2. After editing and before any commit, run `git diff --stat HEAD <path>` and
   inspect the diff.
3. On Save / Add or Append note, the expected diff is mostly insertions (a new
   `topics/<slug>/` tree + one line added to `INDEX.md`). If there are
   significant unintended deletions, stop and recover from `HEAD`.
4. Prefer per-topic edits: a topic's content lives in `topics/<slug>/`, so most
   changes touch one small file, not a monolith. Restructures that move many
   sections should be done with a Python script + a "no content dropped"
   assertion, writing to a temp path and swapping only after verification.
5. `lessons/*.md` and `transcripts/*.md` are write-once; `README.md` /
   `research.md` / `references.md` are edit-in-place.

## Confidentiality

Topic notes can contain private or employer-confidential material. Keep your
notes repo private, do not publish or sync it to an external service, and never
save API keys, credentials, or secrets in any file.

## Git History

This repo preserves MyTutor's learning history. When committing is allowed, use
short messages such as `add topic: Kafka`, `note on Kafka`,
`lesson: gRPC vs HTTP`, or `tweak: gloss DI on first use`.
