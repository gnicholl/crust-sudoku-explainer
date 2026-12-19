# Way 1: run the solver locally as a python script.
# (Way 2, running it in the browser with a text field as input, is in the web/ folder.)

# change to the directory where you saved the files
# (by default: the folder this script is in)
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# numpy and matplotlib need to be installed (e.g. 'pip install numpy matplotlib' in a Windows powershell)

# these import the solver functions
# (you don't install these, they are .py files in the src/ folder)
#   the list of techniques and the solving loop live in src/solver.py,
#   so that this script and the browser version behave the same way
from src.solver import (
  PuzzleContradiction,
  build_techniques,
  metadata_line,
  puzzle_from_file,
  solve,
  solve_step,
  print_summary,
)

# this reads in the puzzle's information from txt file
#   (see txt files in examples folder for how to format;
#    lines starting with # are ignored, title/author/id are optional and only shown)
#   and creates the initial unsolved puzzle
filename = os.path.join("examples", "cyboogie", "classic_crust_04.txt")
puzzle = puzzle_from_file(filename)
print(metadata_line(puzzle), flush=True)

# list of techniques
# order of list => order in which techniques are checked
# (to change the order or leave techniques out, edit build_techniques() in src/solver.py,
#  or change the list here, e.g. list_of_techniques.remove(...))
list_of_techniques = build_techniques(puzzle.puzzle_size)

# this command plots the current state of the puzzle with matplotlib
puzzle.draw()

# the main loop: tries techniques in order until none of them make progress
# (set verbose=False if you don't want text output of the steps being taken)
# (if the clues have no solution, the solver stops with a contradiction)
# (where the techniques get stuck, brute force finishes the puzzle; set brute_force=False to stop there)
try:
  solved = solve(puzzle, list_of_techniques, verbose=True, brute_force=True)
  print("puzzle solved!" if solved else "solver got stuck, puzzle not solved", flush=True)
except PuzzleContradiction as e:
  print(e, flush=True)

# gives a breakdown of each technique used, how many times used, and their difficulty levels
print_summary(list_of_techniques)

# here is a function which allows you to run the solver one step at a time
# and display the current grid
def do_a_run():
  solve_step(puzzle, list_of_techniques)
  puzzle.draw()
