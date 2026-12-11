// Runs the python solver in the browser with Pyodide.
// It runs in a Web Worker so that the page stays responsive while solving.

const PYODIDE_VERSION = "0.27.7";
importScripts(`https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/pyodide.js`);

// python files of the solver, relative to the repository root
const SOURCE_FILES = [
  "src/solver.py",
  "src/crustpuzzle/crustpuzzle.py",
  "src/techniques/headclasses.py",
  "src/techniques/helpers.py",
  "src/techniques/classic.py",
  "src/techniques/spires.py",
  "src/techniques/misc.py",
  "src/techniques/regionbuilding/basic.py",
  "src/techniques/regionbuilding/finalregions.py",
  "src/techniques/regionbuilding/paths.py",
];

// where the src/ folder is, seen from this worker file:
//   on the website, src/ sits next to worker.js  (site/worker.js -> site/src/...)
//   in the repository, it is one folder up       (web/worker.js  -> src/...)
const SOURCE_BASE_CANDIDATES = ["./", "../"].map((p) => new URL(p, self.location.href));

async function findSourceBase() {
  for (const base of SOURCE_BASE_CANDIDATES) {
    const response = await fetch(new URL(SOURCE_FILES[0], base), { method: "HEAD" });
    if (response.ok) return base;
  }
  throw new Error("could not find the solver's python files (src/)");
}

const HOME = "/home/pyodide";

const PY_SETUP = `
import sys
if "${HOME}" not in sys.path:
    sys.path.insert(0, "${HOME}")

import matplotlib
matplotlib.use("Agg")  # no screen in a web worker, draw to images instead

from src import solver

puzzle = None
techniques = None

def web_load(text):
    global puzzle, techniques
    puzzle = solver.puzzle_from_text(text)
    techniques = solver.build_techniques()
    return solver.puzzle_png_base64(puzzle)

def web_step():
    tech = solver.solve_step(puzzle, techniques)
    return {
        "progress": tech is not None,
        "solved": solver.is_solved(puzzle),
        "solution": solver.solution_string(puzzle),
        "image": solver.puzzle_png_base64(puzzle),
    }

import time
import js

# drawing the grid takes a moment, so while solving show the current state
# at most every GRID_UPDATE_SECONDS instead of after every single step
GRID_UPDATE_SECONDS = 1.0

def web_solve():
    last_update = time.monotonic()

    def on_step(n_steps):
        nonlocal last_update
        if time.monotonic() - last_update >= GRID_UPDATE_SECONDS:
            js.postProgress(solver.puzzle_png_base64(puzzle), n_steps)
            last_update = time.monotonic()

    solved = solver.solve(puzzle, techniques, on_step=on_step)
    return web_result(solved)

def web_result(solved):
    return {
        "solved": solved,
        "solution": solver.solution_string(puzzle),
        "rating": solver.difficulty_rating(techniques),
        "summary": [list(row) for row in solver.technique_summary(techniques)],
        "image": solver.puzzle_png_base64(puzzle),
    }
`;

let pyodide = null;

function post(type, data = {}) {
  self.postMessage({ type, ...data });
}

// called from python (web_solve) with the current grid while solving
self.postProgress = (image, steps) => post("progress", { image, steps });

async function writeSources() {
  const base = await findSourceBase();
  for (const path of SOURCE_FILES) {
    const response = await fetch(new URL(path, base));
    if (!response.ok) {
      throw new Error(`could not load ${path} (HTTP ${response.status})`);
    }
    const fullPath = `${HOME}/${path}`;
    pyodide.FS.mkdirTree(fullPath.substring(0, fullPath.lastIndexOf("/")));
    pyodide.FS.writeFile(fullPath, await response.text());
  }
}

async function init() {
  post("status", { text: "Loading Python…" });
  pyodide = await loadPyodide();

  post("status", { text: "Loading numpy and matplotlib…" });
  // keep Pyodide's own loading messages out of the solver log
  await pyodide.loadPackage(["numpy", "matplotlib"], { messageCallback: () => {} });

  post("status", { text: "Loading solver…" });
  await writeSources();
  pyodide.setStdout({ batched: () => {} });
  pyodide.setStderr({ batched: () => {} });
  pyodide.runPython(PY_SETUP);

  // from now on, everything the solver prints (steps taken, trial & error progress) goes to the log
  pyodide.setStdout({ batched: (line) => post("log", { line }) });
  pyodide.setStderr({ batched: (line) => post("log", { line }) });

  post("ready");
}

function call(name, ...args) {
  const fn = pyodide.globals.get(name);
  try {
    const result = fn(...args);
    if (result && typeof result.toJs === "function") {
      const js = result.toJs({ dict_converter: Object.fromEntries });
      result.destroy();
      return js;
    }
    return result;
  } finally {
    fn.destroy();
  }
}

const ready = init().catch((error) => {
  post("fatal", { message: String(error.message || error) });
  throw error;
});

self.onmessage = async (event) => {
  await ready;
  const { action, text } = event.data;
  try {
    if (action === "load") {
      post("loaded", { image: call("web_load", text) });
    } else if (action === "step") {
      post("stepped", call("web_step"));
    } else if (action === "solve") {
      post("status", { text: "Solving…" });
      post("finished", call("web_solve"));
    }
  } catch (error) {
    // python errors (e.g. a badly formatted puzzle) end up here
    post("error", { message: pythonErrorMessage(error) });
  }
};

function pythonErrorMessage(error) {
  const message = String(error.message || error).trim();
  // the last line of a python traceback is the actual error, e.g. "ValueError: ..."
  const lines = message.split("\n").filter((l) => l.trim());
  return lines[lines.length - 1] || message;
}
