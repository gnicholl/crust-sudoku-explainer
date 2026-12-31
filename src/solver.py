# Shared solver core.
#
# Used by both ways of running the solver:
#   - crust_solver.py   (run locally as a python script, plots with matplotlib)
#   - web/              (runs in the browser via Pyodide, puzzle entered in a text field)

import base64
import io

import matplotlib.pyplot as plt
import numpy as np

from src.crustpuzzle.crustpuzzle import CrustPuzzle, PuzzleContradiction
import src.puzzleinput as puzzleinput
# reading the puzzle input lives in src/puzzleinput.py (also used by build_site.py)
from src.puzzleinput import parse_puzzle_text, puzzle_tags
import src.techniques.classic as classic
import src.techniques.spires as spires
import src.techniques.regionbuilding.basic as basic
import src.techniques.regionbuilding.finalregions as fregs
import src.techniques.regionbuilding.paths as paths
import src.techniques.misc as misc


LAST_RESORT_METHODS = set([
  "TrySpireHeight",
  "TryDigit",
  "TryCombiningRegions",
  "TryDisconnectingRegions",
  "TryExtendingRegion",
  "Bifurcation"
])


def build_techniques(puzzle_size=9):
  # list of techniques
  # order of list => order in which techniques are checked
  # (techniques keep state such as n_uses, so build a fresh list for every puzzle)
  return [
    classic.NakedSingles(), # 1
    classic.HiddenSingles(), # 1
    classic.SolvedInRegion(), # 1
    misc.GreaterLesser(), # 1
    misc.KropkiWhiteDot(), #1
    misc.KropkiBlackDot(), #1
    misc.TwoCellSum(), #1
    spires.StartingSpires(), # 1
    spires.SmallClues(), # 1
    spires.LastCellInSum(), # 1
    spires.SumMatchesClue(), # 1
    spires.ConnectionExtendsHeight(), # 1
    spires.HeightKnown(), # 1
    spires.HeightKnown2(), # 1
    spires.MinHeightInRegion(), # 1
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
    classic.SeenByAllPlaces(), # 3
    classic.NakedTriples(), # 3
    classic.HiddenSubsets(2,3), # 3 (hidden pairs)
    classic.HiddenSubsets(3,3), # 3 (hidden triples)
    spires.ImpossibleHeight2(), # 3
    classic.XWing(), # 3
    classic.JigsawLockedSets(), # 3
    classic.JigsawXWing(), # 3
    basic.SharedDigits2(), # 3
    basic.CluesExceedHouseSum(), # 3
    spires.SmallCluesInCorners(), # 3
    spires.KillerCombosInSpire(3), # 3
    spires.KillerCombosInBetweenSpires(3), # 3
    spires.BlindSpotSums(3), # 3
    spires.SpireOverlapSums(3), # 3
    spires.KillerComboCombos(3), # 3
    spires.KillerComboCombos2(3), # 3
    spires.KillerForcing(3), # 3
    fregs.NineDisconnectedRegions(), # 3
    spires.SmotheredFives(), # 3
    paths.AllPathsLead(), # 3
    basic.OnePossibleGrowthPath(), # 3
    paths.RegionOutOfReach(), # 3
    paths.HeightOverfillsRegion(), # 3
    paths.PathCutsOffCells(3), # 3
    paths.PathSmothersRegion(3), # 3
    paths.PathBreaksClues(3), # 3
    paths.HeightCutsOffCells(3), # 3
    paths.HeightSmothersRegion(3), # 3
    paths.HeightBreaksClues(3), # 3
    paths.EnclosedAreas(), # 3
    paths.ClosedPatch(), # 3
    fregs.Seeding1(), # 5
    classic.Swordfish(), # 5
    classic.NakedQuads(), # 5
    classic.HiddenSubsets(4,5), # 5 (hidden quads)
    classic.NakedSubsets(5,5), # 5 (naked quints)
    classic.JigsawSwordfish(), # 5
    classic.FinnedXWing(), # 5
    classic.YWing(), # 5
    classic.XYZWing(), # 5
    classic.WWing(), # 5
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
    spires.VirtualSums(5), # 5
    spires.BlindSpotSums(5), # 5
    spires.SpireOverlapSums(5), # 5
    spires.SpireOverlapMinSums(), # 5
    spires.BlindSpotMax(), # 5
    spires.OffSpireCells(), # 5
    spires.ThirdRegionInLine(), # 5
    spires.KillerLockedDigitsByHeight(), # 5
    spires.KillerComboCombos(5), # 5
    spires.KillerCombosCrossing(), # 5
    spires.CalculatedClue(), # 5
    spires.SandwichCrossing(), # 5
    spires.RegionEntersSandwich(), # 5
    spires.KillerComboCombos2(5), # 5
    spires.KillerForcing(5), # 5
    spires.KillerInteractions(5), # 5
    paths.PathCutsOffCells(5), # 5
    paths.PathSmothersRegion(5), # 5
    paths.PathBreaksClues(5), # 5
    paths.PathLosesDigit(5), # 5
    paths.PathBreaksBlindSpots(5), # 5
    paths.PathsAllFail(5), # 5
    paths.HeightCutsOffCells(5), # 5
    paths.HeightSmothersRegion(5), # 5
    paths.HeightBreaksClues(5), # 5
    paths.HeightsAllFail(5), # 5
    paths.EnclosedAreas(5), # 5
    misc.GeometricForcing(difficulty=5,puzzle_size=puzzle_size), #5
    classic.Jellyfish(), # 7
    classic.JigsawJellyfish(), # 7
    classic.JigsawJellyfishRegionGrowth(), # 7
    classic.LongXChain(), # 7
    classic.NakedSubsets(6,7), # 7 (naked subsets of 6 cells)
    classic.NakedSubsets(7,7), # 7 (naked subsets of 7 cells)
    fregs.Seeding2(), # 7
    spires.KillerCombosInSpire(7), # 7
    spires.KillerCombosInBetweenSpires(7), # 7
    spires.VirtualSums(7), # 7
    spires.BlindSpotSums(7), # 7
    spires.SpireOverlapSums(7), # 7
    spires.SpireOverlapMinSumsInLine(), # 7
    spires.KillerComboCombos(7), # 7
    spires.KillerComboCombos2(7), # 7
    spires.KillerForcing(7), # 7
    spires.KillerInteractions(7), # 7
    paths.PathCutsOffCells(7), # 7
    paths.PathSmothersRegion(7), # 7
    paths.PathBreaksClues(7), # 7
    paths.PathLosesDigit(7), # 7
    paths.PathBreaksBlindSpots(7), # 7
    paths.PathCagesClash(7), # 7
    paths.PathsAllFail(7), # 7
    misc.GeometricForcing(difficulty=7,puzzle_size=puzzle_size), #7
    spires.KillerCombosInSpire(9), # 9
    spires.KillerCombosInBetweenSpires(9), # 9
    spires.VirtualSums(9), # 9
    spires.BlindSpotSums(9), # 9
    spires.SpireOverlapSums(9), # 9
    spires.KillerComboCombos(9), # 9
    spires.KillerComboCombos2(9), # 9
    spires.KillerForcing(9), # 9
    spires.KillerInteractions(9), # 9
    paths.PathCutsOffCells(9), # 9
    paths.PathSmothersRegion(9), # 9
    paths.PathBreaksClues(9), # 9
    paths.PathLosesDigit(9), # 9
    paths.PathBreaksBlindSpots(9), # 9
    paths.PathCagesClash(9), # 9
    paths.PathsAllFail(9), # 9
    misc.TryCombiningRegions(), #9
    misc.TryDisconnectingRegions(), #9
    misc.TryExtendingRegion(), #9
    misc.Bifurcation(), #9
    misc.GeometricForcing(difficulty=9,puzzle_size=puzzle_size), #9
    # last resort, after everything else: they try a lot of assumptions
    misc.TrySpireHeight(), #9
    misc.TryDigit(), #9
  ]


# reading puzzles ##############################################################

def puzzle_from_text(text):
  values, metadata = parse_puzzle_text(text)
  puzzle = CrustPuzzle(**values)
  # kept on the puzzle for display only, the solver never reads them
  puzzle.metadata = metadata
  puzzle.tags = puzzle_tags(values)
  return puzzle


def metadata_line(puzzle):
  # e.g. "Classic Crust 4 (Hhg1) by cyboogie" (see src/puzzleinput.py)
  return puzzleinput.metadata_line(getattr(puzzle, "metadata", {}))


def puzzle_from_file(filename):
  # utf-8, so that e.g. author names with accents are read the same on every system
  with open(filename, "r", encoding="utf-8") as file:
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
      if type(tech).__name__ in LAST_RESORT_METHODS and puzzle.last_resorts_used >= puzzle.max_last_resorts:
        applied = False
      else:
        applied = tech.apply(puzzle)
    except PuzzleContradiction as e:
      raise PuzzleContradiction(
        "the puzzle has no solution, " + type(tech).__name__ + " found a contradiction: " + str(e)
      ) from None
    if applied:
      if verbose:
        tech.msg() # prints the step that was taken
      if type(tech).__name__ in LAST_RESORT_METHODS:
        puzzle.last_resorts_used += 1
      else:
        puzzle.last_resorts_used = 0
      return tech
  return None


def solve(puzzle, techniques, verbose=True, on_step=None, brute_force=True):
  # the main loop: keeps applying techniques until none of them make progress
  # on_step(n_steps) is called after every step, e.g. to show progress
  # brute_force=False leaves the puzzle unsolved where the techniques get stuck,
  # instead of finishing it with misc.BruteForce
  # returns True if the puzzle is completely solved
  n_steps = 0
  while solve_step(puzzle, techniques, verbose) is not None:
    n_steps += 1
    if on_step is not None:
      on_step(n_steps)
      
  if brute_force:
    brute_force_step(puzzle, techniques, verbose)
    
  return is_solved(puzzle)


def brute_force_step(puzzle, techniques, verbose=True):
  # finishes the puzzle with misc.BruteForce where the techniques got stuck
  # it is added to the techniques (once), so that it counts in the summary and the rating
  # returns it if it made progress, else None
  if is_solved(puzzle):
    return None
  bftech = next((tech for tech in techniques if isinstance(tech, misc.BruteForce)), None)
  if bftech is None:
    bftech = misc.BruteForce()
    techniques.append(bftech)
  if bftech.apply(puzzle):
    if verbose:
      bftech.msg()
    return bftech
  return None


# "One step" of the web app ###################################################
#
# One step goes on until the grid shows a change: steps that only change what
# the grid doesn't show (spire heights, killer combos, regions that can't meet,
# ...) are taken together with the next step that the grid shows.

def drawn_state(puzzle):
  # what puzzle.draw() shows of the puzzle (see CrustPuzzle.draw)
  n = puzzle.puzzle_size
  # the edges between neighbouring cells drawn as region borders
  borders = set()
  for i in range(n):
    for j in range(n):
      if j+1 < n and puzzle.is_disconnected(i,j,i,j+1):
        borders.add(((i,j),(i,j+1)))
      if i+1 < n and puzzle.is_disconnected(i,j,i+1,j):
        borders.add(((i,j),(i+1,j)))
  # cell -> the cells of its region, only for the regions of 2+ cells (the coloured ones)
  regions = {}
  for reg_id in puzzle.get_big_regions():
    coords = frozenset(puzzle.get_region_coords(reg_id))
    for cell in coords:
      regions[cell] = coords
  return {
    "candidates": puzzle.candidates.copy(),
    "solution": puzzle.solution.copy(),
    "borders": borders,
    "regions": regions,
  }


def step_highlight(before, after):
  # what changed in the grid between two drawn_state()s, for CrustPuzzle.draw(highlight=...):
  #   solved:     cells solved in between
  #   eliminated: (row, column, digit) of the candidates removed (not those of the solved cells)
  #   borders:    the new region borders
  #   regions:    cells that joined a region (all cells of regions that were merged or are new)
  solved = {(int(i),int(j)) for i,j in zip(*np.nonzero(after["solution"] != before["solution"]))}
  eliminated = {
    (int(i),int(j),int(d)+1)
    for i,j,d in zip(*np.nonzero(before["candidates"] > after["candidates"]))
    if (int(i),int(j)) not in solved
  }
  region_cells = set()
  for region in set(after["regions"].values()):
    if all(before["regions"].get(cell) == region for cell in region):
      continue
    # the regions (or single cells) it was made of
    parts = {before["regions"].get(cell, frozenset([cell])) for cell in region}
    big_parts = [part for part in parts if len(part) > 1]
    if len(big_parts) == 1:
      # a region grew: only the cells that joined it
      region_cells |= region - big_parts[0]
    else:
      # regions merged, or a new region: all its cells
      region_cells |= region
  return {
    "solved": solved,
    "eliminated": eliminated,
    "borders": after["borders"] - before["borders"],
    "regions": region_cells,
  }


CHANGE_KEYS = ("solved", "eliminated", "borders", "regions")


def is_visible(highlight):
  # whether the grid shows a change (the marks of add_marks() aren't one)
  return any(highlight.get(key) for key in CHANGE_KEYS)


def add_marks(highlight, applied):
  # what the techniques applied were based on (issue #120, see Technique.mark_clue),
  # all of them together, for CrustPuzzle.draw(highlight=...)
  #   clues:      (side, i) of the spires whose clues were used
  #   candidates: (row, column, digit) of the candidates of the pattern
  #   digits:     (row, column) of the solved digits that were used
  #   cages:      sets of cells whose sum was used
  marks = {"clues": set(), "candidates": set(), "digits": set(), "cages": []}
  for tech in applied:
    tech_marks = getattr(tech, "marks", None) or {}
    for key in ("clues", "candidates", "digits"):
      marks[key] |= tech_marks.get(key, set())
    for cage in tech_marks.get("cages", []):
      if cage not in marks["cages"]:
        marks["cages"].append(cage)
  return {**highlight, **marks}


def solve_visible_step(puzzle, techniques, verbose=True, brute_force=False):
  # takes steps (solve_step) until the grid shows a change or no technique applies
  # brute_force=True finishes the puzzle with brute force where the techniques
  # get stuck, like solve() does (issue #120)
  # returns (the techniques applied, step_highlight() of all of them together)
  before = drawn_state(puzzle)
  applied = []
  while True:
    tech = solve_step(puzzle, techniques, verbose)
    if tech is None and brute_force:
      tech = brute_force_step(puzzle, techniques, verbose)
    if tech is None:
      break
    applied.append(tech)
    highlight = step_highlight(before, drawn_state(puzzle))
    if is_visible(highlight):
      # only the marks of the step that changed the grid: the steps before it
      # changed nothing the grid shows (killer combos, heights ...), so marks
      # of theirs would point at something without a visible change (issue #120)
      return applied, add_marks(highlight, applied[-1:])
  return applied, add_marks(step_highlight(before, drawn_state(puzzle)), [])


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

def puzzle_png_base64(puzzle, highlight=None):
  # renders the current grid to a PNG image (base64 encoded), e.g. for the browser
  # highlight: what to mark as changed, see step_highlight()
  fig = puzzle.draw(show=False, highlight=highlight)
  buffer = io.BytesIO()
  fig.savefig(buffer, format="png", bbox_inches="tight", dpi=110)
  plt.close(fig)
  return base64.b64encode(buffer.getvalue()).decode("ascii")
