"""Install the skills in this repository for your coding agent.

  python install.py                      both skills into ~/.claude/skills   (Claude Code)
  python install.py --codex              both skills into ~/.codex/skills    (Codex; honours CODEX_HOME)
  python install.py --skills-dir PATH    both skills into PATH               (a project's .claude/skills, for example)
  python install.py --only blender-to-web
  python install.py --update             replace skills that are already there (the old copy is kept beside it)

It copies skills/blender-by-parts and skills/blender-to-web. It never deletes anything: with --update an existing
skill folder is renamed to <name>.old-<date> first. The runnable infinity example (examples/) stays in the
repository; it is not part of either skill.

After installing blender-to-web, run `npm install` once in its scripts folder (this script tells you where).
"""
import argparse
import os
import shutil
import time
from pathlib import Path

SKILLS = ["blender-by-parts", "blender-to-web"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--codex", action="store_true", help="install into the Codex skills folder")
    ap.add_argument("--skills-dir", type=Path, help="install into this folder instead")
    ap.add_argument("--only", choices=SKILLS, help="install one skill")
    ap.add_argument("--update", action="store_true", help="replace an installed skill (the old one is renamed, not deleted)")
    a = ap.parse_args()

    repo = Path(__file__).resolve().parent
    if a.skills_dir:
        parent = a.skills_dir.expanduser()
    elif a.codex:
        parent = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "skills"
    else:
        parent = Path.home() / ".claude" / "skills"
    parent = parent.resolve()
    if parent == repo or repo in parent.parents:
        ap.error("choose a skills folder outside this repository")
    parent.mkdir(parents=True, exist_ok=True)

    done = []
    for name in ([a.only] if a.only else SKILLS):
        src, dst = repo / "skills" / name, parent / name
        if dst.exists():
            if not a.update:
                print(f"skipped {name}: already at {dst} (use --update to replace it)")
                continue
            kept = parent / f"{name}.old-{time.strftime('%Y%m%d-%H%M%S')}"
            dst.rename(kept)
            print(f"kept your previous copy as {kept}")
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules"))
        done.append(name)
        print(f"installed {name} -> {dst}")
    if "blender-to-web" in done:
        print(f"\nonce, for the web tools:   cd \"{parent / 'blender-to-web' / 'scripts'}\"   then   npm install")
    if done:
        print("\nStart a new session and type:   Use the blender-by-parts skill.   (first prompts are in the README)")


if __name__ == "__main__":
    main()
