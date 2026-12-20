---
name: github
description: "GitHub via gh CLI: PRs, issues, reviews, repos, auth."
version: 2.0.0
author: Ben Barclay (benbarclay), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [github, gh, git, pull-requests, issues, code-review, repos, auth, ci]
    category: software-development
    related_skills: [codebase-inspection, requesting-code-review]
---

# GitHub

Work GitHub end to end with the `gh` CLI (REST fallback where noted): auth,
issues, the PR lifecycle, issue-to-PR delivery, code review, and repo
management. This skill consolidates six former skills; each workflow lives
complete in its reference file — ALWAYS read the matching reference before
starting that workflow, the body below only routes.

## Routing

| Task | Read first |
|---|---|
| Auth broken / new machine / token or SSH setup / gh login | `references/auth.md` |
| Create, triage, label, assign, close issues | `references/issues.md` |
| Branch, commit, open PR, watch CI, merge | `references/pr-workflow.md` |
| Carry an ISSUE to a verified PR (full delivery loop) | `references/issue-to-pr.md` |
| Review someone's PR: diffs, inline comments, verdict | `references/code-review.md` |
| Clone/create/fork repos, remotes, releases | `references/repo-management.md` |

Supporting assets: `scripts/gh-env.sh` + `scripts/git-credential-token.py`
(auth helpers), `scripts/gh-install-windows.sh` (winget-less Windows install:
release zip via mirror + unzip + user-PATH write), `scripts/gh-device-login.sh`
(TTY-free OAuth device login: prints the code, polls, stores the token, sets git
identity), `templates/` (PR bodies, bug report, feature request),
`references/ci-troubleshooting.md`, `references/conventional-commits.md`,
`references/github-api-cheatsheet.md`, `references/review-output-template.md`.

## Standing practice

- **Every repo is public.** Never ask and never default to private; scrub secrets (private keys,
  tokens, `.env`, key material) before the first commit — a public first commit is readable forever.
- **Publishing is part of the job, not a follow-up request.** Finish a project → push it and hand over
  the link. Change a project → end with a new published version: version bump, rebuild from the
  committed tree, commit + push, tag + release with the artifact, then read the release back.
- **English only.** Nothing Persian may be published: no `README.fa.md`, no Persian links in
  `README.md`, no Persian repo descriptions, release notes, commit subjects or filenames. If one slips
  in, delete the file, remove links to it in the same commit, and verify the remote tree and README are
  free of Persian characters (`grep -P '[\x{0600}-\x{06FF}]'`) before reporting done.

## Core discipline (applies to every workflow)

- Preflight once per session: `gh auth status` — if it fails, go to
  `references/auth.md` before anything else.
- Authentication is never typed into chat: when a login is needed, start the device flow in the
  background, hand the user the `github.com/login/device` code, and let `gh` store the token itself —
  never ask the user for their password or a PAT in the conversation.
- Prefer `gh` over raw REST; drop to `gh api` only for endpoints the
  porcelain lacks (the cheatsheet lists them).
- Never report CI green without checking `gh pr checks` yourself; never
  claim merged without verifying `state,mergedAt`.
- Read full context before writing: `gh issue view --comments` /
  `gh pr view --comments` — decisions live in threads, not titles.
- **Rebase before you push.** These repos are edited from several sessions, so `git push` rejects a
  stale `main` (`fetch first`). Run `git fetch origin && git rebase origin/main`; a file that
  upstream deleted while you modified it resolves with `git rm --cached <file>` — keeps the local
  copy, drops it from the repo (the right move for a Persian README on an English-only repo).
- **`GIT_EDITOR=true` on every automated `rebase --continue` / `commit`.** A configured editor (even
  `unix2dos`) blocks the command until the timeout and the rebase sits half-applied.
- **Never force-update or delete a tag or release to correct a mistake.** Tags are public history;
  moving one needs explicit approval and usually cannot happen in an unattended turn. Correct course
  by bumping the version and publishing a new tag + release, and report the stray one so the user can
  choose.
- **Remote writes need a user-initiated turn.** A turn that starts from a background notification
  cannot push or create releases (it is refused with "waiting for the user"). Put every remote write
  for one deliverable into a single command so one approval covers it; if it is refused, hand the
  exact commands back in the report instead of retrying.
- Sweep for duplicates before creating anything:
  `gh pr list --search` / `gh issue list --search`.

## Verification

- The workflow's own reference file defines done for that task.
- Cross-cutting: every claim about remote state (CI, merge, release,
  issue state) is backed by a fresh `gh` read, never memory.
