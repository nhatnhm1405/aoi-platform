#!/usr/bin/env python3
"""Structural validation for the control kit; stdlib only."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
required = ["README.md", "AGENTS.md", "rules/security.md", "rules/git.md", "rules/engineering.md", "workflows/feature-development.md"]
errors = []
for rel in required:
    if not (ROOT / rel).is_file():
        errors.append(f"Missing {rel}")
skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
if not skills:
    errors.append("No skills found")
for p in skills:
    data = p.read_text(encoding="utf-8")
    if not re.match(r"^---\s*\nname: [a-z0-9-]+\ndescription: .+?\n---\n", data):
        errors.append(f"Invalid frontmatter: {p.relative_to(ROOT)}")
    name = re.search(r"^name: (.+)$", data, re.M)
    if not name or p.parent.name != name.group(1).strip():
        errors.append(f"Skill name mismatch: {p.relative_to(ROOT)}")
if errors:
    print("\n".join("ERROR: " + x for x in errors))
    raise SystemExit(1)
print(f"OK: {len(skills)} skills, {len(required)} key files")
