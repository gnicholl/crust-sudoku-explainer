// Runs the python solver in the browser with Pyodide.
// It runs in a Web Worker so that the page stays responsive while solving.

const PYODIDE_VERSION = "0.27.7";
importScripts(`https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/pyodide.js`);

// python files of the solver, relative to the repository root
const SOURCE_FILES = [
  "src/solver.py",
  "src/puzzleinput.py",
  "src/satsolver.py",
  "src/crustpuzzle/crustpuzzle.py",
  "src/techniques/headclasses.py",
  "src/techniques/helpers.py",
  "src/techniques/classic.py",
  "src/techniques/spires.py",
  "src/techniques/misc.py",
  "src/techniques/regionbuilding/basic.py",
  "src/techniques/regionbuilding/finalregions.py",
  "src/techniques/regionbuilding/paths.py",
  "src/generate_puzzle.py"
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
from src import generate_puzzle

import copy

puzzle = None
techniques = None
# (puzzle, techniques) before the last "One step", so it can be taken back once
previous = None

def web_load(text):
    global puzzle, techniques, previous
    puzzle = solver.puzzle_from_text(text)
    techniques = solver.build_techniques(puzzle.puzzle_size)
    previous = None
    return {
        "image": solver.puzzle_png_base64(puzzle),
        "metadata": solver.metadata_line(puzzle),
        # as a dict, e.g. to name the puzzle in the list of recent puzzles
        "info": dict(puzzle.metadata),
        "tags": list(puzzle.tags),
    }

def web_step(brute_force):
    # steps until the grid shows a change (see solver.solve_visible_step),
    # the image marks what changed
    # brute_force=True finishes the puzzle with brute force where the techniques get stuck
    global previous
    # techniques count their uses, so they are copied together with the puzzle
    snapshot = copy.deepcopy((puzzle, techniques))
    applied, highlight = solver.solve_visible_step(puzzle, techniques, brute_force=brute_force)
    if applied:
        previous = snapshot
    return {
        **web_state(bool(applied), highlight),
        "steps": len(applied),
        "visible": solver.is_visible(highlight),
    }

def web_step_back():
    global puzzle, techniques, previous
    puzzle, techniques = previous
    previous = None
    return web_state(True)

def web_state(progress, highlight=None):
    return {
        "progress": progress,
        "can_step_back": previous is not None,
        "solved": solver.is_solved(puzzle),
        "solution": solver.solution_string(puzzle),
        "image": solver.puzzle_png_base64(puzzle, highlight),
        # for the summary once "One step" reaches the end, as after "Solve"
        "rating": solver.difficulty_rating(techniques),
        "summary": [list(row) for row in solver.technique_summary(techniques)],
    }

import time
import js

# drawing the grid takes a moment, so while solving show the current state
# at most every GRID_UPDATE_SECONDS instead of after every single step
GRID_UPDATE_SECONDS = 1.0

def web_solve(live_grid, brute_force):
    # live_grid=False only reports the number of steps, skipping the drawing makes solving faster
    # brute_force=False stops where the techniques get stuck (see solver.solve)
    global previous
    previous = None
    last_update = time.monotonic()

    def on_step(n_steps):
        nonlocal last_update
        if time.monotonic() - last_update >= GRID_UPDATE_SECONDS:
            image = solver.puzzle_png_base64(puzzle) if live_grid else None
            js.postProgress(image, n_steps)
            last_update = time.monotonic()

    # the solve time includes the grid updates while solving (if they are on),
    # but not loading the puzzle or drawing the final grid
    start = time.monotonic()
    solved = solver.solve(puzzle, techniques, on_step=on_step, brute_force=brute_force)
    seconds = time.monotonic() - start
    return {**web_result(solved), "seconds": seconds}

def web_result(solved):
    return {
        "solved": solved,
        "solution": solver.solution_string(puzzle),
        "rating": solver.difficulty_rating(techniques),
        "summary": [list(row) for row in solver.technique_summary(techniques)],
        "image": solver.puzzle_png_base64(puzzle),
    }
    
def make_random_crust(options=None):
    opts = options.to_py() if options is not None else {}
    return generate_puzzle.generate_puzzle(**opts)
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
    // "no-cache": always ask the server whether the file changed (an unchanged file is not
    // downloaded again), so after an update the browser doesn't mix a cached old solver.py
    // with the new worker.js
    const response = await fetch(new URL(path, base), { cache: "no-cache" });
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
  await pyodide.loadPackage(["numpy", "matplotlib", "python-sat"], { messageCallback: () => {} });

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
  const { action, text, liveGrid, bruteForce, options } = event.data;
  try {
    if (action === "load") {
      post("loaded", call("web_load", text));
    } else if (action === "step") {
      post("stepped", call("web_step", Boolean(bruteForce)));
    } else if (action === "step-back") {
      post("stepped-back", call("web_step_back"));
    } else if (action === "solve") {
      post("status", { text: "Solving…" });
      post("finished", call("web_solve", Boolean(liveGrid), Boolean(bruteForce)));
    } else if (action === "random") {
      post("status", { text: "Generating…" });
      post("random-ready", { text: call("make_random_crust",options) });
}
  } catch (error) {
    // python errors (e.g. a badly formatted puzzle) end up here,
    // the action tells the page whether the input could not be read ("load")
    post("error", { message: pythonErrorMessage(error), action });
  }
};

function pythonErrorMessage(error) {
  const message = String(error.message || error).trim();
  // the last line of a python traceback is the actual error, e.g. "ValueError: ..."
  const lines = message.split("\n").filter((l) => l.trim());
  return lines[lines.length - 1] || message;
}
