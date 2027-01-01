
import numpy as np
import itertools
import copy
from src.techniques.headclasses import *
from src.techniques.helpers import get_cells_n_steps_away, cells_within_n_steps_mask, candidate_tables
from src.crustpuzzle.crustpuzzle import CrustPuzzle, PuzzleContradiction, cells_to_mask, mask_to_cells
from src.techniques.regionbuilding.finalregions import get_disconnected_region_sets, mutually_disconnected_combos
from src.satsolver import solve_chaos_border_sum

# helpers ######################################################################



################################################################################

class LockedInReachable(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Cells that could possibly contain region's missing digit locked to row or column.",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    # Performance: the places of the digits and the cells in reach are
    # bitmasks, so whether a digit is locked is one comparison
    places = candidate_tables(puzzle)[0]
    row_mask = (1 << n) - 1
    col_mask = sum(1 << (n*i) for i in range(n))
    
    for reg_id in puzzle.get_regions():
      coords = puzzle.get_region_coords(reg_id)
      if len(coords)<n:
        reach = cells_to_mask(coords) | cells_within_n_steps_mask(puzzle,reg_id,n-len(coords))
        for d in range(1,n+1):
          # the cells in reach that can be d
          in_reach = places[d] & reach
          if not in_reach:
            continue
          first = (in_reach & -in_reach).bit_length() - 1
          # by row, then by column
          for line in (row_mask << (first - first % n), col_mask << (first % n)):
            if in_reach & ~line:
              continue
            others = places[d] & line & ~reach
            if others:
              for cell in mask_to_cells(others):
                puzzle.unset_candidate(*cell,d)
              # issue #120: the locked candidates (the region's places for the digit)
              self.mark_candidates(puzzle,mask_to_cells(in_reach),d)
              return True
    
    return False  
    
    
    

class KillerCombosOutOfSpires(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Killer Combos: Maximum sum of cells not contained in spires restricts digits",
      difficulty=7
    )  
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      thecoords = puzzle.get_region_coords(reg_id)
      for side in ["top","bottom","left","right"]:
        in_spire_coords = set()
        spire_total = 0
        for i in range(puzzle.puzzle_size):
          cur_coords = puzzle.get_side_coords(side,i)
          cur_coords = [cur_coords[k] for k in range(puzzle.get_min(side,i))]
          cur_coords = set(cur_coords) & thecoords
          if cur_coords:
            in_spire_coords = in_spire_coords.union(cur_coords)
            spire_total += puzzle.get_clue(side,i)
        out_spire_coords = list(thecoords - in_spire_coords)
        out_max = puzzle.house_sum - spire_total
        out_candidates = [puzzle.get_candidate_digits(*cell) for cell in out_spire_coords]
        bycell = [set() for k in range(len(out_candidates))]
        for combo in itertools.product(*out_candidates):
          if (len(set(combo))==len(combo)):
            if (sum(combo)<=out_max):
              for j in range(len(combo)):
                bycell[j] = bycell[j].union([combo[j]])
        flag = False
        for k in range(len(out_candidates)):
          if bycell[k] != set(out_candidates[k]):
            flag = True
            for d in set(out_candidates[k]) - bycell[k]:
              puzzle.unset_candidate(*out_spire_coords[k],d)
              self.post_unset_candidate(*out_spire_coords[k],d)
        if flag:
          return True
        
    return False

#### Two-Cell Constraints ######################################################

class GreaterLesser(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Greater/Lesser: Basic Deduction",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for cell1,cell2 in puzzle.two_cell_constraints['>']:
      cands1 = puzzle.get_candidate_digits(*cell1)
      cands2 = puzzle.get_candidate_digits(*cell2)
      min_cands2 = min(cands2)
      max_cands1 = max(cands1)
      for d in cands1:
        if d <= min_cands2:
          puzzle.unset_candidate(*cell1,d)
          self.post_unset_candidate(*cell1,d)
          flag = True
      for d in cands2:
        if d >= max_cands1:
          puzzle.unset_candidate(*cell2,d)
          self.post_unset_candidate(*cell2,d)
          flag = True          
          
    return flag
  
class KropkiWhiteDot(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Kropki White Dot (difference): Basic Deduction",
      difficulty=1
    ) 
    
  def check_tech(self,puzzle):
    flag = False
    for cell1,cell2,i in puzzle.two_cell_constraints['o']:
      cands1 = set(puzzle.get_candidate_digits(*cell1))
      cands2 = set(puzzle.get_candidate_digits(*cell2))
      for d in cands1:
        if not (set([d+i,d-i]) & cands2):
          puzzle.unset_candidate(*cell1,d)
          self.post_unset_candidate(*cell1,d)
          flag = True
      for d in cands2:
        if not (set([d+i,d-i]) & cands1):
          puzzle.unset_candidate(*cell2,d)
          self.post_unset_candidate(*cell2,d)
          flag = True          
          
    return flag
  
class KropkiBlackDot(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Kropki Black Dot (ratio): Basic Deduction",
      difficulty=1
    ) 
    
  def possible_pairs(self,d,n,r):
    res = set()
    if 1 <= d*r <= n:
      res.add(d*r)
    if d % r == 0:
      if 1 <= (d // r) <= n:
        res.add(d // r)
    return res
    
  def check_tech(self,puzzle):
    flag = False
    n = puzzle.puzzle_size
    for cell1,cell2,r in puzzle.two_cell_constraints['*']:
      cands1 = set(puzzle.get_candidate_digits(*cell1))
      cands2 = set(puzzle.get_candidate_digits(*cell2))
      for d in cands1:
        if not (self.possible_pairs(d,n,r) & cands2):
          puzzle.unset_candidate(*cell1,d)
          self.post_unset_candidate(*cell1,d)
          flag = True
      for d in cands2:
        if not (self.possible_pairs(d,n,r) & cands1):
          puzzle.unset_candidate(*cell2,d)
          self.post_unset_candidate(*cell2,d)
          flag = True          
          
    return flag

class TwoCellSum(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Two-Cell Sum: Basic Deduction",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for cell1,cell2,target in puzzle.two_cell_constraints['+']:
      cands1 = puzzle.get_candidate_digits(*cell1)
      cands2 = puzzle.get_candidate_digits(*cell2)
      for d in cands1:
        if ((target-d) not in cands2) or ((target-d)==d):
          puzzle.unset_candidate(*cell1,d)
          self.post_unset_candidate(*cell1,d)
          flag = True
      for d in cands2:
        if ((target-d) not in cands1) or ((target-d)==d):
          puzzle.unset_candidate(*cell2,d)
          self.post_unset_candidate(*cell2,d)
          flag = True          
          
    return flag

################################################################################














import src.techniques.classic as classic
import src.techniques.spires as spires
import src.techniques.regionbuilding.basic as basic
import src.techniques.regionbuilding.finalregions as fregs
import src.techniques.regionbuilding.paths as paths
import src.techniques.misc as misc
def gen_techniques():
  list_of_techniques = [
    classic.NakedSingles(), # 1
    classic.HiddenSingles(), # 1
    GreaterLesser(), # 1
    KropkiWhiteDot(), # 1
    KropkiBlackDot(), # 1
    TwoCellSum(), # 1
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
    classic.NakedDoubles(), # 3
    classic.LockedSets(), # 3
    classic.NakedTriples(), # 3
    spires.ImpossibleHeight2(), # 3
    classic.XWing(), # 3
    basic.SharedDigits2(), # 3
    spires.SmallCluesInCorners(), # 3
    spires.KillerCombosInSpire(3), # 3 
    spires.KillerCombosInBetweenSpires(3), # 3
    spires.BlindSpotSums(3), # 3
    spires.KillerComboCombos(3), # 3
    spires.KillerComboCombos2(3), # 3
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
    fregs.Seeding1(), # 5
    classic.Swordfish(), # 5
    basic.OnlyDigitInReach(), # 5
    spires.LastCellOutOfSpire(), # 5
    spires.MinimumCellsOutOfSpire(), # 5
    misc.LockedInReachable(), # 5
    basic.NeedCellToReachDigit(), # 5
    spires.KillerCombosInSpire(5), # 5
    spires.KillerCombosInBetweenSpires(5), # 5
    spires.BlindSpotSums(5), # 5
    spires.BlindSpotMax(), # 5
    spires.KillerComboCombos(5), # 5
    spires.KillerComboCombos2(5), # 5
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
    classic.Jellyfish(), # 7
    fregs.Seeding2(), # 7
    spires.KillerCombosInSpire(7), # 7
    spires.KillerCombosInBetweenSpires(7), # 7
    spires.BlindSpotSums(7), # 7
    spires.KillerComboCombos(7), # 7
    spires.KillerComboCombos2(7), # 7
    spires.KillerInteractions(7), # 7
    #misc.KillerCombosOutOfSpires(), # 7
    paths.PathCutsOffCells(7), # 7
    paths.PathSmothersRegion(7), # 7
    paths.PathBreaksClues(7), # 7
    paths.PathLosesDigit(7), # 7
    paths.PathBreaksBlindSpots(7), # 7
    paths.PathCagesClash(7), # 7
    paths.PathsAllFail(7), # 7
    spires.KillerComboCombos(9), # 9
    spires.KillerComboCombos2(9), # 9
    spires.KillerInteractions(9), # 9
    paths.PathCutsOffCells(9), # 9
    paths.PathSmothersRegion(9), # 9
    paths.PathBreaksClues(9), # 9
    paths.PathLosesDigit(9), # 9
    paths.PathBreaksBlindSpots(9), # 9
    paths.PathCagesClash(9), # 9
    paths.PathsAllFail(9) # 9
  ]

  return list_of_techniques


# trial and error helpers ######################################################

def run_until_contradiction(puzzle_copy,list_of_techniques,max_iter):
  # applies techniques to a hypothetical copy of the puzzle until none of them
  # make progress (or max_iter steps were made)
  # returns (True if the copy ended up in an invalid state, number of iterations)
  progress = True
  m = 0
  while progress and (m<max_iter):
    if not puzzle_copy.is_valid_state():
      break
    progress = False
    m += 1
    #print("------- trying iter "+str(m),flush=True)
    try:
      for tech in list_of_techniques:
        if tech.apply(puzzle_copy):
          progress = True
          break
    except PuzzleContradiction:
      # a technique ran into an impossible state => the assumption was wrong
      return True, m
  return (not puzzle_copy.is_valid_state()), m


def trial_techs():
  # techniques used inside TryCombiningRegions, TryDisconnectingRegions and Bifurcation
  list_of_techniques = [
    classic.NakedSingles(), # 1
    classic.HiddenSingles(), # 1
    GreaterLesser(), # 1
    KropkiWhiteDot(), # 1
    KropkiBlackDot(), # 1
    TwoCellSum(), # 1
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
    classic.XWing(), # 3
    basic.SharedDigits2(), # 3
    spires.SmallCluesInCorners(), # 3
    spires.KillerCombosInSpire(3), # 3 
    spires.KillerCombosInBetweenSpires(3), # 3
    spires.BlindSpotSums(3), # 3
    spires.KillerComboCombos(3), # 3
    spires.KillerComboCombos2(3), # 3
    spires.KillerForcing(3), # 3
    fregs.NineDisconnectedRegions(), # 3
    spires.SmotheredFives(), # 3
    fregs.Seeding1(), # 5
    classic.Swordfish(), # 5
    basic.OnlyDigitInReach(), # 5
    spires.LastCellOutOfSpire(), # 5
    spires.CornerSums(), #5
    spires.MinimumCellsOutOfSpire(), # 5
    misc.LockedInReachable(), # 5
    basic.NeedCellToReachDigit(), # 5
    spires.KillerCombosInSpire(5), # 5
    spires.KillerCombosInBetweenSpires(5), # 5
    spires.BlindSpotSums(5), # 5
    spires.BlindSpotMax(), # 5
    spires.KillerComboCombos(5), # 5
    spires.KillerComboCombos2(5), # 5
    spires.KillerForcing(5), # 5
    spires.KillerInteractions(5), # 5
  ]
  return list_of_techniques


class ExtendRegionForcing(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # Extend a region by one neighbouring cell (or combine it with the region
  # that cell belongs to) in a copy of the puzzle. If that leads to a
  # contradiction, the cell can't belong to the region.
  def __init__(self,message,difficulty,max_iter,label,min_reg_size=2,max_reg_size=9):
    super().__init__(message=message,difficulty=difficulty)
    self.base_message = message
    self.max_iter = max_iter
    self.label = label
    self.min_reg_size = min_reg_size
    self.max_reg_size = max_reg_size

  def copy_puzzle(self,puzzle):
    return quick_copy(puzzle)

  def gen_techs(self):
    raise NotImplementedError

  def check_tech(self,puzzle):
    # Performance: a trial that ended without a contradiction before max_iter
    # steps ends the same way with a larger max_iter, so the higher
    # difficulties skip the ones that were tried on the same state
    # ((region, cell) -> the number of steps)
    state = (
      type(self).__name__,puzzle.n_candidate_changes,puzzle.n_region_changes,
      puzzle.n_spire_changes,len(puzzle.final_regions),
    )
    kept = puzzle.__dict__.get("_finished_trials")
    if kept is None or kept[0] != state:
      kept = puzzle._finished_trials = (state,{})
    finished = kept[1]
    for reg_id in puzzle.get_big_regions():
      if not (self.min_reg_size <= len(puzzle.get_region_coords(reg_id)) <= self.max_reg_size):
        continue
      # a complete region can't grow (issue #120)
      if puzzle.is_complete_region(reg_id):
        continue
      #print(self.label+" --- trying region "+str(reg_id),flush=True)
      for coord in get_cells_n_steps_away(puzzle,reg_id,1):
        #print("--- trying coord "+str(coord),flush=True)
        if finished.get((reg_id,coord),self.max_iter) < self.max_iter:
          continue
        puzzle_copy = self.copy_puzzle(puzzle)
        if puzzle.region_grid[coord] == 0:
          puzzle_copy.add_to_region(reg_id,coord)
        else:
          puzzle_copy.combine_regions([reg_id,puzzle.region_grid[coord]])
        contradiction, m = run_until_contradiction(puzzle_copy,self.gen_techs(),self.max_iter)
        if not contradiction:
          finished[(reg_id,coord)] = m
        if contradiction:
          self.message = self.base_message + " (" + str(m) + " iters)"
          if puzzle.region_grid[coord] == 0:
            puzzle.disconnect_from_reg(coord,reg_id)
            self.post_disconnect_from_reg(coord,reg_id)
          else:
            puzzle.disconnect_regions(reg_id,puzzle.region_grid[coord])
            self.post_disconnect_regions(reg_id,puzzle.region_grid[coord])
          return True

    return False


class TrialAndError(ExtendRegionForcing):
  def __init__(self,max_iter=100):
    super().__init__(
      message="Trial and Error: Attempt to extend region, find contradiction",
      difficulty=9,
      max_iter=max_iter,
      label="trial & error"
    )

  def copy_puzzle(self,puzzle):
    return copy.deepcopy(puzzle)

  def gen_techs(self):
    return gen_techniques()


# What CrustPuzzle and the techniques keep on a puzzle as (change counter,
# answers), see quick_copy
KEPT_ANSWERS = (
  "_all_digits_solved","_all_regions_complete","_region_ids","_region_masks","_completed_regions",
  "_region_spire_ids","_reach_cache","_reach_mask_cache","_digit_masks_cache","_candidate_tables_cache",
  "_too_tall_masks","_clue_lines",
)

def quick_copy(puzzle):
  # Performance: the copy is made without CrustPuzzle.__init__(), which would
  # set up a new puzzle (spires, one region per cell, the disconnections of
  # far apart cells) only for all of it to be replaced below. The attributes
  # are the ones __init__() sets, with the values a new puzzle has before
  # anything is solved.
  puzzle_copy = CrustPuzzle.__new__(CrustPuzzle)
  puzzle_copy.puzzle_size = puzzle.puzzle_size
  puzzle_copy.house_sum = puzzle.house_sum
  puzzle_copy.top = puzzle.top
  puzzle_copy.bottom = puzzle.bottom
  puzzle_copy.left = puzzle.left
  puzzle_copy.right = puzzle.right
  puzzle_copy._neigh_cache = {}
  puzzle_copy._neigh_cache_owner = None
  puzzle_copy._cand_cache = {}
  puzzle_copy._cand_cache_owner = None
  puzzle_copy._solution_list = None
  puzzle_copy._solution_owner = None
  # (the copy makes its own, which take over the complete regions found so far)
  puzzle_copy._path_queries = puzzle._path_queries
  puzzle_copy.need_to_update_paths = True
  puzzle_copy.need_to_run_geoforcing = True
  # Performance: the copy starts with the same state and counters, so the
  # answers kept until a counter changes are right for it too. (After a
  # change the copy replaces them by its own, and nobody changes them.)
  for name in KEPT_ANSWERS:
    kept = puzzle.__dict__.get(name)
    if kept is not None:
      setattr(puzzle_copy,name,kept)
  puzzle_copy._valid_passed = puzzle.__dict__.get("_valid_passed",{}).copy()
  puzzle_copy.n_candidate_changes = puzzle.n_candidate_changes
  puzzle_copy.n_solution_changes = puzzle.n_solution_changes
  puzzle_copy.n_region_changes = puzzle.n_region_changes
  puzzle_copy.n_region_cell_changes = puzzle.n_region_cell_changes
  puzzle_copy.cell_changes = puzzle.cell_changes.copy()
  # (still right for the copy: it starts with the same state and counters)
  puzzle_copy._without_finds = puzzle._without_finds.copy()
  puzzle_copy.candidates = puzzle.candidates.copy()
  puzzle_copy.solution = puzzle.solution.copy()
  puzzle_copy.regions = puzzle.regions.copy()
  puzzle_copy.final_regions = puzzle.final_regions.copy()
  puzzle_copy.region_grid = puzzle.region_grid.copy()
  puzzle_copy.region_candidates = puzzle.region_candidates.copy()
  puzzle_copy.cell_connections = puzzle.cell_connections.copy()
  # (these are changed along with the puzzle, so they are copied)
  if puzzle._neigh_cache_owner is puzzle.cell_connections:
    puzzle_copy._neigh_cache = puzzle._neigh_cache.copy()
    puzzle_copy._neigh_cache_owner = puzzle_copy.cell_connections
  puzzle_copy._disc_masks = puzzle.disconnected_masks().copy()
  puzzle_copy._disc_masks_owner = puzzle_copy.cell_connections
  if puzzle._cand_cache_owner is puzzle.candidates:
    puzzle_copy._cand_cache = puzzle._cand_cache.copy()
    puzzle_copy._cand_cache_owner = puzzle_copy.candidates
  puzzle_copy.disregions = puzzle.disregions.copy()
  # (the index of the disconnected regions is copied too: nearly every trial
  # needs it right away, and building it from the pairs takes longer)
  puzzle_copy._disregion_index = {R: list(others) for R,others in puzzle._disregion_index_for().items()}
  puzzle_copy._disregion_index_owner = puzzle_copy.disregions
  puzzle_copy.top_min = puzzle.top_min.copy()
  puzzle_copy.left_min = puzzle.left_min.copy()
  puzzle_copy.right_min = puzzle.right_min.copy()
  puzzle_copy.bottom_min = puzzle.bottom_min.copy()
  puzzle_copy.top_max = puzzle.top_max.copy()
  puzzle_copy.left_max = puzzle.left_max.copy()
  puzzle_copy.right_max = puzzle.right_max.copy()
  puzzle_copy.bottom_max = puzzle.bottom_max.copy()
  puzzle_copy.spires = {key: spire.copy() for key,spire in puzzle.spires.items()}
  puzzle_copy.two_cell_constraints = puzzle.two_cell_constraints
  for op in puzzle.two_cell_constraints.keys():
    puzzle_copy.two_cell_constraints[op] = puzzle.two_cell_constraints[op].copy()
  return puzzle_copy

def geometric_techs():
  list_of_techniques = [
    spires.ImpossibleHeight(), # 1
    basic.RegionIsComplete(), # 1
    basic.OneWayOut(), # 1
    basic.OneWayOutSubregion(), # 1
    basic.Surrounded(), # 1 
    fregs.OnlyPossibleRegionConnection(), # 1
    fregs.OnlyPossibleRegionForCell(), # 1
    basic.OneWayOut2(), # 3
    basic.Surrounded2(), #3
    spires.ImpossibleHeight2(), # 3
    fregs.NineDisconnectedRegions(), # 3
    basic.OnePossibleGrowthPath(), # 3
  ]
  return list_of_techniques


class GeometricForcing(ExtendRegionForcing):
  def __init__(self,difficulty,puzzle_size=9):
    if difficulty==5:
      max_iter, min_reg_size = 5, (puzzle_size-1)
    elif difficulty==7:
      max_iter, min_reg_size = 10, (puzzle_size-2)
    elif difficulty==9:
      max_iter, min_reg_size = 30, 2
    else:
      raise ValueError("GeometricForcing(): bad difficulty level")
    super().__init__(
      message="Geometric Forcing: Attempt to extend region, find contradiction",
      difficulty=difficulty,
      max_iter=max_iter,
      label="Geometric Forcing",
      min_reg_size=min_reg_size,
      max_reg_size=(puzzle_size-1)
    )

  def gen_techs(self):
    return geometric_techs()


class RegionPairForcing(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # Assume something about two large regions (e.g. that they are the same
  # region) in a copy of the puzzle. If that leads to a contradiction, the
  # opposite must be true.

  # Performance: whether assuming it about (reg2,reg1) gives exactly the same
  # copy as about (reg1,reg2), so that each pair is only tried once
  symmetric = False

  def __init__(self,message,found_message,label,max_iter):
    super().__init__(message=message,difficulty=9)
    self.found_message = found_message
    self.label = label
    self.max_iter = max_iter

  def assume(self,puzzle_copy,reg1,reg2):
    raise NotImplementedError

  def conclude(self,puzzle,reg1,reg2):
    raise NotImplementedError

  def check_tech(self,puzzle):
    for reg1 in puzzle.get_big_regions():
      if not (2 <= len(puzzle.get_region_coords(reg1)) < puzzle.puzzle_size):
        continue
      #print(self.label+" --- trying region "+str(reg1),flush=True)
      for reg2 in puzzle.get_big_regions():
        if reg1==reg2 or (self.symmetric and reg2 < reg1):
          continue
        if not (2 <= len(puzzle.get_region_coords(reg2)) < puzzle.puzzle_size):
          continue
        if reg2 in puzzle.get_disconnected_regions(reg1):
          continue
        puzzle_copy = quick_copy(puzzle)
        self.assume(puzzle_copy,reg1,reg2)
        contradiction, m = run_until_contradiction(puzzle_copy,trial_techs(),self.max_iter)
        if contradiction:
          self.message = self.found_message + " (" + str(m) + " iters)"
          self.conclude(puzzle,reg1,reg2)
          return True

    return False


class TryCombiningRegions(RegionPairForcing):
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Combining Regions: Attempt to combine two regions => find contradiction",
      found_message="TryCombiningRegions: Attempt to combine two large regions => find contradiction",
      label="TryCombiningRegions",
      max_iter=max_iter
    )

  def assume(self,puzzle_copy,reg1,reg2):
    #print("--- trying to combine with "+str(reg2),flush=True)
    puzzle_copy.combine_regions([reg1,reg2])

  def conclude(self,puzzle,reg1,reg2):
    puzzle.disconnect_regions(reg1,reg2)
    self.post_disconnect_regions(reg1,reg2)


class TryDisconnectingRegions(RegionPairForcing):
  symmetric = True

  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Disconnecting Regions: Attempt to disconnect two regions => find contradiction",
      found_message="TryDisconnectingRegions: Attempt to disconnect two regions => find contradiction",
      label="TryDisconnectingRegions",
      max_iter=max_iter
    )

  def assume(self,puzzle_copy,reg1,reg2):
    #print("--- trying to disconnect from "+str(reg2),flush=True)
    puzzle_copy.disconnect_regions(reg1,reg2)

  def conclude(self,puzzle,reg1,reg2):
    puzzle.combine_regions([reg1,reg2])
    self.post_combine_regions(reg1,reg2)


class TryExtendingRegion(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # Assume a big region takes a neighbouring cell that is still a region of
  # its own, in a copy of the puzzle. If that leads to a contradiction, the
  # cell doesn't belong to the region. Unlike Geometric Forcing, the copy is
  # solved with digit and sum techniques too (trial_techs).
  # E.g. Crust of Void IV: region 17 has 8 cells and can only grow into
  # R4C6 or R5C5. Taking R4C6 fixes the top spire of column 5 at height 4
  # and leads to a contradiction, so the region takes R5C5.
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Extending Region: Attempt to add a cell to a region => find contradiction",
      difficulty=9
    )
    self.base_message = self.message
    self.max_iter = max_iter

  def check_tech(self,puzzle):
    for reg_id in puzzle.get_big_regions():
      if len(puzzle.get_region_coords(reg_id)) >= puzzle.puzzle_size:
        continue
      #print("TryExtendingRegion --- trying region "+str(reg_id),flush=True)
      for coord in sorted(get_cells_n_steps_away(puzzle,reg_id,1)):
        other = puzzle.region_grid[coord]
        if len(puzzle.get_region_coords(other)) != 1:
          # two big regions: TryCombiningRegions
          continue
        #print("--- trying coord "+str(coord),flush=True)
        puzzle_copy = quick_copy(puzzle)
        puzzle_copy.combine_regions([reg_id,other])
        contradiction, m = run_until_contradiction(puzzle_copy,trial_techs(),self.max_iter)
        if contradiction:
          self.message = (
            "Try Extending Region: adding " + str(coord) + " to region "
            + str(reg_id) + " leads to a contradiction (" + str(m) + " iters)"
          )
          puzzle.disconnect_regions(reg_id,other)
          self.post_disconnect_regions(reg_id,other)
          return True

    return False


class Bifurcation(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self,max_iter=50):
    super().__init__(
      message="Bifurcation: Cells with two digits => try each digit to find contradiction",
      difficulty=9
    )
    self.base_message = self.message
    self.max_iter = max_iter

  def check_tech(self,puzzle):
    for i in range(puzzle.puzzle_size):
      for j in range(puzzle.puzzle_size):
        cands = set(puzzle.get_candidate_digits(i,j))
        if len(cands)==2:
          #print("Bifurcation --- trying cell "+str((i,j)),flush=True)
          for d in cands:
            #print("--- trying digit "+str(d),flush=True)
            puzzle_copy = quick_copy(puzzle)
            puzzle_copy.solve_digit(i,j,d)
            contradiction, m = run_until_contradiction(puzzle_copy,trial_techs(),self.max_iter)
            if contradiction:
              self.message = self.base_message + " (" + str(m) + " iters)"
              puzzle.unset_candidate(i,j,d)
              self.post_unset_candidate(i,j,d)
              return True

    return False


def assume_until_contradiction(puzzle_copy,assume,max_iter):
  # applies the assumption to the copy, then solves the copy with trial_techs
  # returns (True if the assumption leads to a contradiction, number of iterations)
  try:
    assume(puzzle_copy)
  except PuzzleContradiction:
    return True, 0
  return run_until_contradiction(puzzle_copy,trial_techs(),max_iter)


class TrySpireHeight(Technique):
  # Assume a spire whose height isn't known yet has one of its possible heights,
  # in a copy of the puzzle. If that leads to a contradiction, the spire can't
  # have that height.
  # E.g. Moz2 (5x5, issue #72): the 4 at the bottom of C3 can't be 2 long.
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Spire Height: Assume a spire height => find contradiction",
      difficulty=9
    )
    self.max_iter = max_iter

  def check_tech(self,puzzle):
    for side,i in sorted(puzzle.spires.keys()):
      if puzzle.is_known_length(side,i):
        continue
      for h in sorted(puzzle.spires[(side,i)].get_cur_lengths()):
        #print("TrySpireHeight --- trying spire "+str((side,i))+" with height "+str(h),flush=True)
        def assume(puzzle_copy):
          if h > puzzle_copy.get_min(side,i):
            puzzle_copy.set_min(side,i,h)
          if h < puzzle_copy.get_max(side,i):
            puzzle_copy.set_max(side,i,h)
        contradiction, m = assume_until_contradiction(quick_copy(puzzle),assume,self.max_iter)
        if contradiction:
          self.message = (
            "Try Spire Height: spire " + str((side,i)) + " with height " + str(h)
            + " leads to a contradiction (" + str(m) + " iters)"
          )
          if h == puzzle.get_min(side,i):
            puzzle.set_min(side,i,h+1)
            self.post_set_min(side,i,h+1)
          elif h == puzzle.get_max(side,i):
            puzzle.set_max(side,i,h-1)
            self.post_set_max(side,i,h-1)
          else:
            # a height in between: only its killer combos go
            puzzle.spires[(side,i)].remove_length(h)
            self.last_changes.append("-----spire "+str((side,i))+": height =/= "+str(h))
          return True

    return False


class TryDigit(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # Like Bifurcation, but for cells with more than two candidates: assume a
  # candidate in a copy of the puzzle. If that leads to a contradiction, the
  # candidate is removed.
  # E.g. Moz6 (5x5, issue #72) has no cell with only two candidates left.
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Digit: Assume a digit in a cell => find contradiction",
      difficulty=9
    )
    self.max_iter = max_iter
    self.start_idx = 0

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    total_cells = n*n
    
    for offset in range(total_cells):
      idx = (self.start_idx + offset) % total_cells
      i,j = divmod(idx,n)

      cands = puzzle.get_candidate_digits(i,j)
      # (cells with two candidates were already tried by Bifurcation)
      if puzzle.is_solved(i,j) or len(cands) <= 2:
        continue
      #print("TryDigit --- trying cell "+str((i,j)),flush=True)
      for d in cands:
        #print("--- trying digit "+str(d),flush=True)
        contradiction, m = assume_until_contradiction(
          quick_copy(puzzle), lambda puzzle_copy: puzzle_copy.solve_digit(i,j,d), self.max_iter
        )
        if contradiction:
          self.message = (
            "Try Digit: " + str(d) + " in " + str((i,j))
            + " leads to a contradiction (" + str(m) + " iters)"
          )
          puzzle.unset_candidate(i,j,d)
          self.post_unset_candidate(i,j,d)
          self.start_idx = idx
          return True
        
    self.start_idx = 0
    return False

### BRUTE FORCE ################################################################

class BruteForce(OneTimeTechnique):
  # Converts information from the partially-solved puzzle into 
  # a Constraint Programming problem and solves with OR-Tools
  def __init__(self):
    super().__init__(
      message="Brute Force: CP-SAT Solver",
      difficulty=11
    )
    self.already_used = False

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    # solved digits (0 = not solved)
    givens = [[puzzle.solution[i,j] for j in range(n)] for i in range(n)]
    
    # crust clues (None = no clue)
    top_clues = [
      puzzle.top[i] if puzzle.top[i]!=0 else None
      for i in range(n)
    ]
    bottom_clues = [
      puzzle.bottom[i] if puzzle.bottom[i]!=0 else None
      for i in range(n)
    ]
    left_clues = [
      puzzle.left[i] if puzzle.left[i]!=0 else None
      for i in range(n)
    ]
    right_clues = [
      puzzle.right[i] if puzzle.right[i]!=0 else None
      for i in range(n)
    ]
    
    # known mutually-disconnected regions
    if puzzle.final_regions:
      # n final regions already set
      known_regions = [
        [
          puzzle.get_freg_index(puzzle.region_grid[i,j])
          if puzzle.region_grid[i,j] in puzzle.final_regions else None
          for j in range(n)
        ]
        for i in range(n)
      ]
      partial_regs = puzzle.final_regions
    else:
      # find biggest number of mutually disconnected regions possible
      target = 8
      complete_regs = set(puzzle.get_completed_regions())
      n_complete = len(complete_regs)
      target -= n_complete
      disconnected = get_disconnected_region_sets(puzzle)
      big_regs = set(puzzle.get_big_regions()) - complete_regs
      partial_regs = []
      while target >= 2:
        # not enough partial regions, reduce target number
        if target > len(big_regs):
          target -= 1
          continue
        
        # stop once you've found target number of disconnected regions
        for reg_combo in mutually_disconnected_combos(big_regs, target, disconnected):
          partial_regs = list(reg_combo)
          break
        
        if partial_regs:
          break
        else:
          target -= 1
      
      # set the regions, using reg_ids recast from 0 to n
      known_regions = [[None] * n for _ in range(n)]
      new_id = 0
      for reg_id in partial_regs:
        for cell in puzzle.get_region_coords(reg_id):
          known_regions[cell[0]][cell[1]] = new_id
        new_id += 1
        
    # cell clusters (connected cells, possibly part of the regions above)
    # (exclude regions found in previous step)
    known_clusters = [
      list(puzzle.get_region_coords(reg_id))
      for reg_id in puzzle.get_big_regions()
      if reg_id not in partial_regs
    ]
          
    # cells known to be disconnected
    disjoint_cells = []
    for reg1 in puzzle.get_regions():
      cell1 = list(puzzle.get_region_coords(reg1))[0]
      for reg2 in puzzle.get_disconnected_regions(reg1):
        if reg2 > reg1:
          if puzzle.get_region_coords(reg2):
            cell2 = list(puzzle.get_region_coords(reg2))[0]
            disjoint_cells.append((cell1,cell2))
      
    # cell candidates
    candidate_digits = [
      [set(puzzle.get_candidate_digits(i,j)) for j in range(n)]
      for i in range(n)
    ]
    

    # attempt solve with cpsat solver
    attempt_solve = solve_chaos_border_sum(
      givens = givens,
      top_clues = top_clues,
      bottom_clues = bottom_clues,
      left_clues = left_clues,
      right_clues = right_clues,
      known_regions = known_regions,
      known_clusters = known_clusters,
      disjoint_cells = disjoint_cells,
      candidate_digits = candidate_digits,
      greater_than = copy.deepcopy(puzzle.two_cell_constraints['>']),
      kropki_white = copy.deepcopy(puzzle.two_cell_constraints['o']),
      kropki_black = copy.deepcopy(puzzle.two_cell_constraints['*']),
      two_cell_sums = copy.deepcopy(puzzle.two_cell_constraints['+']),
      max_region_solutions = 100
    )
    
    if attempt_solve is not None:
      puzzle.digits_unique = True
      cpsat_digits, cpsat_same_region, cpsat_borders, puzzle.regions_unique = attempt_solve
      
      # solve digits
      for i in range(n):
        for j in range(n):
          if not puzzle.is_solved(i,j):
            puzzle.solve_digit(i,j,cpsat_digits[i][j])
            self.post_solved(i,j,cpsat_digits[i][j])
            
      # solve cell pair connections
      for cell1,cell2 in cpsat_same_region:
        reg1 = puzzle.region_grid[cell1]
        reg2 = puzzle.region_grid[cell2]
        if reg1 != reg2:
          puzzle.combine_regions([reg1,reg2])
          self.post_combine_regions(reg1,reg2)
          
      # solve cell pair borders
      for cell1,cell2 in cpsat_borders:
        reg1 = puzzle.region_grid[cell1]
        reg2 = puzzle.region_grid[cell2]
        if (reg1 != reg2) and reg2 not in puzzle.get_disconnected_regions(reg1):
          puzzle.disconnect_regions(reg1,reg2)
          self.post_disconnect_regions(reg1,reg2)
      
      return True


    return False

################################################################################
