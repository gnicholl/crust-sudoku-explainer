# Builds the whole website into site/:
#   site/            -> the solver (web/index.html + web/worker.js)
#   site/src/        -> the python files the solver runs in the browser
#   site/docs/       -> the documentation (built by zensical from docs/)
#   site/examples/   -> the example puzzles + index.json listing them (the "Stored" tab)
#
# usage: python build_site.py          (needs: pip install zensical)
# preview: python -m http.server --directory site   then open http://localhost:8000/

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"

sys.path.insert(0, str(ROOT))
from src.puzzleinput import parse_puzzle_text, puzzle_tags

# start from an empty site/ so no old files are left behind
shutil.rmtree(SITE, ignore_errors=True)

# documentation -> site/docs/ (see site_dir in zensical.toml)
subprocess.run([sys.executable, "-m", "zensical", "build", "--clean"], cwd=ROOT, check=True)

# solver -> site/
for name in ["index.html", "worker.js"]:
  shutil.copy2(ROOT / "web" / name, SITE / name)
shutil.copytree(ROOT / "src", SITE / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


# example puzzles -> site/examples/ (with subfolders, e.g. examples/h4nv/)
# All .txt files in examples/, also the ones in .gitignore: those only exist
# locally, the GitHub Action checks out tracked files only, so they show up
# in a local build but never on the website.
EXAMPLES = ROOT / "examples"


def read_example(path):
  # metadata and tags of a puzzle file, read with the same rules as the solver
  # (src/puzzleinput.py doesn't need numpy/matplotlib, which the build doesn't install)
  # "file" is the path inside examples/, e.g. "h4nv/void_of_crust_II.txt"
  file = path.relative_to(EXAMPLES).as_posix()
  try:
    values, metadata = parse_puzzle_text(path.read_text(encoding="utf-8"))
  except ValueError as e:
    sys.exit("example puzzle " + file + " can't be read: " + str(e))
  return {"file": file, **metadata, "tags": puzzle_tags(values)}


examples = []
for path in sorted(EXAMPLES.rglob("*.txt")):
  example = read_example(path)
  target = SITE / "examples" / example["file"]
  target.parent.mkdir(parents=True, exist_ok=True)
  shutil.copy2(path, target)
  examples.append(example)
(SITE / "examples").mkdir(exist_ok=True)
examples.sort(key=lambda e: (e.get("title", e["file"]).lower(), e["file"]))
(SITE / "examples" / "index.json").write_text(json.dumps(examples, indent=2, ensure_ascii=False), encoding="utf-8")

print("website built in " + str(SITE))
