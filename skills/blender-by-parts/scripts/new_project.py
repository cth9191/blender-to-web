"""Start a project folder from the skill's template.

  python scripts/new_project.py DESTINATION [--example]

Copies template/ (kit.py, build.py, tools/, farm/, parts/05_standin.py, RULES.md, SCORE.md) into DESTINATION and makes
the empty folders the method uses. --example also copies the toy beacon (parts.json, shot.json, three parts and a shot)
so the tools can be tried before there is a real object. The destination must not exist or must be empty: this never
writes over a project.
"""
import os
import shutil
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
if not args:
    sys.exit(__doc__)
dest = os.path.abspath(args[0])
if os.path.exists(dest) and os.listdir(dest):
    sys.exit(f"{dest} exists and is not empty")
shutil.copytree(os.path.join(SKILL, "template"), dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
if "--example" in sys.argv:
    shutil.copytree(os.path.join(SKILL, "example"), dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "proof", "README.md"))
for d in ("concepts", "views", "refs", "briefs", "previews", "renders", "review", "review/keys", "logs", "out"):
    os.makedirs(os.path.join(dest, d), exist_ok=True)
print("project ready:", dest)
print("next: write parts.json (or try the example):  python tools/envelope_check.py")
