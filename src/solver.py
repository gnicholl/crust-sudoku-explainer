# Shared solver core.
#
# Used by both ways of running the solver:
#   - crust_solver.py   (run locally as a python script, plots with matplotlib)
#   - web/              (runs in the browser via Pyodide, puzzle entered in a text field)

import ast
import base64
import io

import matplotlib.pyplot as plt

from src.crustpuzzle.crustpuzzle import CrustPuzzle, PuzzleContradiction
import src.techniques.classic as classic
import src.techniques.spires as spires
import src.techniques.regionbuilding.basic as basic
import src.techniques.regionbuilding.finalregions as fregs
import src.techniques.regionbuilding.paths as paths
import src.techniques.misc as misc


PUZZLE_KEYS = ("top", "bottom", "left", "right", "givens")
CLUE_SIDES = ("top", "bottom", "left", "right")


def build_techniques():
  # list of techniques
  # order of list => order in which techniques are checked
  # (techniques keep state such as n_uses, so build a fresh list for every puzzle)
  return [
    classic.NakedSingles(), # 1
    classic.HiddenSingles(), # 1
    classic.SolvedInRegion(), # 1
    spires.StartingSpires(), # 1
    spires.SmallClues(), # 1
    spires.LastCellInSum(), # 1
    spires.SumMatchesClue(), # 1
    spires.ConnectionExtendsHeight(), # 1
    spires.HeightKnown(), # 1
    spires.HeightKnown2(), # 1
    spires.KillerCombosAdjustHeight(), # 1
    spires.ImpossibleHeight(), # 1
    basic.RegionIsComplete(), # 1
    basic.OneWayOut(), # 1
    basic.OneWayOutSubregion(), # 1
    basic.Surrounded(), # 1
    basic.SharedDigits(), # 1
    fregs.OnlyPossibleRegionConnection(), # 1
    fregs.OnlyPossibleRegionForCell(), # 1
    basic.OneWayOut2(), # 3
    basic.Surrounded2(), #3
    classic.NakedDoubles(), # 3
    classic.LockedSets(), # 3
    classic.NakedTriples(), # 3
    spires.ImpossibleHeight2(), # 3
    spires.SpiresMustMeet(), # 3
    classic.XWing(), # 3
    classic.JigsawLockedSets(), # 3
    classic.JigsawXWing(), # 3
    basic.SharedDigits2(), # 3
    spires.SmallCluesInCorners(), # 3
    spires.KillerCombosInSpire(3), # 3
    spires.KillerCombosInBetweenSpires(3), # 3
    spires.BlindSpotSums(3), # 3
    spires.SpireOverlapSums(3), # 3
    spires.KillerLockedDigits(3), # 3
    spires.KillerComboCombos(3), # 3
    spires.KillerComboCombos2(3), # 3
    spires.KillerForcing(3), # 3
    fregs.NineDisconnectedRegions(), # 3
    spires.SmotheredFives(), # 3
    paths.AllPathsLead(), # 3
    basic.OnePossibleGrowthPath(), # 3
    paths.PathChecking(3), # 3
    paths.HeightChecking(3), # 3
    paths.EnclosedAreas(), # 3
    fregs.Seeding1(), # 5
    classic.Swordfish(), # 5
    classic.NakedQuads(), # 5
    classic.JigsawSwordfish(), # 5
    classic.FinnedXWing(), # 5
    classic.YWing(), # 5
    classic.XYZWing(), # 5
    classic.ShortXChain(), # 5
    basic.OnlyDigitInReach(), # 5
    spires.LastCellOutOfSpire(), # 5
    spires.CornerSums(), #5
    spires.MinimumCellsOutOfSpire(), # 5
    misc.LockedInReachable(), # 5
    basic.NeedCellToReachDigit(), # 5
    classic.JigsawLockedSetsRegionGrowth(), # 5
    classic.JigsawXWingRegionGrowth(), # 5
    classic.JigsawSwordfishRegionGrowth(), # 5
    spires.KillerCombosInSpire(5), # 5
    spires.KillerCombosInBetweenSpires(5), # 5
    spires.BlindSpotSums(5), # 5
    spires.SpireOverlapSums(5), # 5
    spires.SpireOverlapMinSums(), # 5
    spires.BlindSpotMax(), # 5
    spires.KillerLockedDigits(5), # 5
    spires.KillerLockedDigitsByHeight(), # 5
    spires.KillerComboCombos(5), # 5
    spires.KillerCombosCrossing(), # 5
    spires.KillerComboCombos2(5), # 5
    spires.KillerForcing(5), # 5
    spires.KillerInteractions(5), # 5
    paths.PathChecking(5), # 5
    paths.HeightChecking(5), # 5
    misc.GeometricForcing(5), #5
    classic.Jellyfish(), # 7
    classic.JigsawJellyfish(), # 7
    classic.JigsawJellyfishRegionGrowth(), # 7
    classic.LongXChain(), # 7
    fregs.Seeding2(), # 7
    spires.KillerCombosInSpire(7), # 7
    spires.KillerCombosInBetweenSpires(7), # 7
    spires.BlindSpotSums(7), # 7
    spires.SpireOverlapSums(7), # 7
    spires.SpireOverlapMinSumsInLine(), # 7
    spires.KillerLockedDigits(7), # 7
    spires.KillerComboCombos(7), # 7
    spires.KillerComboCombos2(7), # 7
    spires.KillerForcing(7), # 7
    spires.KillerInteractions(7), # 7
    paths.PathChecking(7), # 7
    misc.GeometricForcing(7), #7
    spires.KillerCombosInSpire(9), # 9
    spires.KillerCombosInBetweenSpires(9), # 9
    spires.BlindSpotSums(9), # 9
    spires.SpireOverlapSums(9), # 9
    spires.KillerLockedDigits(9), # 9
    spires.KillerComboCombos(9), # 9
    spires.KillerComboCombos2(9), # 9
    spires.KillerForcing(9), # 9
    spires.KillerInteractions(9), # 9
    misc.TryCombiningRegions(), #9
    misc.TryDisconnectingRegions(), #9
    misc.Bifurcation(), #9
    paths.PathChecking(9), # 9
    misc.GeometricForcing(9), #9
  ]


# reading puzzles ##############################################################

def parse_puzzle_text(text):
  # Reads the puzzle format used in the examples folder, e.g.
  #   top=[3,5,13,24,16,24,9,1,2]
  #   bottom=[4,1,12,8,5,9,2,20,30]
  #   left=[14,5,9,5,7,8,6,5,8]
  #   right=[20,17,15,13,19,3,9,5,7]
  # optionally also givens="000...0" (81 digits, row by row, 0 = empty).
  # Only plain values are accepted (no code is executed), so it is safe
  # to use on text pasted into a browser.
  try:
    tree = ast.parse(text)
  except SyntaxError as e:
    raise ValueError("could not read puzzle (line " + str(e.lineno) + "): " + str(e.msg))

  values = {}
  for node in tree.body:
    if not (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)):
      raise ValueError("line " + str(node.lineno) + ": expected something like top=[...]")
    name = node.targets[0].id
    if name not in PUZZLE_KEYS:
      raise ValueError("line " + str(node.lineno) + ": unknown name '" + name
                       + "' (allowed: " + ", ".join(PUZZLE_KEYS) + ")")
    try:
      values[name] = ast.literal_eval(node.value)
    except ValueError:
      raise ValueError("line " + str(node.lineno) + ": value of '" + name + "' must be a plain list or string")

  for side in CLUE_SIDES:
    clues = values.get(side, [0] * 9)
    if (not isinstance(clues, (list, tuple)) or len(clues) != 9
        or not all(isinstance(c, int) and c >= 0 for c in clues)):
      raise ValueError("'" + side + "' must be a list of 9 non-negative whole numbers (0 = no clue)")
    values[side] = list(clues)

  givens = values.get("givens", "0" * 81)
  if not (isinstance(givens, str) and len(givens) == 81 and givens.isdigit()):
    raise ValueError("'givens' must be a string of 81 digits (0 = empty cell)")
  values["givens"] = givens

  return values


def puzzle_from_text(text):
  return CrustPuzzle(**parse_puzzle_text(text))


def puzzle_from_file(filename):
  with open(filename, "r") as file:
    return puzzle_from_text(file.read())


# solving ######################################################################

def solve_step(puzzle, techniques, verbose=True):
  # applies the first technique (in list order) that makes progress
  # returns that technique, or None if no technique applies
  # techniques assume a consistent grid, so stop before running them on a contradiction
  if not puzzle.is_valid_state():
    raise PuzzleContradiction("the grid has reached a contradiction, so the puzzle has no solution")
  # a technique can also run into a contradiction itself (raises PuzzleContradiction)
  for tech in techniques:
    #print("trying " + type(tech).__name__ + "....",flush=True)
    try:
      applied = tech.apply(puzzle)
    except PuzzleContradiction as e:
      raise PuzzleContradiction(
        "the puzzle has no solution, " + type(tech).__name__ + " found a contradiction: " + str(e)
      ) from None
    if applied:
      if verbose:
        tech.msg() # prints the step that was taken
      return tech
  return None


def solve(puzzle, techniques, verbose=True, on_step=None):
  # the main loop: keeps applying techniques until none of them make progress
  # on_step(n_steps) is called after every step, e.g. to show progress
  # returns True if the puzzle is completely solved
  n_steps = 0
  while solve_step(puzzle, techniques, verbose) is not None:
    n_steps += 1
    if on_step is not None:
      on_step(n_steps)
  return is_solved(puzzle)


def is_solved(puzzle):
  return bool((puzzle.solution > 0).all())


def solution_string(puzzle):
  # the 81 digits of the grid, row by row (0 = not solved yet),
  # e.g. to paste the solution into the Sudoku Coach constructor
  return "".join(str(int(d)) for d in puzzle.solution.flatten())


def technique_summary(techniques):
  # (name, times used, difficulty) of each technique that was used
  return [
    (type(tech).__name__, tech.n_uses, tech.difficulty)
    for tech in techniques
    if tech.n_uses > 0
  ]


def difficulty_rating(techniques):
  # the puzzle's rating is the hardest technique that was needed
  used = [tech.difficulty for tech in techniques if tech.n_uses > 0]
  return max(used) if used else 0


def print_summary(techniques):
  # gives a breakdown of each technique used, how many times used, and their difficulty levels
  for name, n_uses, difficulty in technique_summary(techniques):
    print(name + ": " + str(n_uses) + " times (difficulty = " + str(difficulty) + ")", flush=True)


# drawing ######################################################################

def puzzle_png_base64(puzzle):
  # renders the current grid to a PNG image (base64 encoded), e.g. for the browser
  fig = puzzle.draw(show=False)
  buffer = io.BytesIO()
  fig.savefig(buffer, format="png", bbox_inches="tight", dpi=110)
  plt.close(fig)
  return base64.b64encode(buffer.getvalue()).decode("ascii")
