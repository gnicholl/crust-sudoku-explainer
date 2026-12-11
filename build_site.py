# Builds the whole website into site/:
#   site/            -> the solver (web/index.html + web/worker.js)
#   site/src/        -> the python files the solver runs in the browser
#   site/docs/       -> the documentation (built by zensical from docs/)
#
# usage: python build_site.py          (needs: pip install zensical)
# preview: python -m http.server --directory site   then open http://localhost:8000/

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"

# start from an empty site/ so no old files are left behind
shutil.rmtree(SITE, ignore_errors=True)

# documentation -> site/docs/ (see site_dir in zensical.toml)
subprocess.run([sys.executable, "-m", "zensical", "build", "--clean"], cwd=ROOT, check=True)

# solver -> site/
for name in ["index.html", "worker.js"]:
  shutil.copy2(ROOT / "web" / name, SITE / name)
shutil.copytree(ROOT / "src", SITE / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

print("website built in " + str(SITE))
