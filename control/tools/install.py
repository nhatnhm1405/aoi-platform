#!/usr/bin/env python3
"""Copy native instructions and skills into another project. No overwrite by default."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--target", type=Path, required=True)
p.add_argument("--tool", choices=["codex", "claude"], required=True)
p.add_argument("--force", action="store_true", help="Overwrite files already present")
a = p.parse_args()
target = a.target.expanduser().resolve()
if not target.is_dir():
    p.error("--target must be an existing project directory")
if target == ROOT or ROOT in target.parents:
    p.error("Select a separate project root, not this kit or its child")

header = "# Imported Control Instructions\n\n"
base = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
base += "\n\n# Shared Engineering Rules\n\n"
for rel in ("rules/engineering.md", "rules/security.md", "rules/git.md"):
    base += f"\n\n<!-- {rel} -->\n" + (ROOT / rel).read_text(encoding="utf-8")
path = target / ("AGENTS.md" if a.tool == "codex" else "CLAUDE.md")
written = []
skipped = []
def save(dst, content):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and not a.force:
        skipped.append(str(dst))
        return
    dst.write_text(content, encoding="utf-8")
    written.append(str(dst))

save(path, header + base)
skill_base = target / (".agents/skills" if a.tool == "codex" else ".claude/skills")
for src in sorted((ROOT / "skills").glob("*/SKILL.md")):
    save(skill_base / src.parent.name / "SKILL.md", src.read_text(encoding="utf-8"))
print(f"Installed {len(written)} files. Skipped {len(skipped)} existing files.")
for x in skipped:
    print(f"SKIP {x} (use --force to replace)")
print("Note: this copies skills/instructions, not role auto-routing. Invoke roles/workflows explicitly as needed.")
