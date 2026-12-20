# Hermes Skills — software-development

**39 skills · 7.7 MB** — every skill from the `software-development` category of a Hermes Agent profile's skills directory, published as a standalone repository.

Part of the [**hermes-skills**](https://github.com/Ali-kahnamoye/hermes-skills) archive, which holds all categories in one place.

Each folder is a complete skill: the `SKILL.md` the agent reads, plus whatever that skill needs at
runtime — reference files, scripts, templates and assets. Nothing is summarised or trimmed.

## Install

```bash
# Linux / macOS / Git Bash
./install.sh                 # every skill in this repository
./install.sh archify         # just one
```

```powershell
# Windows / PowerShell
pwsh -File ./install.ps1
pwsh -File ./install.ps1 -Name archify,remotion
```

Skills are copied to `<skills-dir>/software-development/<skill>/` under the Hermes skills directory —
`%LOCALAPPDATA%\hermes\skills` on Windows, `~/.hermes/skills` elsewhere. Set `HERMES_SKILLS` to
point at a different directory. Restart Hermes (or start a new session) to pick them up.

## Layout

```
skills/software-development/<skill-name>/
├── SKILL.md        # frontmatter (name / description / tags) + the instructions
├── references/     # long-form references the SKILL.md points to
├── scripts/        # executables the skill runs
├── templates/      # ready-made templates
└── assets/         # images, fonts, sample data
```

## Skills

| Skill | What it covers | Size |
|---|---|---:|
| [`android-apk-cli`](skills/software-development/android-apk-cli/) | Build, sign and ship Android APKs without Studio or Gradle. | 102 KB |
| [`android-custom-rom-flashing`](skills/software-development/android-custom-rom-flashing/) | Use when flashing a ROM/GSI or installing APKs over adb. | 35 KB |
| [`antigravity-patch`](skills/software-development/antigravity-patch/) | Patch and run Google Antigravity in restricted regions. | 10 KB |
| [`brainstorming`](skills/software-development/brainstorming/) | Use when starting any new build, feature, or design work. | 78 KB |
| [`caveman`](skills/software-development/caveman/) | Terse caveman voice: answer first, fluff gone, every technical fact kept. Use for /caveman, "caveman mode", "talk like caveman", "be brief", "less… | 8 KB |
| [`caveman-compress`](skills/software-development/caveman-compress/) | Compress a memory file such as CLAUDE.md or a todo list into caveman format to save input tokens, keeping a readable backup. Sends the file's text to… | 114 KB |
| [`claudeception`](skills/software-development/claudeception/) | Claudeception is a continuous learning system that extracts reusable knowledge from work sessions. Triggers: (1) /claudeception command to review… | 49 KB |
| [`codebase-inspection`](skills/software-development/codebase-inspection/) | Inspect codebases w/ pygount: LOC, languages, ratios. | 4 KB |
| [`continuous-learning`](skills/software-development/claudeception/.claude/skills/continuous-learning/) | Continuous learning system that extracts reusable knowledge from work sessions. Triggers: (1) /continuous-learning command to review session… | 13 KB |
| [`diagnosing-superpowers`](skills/software-development/diagnosing-superpowers/) | Use when a superpowers session went wrong and your human partner wants to know why — repeated work, ignored plans, stumbles, poor results, a skill… | 41 KB |
| [`dogfood`](skills/software-development/dogfood/) | Exploratory QA of web apps: find bugs, evidence, reports. | 14 KB |
| [`ecc-engineering`](skills/software-development/ecc-engineering/) | Use when building, reviewing or verifying software: ECC gates. | 4.0 MB |
| [`execplan`](skills/software-development/execplan/) | When writing complex features or significant refactors or user ask explicitly, use an ExecPlan from design to implementation. | 16 KB |
| [`executing-plans`](skills/software-development/executing-plans/) | Use when executing a written plan task by task with checks. | 21 KB |
| [`game-packet-routing`](skills/software-development/game-packet-routing/) | Use when building game ping/latency or packet-routing tools. | 8 KB |
| [`github`](skills/software-development/github/) | GitHub via gh CLI: PRs, issues, reviews, repos, auth. | 100 KB |
| [`graphify`](skills/software-development/graphify/) | Use for any question about a codebase, its architecture, file relationships, or project content — especially when graphify-out/ exists, where the… | 102 KB |
| [`gstack`](skills/software-development/gstack/) | Install and use gstack in Capy and Claude Code. Load at session start to check this machine, and for gstack planning, code review, debugging, QA,… | 70 KB |
| [`idea-to-design-doc`](skills/software-development/idea-to-design-doc/) | Use when turning a rough idea into a focused product/design Markdown doc through guided questions, without moving into implementation too early. | 6 KB |
| [`idea-to-implementation-doc`](skills/software-development/idea-to-implementation-doc/) | Use when reviewing one specific idea/design doc, researching similar products, and producing a separate technical implementation plan or roadmap. | 18 KB |
| [`per-app-vpn-routing`](skills/software-development/per-app-vpn-routing/) | Use when only one app should use a VPN or proxy. | 10 KB |
| [`planning-with-files`](skills/software-development/planning-with-files/) | Persistent file-based planning for multi-step AI-agent work. Keeps task_plan.md, findings.md, and progress.md on disk; lifecycle hooks inject… | 622 KB |
| [`playwright-core`](skills/software-development/playwright-core/) | Battle-tested Playwright patterns for writing and debugging reliable E2E, API, component, visual, accessibility, and security tests. Use when you… | 1.5 MB |
| [`playwright-qa`](skills/software-development/playwright-qa/) | QA engineering workflows on top of Playwright. Use when a QA engineer asks to design test cases from a ticket, PRD or acceptance criteria, decide… | 31 KB |
| [`py-side6-gui-design`](skills/software-development/py-side6-gui-design/) | Use when designing a PySide6/PyQt desktop GUI. | 47 KB |
| [`python-debugpy`](skills/software-development/python-debugpy/) | Debug Python: pdb REPL + debugpy remote (DAP). | 15 KB |
| [`requesting-code-review`](skills/software-development/requesting-code-review/) | Pre-commit review: security scan, quality gates, auto-fix. | 9 KB |
| [`rust-egui-windows-app`](skills/software-development/rust-egui-windows-app/) | Use when shipping a Rust egui Windows desktop app. | 28 KB |
| [`simplify-code`](skills/software-development/simplify-code/) | Parallel 4-agent cleanup of recent code changes. | 14 KB |
| [`Skill Factory`](skills/software-development/skill-factory/) | A meta-skill that silently watches your workflows and automatically generates reusable Hermes skills from them. | 7 KB |
| [`spike`](skills/software-development/spike/) | Throwaway experiments to validate an idea before build. | 9 KB |
| [`systematic-debugging`](skills/software-development/systematic-debugging/) | 4-phase root cause debugging: understand bugs before fixing. | 14 KB |
| [`test-driven-development`](skills/software-development/test-driven-development/) | TDD: enforce RED-GREEN-REFACTOR, tests before code. | 10 KB |
| [`understand`](skills/software-development/understand/) | Analyze a codebase to produce an interactive knowledge graph for understanding architecture, components, and relationships | 504 KB |
| [`understand-explain`](skills/software-development/understand-explain/) | Use when you need a deep-dive explanation of a specific file, function, or module in the codebase | 5 KB |
| [`using-superpowers`](skills/software-development/using-superpowers/) | Use when starting any conversation - establishes how to find and use skills, requiring skill invocation before ANY response including clarifying… | 20 KB |
| [`verification-before-completion`](skills/software-development/verification-before-completion/) | Use when about to claim work is done, fixed, or passing. | 3 KB |
| [`windows-process-forensics`](skills/software-development/windows-process-forensics/) | Use when a process, port or file lock must be identified. | 4 KB |
| [`writing-plans`](skills/software-development/writing-plans/) | Use when a spec exists and a multi-step plan is needed. | 10 KB |

## Updating this repository

```bash
./tools/sync.sh        # re-copy this category from the live profile, rebuild README + index.json
```

```powershell
pwsh -File ./tools/sync.ps1
```

## Licensing

Every skill keeps its own `author`, `license` and `source` fields in its `SKILL.md` frontmatter.
This repository only packages them; it does not relicense anything. See [`NOTICE.md`](NOTICE.md).

_Last synced: 2026-12-20_
