
import numpy as np
from collections import deque
from operator import itemgetter
from src.techniques.headclasses import *
from src.crustpuzzle.crustpuzzle import cells_to_mask, mask_to_cells, ALL_CELLS, SIDE_COORDS
from src.techniques.regionbuilding.basic import grow_through
from src.techniques.helpers import get_cells_n_steps_away, get_cells_within_n_steps, get_disconnected_groups, spire_lengths_in_region, region_sum_cages, cage_assignments, reach_neighbour_masks

# helpers ######################################################################


  
  
# def smother_regions(puzzle,hyp_reg,excl_reg):
#   # only want to look at regions which are disconnected from excl_regs
#   discon_regs = set()
#   for reg_id in excl_reg:
#     discon_regs = discon_regs.union(puzzle.get_disconnected_regions(reg_id))
#   
#   for reg_id in puzzle.get_regions():
#     if reg_id not in excl_reg:
#       if reg_id in discon_regs:
#         cur_len = len(puzzle.get_region_coords(reg_id))
#         if cur_len < 9:
#           all_cells = set()
#           for n in range(1,9-cur_len+1):
#             all_cells = all_cells.union(get_cells_n_steps_away(puzzle,reg_id,n,hyp_reg))
#             if (cur_len + len(all_cells))>=9:
#               break
#           if (cur_len + len(all_cells))<9:
#             return True
#   return False


  

# here hyp_reg is an extension of region reg_id.
# trying to see if it is a valid extension


  







################################################################################







def min_sum_exceeds_45(puzzle,hyp_reg):

  # Performance: runs for every path that is checked. The side tables are
  # read directly (get_side_coords() makes a copy), and each cell's min
  # candidate is looked up once instead of once per side.
  cand_min = {}
  for side in ["top","bottom","left","right"]:
    regsum = 0
    coords_copy = set(hyp_reg)
    for i in range(puzzle.puzzle_size):
      theclue = puzzle.get_clue(side,i)
      if theclue>0:
        side_coords = SIDE_COORDS[(side,i)]
        add_me = 0
        for c in side_coords:
          if c in hyp_reg:
            coords_copy.remove(c)
            add_me = theclue
          else:
            break
        regsum += add_me
        
    if coords_copy:
      # coordinates unassigned to a spire => add the minimum candidate value
      for c in coords_copy:
        value = cand_min.get(c)
        if value is None:
          value = cand_min[c] = min(puzzle.get_candidate_digits(*c))
        regsum = regsum + value
    if regsum > puzzle.house_sum:
      return True
    
  return False


def max_sum_lessthan_45(puzzle,hyp_reg):

  # Performance: runs for every path that is checked. The side tables are
  # read directly (get_side_coords() makes a copy), and each cell's max
  # candidate is looked up once instead of once per side.
  cand_max = {}
  for side in ["top","bottom","left","right"]:
    regsum = 0
    coords_copy = set(hyp_reg)
    for i in range(puzzle.puzzle_size):
      theclue = puzzle.get_clue(side,i)
      if theclue>0:
        side_coords = SIDE_COORDS[(side,i)]
        add_me = 0
        for c in side_coords:
          if c in hyp_reg:
            coords_copy.remove(c)
            add_me = theclue
          else:
            break
        regsum += add_me
        
    if coords_copy:
      # coordinates unassigned to a spire => add the minimum candidate value
      for c in coords_copy:
        value = cand_max.get(c)
        if value is None:
          value = cand_max[c] = max(puzzle.get_candidate_digits(*c))
        regsum = regsum + value
    if regsum < puzzle.house_sum:
      return True
    
  return False







def distinct_digits_can_sum(digit_sets,target):
  # can each set give a different digit, with the digits summing to target?
  digit_sets = sorted(digit_sets,key=len)
  n = len(digit_sets)
  failed = set()
  def search(k,used,remaining):
    if k == n:
      return remaining == 0
    if (k,used,remaining) in failed:
      return False
    for d in digit_sets[k]:
      if d <= remaining and not used & (1 << d):
        if search(k+1,used | (1 << d),remaining-d):
          return True
    failed.add((k,used,remaining))
    return False
  return search(0,0,target)


def allowed_in_complete_region(puzzle,hyp_reg,lengths):
  # digits each cell of a complete region can have: its candidates,
  # limited by every spire covering it at its now known height
  allowed = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in hyp_reg}
  for (side,i),L in lengths.items():
    combos = puzzle.spires[(side,i)].killer_combos.get(L,[])
    spire_digits = set().union(*combos)
    for cell in puzzle.get_side_coords(side,i)[:L]:
      allowed[cell] &= spire_digits
  return allowed


# a cage with more ways to fill it than this is skipped
MAX_CAGE_ASSIGNMENTS = 300

# (puzzle size and clues, region cells, their candidates) -> the region's cages
# with the ways to fill them. Shared by all puzzles (e.g. one after the other
# in the browser), so the key says which puzzle it is.
_complete_region_cages_cache = {}

def cages_with_assignments(puzzle,hyp_reg,allowed,lengths):
  # [(cells, ways to fill them)] for the region sum cages of the complete
  # region hyp_reg; None if a cage can't be filled at all
  result = []
  for subset,weights,target in region_sum_cages(puzzle,hyp_reg,lengths):
    cells = sorted(weights.keys(),key=lambda cell: len(allowed[cell]))
    assignments = cage_assignments(cells,weights,allowed,target,limit=MAX_CAGE_ASSIGNMENTS)
    if assignments is None:
      continue
    if not assignments:
      return None
    result.append((cells,assignments))
  return result


def real_region_cages(puzzle,coords):
  # cages_with_assignments of a complete region of the puzzle, cached as
  # long as the candidates of its cells don't change
  cells = sorted(coords)
  clues = tuple(tuple(puzzle.get_clue(side,i) for i in range(puzzle.puzzle_size)) for side in ("top","bottom","left","right"))
  key = (puzzle.puzzle_size,clues,tuple(cells),puzzle.candidates[tuple(zip(*cells))].tobytes())
  if key not in _complete_region_cages_cache:
    if len(_complete_region_cages_cache) > 2000:
      _complete_region_cages_cache.clear()
    lengths = spire_lengths_in_region(puzzle,set(cells))
    allowed = allowed_in_complete_region(puzzle,cells,lengths)
    _complete_region_cages_cache[key] = cages_with_assignments(puzzle,cells,allowed,lengths) or []
  return _complete_region_cages_cache[key]


def digits_in_line(cells,assignments,line_cells):
  # the sets of digits that the ways to fill a cage put into the cells of a line
  positions = [k for k,cell in enumerate(cells) if cell in line_cells]
  # Performance: many ways to fill the cage put the same digits into the
  # line, so the digits are picked with itemgetter and the duplicates dropped
  # before the frozensets are made
  if not positions:
    return {frozenset() for digits in assignments}
  picked = set(map(itemgetter(*positions),assignments))
  if len(positions) == 1:
    # (itemgetter with one position gives the digit, not a tuple)
    return {frozenset((digit,)) for digit in picked}
  return {frozenset(digits) for digits in picked}


def cages_clash_in_line(puzzle,hyp_reg):
  # The region sum cages (see region_sum_cages) of the complete region
  # hyp_reg against those of the complete regions: two cages that share a row
  # or column must put different digits into it. If no way to fill a cage of
  # hyp_reg fits with any way to fill a cage of another region in the same
  # line, the region is invalid (issue #43).
  # E.g. a region of R7C6 + R8C5-6 + R9C5-6 + R7C8-R9C8 + R9C7 with 14 and 24
  # at the bottom of C6 and C8: its blind spots R8C5+R9C5+R9C7 are
  # 45-14-24 = 7 = 1+2+4, so R9C5 and R9C7 are two of 1, 2 and 4. But the
  # complete region R7C4 + R8C1-4 + R9C1-4 has R8C4 - (R9C1+R9C2+R9C3) = 1
  # with R8C4 at most 9, so R9C1-3 are 1+2+3, 1+2+4, 1+2+5 or 1+3+4, which
  # always use two of 1, 2 and 4 as well.
  hyp_reg = set(hyp_reg)
  if len(hyp_reg) != puzzle.puzzle_size:
    return False
  lengths = spire_lengths_in_region(puzzle,hyp_reg)
  allowed = allowed_in_complete_region(puzzle,hyp_reg,lengths)
  hyp_cages = cages_with_assignments(puzzle,hyp_reg,allowed,lengths)
  if hyp_cages is None:
    return True
  if not hyp_cages:
    return False
  
  other_cages = []
  for reg_id in puzzle.get_completed_regions():
    coords = puzzle.get_region_coords(reg_id)
    if not hyp_reg & set(coords):
      other_cages.extend(real_region_cages(puzzle,coords))
  if not other_cages:
    return False
  
  # Performance: the digits a cage puts into a line only depend on the cage
  # and the line (the two regions have no cell in common), so they are worked
  # out once per cage and line instead of once per pair of cages
  line_digits = {}
  def digits_of(cage_no,cells,assignments,idx,k):
    key = (cage_no,idx,k)
    digits = line_digits.get(key)
    if digits is None:
      digits = line_digits[key] = digits_in_line(cells,assignments,{cell for cell in cells if cell[idx] == k})
    return digits
  other_lines = [({cell[0] for cell in cells},{cell[1] for cell in cells}) for cells,_ in other_cages]
  for h,(hyp_cells,hyp_assignments) in enumerate(hyp_cages):
    hyp_lines = ({cell[0] for cell in hyp_cells},{cell[1] for cell in hyp_cells})
    for o,(other_cells,other_assignments) in enumerate(other_cages):
      for idx in (0,1):
        # rows (idx 0) or columns (idx 1) both cages are in
        for k in hyp_lines[idx] & other_lines[o][idx]:
          hyp_digits = digits_of(("hyp",h),hyp_cells,hyp_assignments,idx,k)
          other_digits = digits_of(("other",o),other_cells,other_assignments,idx,k)
          if not any(a.isdisjoint(b) for a in hyp_digits for b in other_digits):
            return True
  return False


def blind_spot_sum_invalid(puzzle,hyp_reg):
  # For a complete region, the height of each spire starting in it is known:
  # it runs until the line leaves the region. Looking from one side, the
  # region's cells outside that side's spires ("blind spots") must sum to 45
  # minus the side's clues. Their digits are also limited by the spires from
  # the other sides that cover them, at their now known heights.
  # E.g. (issue #31) a region of R6C7 + R6789C89 has 24 and 15 at the bottom
  # of C8 and C9, so the blind spot R6C7 is 45-24-15 = 6, but it is also in
  # the 24 from the right of R6, which has 3 cells (7,8,9) => contradiction.
  hyp_reg = set(hyp_reg)
  if len(hyp_reg) != puzzle.puzzle_size:
    return False
  lengths = spire_lengths_in_region(puzzle,hyp_reg)
  allowed = allowed_in_complete_region(puzzle,hyp_reg,lengths)
  if any(not digits for digits in allowed.values()):
    return True
  
  for side in ["top","bottom","left","right"]:
    spire_sum = 0
    blind_spots = set(hyp_reg)
    for (spire_side,i),L in lengths.items():
      if spire_side == side:
        spire_sum += puzzle.get_clue(side,i)
        blind_spots -= set(puzzle.get_side_coords(side,i)[:L])
    if spire_sum == 0:
      continue
    if not distinct_digits_can_sum([allowed[cell] for cell in blind_spots],puzzle.house_sum-spire_sum):
      return True
  return False







# The results of the path checks for one puzzle state, by (cells of the
# region with the path, check).
# Performance: PathChecking(3), (5) and (7) and HeightChecking run on the same
# puzzle state one after the other, and check many of the same paths again
# (the higher levels look at the paths of the lower ones too): more than
# half of all checks were repeats. The results are kept until the state
# changes.
_path_check_owner = None
_path_check_state = None
_path_check_results = {}

def path_check_counts(puzzle):
  # The change counters that cover everything the path checks read
  # (candidates and solved digits, regions, connections and disconnected
  # regions, spire heights and combos: none of them changes without its
  # counter moving). Performance: comparing a copy of all of that instead
  # took longer than many of the checks.
  return (puzzle.n_candidate_changes,puzzle.n_region_changes,puzzle.n_spire_changes)

def valid_paths(puzzle,reg_id,naive_paths,check_funcs):
  # The paths (bitmasks, see GrowthPathQueries) that pass all the checks,
  # as sets of cells. A path fails a check if the region with the path's
  # cells is invalid.
  global _path_check_owner, _path_check_state, _path_check_results
  # (the puzzle itself is compared too: copies of a puzzle, e.g. for trial
  # & error, start with its counters but go their own way; it is kept
  # referenced, so another puzzle can't take its place under the same id)
  state = path_check_counts(puzzle)
  if _path_check_owner is not puzzle or state != _path_check_state:
    _path_check_owner = puzzle
    _path_check_state = state
    _path_check_results = {}
  results = _path_check_results
  reg_coords = puzzle.get_region_coords(reg_id)
  reg_mask = cells_to_mask(reg_coords)
  valid = []
  for path in naive_paths:
    # (the cells are only made when a check has to run, or the path is valid:
    # most of the answers are kept from before)
    cells = hyp_reg = None
    hyp_mask = path | reg_mask
    for func in check_funcs:
      key = (hyp_mask,func)
      invalid = results.get(key)
      if invalid is None:
        if hyp_reg is None:
          cells = mask_to_cells(path)
          hyp_reg = cells.union(reg_coords)
        invalid = results[key] = bool(func(puzzle,hyp_reg))
      if invalid:
        break
    else:
      valid.append(cells if cells is not None else mask_to_cells(path))
  return valid


class PathChecking(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self,difficulty):
    super().__init__(
      message="Path Checking: Check if two regions must (not) be combined",
      difficulty=difficulty
    )
    if self.difficulty==3:
      self.max_naive_paths = 5
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45]
    elif self.difficulty==5:
      self.max_naive_paths = 10
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid]
    elif self.difficulty==7:
      self.max_naive_paths = 15
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid,cages_clash_in_line]
    elif self.difficulty==9:
      self.max_naive_paths = 50
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid,cages_clash_in_line]
    else:
      raise ValueError("bad!")
    
  def apply_path_checks(self,puzzle,coords):
    
    for func in self.check_funcs:
      if func(puzzle,coords):
        return True
      
    return False
  
  def get_valid_paths(self,puzzle,reg_id,naive_paths):
    return valid_paths(puzzle,reg_id,naive_paths,self.check_funcs)
    
  def check_tech(self,puzzle):
    flag = False
    
    # (the paths as they are now, also after this changes the puzzle below)
    queries = puzzle.path_queries()
    limit = self.max_naive_paths + 1
    
    for reg1 in puzzle.get_regions():
      if 0<len(puzzle.get_region_coords(reg1)) < puzzle.puzzle_size:
        # see if same cells appear in all paths
        naive_paths = queries.paths(reg1,limit)
        if len(naive_paths) <= self.max_naive_paths:
          all_valid_paths = self.get_valid_paths(puzzle,reg1,naive_paths)
          shared_cells = all_valid_paths[0]
          for path in all_valid_paths:
            shared_cells = shared_cells & path
            if not shared_cells:
              break
          if shared_cells:
            for cell in shared_cells:
              if puzzle.region_grid[cell]!=reg1:
                self.post_combine_regions(reg1,puzzle.region_grid[cell])
                puzzle.combine_regions([reg1,puzzle.region_grid[cell]])
            flag = True
            continue
        
        # see if regions connected
        # (the regions disconnected from reg1 before this loop: a pair that
        # gets disconnected below is one reg2 that the loop is already past)
        disconnected = set(puzzle.get_disconnected_regions(reg1))
        for reg2 in puzzle.get_regions():
          if (reg2>reg1) and reg2 not in disconnected:
            # paths that merge with reg2 (its cells when the paths were looked at)
            naive_paths = queries.paths(reg1,limit,must=queries.region_mask.get(reg2,0))
            if not naive_paths:
              puzzle.disconnect_regions(reg1,reg2)
              self.post_disconnect_regions(reg1,reg2)
              flag = True
            else:
              if len(naive_paths) <= self.max_naive_paths:
                all_valid_paths = self.get_valid_paths(puzzle,reg1,naive_paths)
                if len(all_valid_paths)==0:
                  puzzle.disconnect_regions(reg1,reg2)
                  self.post_disconnect_regions(reg1,reg2)
                  flag = True
            
    return flag
 

 
 
 
class HeightChecking(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self,difficulty):
    super().__init__(
      message="Height Checking: Check if max spire height is invalid",
      difficulty=difficulty
    )
    if self.difficulty==3:
      self.max_naive_paths = 5
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45]
    elif self.difficulty==5:
      self.max_naive_paths = 10
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid]
    elif self.difficulty==7:
      self.max_naive_paths = 15
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid,cages_clash_in_line]
    elif self.difficulty==9:
      self.max_naive_paths = 50
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid,cages_clash_in_line]
    else:
      raise ValueError("bad!")
    
  def apply_path_checks(self,puzzle,coords):
    
    for func in self.check_funcs:
      if func(puzzle,coords):
        return True
      
    return False
  
  def get_valid_paths(self,puzzle,reg_id,naive_paths):
    return valid_paths(puzzle,reg_id,naive_paths,self.check_funcs)
    
  def check_tech(self,puzzle):
    flag = False
    
    # (the paths as they are now, also after this changes the puzzle below)
    queries = puzzle.path_queries()
    
    for side,i in puzzle.spires.keys():
      if not puzzle.is_known_length(side,i):
        all_regions = set()
        thecoords = puzzle.get_side_coords(side,i)
        cur_max = puzzle.get_max(side,i)
        for cell in thecoords[0:cur_max]:
          all_regions.add(puzzle.region_grid[cell])
        head_reg = list(all_regions)[0]
        
        coords_in_hyp_reg = set()
        for reg_id in all_regions:
          coords_in_hyp_reg = coords_in_hyp_reg | set(puzzle.get_region_coords(reg_id))
          
        # if region is too large, obviously invalid
        if len(coords_in_hyp_reg) > puzzle.puzzle_size:
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          flag = True
          break
        
        # if region has 9 cells, check if that region is valid
        if len(coords_in_hyp_reg) == puzzle.puzzle_size:
          if self.apply_path_checks(puzzle,coords_in_hyp_reg):
            puzzle.set_max(side,i,cur_max-1)
            self.post_set_max(side,i,cur_max-1)
            flag = True
            break
      
        # for all other big regions, check if there are any valid paths
        # ALSO: paths must contain ALL or NONE of the cells in the hypothetical region
        hyp_reg_mask = cells_to_mask(coords_in_hyp_reg)
        for reg_id in set(puzzle.get_big_regions()) - all_regions:
          if len(puzzle.get_region_coords(reg_id)) < puzzle.puzzle_size:
            naive_paths = queries.paths_all_or_none(reg_id,self.max_naive_paths+1,hyp_reg_mask)
            if len(naive_paths) <= self.max_naive_paths:
              all_valid_paths = self.get_valid_paths(
                puzzle,
                reg_id,
                naive_paths
              )
              if not all_valid_paths:
                puzzle.set_max(side,i,cur_max-1)
                self.post_set_max(side,i,cur_max-1)
                flag = True
                break              
            
    return flag
 
            

 
 
 
class AllPathsLead(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="All Paths Lead Through: All paths out from region pass through the same other region => combine them",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    queries = puzzle.path_queries()
    
    # Collect every pair first and combine them all in one step: each pair is
    # a valid conclusion from the same grid, and the paths take long to
    # rebuild after every single combine (e.g. when a whole corner can only be
    # reached through one cell, see issue #17).
    # Regions are remembered by one of their cells, since combining changes
    # region ids.
    pairs = []
    for reg1 in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg1)) < puzzle.puzzle_size:
        
        # region is in every path => combine
        for reg2 in queries.regions_in_every_path(reg1):
          pairs.append((
            next(iter(puzzle.get_region_coords(reg1))),
            next(iter(puzzle.get_region_coords(reg2))),
          ))
    
    for cell1,cell2 in pairs:
      reg1 = puzzle.region_grid[cell1]
      reg2 = puzzle.region_grid[cell2]
      if reg1 != reg2:
        self.post_combine_regions(reg1,reg2)
        puzzle.combine_regions([reg1,reg2])
            
    return bool(pairs)
            
# class DisconnectedReg2Cell(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Cell not contained in region's possible paths: must be disconnected",
#       difficulty=1
#     )
#     
#   def check_tech(self,puzzle):
#     return_flag = False
#     for reg1 in puzzle.get_big_regions():
#       for reg2 in puzzle.get_onecell_regions():
#           if reg1 not in puzzle.get_disconnected_regions(reg2):
#             flag = True
#             for path in puzzle.growth_paths[reg1-1]:
#               hyp_reg = path.union(puzzle.get_region_coords(reg1))
#               if (hyp_reg & puzzle.get_region_coords(reg2)) == puzzle.get_region_coords(reg2):
#                 flag = False
#                 break
#             if flag:
#               puzzle.disconnect_regions(reg1,reg2)
#               self.post_disconnect_regions(reg1,reg2)
#               return_flag = True
#               continue
#             flag = True
#             for path in puzzle.growth_paths[reg2-1]:
#               hyp_reg = path.union(puzzle.get_region_coords(reg2))
#               if (hyp_reg & puzzle.get_region_coords(reg1)) == puzzle.get_region_coords(reg1):
#                 flag = False
#                 break            
#             if flag:
#               puzzle.disconnect_regions(reg1,reg2)
#               self.post_disconnect_regions(reg1,reg2)
#               return_flag = True
#               continue
#             
#     return return_flag
            




### INVALID PATHS ##############################################################

# Head class #############################
# class InvalidPaths(Technique):
#   def __init__(self,message,difficulty,path_check):
#     super().__init__(
#       message=message,
#       difficulty=difficulty
#     )
#     self.path_check = path_check
#     
#   def check_tech(self,puzzle):
#     flag = False
#     for reg_id in puzzle.get_regions():
#       if len(puzzle.get_region_coords(reg_id))<9:
#         new_paths = [
#           path
#           for path in puzzle.growth_paths[reg_id-1]
#           if not self.path_check(
#             puzzle,
#             path.union(puzzle.get_region_coords(reg_id))
#           )
#         ]
#         if len(new_paths) < len(puzzle.growth_paths[reg_id-1]):
#           flag = True
#           self.post_rm_paths(reg_id,len(puzzle.growth_paths[reg_id-1]) - len(new_paths),len(puzzle.growth_paths[reg_id-1]))
#           puzzle.growth_paths[reg_id-1] = new_paths   
#     return flag
###############################################

# region would cause isolated cells ###########
# puzzle size -> bitmask of the cells next to each cell (by bit index) in the grid
GRID_NEIGHBOUR_MASKS = {}

def region_causes_isolated_cells(puzzle,hyp_reg):
  # True if a group of cells next to the region, that is cut off by the
  # region, can't be split into full regions (its size isn't a multiple of 9)
  #
  # Performance: this runs for every path that is checked, so the groups are
  # grown with bitmasks (see reach_neighbour_masks)
  grid_masks = GRID_NEIGHBOUR_MASKS.get(puzzle.puzzle_size)
  if grid_masks is None:
    grid_masks = [cells_to_mask(puzzle.one_step_from(*cell)) for cell in ALL_CELLS]
    GRID_NEIGHBOUR_MASKS[puzzle.puzzle_size] = grid_masks
  
  neighbour_masks = reach_neighbour_masks(puzzle)
  blocked = cells_to_mask(hyp_reg)
  starts = 0
  for cell in hyp_reg:
    starts |= grid_masks[puzzle.puzzle_size*cell[0] + cell[1]]
  starts &= ~blocked
  while starts:
    group = layer = starts & -starts
    while layer:
      new = 0
      while layer:
        low = layer & -layer
        layer ^= low
        new |= neighbour_masks[low.bit_length() - 1]
      layer = new & ~blocked & ~group
      group |= layer
    if group.bit_count() % puzzle.puzzle_size != 0:
      return True
    starts &= ~group
  return False


def disconnected_from_reg_mask(puzzle,reg_id):
  # bitmask of the cells disconnected from region reg_id. Also kept with the
  # neighbour cache; regions can change without a connection changing, so
  # the region's cells are stored along with it and compared on every lookup.
  cache = puzzle._neigh_cache_for()
  coords = puzzle.get_region_coords(reg_id)
  key = ("disconnected_from_reg_mask",reg_id)
  entry = cache.get(key)
  if entry is None or entry[0] != coords:
    # the cells disconnected from some cell of the region (as
    # is_disconnected_from_reg(), for all cells at once)
    masks = puzzle.disconnected_masks()
    mask = 0
    for i,j in coords:
      mask |= masks[puzzle.puzzle_size*i + j]
    entry = (frozenset(coords),mask)
    cache[key] = entry
  return entry[1]


def smother_region_table(puzzle):
  # (cells, number of cells, cells the region can't grow into) as bitmasks,
  # for every region that isn't complete. Kept with the neighbour cache (so
  # it is rebuilt when a connection changes) along with the region grid it
  # was built from (regions can change without a connection changing).
  cache = puzzle._neigh_cache_for()
  grid_key = puzzle.region_grid.tobytes()
  entry = cache.get("smother_region_table")
  if entry is None or entry[0] != grid_key:
    neighbour_masks = reach_neighbour_masks(puzzle)
    table = []
    for reg_id in puzzle.get_regions():
      coords = puzzle.get_region_coords(reg_id)
      if len(coords) < puzzle.puzzle_size:
        reg_mask = cells_to_mask(coords)
        needed = puzzle.puzzle_size - len(coords)
        blocked = reg_mask | disconnected_from_reg_mask(puzzle,reg_id)
        # the search without a path: whether the region reaches enough
        # cells, and the cells it took (see smother_regions)
        reaches,taken = smother_search(neighbour_masks,reg_mask,needed,blocked)
        table.append((reg_mask,needed,blocked,reaches,taken))
    entry = (grid_key,table)
    cache["smother_region_table"] = entry
  return entry[1]


def smother_search(neighbour_masks,reg_mask,needed,excluded):
  # Grows the region reg_mask step by step into the cells that aren't
  # excluded, until it has reached `needed` cells or can't grow any more.
  # Returns (whether it reached them, the cells it took).
  layer = reg_mask
  taken = 0
  count = 0
  for _ in range(needed):
    new = 0
    while layer:
      low = layer & -layer
      layer ^= low
      new |= neighbour_masks[low.bit_length() - 1]
    new &= ~excluded
    if not new:
      break
    excluded |= new
    taken |= new
    count += new.bit_count()
    if count >= needed:
      break
    layer = new
  return count >= needed,taken


def smother_regions(puzzle,hyp_reg):
  # True if a region (other than the ones in hyp_reg) can't reach enough
  # cells to grow to 9 once hyp_reg is a region.
  # Performance: this runs for every path that is checked, and for every
  # region, so the search is done with bitmasks and a table of the regions
  # that is built once per puzzle state. The table also holds the search of
  # each region without the path: if the path has none of the cells that
  # search took, the search with the path takes the same cells step by step
  # (the path's cells are never among them), so its answer is known.
  hyp_mask = cells_to_mask(hyp_reg)
  neighbour_masks = None
  for reg_mask,needed,blocked,reaches,taken in smother_region_table(puzzle):
    if reg_mask & hyp_mask:
      continue
    if not taken & hyp_mask:
      if not reaches:
        return True
      continue
    if neighbour_masks is None:
      neighbour_masks = reach_neighbour_masks(puzzle)
    if not smother_search(neighbour_masks,reg_mask,needed,blocked | hyp_mask)[0]:
      return True
  return False
###################################################



# region would be missing digits ##################
def region_missing_digits(puzzle,hyp_reg):
  remaining_digs = set(range(1,puzzle.puzzle_size+1))
  for cell in hyp_reg:
    remaining_digs = remaining_digs - set(puzzle.get_candidate_digits(*cell))
    if not remaining_digs:
      return False
  
  return True


# class InvalidPaths_MissingDigits(InvalidPaths):
#   def __init__(self):
#     super().__init__(
#       message="Invalid Paths Removed: Path does not contain all digits.",
#       difficulty=5,
#       path_check=region_missing_digits
#     )
####################################################



# region would cause row or column to be mising digit #
def region_clears_digit(puzzle,hyp_reg):
  # True if, for some digit, the region would contain every cell of the digit
  # in two of its rows (or two of its columns). A row without any cell for
  # the digit counts as well, as in the original cell-by-cell comparison.
  #
  # Performance: this runs for every path that is checked, so it looks at the
  # candidates of all digits at once with numpy instead of cell by cell.
  rows = sorted({cell[0] for cell in hyp_reg})
  cols = sorted({cell[1] for cell in hyp_reg})
  in_region = np.zeros((puzzle.puzzle_size,puzzle.puzzle_size),dtype=bool)
  for cell in hyp_reg:
    in_region[cell] = True
  # [r,c,d-1]: cell (r,c) outside the region can still be d
  outside = (puzzle.candidates == 1) & ~in_region[:,:,None]
  # [row, d-1]: no cell of the row outside the region can be d
  rows_cleared = ~outside[rows].any(axis=1)
  if (rows_cleared.sum(axis=0) > 1).any():
    return True
  cols_cleared = ~outside[:,cols].any(axis=0)
  return bool((cols_cleared.sum(axis=0) > 1).any())

# class InvalidPaths_ClearsDigit(InvalidPaths):
#   def __init__(self):
#     super().__init__(
#       message="Invalid Paths Removed: Path would remove digit from all cells in a row or column.",
#       difficulty=7,
#       path_check=region_clears_digit
#     )
####################################################


###########

# takes group of cells and returns list of all disconnected subgroups
  
# asks whether disconnected subgroups can be connected  
def can_connect_subregions(puzzle,reg_id,from_cells,to_cells,block_cells):
  visited = set()
  visited = visited.union(from_cells)
  visited = visited.union(block_cells)
  Q = deque()
  
  for start_cell in from_cells:
    Q.append(start_cell)
    
  while Q:
    cur_cell = Q.popleft()
    if cur_cell in to_cells:
      return True
    
    all_neighbours = puzzle.get_avail_neighs(*cur_cell)
    all_neighbours = all_neighbours.union(puzzle.get_connected_neighs(*cur_cell))
    for next_cell in all_neighbours:
      if next_cell not in visited:
        if not puzzle.region_grid[next_cell] in puzzle.get_disconnected_regions(reg_id):
          visited.add(next_cell)
          Q.append(next_cell)
    
  return False 
  
def get_subregions(puzzle,reg_id):
  # the orthogonally connected groups of region reg_id's cells. They don't
  # depend on the path, so they are kept with the neighbour cache, along with
  # the region's cells they were found for.
  cache = puzzle._neigh_cache_for()
  coords = puzzle.get_region_coords(reg_id)
  key = ("subregions",reg_id)
  entry = cache.get(key)
  if entry is None or entry[0] != coords:
    entry = (frozenset(coords),get_disconnected_groups(coords))
    cache[key] = entry
  return entry[1]

# (puzzle, n_region_changes, split regions) of the last split_regions() lookup
_split_regions_cache = [None,None,None]

def split_regions(puzzle):
  # (reg_id, subregions) of the regions whose cells are more than one
  # orthogonally connected group, in ascending order of reg_id.
  # Performance: cuts_off_subregions runs for every path that is checked,
  # and only these regions can be cut off, so they are kept until a region
  # changes (every change of a region moves n_region_changes). The puzzle
  # is compared too and kept referenced, as in valid_paths.
  owner,count,result = _split_regions_cache
  if owner is not puzzle or count != puzzle.n_region_changes:
    result = []
    for reg_id in puzzle.get_regions():
      subregions = get_subregions(puzzle,reg_id)
      if len(subregions) > 1:
        result.append((reg_id,subregions))
    _split_regions_cache[:] = [puzzle,puzzle.n_region_changes,result]
  return result

# asks whether 
def cuts_off_subregions(puzzle,hyp_reg):
  splits = split_regions(puzzle)
  if not splits:
    return False
  # get regions associated with hyp_reg
  avoid_regs = set()
  for cell in hyp_reg:
    if puzzle.region_grid[cell]>0:
      avoid_regs.add(puzzle.region_grid[cell])
  
  for reg_id,subregions in splits:
    if reg_id in avoid_regs:
      continue
    for g1 in range(len(subregions)):
      for g2 in range(len(subregions)):
        if g2>g1:
          if not can_connect_subregions(puzzle,reg_id,subregions[g1],subregions[g2],hyp_reg):
            return True
  
  return False




################################################################################


def spire_too_tall(puzzle,hyp_reg):
  hyp_reg = set(hyp_reg)
  for side,i in puzzle.spires.keys():
    side_coords = puzzle.side_coords(side,i)
    if side_coords[0] in hyp_reg:
      count = 0
      for cell in side_coords:
        if cell in hyp_reg:
          count+=1
        else:
          break
      if count > puzzle.get_max(side,i):
        return True
  return False



### ENCLOSED AREAS #############################################################

def disconnected_cell_masks(puzzle):
  # bitmask of the cells each cell (by bit index) is disconnected from.
  # Kept with the puzzle's neighbour cache, which is cleared whenever a
  # connection changes.
  cache = puzzle._neigh_cache_for()
  masks = cache.get("disconnected_cell_masks")
  if masks is None:
    is_disconnected = puzzle.cell_connections == -1
    masks = [
      cells_to_mask((int(i),int(j)) for i,j in np.argwhere(is_disconnected[cell]))
      for cell in ALL_CELLS
    ]
    cache["disconnected_cell_masks"] = masks
  return masks


def grow_mask(start,allowed,neighbour_masks):
  # the cells of allowed connected to start (cells within allowed only)
  group = layer = start & allowed
  while layer:
    new = 0
    while layer:
      low = layer & -layer
      layer ^= low
      new |= neighbour_masks[low.bit_length() - 1]
    layer = new & allowed & ~group
    group |= layer
  return group


class EnclosedAreas(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self,difficulty=3):
    super().__init__(
      message="Enclosed Areas: if the region took this cell, the cells it cuts off would have to join it as well => impossible",
      difficulty=difficulty
    )
    if difficulty==3:
      self.complete_region_checks = []
    elif difficulty==5:
      # Issue #101: the cells the region would have to take can make it
      # complete. Its digits and sums are then known to be checked like
      # those of a growth path (see PathChecking(5)), e.g. the 10 at the top
      # of C7 taking R3C7 of the 20 on the right of R3 cuts off R1-2C8-9, so
      # the region would be the whole box, but its blind spots R1-3C8 can't
      # sum to 45-10-10 = 25.
      self.complete_region_checks = [min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit,blind_spot_sum_invalid]
    else:
      raise ValueError("bad!")

  def forced_region(self,puzzle,hyp_mask):
    # The cells the region must have if it has the cells of hyp_mask, or
    # None if that is impossible.
    # Every other region lies within one group of the cells outside the
    # region, so a group of fewer than 9 cells next to the region can't hold
    # another region: all of its cells join the region. Cells that join take
    # their whole region along.
    n = puzzle.puzzle_size
    neighbour_masks = reach_neighbour_masks(puzzle)
    region_masks = {R: cells_to_mask(puzzle.get_region_coords(R)) for R in puzzle.get_regions()}
    region_of_bit = [puzzle.region_grid[cell] for cell in ALL_CELLS]
    all_cells = (1 << (n*n)) - 1
    
    region = hyp_mask
    changed = True
    while changed:
      changed = False
      # whole regions
      rest = region
      while rest:
        low = rest & -rest
        rest ^= low
        R = region_of_bit[low.bit_length() - 1]
        if R != 0 and region_masks[R] & ~region:
          region |= region_masks[R]
          changed = True
      if region.bit_count() > n:
        return None
      # cut off groups next to the region
      outside = all_cells & ~region
      next_to_region = 0
      rest = region
      while rest:
        low = rest & -rest
        rest ^= low
        next_to_region |= neighbour_masks[low.bit_length() - 1]
      starts = next_to_region & outside
      while starts:
        group = grow_mask(starts & -starts,outside,neighbour_masks)
        starts &= ~group
        if group.bit_count() < n:
          region |= group
          changed = True
      if region.bit_count() > n:
        return None
    return region
    
  def is_impossible(self,puzzle,region_mask):
    if region_mask is None:
      return True
    # two of its cells are disconnected
    disconnected_masks = disconnected_cell_masks(puzzle)
    rest = region_mask
    while rest:
      low = rest & -rest
      rest ^= low
      if region_mask & disconnected_masks[low.bit_length() - 1]:
        return True
    # a spire starting in it would be taller than its maximum height
    # (the region can only grow, so the spire can only get taller)
    cells = mask_to_cells(region_mask)
    if spire_too_tall(puzzle,cells):
      return True
    # a complete region can't grow any more, so it is the final region
    if self.complete_region_checks and region_mask.bit_count() == puzzle.puzzle_size:
      return any(func(puzzle,cells) for func in self.complete_region_checks)
    return False

  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id)) >= puzzle.puzzle_size:
        continue
      reg_mask = cells_to_mask(puzzle.get_region_coords(reg_id))
      for coord in sorted(get_cells_n_steps_away(puzzle,reg_id,1)):
        other_reg = puzzle.region_grid[coord]
        hyp_mask = reg_mask | cells_to_mask([coord])
        if self.is_impossible(puzzle,self.forced_region(puzzle,hyp_mask)):
          if other_reg == 0:
            puzzle.disconnect_from_reg(coord,reg_id)
            self.post_disconnect_from_reg(coord,reg_id)
          else:
            puzzle.disconnect_regions(reg_id,other_reg)
            self.post_disconnect_regions(reg_id,other_reg)
          return True
    return False



### CLOSED PATCHES #############################################################
# Issue #129 (h4nv): a closed patch is a group of free cells (cells that are
# still a region of their own) that the regions around it fence in: no free
# cell outside the group can join a cell of it. Every final region with cells
# in the patch is either one of the regions around it, grown into the patch,
# or a new region of 9 free cells, which lies entirely inside the patch.
# A region around the patch can take at most as many cells as it has room
# left (9 minus its size), so if all of them together have room for fewer
# cells than the patch has, the rest are new regions of exactly 9 cells:
# patch = cells taken by the regions around it + 9 * new regions.
# That fixes how many cells the regions around it take, between
#   at most:  patch - 9 * (fewest new regions)
#   at least: patch - 9 * (most new regions)

def closed_patches(puzzle):
  # the groups of free cells, connected through cells that can still join
  # each other (a group of several regions' worth of cells is one patch too)
  free = {cell for R in puzzle.get_onecell_regions() for cell in puzzle.get_region_coords(R)}
  seen = set()
  for start in sorted(free):
    if start in seen:
      continue
    group = {start}
    stack = [start]
    while stack:
      cell = stack.pop()
      for neigh in puzzle.get_reach_neighs(*cell):
        if neigh in free and neigh not in group:
          group.add(neigh)
          stack.append(neigh)
    seen |= group
    yield group


class ClosedPatch(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # reads the regions and the cell connections only (issue #91)
  watches = ("n_region_changes",)

  def __init__(self):
    super().__init__(
      message="Closed Patch: the regions around a fenced-in patch of free cells can take only so many of its cells, the rest are new regions of 9 cells",
      difficulty=3
    )

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    for patch in closed_patches(puzzle):
      size = len(patch)
      # the regions of 2+ cells that can take a cell of the patch:
      # region -> (room left, cells of the patch it can take, cells outside it can take)
      around = {}
      for R in puzzle.get_big_regions():
        room = n - len(puzzle.get_region_coords(R))
        if room == 0:
          continue
        reach = get_cells_n_steps_away(puzzle,R,1)
        if reach & patch:
          around[R] = (room, reach & patch, reach - patch)
      total_room = sum(room for room,_,_ in around.values())
      # how many new regions (9 cells each) the patch holds
      fewest_new = max(0, -(-(size - total_room) // n))
      most_new = size // n
      if fewest_new > most_new:
        # the patch can't be filled: a contradiction, left to the checks of a valid state
        continue
      most_taken = size - n*fewest_new
      least_taken = size - n*most_new
      # Two regions around the patch in one final region have room for 9
      # cells fewer than the two on their own. If even that is too little
      # for the fewest cells they have to take, none of them join up.
      can_join_up = total_room - n >= least_taken
      def joins_another(R):
        # region R can end up in one final region with another region around the patch
        return can_join_up and any(
          R2 != R and R2 not in puzzle.get_disconnected_regions(R)
          for R2 in around
        )
      # the changes are found first and made afterwards, all of them follow
      # from the state the step started with
      disconnect = []   # (region, cell or region) that can't be in one region
      grow = []         # (region, cell) that has to join the region
      for R,(room,inside,outside) in around.items():
        if most_taken == 0:
          # the patch is all new regions: no region around it takes a cell of it
          disconnect += [(R,cell) for cell in sorted(inside)]
          continue
        if not can_join_up or not joins_another(R):
          others_room = total_room - room
          if least_taken - others_room >= room:
            # it has to take all of its room inside the patch: it is complete
            # without any cell outside the patch
            disconnect += [(R,cell) for cell in sorted(outside)]
          elif most_taken < room and len(outside) == 1:
            # it can take only most_taken cells of the patch, so it has to grow
            # outside the patch as well, and has only one cell there to grow to
            # (unless that is a region around the patch, which it can't join:
            # a contradiction, left to the checks of a valid state)
            target = next(iter(outside))
            if puzzle.region_grid[target] not in around:
              grow.append((R,target))
      if not disconnect and not grow:
        continue
      for R,target in disconnect:
        self.disconnect(puzzle,R,target)
      for R,cell in grow:
        # (a region that joined another one in this step is no region any more)
        if puzzle.get_region_coords(R):
          grow_through(self,puzzle,R,cell)
      return True
    return False

  def disconnect(self,puzzle,R,cell):
    # (a free cell is a region of its own, see EnclosedAreas)
    other = puzzle.region_grid[cell]
    if other != R and other not in puzzle.get_disconnected_regions(R):
      puzzle.disconnect_regions(R,other)
      self.post_disconnect_regions(R,other)
