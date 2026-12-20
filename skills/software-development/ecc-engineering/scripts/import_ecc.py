"""Re-import the ECC library into this skill.

Usage (from anywhere):
    python scripts/import_ecc.py                # clone latest main to a temp dir and import
    python scripts/import_ecc.py --src <clone>  # import from an existing checkout

The destination is this skill's own references/library/ directory. Existing files are
overwritten; nothing outside the skill directory is touched. Sources: affaan-m/ECC (MIT).
"""

import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
LIB = SKILL_DIR / "references" / "library"

KEEP_DOCS = [
    "SKILL-DEVELOPMENT-GUIDE.md", "the-longform-guide.md", "the-shortform-guide.md",
    "PLAN-PRD-PATTERN.md", "token-optimization.md", "capability-surface-selection.md",
    "skill-adaptation-policy.md", "SKILL-PLACEMENT-POLICY.md", "MANUAL-ADAPTATION-GUIDE.md",
    "continuous-learning-v2-spec.md", "SELECTIVE-INSTALL-ARCHITECTURE.md",
    "ECC-2.0-REFERENCE-ARCHITECTURE.md", "MCP-CONNECTOR-POLICY.md", "HERMES-SETUP.md",
]
KEEP_ROOT = ["AGENTS.md", "CLAUDE.md", "VERSION"]


def frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"').strip("'")
    return fm


def trunc(s, n=150):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "\u2026"


def import_from(src: pathlib.Path) -> dict:
    for sub in ["skills", "agents", "rules", "docs"]:
        (LIB / sub).mkdir(parents=True, exist_ok=True)

    skills, agents = [], []
    for d in sorted((src / "skills").iterdir()):
        f = d / "SKILL.md"
        if not f.is_file():
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        fm = frontmatter(txt)
        shutil.copyfile(f, LIB / "skills" / f"{d.name}.md")
        skills.append({"name": d.name, "desc": fm.get("description", ""),
                       "lines": txt.count("\n") + 1})

    for f in sorted((src / "agents").glob("*.md")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        fm = frontmatter(txt)
        shutil.copyfile(f, LIB / "agents" / f.name)
        agents.append({"name": f.stem, "desc": fm.get("description", ""),
                       "lines": txt.count("\n") + 1})

    rule_langs = set()
    for d in sorted((src / "rules").iterdir()):
        if not d.is_dir():
            continue
        (LIB / "rules" / d.name).mkdir(parents=True, exist_ok=True)
        for f in sorted(d.glob("*.md")):
            shutil.copyfile(f, LIB / "rules" / d.name / f.name)
        rule_langs.add(d.name)

    for name in KEEP_DOCS:
        p = src / "docs" / name
        if p.is_file():
            shutil.copyfile(p, LIB / "docs" / name)
    for name in KEEP_ROOT:
        p = src / name
        if p.is_file():
            shutil.copyfile(p, LIB / name)

    out = ["# ECC Library Catalog", "",
           "Full text of every skill, agent and rule set imported from "
           "[affaan-m/ECC](https://github.com/affaan-m/ECC) (MIT). Read any entry with "
           "`skill_view(name='ecc-engineering', file_path='references/library/<path>')`.", "",
           f"## Skills ({len(skills)})", "", "| skill | lines | full text | summary |", "|---|---|---|---|"]
    out += [f"| `{s['name']}` | {s['lines']} | `skills/{s['name']}.md` | {trunc(s['desc'])} |"
            for s in skills]
    out += ["", f"## Agents ({len(agents)})", "", "| agent | lines | full text | summary |", "|---|---|---|---|"]
    out += [f"| `{a['name']}` | {a['lines']} | `agents/{a['name']}.md` | {trunc(a['desc'])} |"
            for a in agents]
    out += ["", "## Rules", "",
            "Always-follow standards per language: `common/` plus "
            + ", ".join(f"`{l}/`" for l in sorted(rule_langs) if l != "common") + ".",
            "Each directory holds `coding-style.md`, `testing.md`, `security.md`, `patterns.md`, "
            "`hooks.md` (some also `agents.md`, `code-review.md`, `development-workflow.md`, "
            "`git-workflow.md`, `performance.md`).", "", "## Docs", ""]
    out += [f"- `docs/{f.name}`" for f in sorted((LIB / "docs").glob("*"))]
    (LIB / "CATALOG.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    return {"skills": len(skills), "agents": len(agents), "rule_langs": len(rule_langs)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="existing ECC checkout to import from")
    args = ap.parse_args()

    tmp = None
    if args.src:
        src = pathlib.Path(args.src).resolve()
    else:
        tmp = tempfile.mkdtemp(prefix="ecc-import-")
        src = pathlib.Path(tmp) / "ecc"
        print(f"cloning affaan-m/ECC into {src}")
        subprocess.run(["git", "clone", "--depth", "1",
                        "https://github.com/affaan-m/ECC.git", str(src)], check=True)

    try:
        stats = import_from(src)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)

    size = sum(f.stat().st_size for f in SKILL_DIR.rglob("*") if f.is_file())
    print(f"imported: {stats['skills']} skills, {stats['agents']} agents, "
          f"{stats['rule_langs']} rule sets -> {LIB}")
    print(f"skill dir size: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
