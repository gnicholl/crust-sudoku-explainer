
import functools
import math
import numpy as np
import itertools
import builtins
from src.techniques.headclasses import *
from src.crustpuzzle.crustpuzzle import PuzzleContradiction, CELL_BIT, LINE_PICKER, cell_picker, cells_to_mask
from src.techniques.helpers import puzzle_clue_key, spire_lengths_in_region, region_sum_cages, n_weighted_digit_combos, cage_assignments
from src.techniques.helpers import region_min_sum_cages, min_sum_assignments, get_cells_within_n_steps, combo_fits_cage, candidate_tables

# helpers ######################################################################

def opposite_side(side):
  if side=="top":
    return "bottom"
  if side=="bottom":
    return "top"
  if side=="left":
    return "right"
  if side=="right":
    return "left"


def combos_fit_in_line(combo1, combo2, puzzle_size=9):
  # can two spires on opposite ends of the same row/column have these combos?
  # if they don't overlap, they share no cells, so they can't share a digit.
  # if they overlap, the whole line is one region and both spires cover all 9 cells.
  if len(combo1) + len(combo2) <= puzzle_size:
    return combo1.isdisjoint(combo2)
  return len(combo1) == puzzle_size and len(combo2) == puzzle_size


def mark_spire_clue(tech,puzzle,side,i):
  # issue #120: circle the clue of a spire whose sum the step used (a side
  # without a clue has nothing to circle)
  if puzzle.get_clue(side,i) > 0:
    tech.mark_clue(side,i)


def num_leading_dups(lst):
  if not lst:
    return 0

  count = 0
  head = lst[0]

  for i in range(len(lst)):
    if lst[i]==head:
      count = count + 1
    else:
      break
  return count


################################################################################



# start region building
class StartingSpires(OneTimeTechnique):
  def __init__(self):
    super().__init__(
      message="Initial region construction",
      difficulty=1
    )
    self.already_used = False
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    for side in ["top","bottom","left","right"]:
      for i in range(n):
        theclue = puzzle.get_clue(side,i)
        if theclue>0:
          thecoords = puzzle.get_side_coords(side,i)
          thecoords = [thecoords[k] for k in range(puzzle.get_min(side,i))]
          puzzle.add_region(thecoords)
    return True

# Small clues
class SmallClues(OneTimeTechnique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Small clues",
      difficulty=1
    )
    self.already_used = False
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(n):
        theclue = puzzle.get_clue(side,i)
        thecoords = puzzle.get_side_coords(side,i)
        n_changes = len(self.last_changes)
        if theclue in [1,2]:
          if not puzzle.is_solved(*thecoords[0]):
            puzzle.solve_digit(*thecoords[0],theclue)
            self.post_solved(*thecoords[0],theclue)
            flag = True
        elif theclue in range(3,n+1):
          for d in range(theclue+1,n+1):
            if puzzle.is_candidate(*thecoords[0],d):
              puzzle.unset_candidate(*thecoords[0],d)
              self.post_unset_candidate(*thecoords[0],d)
              flag = True
          if puzzle.is_candidate(*thecoords[1],theclue):
            puzzle.unset_candidate(*thecoords[1],theclue)
            self.post_unset_candidate(*thecoords[1],theclue)
            flag = True
        if self.visible_since(n_changes):
          mark_spire_clue(self,puzzle,side,i)
    return flag
  
class LastCellInSum(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Last Cell in Sum: set cell to total minus the sum of the other cells",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      thespire = puzzle.spires[(side,i)]
      theclue = thespire.get_clue()
      thecoords = puzzle.side_coords(side,i)
      if thespire.is_known_height():
        n_cells = thespire.get_min()
        n_solved = sum([
          puzzle.is_solved(*thecoords[k])
          for k in range(n_cells)
        ])
        if n_solved == n_cells - 1:
          sum_so_far = sum([
            puzzle.solution[thecoords[k]]
            for k in range(n_cells)
          ])
          # (issue #120: the clue; the other digits of the spire are clear
          # without marks of their own)
          mark_spire_clue(self,puzzle,side,i)
          for k in range(n_cells):
            if not puzzle.is_solved(*thecoords[k]):
              puzzle.solve_digit(*thecoords[k],theclue-sum_so_far)
              self.post_solved(*thecoords[k],theclue-sum_so_far)
              flag = True
    return flag


# corner clues (3 4 or 5)
class SmallCluesInCorners(OneTimeTechnique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Small clues in the corners",
      difficulty=5
    )
    
  def mark_corner_clues(self,puzzle,d,pairs):
    # issue #120: the two clues d of the corner that solved it
    for pair in pairs:
      if all(puzzle.get_clue(side,i)==d for side,i in pair):
        for side,i in pair:
          self.mark_clue(side,i)

  def check_tech(self,puzzle):
    if puzzle.puzzle_size != 9:
      return False
    
    flag = False
    for d in [3,4,5]:
      if ((puzzle.bottom[0]==d) and (puzzle.left[7]==d)) | ((puzzle.bottom[1]==d) and (puzzle.left[8]==d)):
        if not puzzle.is_solved(8,0):
          puzzle.solve_digit(8,0,d)
          self.post_solved(8,0,d)
          self.mark_corner_clues(puzzle,d,[[("bottom",0),("left",7)],[("bottom",1),("left",8)]])
          flag=True
      if (puzzle.top[0]==d and puzzle.left[1]==d) | (puzzle.top[1]==d and puzzle.left[0]==d):
        if not puzzle.is_solved(0,0):
          puzzle.solve_digit(0,0,d)
          self.post_solved(0,0,d)
          self.mark_corner_clues(puzzle,d,[[("top",0),("left",1)],[("top",1),("left",0)]])
          flag=True
      if (puzzle.bottom[8]==d and puzzle.right[7]==d) | (puzzle.bottom[7]==d and puzzle.right[8]==d):
        if not puzzle.is_solved(8,8):
          puzzle.solve_digit(8,8,d)
          self.post_solved(8,8,d)
          self.mark_corner_clues(puzzle,d,[[("bottom",8),("right",7)],[("bottom",7),("right",8)]])
          flag=True
      if (puzzle.top[8]==d and puzzle.right[1]==d) | (puzzle.top[7]==d and puzzle.right[0]==d):
        if not puzzle.is_solved(0,8):
          puzzle.solve_digit(0,8,d)
          self.post_solved(0,8,d)
          self.mark_corner_clues(puzzle,d,[[("top",8),("right",1)],[("top",7),("right",0)]])
          flag=True
    return flag
  

class SumMatchesClue(Technique):
  # (issue #91) reads the solved digits, the regions and the connections only
  watches = ("n_candidate_changes","n_region_changes")

  def __init__(self):
    super().__init__(
      message="Sum equals clue => spire height determined",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    # Performance: the solved digits are read once as lists (reading single
    # entries of a numpy array is slow); this technique doesn't solve digits
    solution = puzzle.solution.tolist()
    for side,i in puzzle.spires.keys():
      theclue = puzzle.get_clue(side,i)
      thecoords = puzzle.get_side_coords(side,i)
      digsum = 0
      for j in range(1,puzzle.puzzle_size):
        spire_reg = puzzle.region_grid[thecoords[0]]
        subcoords = thecoords[:j]
        r,c = thecoords[j-1]
        if solution[r][c] == 0:
          # (the first j cells aren't all solved, nor are more of them)
          break
        digsum += solution[r][c]
        if (digsum == theclue):
          n_changes = len(self.last_changes)
          for cell in subcoords:
            if puzzle.region_grid[cell]==0:
              puzzle.add_to_region(spire_reg,cell)
              self.post_add_to_region(spire_reg,cell)
              flag = True
            elif puzzle.region_grid[cell]!=spire_reg:
              self.post_combine_regions(spire_reg,puzzle.region_grid[cell])
              puzzle.combine_regions([spire_reg,puzzle.region_grid[cell]])
          
          if puzzle.possible_connection(*thecoords[j-1], *thecoords[j]):
            if puzzle.region_grid[thecoords[j]] == 0:
              puzzle.disconnect_from_reg(thecoords[j],puzzle.region_grid[thecoords[j-1]])
              self.post_disconnect_from_reg(thecoords[j],puzzle.region_grid[thecoords[j-1]])
            else:
              puzzle.disconnect_regions(
                puzzle.region_grid[thecoords[j-1]],
                puzzle.region_grid[thecoords[j]]
              )
              self.post_disconnect_regions(
                puzzle.region_grid[thecoords[j-1]],
                puzzle.region_grid[thecoords[j]]                      
              )
            if puzzle.get_min(side,i)!=j:
              puzzle.set_min(side,i,j)
              self.post_set_min(side,i,j)
            if puzzle.get_max(side,i)!=j:
              puzzle.set_max(side,i,j)
              self.post_set_max(side,i,j)
            flag = True
          # issue #120: the clue that the digits add up to (the digits
          # themselves stay unmarked, issue #131: orange digits are only
          # the reference of SolvedInRegion)
          if self.visible_since(n_changes):
            mark_spire_clue(self,puzzle,side,i)
            
    return flag
  
  
  
  
def draw_spire_end(tech,puzzle,side,i):
  # if the height of the spire is known, the border after its last cell
  # (also used by techniques that find the height, issue #120, so that the
  # border shows in the same step). Returns whether it drew one.
  if not puzzle.is_known_length(side,i):
    return False
  L = puzzle.get_max(side,i)
  thecoords = puzzle.get_side_coords(side,i)
  if L >= puzzle.puzzle_size or not puzzle.possible_connection(*thecoords[L-1], *thecoords[L]):
    return False
  if puzzle.region_grid[thecoords[L]] == 0:
    puzzle.disconnect_from_reg(thecoords[L],puzzle.region_grid[thecoords[L-1]])
    tech.post_disconnect_from_reg(thecoords[L],puzzle.region_grid[thecoords[L-1]])
  else:
    puzzle.disconnect_regions(
      puzzle.region_grid[thecoords[L-1]],
      puzzle.region_grid[thecoords[L]]
    )
    tech.post_disconnect_regions(
      puzzle.region_grid[thecoords[L-1]],
      puzzle.region_grid[thecoords[L]]
    )
  return True


class HeightKnown(Technique):
  def __init__(self):
    super().__init__(
      message="Min spire height = max spire height => draw border",
      difficulty=1
    )
    
  # (issue #94) reads the heights and the borders only
  watches = ("n_spire_changes","n_region_changes")

  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      if draw_spire_end(self,puzzle,side,i):
        flag = True
    return flag
  
class HeightKnown2(Technique):
  def __init__(self):
    super().__init__(
      message="Border drawn => Spire height known",
      difficulty=1
    )  
    
  # (issue #94) reads the heights and the borders only
  watches = ("n_spire_changes","n_region_changes")

  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
          
      if puzzle.get_min(side,i)!=puzzle.get_max(side,i):
        thecoords = puzzle.get_side_coords(side,i)
        n_in_reg = num_leading_dups([puzzle.region_grid[thecoords[k]] for k in range(puzzle.puzzle_size)])
        
        if puzzle.is_disconnected(*thecoords[n_in_reg-1],*thecoords[n_in_reg]):
          
          if puzzle.get_min(side,i)!=n_in_reg:
            puzzle.set_min(side,i,n_in_reg)
            self.post_set_min(side,i,n_in_reg)
              
          if puzzle.get_max(side,i)!=n_in_reg:
            puzzle.set_max(side,i,n_in_reg)
            self.post_set_max(side,i,n_in_reg)
                
          flag = True
          
    return flag

class ImpossibleHeight2(Technique):
  def __init__(self):
    super().__init__(
      message="Impossible Height: Cell in same region is at max height+1 => max height is impossible",
      difficulty=3
    )  
    
  def check_tech(self,puzzle):
    for side,i in puzzle.spires.keys():
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      if not thespire.is_known_height():
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        cur_max = thespire.get_max()
        if puzzle.region_grid[thecoords[cur_max]] == theregion:
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          return True
          
    return False
  
class ImpossibleHeight(Technique):
  def __init__(self):
    super().__init__(
      message="Impossible Height: Max height would connect to a disconnected cell/region",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      if not thespire.is_known_height():
        cur_max = thespire.get_max()
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        reg_at_max_height = puzzle.region_grid[thecoords[cur_max-1]]
        
        if reg_at_max_height in puzzle.get_disconnected_regions(theregion):
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          flag = True
          
    return flag

class MinHeightInRegion(Technique):
  # The cells of a spire up to its minimum height are in the region of its
  # first cell. StartingSpires puts them there for the heights known at the
  # start; this does it when a minimum height grows later (issue #105: Region
  # Enters Sandwich makes the 20 on the right of R3 at least 4 long, so R3C6
  # joins its region).
  watches = ("n_region_changes","n_spire_changes")

  def __init__(self):
    super().__init__(
      message="Minimum spire height => the cells up to it are in the spire's region",
      difficulty=1
    )

  def check_tech(self,puzzle):
    for side,i in puzzle.spires.keys():
      thecoords = puzzle.get_side_coords(side,i)
      flag = False
      for cell in thecoords[1:puzzle.get_min(side,i)]:
        spire_reg = puzzle.region_grid[thecoords[0]]
        if puzzle.region_grid[cell] == 0:
          puzzle.add_to_region(spire_reg,cell)
          self.post_add_to_region(spire_reg,cell)
          flag = True
        elif puzzle.region_grid[cell] != spire_reg:
          self.post_combine_regions(spire_reg,puzzle.region_grid[cell])
          puzzle.combine_regions([spire_reg,puzzle.region_grid[cell]])
          flag = True
      if flag:
        return True
    return False


class ConnectionExtendsHeight(Technique):
  def __init__(self):
    super().__init__(
      message="Connected cells => sets minimum spire height",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    for side,i in puzzle.spires.keys():
      thecoords = puzzle.get_side_coords(side,i)
      cur_min = puzzle.get_min(side,i)
      # a spire that already reaches the opposite edge (e.g. a 45 clue) can't grow any further
      if cur_min >= len(thecoords):
        continue
      if puzzle.is_connected(*thecoords[cur_min-1],*thecoords[cur_min]):
        puzzle.set_min(side,i,cur_min+1)
        self.post_set_min(side,i,cur_min+1)
        return True
          
    return False
  
  
class KillerCombosAdjustHeight(Technique):
  def __init__(self):
    super().__init__(
      message="All valid killer combos are above min height or below max height => update min/max height",
      difficulty=1
    )
    
  # (issue #94) reads the killer combos of each height, which update_spire()
  # first narrows down to the current candidates and heights
  watches = ("n_candidate_changes","n_spire_changes")

  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
        puzzle.update_spire(side,i)
        n_changes = len(self.last_changes)
        
        thespire = puzzle.spires[(side,i)]
        cur_lengths = thespire.get_cur_lengths()
        cur_min = thespire.min_len
        cur_max = thespire.max_len
        new_min = thespire.max_len
        new_max = thespire.min_len
        to_remove = set()
        for L in cur_lengths:
          if thespire.get_n_combos_per_len(L)==0:
            to_remove.add(L)
          else:
            new_min = min(new_min,L)
            new_max = max(new_max,L)
          
        for L in to_remove:  
          thespire.remove_length(L)
        
        if not thespire.killer_combos:
          raise PuzzleContradiction(
            "no killer combo fits spire " + str((side,i))
            + " (clue " + str(thespire.get_clue()) + ")"
          )
            
        if new_min > thespire.min_len:
          puzzle.set_min(side,i,new_min)
          self.post_set_min(side,i,new_min)
          
          thecoords = puzzle.get_side_coords(side,i)
          theregion = puzzle.region_grid[thecoords[0]]
          for k in range(cur_min,new_min):
            if puzzle.region_grid[thecoords[k]] != theregion:
              self.post_combine_regions(theregion,puzzle.region_grid[thecoords[k]])
              puzzle.combine_regions([theregion,puzzle.region_grid[thecoords[k]]])
          flag = True
          
        if new_max < thespire.max_len:
          puzzle.set_max(side,i,new_max)
          self.post_set_max(side,i,new_max)
          flag = True

        # issue #120: only a spire whose new height changed the regions
        if self.visible_since(n_changes):
          mark_spire_clue(self,puzzle,side,i)
            
    return flag    



class SmotheredFives(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Smothered Fives: Two-cell 5 clue can't be trapped by two-cell 3 or 4 clue.",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    for side,i in puzzle.spires.keys():
        if puzzle.get_clue(side,i)==5:
          if puzzle.get_min(side,i)==2:
            thecoords = puzzle.get_side_coords(side,i)[0:2]
            neighbours = puzzle.get_avail_neighs(*thecoords[0])
            neighbours = neighbours.union(puzzle.get_avail_neighs(*thecoords[1]))
            if i>0:
              next_clue = puzzle.get_clue(side,i-1)
              next_coords = puzzle.get_side_coords(side,i-1)
              if not puzzle.is_solved(*next_coords[0]):
                if next_clue in [3,4]:
                  if set(next_coords[0:2])==neighbours:
                    puzzle.solve_digit(*next_coords[0], next_clue)
                    self.post_solved(*next_coords[0], next_clue)
                    self.mark_clue(side,i)
                    self.mark_clue(side,i-1)
                    return True
            if i<puzzle.puzzle_size-1:
              next_clue = puzzle.get_clue(side,i+1)
              next_coords = puzzle.get_side_coords(side,i+1)
              if not puzzle.is_solved(*next_coords[0]):
                if next_clue in [3,4]:
                  if set(next_coords[0:2])==neighbours:
                    puzzle.solve_digit(*next_coords[0], next_clue)
                    self.post_solved(*next_coords[0], next_clue)
                    self.mark_clue(side,i)
                    self.mark_clue(side,i+1)
                    return True
    return False





def digits_fit_distinct(cell_cands):
  # can every cell get a digit of its own from its candidates? (a bipartite
  # matching of cells to digits, grown one cell at a time)
  cell_of_digit = {}

  def assign(k, seen):
    for d in cell_cands[k]:
      if d in seen:
        continue
      seen.add(d)
      if d not in cell_of_digit or assign(cell_of_digit[d], seen):
        cell_of_digit[d] = k
        return True
    return False

  return all(assign(k, set()) for k in range(len(cell_cands)))


def spire_region_cells(puzzle, spire_cells):
  # the cells that are in one region with the spire if these are its cells:
  # the spire's cells and every region they touch
  cells = set()
  for cell in spire_cells:
    reg_id = puzzle.region_grid[cell]
    if reg_id:
      cells |= set(puzzle.get_region_coords(reg_id))
    else:
      cells.add(cell)
  return cells


def spire_region_sets(puzzle, grid, side, i):
  # the cells of the region of each cell up to the maximum height of the spire
  # (what spire_region_cells() reads of the regions), as the state for
  # CrustPuzzle.found_nothing. grid: puzzle.region_grid as a list
  regions = puzzle.regions
  return tuple(
    regions[grid[r][c]-1] if grid[r][c] else None
    for r,c in puzzle.side_coords(side,i)[:puzzle.get_max(side,i)]
  )


def is_valid_combo(combo, cell_cands):
  # True if the cells can take distinct digits of combo, each cell one of its
  # candidates (cell_cands: one set of digits per cell)
  # Performance: called about a million times while solving the examples,
  # mostly with the same few combos and candidates, so the digits are turned
  # into bitmasks and the answer for them is kept (see _combo_fits).
  if not cell_cands:
    return True
  available = 0
  for d in combo:
    available |= 1 << d
  masks = []
  for cands in cell_cands:
    mask = 0
    for d in cands:
      mask |= 1 << d
    mask &= available
    if not mask:
      return False
    masks.append(mask)
  # (the cells with the fewest digits first: the search finds dead ends sooner)
  masks.sort(key=int.bit_count)
  return _combo_fits(available,tuple(masks))


def digit_mask(digits):
  # the digits as a bitmask (bit d for digit d), as is_valid_combo uses them
  mask = 0
  for d in digits:
    mask |= 1 << d
  return mask


def masks_fit_combo(available,cell_masks):
  # is_valid_combo() with the combo (available) and the cells' candidates
  # (cell_masks) as bitmasks already
  if not cell_masks:
    return True
  masks = []
  for mask in cell_masks:
    mask &= available
    if not mask:
      return False
    masks.append(mask)
  masks.sort(key=int.bit_count)
  return _combo_fits(available,tuple(masks))


@functools.lru_cache(maxsize=1 << 16)
def _combo_fits(available,masks):
  # is_valid_combo with bitmasks: can each cell (masks[k]: its digits) take a
  # distinct digit of available?
  n = len(masks)
  def search(k,available):
    if k == n:
      return True
    options = masks[k] & available
    while options:
      low = options & -options
      if search(k+1,available ^ low):
        return True
      options ^= low
    return False
  return search(0,available)


def digits_out_of_sum_range(cell_cands,target_sum):
  # cell_cands: the candidates of cells that hold different digits and add up
  # to target_sum. Returns the (k,d) where digit d in cell k is too small or too
  # large: even with the largest (smallest) digits the other cells could hold
  # the sum stays below (above) target_sum. E.g. 19 in 3 cells has no 1, as
  # 1+8+9 = 18.
  n_others = len(cell_cands) - 1
  res = []
  for k,cands in enumerate(cell_cands):
    others = sorted(set().union(*(cell_cands[:k] + cell_cands[k+1:])))
    for d in sorted(cands):
      digits = [digit for digit in others if digit != d]
      smallest = d + sum(digits[:n_others])
      largest = d + sum(digits[len(digits)-n_others:])
      if target_sum < smallest or target_sum > largest:
        res.append((k,d))
  return res


def remove_killer_locked_digits(tech,puzzle,side,i):
  # A digit that is in every killer combo of the spire is in the spire (within
  # its maximum height), so it isn't in the rest of the row/column or of the
  # spire's region. Returns whether a candidate was removed.
  locked_digs = puzzle.spires[(side,i)].get_locked_digits()
  if not locked_digs:
    return False
  flag = False
  thecoords = puzzle.get_side_coords(side,i)
  max_hgt = puzzle.get_max(side,i)
  in_spire = set(thecoords[:max_hgt])
  theregion = puzzle.region_grid[thecoords[0]]
  other_cells = list(thecoords[max_hgt:]) + sorted(puzzle.get_region_coords(theregion) - in_spire)
  for d in locked_digs:
    removed = False
    for cell in other_cells:
      if puzzle.is_candidate(*cell,d):
        puzzle.unset_candidate(*cell,d)
        tech.post_unset_candidate(*cell,d)
        removed = True
    if removed:
      # issue #120: the locked digit's candidates in the spire (green dots)
      tech.mark_candidates(puzzle,thecoords[:max_hgt],d)
      flag = True
  return flag


class KillerCombosInSpire(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # Issue #120: the digits locked in the killer combos (in all of them) are
  # removed from the rest of the row/column and region here as well. A human
  # finds them as a result of the reduced list of combos, so this isn't a
  # technique of its own (it was Killer Locked Digits).
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combos in Spire: remove the combos that don't fit, then the digits that fit no combo, and the digits in all combos from the rest of the row/column/region",
      difficulty=difficulty
    )
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16

    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerCombosInSpire(): difficulty is 3, 5 or 7")
    
  # (issue #94) reads the candidates, the solution, the heights and killer
  # combos, and the region of the spire (for the digits solved in it)
  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  def check_tech(self,puzzle):
    flag = False
    # (only candidates and combos change in here, not the regions)
    grid = puzzle.region_grid.tolist()
    for side,i in puzzle.spires.keys():
      thespire = puzzle.spires[(side,i)]
      # Performance: skipped until the spire, its line, or a region it is in changes
      key = ("KillerCombosInSpire",self.difficulty,side,i)
      region_sets = spire_region_sets(puzzle,grid,side,i)
      if puzzle.found_nothing(key,(thespire.n_changes,region_sets)):
        continue

      # a solved spire has nothing left to remove (a wrong sum is a
      # contradiction that KillerCombosAdjustHeight finds)
      if puzzle.is_spire_solved(side,i):
        continue
      
      puzzle.update_spire(side,i)
      n_changes = len(self.last_changes)
      
      if thespire.get_n_combos() <= self.max_n_combos:
          
        # step 1: remove killer combos if they include digits solved elsewhere in the region
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        solved_digits = set(puzzle.get_solved_in_region(theregion)) - set(puzzle.get_solved_in_spire(side,i))
        
        for L in thespire.get_cur_lengths():
          keep_combos = []
          rm_combos = []
          for combo in thespire.killer_combos[L]:
            if not (combo & solved_digits):
              keep_combos.append(combo)
            else:
              rm_combos.append(combo)
          if rm_combos:
            thespire.set_combos(L,keep_combos)
            self.post_rm_killer_combos(side,i,rm_combos)
            flag = True
        
          
        all_digits = digit_mask(range(1,puzzle.puzzle_size+1))
        # step 2: remove invalid killer combos based on candidates in cells.
        # The spire is one region with the other cells of the regions its
        # cells are in, so these cells need digits outside the combo (issue
        # #95). E.g. Spicy Dessert: the 8 on the left of R5 is 3+5, 1+2+5 or
        # 1+3+4, and R5C1-2 are in one region with R4C1. R4C1 and R5C1 are
        # 1 and 5, so 1+2+5 would leave nothing for R4C1.
        for L in thespire.get_cur_lengths():
          keep_combos = []
          rm_combos = []
          # Performance: the candidates and combos as bitmasks
          thecands = [digit_mask(puzzle._candidate_list(*cell)) for cell in thecoords[:L]]
          other_cells = spire_region_cells(puzzle,thecoords[:L]) - set(thecoords[:L])
          other_cands = [digit_mask(puzzle._candidate_list(*cell)) for cell in other_cells]
          for combo in thespire.killer_combos[L]:
            combo_mask = digit_mask(combo)
            if masks_fit_combo(combo_mask,thecands) and masks_fit_combo(all_digits & ~combo_mask,other_cands):
              keep_combos.append(combo)
            else:
              rm_combos.append(combo)
          if rm_combos:
            thespire.set_combos(L,keep_combos)
            self.post_rm_killer_combos(side,i,rm_combos)
            flag = True
              
        # step 3: remove invalid candidates
        combo_masks = [(L,[digit_mask(combo) for combo in thespire.killer_combos[L]]) for L in thespire.get_cur_lengths()]
        for k in range(puzzle.get_min(side,i)):
          # (read again for each cell: the cells before it can have lost digits)
          cell_masks = [digit_mask(puzzle._candidate_list(*cell)) for cell in thecoords]
          others = [(cell_masks[:k] + cell_masks[k+1:L],masks) for L,masks in combo_masks]
          for d in puzzle.get_candidate_digits(*thecoords[k]):
            bit = 1 << d
            digit_is_possible = any(
              mask & bit and masks_fit_combo(mask ^ bit,remaining_cands)
              for remaining_cands,masks in others
              for mask in masks
            )
                  
            if not digit_is_possible:
              puzzle.unset_candidate(*thecoords[k],d)
              self.post_unset_candidate(*thecoords[k],d)
              flag = True

        # step 4: digits in all combos are in the spire, remove them from the
        # rest of the row/column and region
        if remove_killer_locked_digits(self,puzzle,side,i):
          flag = True

      elif self.difficulty==3 and thespire.is_known_height():
        # Issue #155: too many combos to go through them, but digits that are
        # too small or too large for the sum are found without the combos.
        # E.g. Mm5z: the 19 on the left of R8 is 3 long. That has 5 combos,
        # but 1 is in none of them, since 1+8+9 is only 18.
        thecoords = puzzle.get_side_coords(side,i)[:thespire.get_min()]
        thecands = [set(puzzle.get_candidate_digits(*cell)) for cell in thecoords]
        for k,d in digits_out_of_sum_range(thecands,thespire.get_clue()):
          self.unset(puzzle,thecoords[k],d)
          flag = True

      if len(self.last_changes) == n_changes:
        cells = set(puzzle.side_coords(side,i)).union(*(cells for cells in region_sets if cells))
        puzzle.remember_nothing_found(key,(thespire.n_changes,region_sets),cell_picker(cells,puzzle.puzzle_size))

      # issue #120: circle the clue of every spire this step changed
      if self.visible_since(n_changes):
        mark_spire_clue(self,puzzle,side,i)
                      
    return flag






class KillerLockedDigitsByHeight(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Locked in Killer Combos by height: a digit fits no height of the spire, neither in the spire nor beyond it",
      difficulty=5
    )

  def check_tech(self,puzzle):
    # For a cell in the line of a spire whose height isn't known yet (between
    # its minimum and maximum height), try every height the spire can still
    # have: if the cell is in the spire, a digit must be in one of the killer
    # combos of that height; if it is beyond the spire, a digit that is in all
    # combos of that height is already used in the line. A digit that fits no
    # height can't be in the cell (issue #43).
    # E.g. Crust of Void III: the 20 at the top of C8 is 3 long with R1C8-R3C8
    # = 5+6+9 or 5+7+8, or 4 long with R3C8 + R4C8 = 1+4 or 2+3. R4C8 can't be
    # 5: with height 4 it is in the spire, which has no 5, with height 3 the 5
    # is in R1C8-R3C8.
    flag = False
    for side,i in puzzle.spires.keys():
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      lengths = list(thespire.get_cur_lengths())
      if len(lengths) < 2:
        continue
      thecoords = puzzle.get_side_coords(side,i)
      in_spire = {L: set().union(*thespire.killer_combos[L]) for L in lengths}
      in_all = {L: set.intersection(*[set(combo) for combo in thespire.killer_combos[L]]) if thespire.killer_combos[L] else set(range(1,puzzle.puzzle_size+1)) for L in lengths}
      for k in range(min(lengths),max(lengths)):
        cell = thecoords[k]
        for d in puzzle.get_candidate_digits(*cell):
          fits = any(
            (d in in_spire[L]) if k < L else (d not in in_all[L])
            for L in lengths
          )
          if not fits:
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True
      if flag:
        mark_spire_clue(self,puzzle,side,i)
        return True
    return False


class KillerForcing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self,difficulty):
    super().__init__(
      message="Killer Forcing: Killer combo causes contradiction in the rest of the row or column, or in one that crosses its region.",
      difficulty=difficulty
    )  

    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
    
    elif self.difficulty==5:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerForcing(): difficulty is 3, 5, 7 or 8")
    
  def check_tech(self,puzzle):
    flag = False
    n = puzzle.puzzle_size
    # (the puzzle only changes right before returning)
    grid = puzzle.region_grid.tolist()
    
    for side,i in puzzle.spires.keys():
      
      thespire = puzzle.spires[(side,i)]
      thecoords = puzzle.side_coords(side,i)
      
      if 1 < thespire.get_n_combos() <= self.max_n_combos:

        # Performance: a spire is skipped until what the checks read changes:
        # its combos and its line, and for the crossing lines also the regions
        # it is in and the rows and columns of their cells
        line_key = ("KillerForcing",side,i)
        line_checked = puzzle.found_nothing(line_key,thespire.n_changes)
        crossing_key = ("KillerForcing crossing",side,i)
        crossing_state = None
        crossing_checked = True
        if self.difficulty >= 5:
          crossing_state = (thespire.n_changes,spire_region_sets(puzzle,grid,side,i))
          crossing_checked = puzzle.found_nothing(crossing_key,crossing_state)
        if line_checked and crossing_checked:
          continue
        
        for combo in thespire.get_all_combos():
          
          # remove combo digits from each cell
          height = len(combo)
          free_cells = [
            cell
            for cell in thecoords[height:]
            if not puzzle.is_solved(*cell)
          ]
          
          if free_cells and not line_checked:
            # if num candidates in k cells < k => contradiction
            # Performance: that is the case exactly when the cells can't all
            # take different digits (Hall's theorem), which masks_fit_combo
            # finds with bitmasks instead of trying every set of k cells
            combo_mask = digit_mask(combo)
            masks = [digit_mask(puzzle.get_candidate_digits(*cell)) & ~combo_mask for cell in free_cells]
            available = 0
            for mask in masks:
              available |= mask
            if not masks_fit_combo(available,masks):
              self.remove_combo(puzzle,side,i,combo)
              return True

          if not crossing_checked and self.breaks_crossing_line(puzzle,thecoords[:height],combo):
            self.remove_combo(puzzle,side,i,combo)
            return True

        if not line_checked:
          puzzle.remember_nothing_found(line_key,thespire.n_changes,LINE_PICKER[(side,i)])
        if not crossing_checked:
          cells = set(thecoords).union(*(cells for cells in crossing_state[1] if cells))
          rows,cols = {r for r,_ in cells},{c for _,c in cells}
          puzzle.remember_nothing_found(crossing_key,crossing_state,cell_picker(
            [(r,c) for r in range(n) for c in range(n) if r in rows or c in cols],n
          ))
        
    return False  

  def remove_combo(self,puzzle,side,i,combo):
    thespire = puzzle.spires[(side,i)]
    height = len(combo)
    thespire.set_combos(height,[
      item
      for item in thespire.killer_combos[height]
      if item != combo
    ])
    self.post_rm_killer_combos(side,i,[combo])
    mark_spire_clue(self,puzzle,side,i)

  def breaks_crossing_line(self,puzzle,spire_cells,combo):
    # Issue #154 (h4nv): the other cells of the spire's region can't have the
    # combo's digits either. Can a row or column with such cells then still
    # give all its cells different digits?
    # E.g. CoV IV: the 17 at the bottom of C4 is R7C4-R9C4. With 3+6+8 there,
    # R8C5 and R9C5 (same region) could only be 2 or 4, like R7C5: three
    # cells of C5 for two digits. So the 17 isn't 3+6+8.
    n = puzzle.puzzle_size
    combo_mask = digit_mask(combo)
    other_cells = {
      cell
      for cell in spire_region_cells(puzzle,spire_cells) - set(spire_cells)
      if not puzzle.is_solved(*cell)
    }
    lines = {("row",row) for row,_ in other_cells} | {("column",col) for _,col in other_cells}
    for kind,k in sorted(lines):
      line = [(k,j) if kind=="row" else (j,k) for j in range(n)]
      masks = []
      for cell in line:
        if puzzle.is_solved(*cell):
          continue
        mask = digit_mask(puzzle.get_candidate_digits(*cell))
        masks.append(mask & ~combo_mask if cell in other_cells else mask)
      if not masks_fit_combo(digit_mask(range(1,n+1)),masks):
        return True
    return False



# class KillerCombosInLine(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Killer Combos: Remove candidates based on killer combos in entire row or column",
#       difficulty=5
#     )  
#     
#   def check_tech(self,puzzle):
#     flag = False
#     sides = [["left","right"],["top","bottom"]]
#     for side in sides:
#       for i in range(9):
#         if puzzle.get_clue(side[0],i)>0 or puzzle.get_clue(side[1],i)>0:
#           killercombos = killer_combos_in_line(puzzle,side[0],i)
#           thecoords = puzzle.get_side_coords(side[0],i)
#           for k in range(9):
#             cur_candidates = set(np.where(puzzle.candidates[thecoords[k]])[0] + 1)
#             for d in cur_candidates-killercombos[k]:
#               puzzle.unset_candidate(*thecoords[k],d)
#               self.post_unset_candidate(*thecoords[k],d)
#               flag = True
#         
#     return flag 




class MinimumCellsOutOfSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Minimum Number of Out-of-Spire Cells: spire sums < house total => minimum number of out-of-spire cells => restricts height",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    for side in ["top","bottom","left","right"]:
      head_regions = puzzle.get_side_head_regions(side)
      
      for reg_id in head_regions:
        spire_sum = 0
        spire_cells = set()
        for i in range(n):
          theclue = puzzle.get_clue(side,i)
          if theclue>0:
            thecoords = puzzle.side_coords(side,i)
            if puzzle.region_grid[thecoords[0]] == reg_id:
              spire_sum += theclue
              for cell in thecoords:
                if puzzle.region_grid[cell]==reg_id:
                  spire_cells.add(cell)
                else:
                  break
        remainder = puzzle.house_sum - spire_sum
        n_allowed = n - len(spire_cells) - puzzle.min_cells(remainder)
        
        for i in range(n):
          theclue = puzzle.get_clue(side,i)
          if theclue>0:
            thecoords = puzzle.side_coords(side,i)
            if puzzle.region_grid[thecoords[0]] == reg_id:
              cur_max = puzzle.get_max(side,i)
              cur_min = puzzle.get_min(side,i)
              if (cur_max - cur_min)  > n_allowed:
                self.post_set_max(side,i,cur_min+n_allowed)
                puzzle.set_max(side,i,cur_min+n_allowed)
                # issue #120: the clues of the region on this side, whose sum it used
                for k in range(n):
                  if puzzle.get_clue(side,k)>0 and puzzle.region_grid[puzzle.side_coords(side,k)[0]] == reg_id:
                    self.mark_clue(side,k)
                return True
        
    return False 


class KillerComboCombos(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo Combos: Inferences from interaction between two spires in the same region",
      difficulty=difficulty
    )  
    
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerComboCombos(): difficulty is 3, 5, 7, or 9")
    
  def check_tech(self,puzzle):
    
    flag = False
    
    for side in ["top","bottom","left","right"]:
      for reg_id in puzzle.get_side_head_regions(side):
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        
        if len(region_spires)>1:
          for j in range(len(region_spires)):
            for k in range(len(region_spires)):
              if k > j:
                spire1 = puzzle.spires[region_spires[j]]
                spire2 = puzzle.spires[region_spires[k]]
                if spire1.get_n_combos() * spire2.get_n_combos() <= self.max_n_combos:
                  killers1 = spire1.get_all_combos()
                  killers2 = spire2.get_all_combos()
                  n_changes = len(self.last_changes)
                  combined_combos,uncombined_combos_1,uncombined_combos_2 = combos_side_by_side(
                    tuple(map(frozenset,killers1)),tuple(map(frozenset,killers2))
                  )
                  
                  # see if we can remove some combos
                  if len(uncombined_combos_1) < spire1.get_n_combos():
                    for L in spire1.killer_combos.keys():
                      keep_combos = []
                      rm_combos = []
                      for item in spire1.killer_combos[L]:
                        if item in uncombined_combos_1:
                          keep_combos.append(item)
                        else:
                          rm_combos.append(item)
                      if rm_combos:
                        spire1.set_combos(L,keep_combos)
                        self.post_rm_killer_combos(*region_spires[j],rm_combos)
                    flag = True
                    
                  if len(uncombined_combos_2) < spire2.get_n_combos():
                    for L in spire2.killer_combos.keys():
                      keep_combos = []
                      rm_combos = []
                      for item in spire2.killer_combos[L]:
                        if item in uncombined_combos_2:
                          keep_combos.append(item)
                        else:
                          rm_combos.append(item)
                      if rm_combos:
                        spire2.set_combos(L,keep_combos)
                        self.post_rm_killer_combos(*region_spires[k],rm_combos)
                    flag = True
                        
                  # issue #120: the clues of both spires (also for the disconnections below)
                  self.mark_pair_if_changed(puzzle,n_changes,region_spires[j],region_spires[k])

                  # no compatible pair of combos means the puzzle state is a contradiction
                  # (e.g. inside trial & error); there is nothing more to deduce here
                  if not combined_combos:
                    continue

                  # Issue #154 (h4nv): digits in every pair of combos that fits are
                  # in one of the two spires, so not in the other cells of the region.
                  # E.g. CoV IV: the 17 at the bottom of C4 is 179, 359 or 368 and the
                  # 10 at the bottom of C6 is 19 or 28. Together they always have both
                  # the 8 and the 9, so R8C7 and R9C7 can't be 8 or 9.
                  locked_digits = frozenset.intersection(*combined_combos)
                  spire_cells = set()
                  for key in (region_spires[j],region_spires[k]):
                    spire_cells |= set(puzzle.get_side_coords(*key)[:puzzle.get_max(*key)])
                  for cell in sorted(set(puzzle.get_region_coords(reg_id)) - spire_cells):
                    if not puzzle.is_solved(*cell):
                      for d in sorted(locked_digits):
                        if self.unset(puzzle,cell,d):
                          flag = True

                  # see if minimum cells added by combos would cause region to reach 9 cells
                  cur_min = spire1.get_min() + spire2.get_min()
                  new_min = min([
                    len(x)
                    for x in combined_combos
                  ])
                  cells_added = new_min - cur_min
                  if len(puzzle.get_region_coords(reg_id)) + cells_added >=puzzle.puzzle_size:
                    for other_reg_id in puzzle.get_regions():
                      if other_reg_id != reg_id:
                        if not other_reg_id in puzzle.get_disconnected_regions(reg_id):
                          if not set(spire1.cells) & puzzle.get_region_coords(other_reg_id):
                            if not set(spire2.cells) & puzzle.get_region_coords(other_reg_id):
                              puzzle.disconnect_regions(reg_id,other_reg_id)
                              self.post_disconnect_regions(reg_id,other_reg_id)
                              flag = True
                  self.mark_pair_if_changed(puzzle,n_changes,region_spires[j],region_spires[k])
                  
    return flag  

  def mark_pair_if_changed(self,puzzle,n_changes,key1,key2):
    if self.visible_since(n_changes):
      mark_spire_clue(self,puzzle,*key1)
      mark_spire_clue(self,puzzle,*key2)



class KillerCombosCrossing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message=KILLER_COMBOS_CROSSING_MESSAGE,
      difficulty=5
    )

  def check_tech(self,puzzle):
    # A row spire and a column spire headed in the same region: all their
    # cells are in the region, so a digit in both spires is in the cell where
    # they cross (if both reach it), and nowhere else. A pair of combos fits
    # only if it shares exactly one digit (a candidate of the crossing cell)
    # when both spires reach that cell, and no digit when they don't. Combos
    # (of any height) without a fitting combo of the other spire go (issue #43).
    # E.g. Crust of Void III: 20 at the bottom of C8 (569 or 578 when 3 long,
    # 1469, 1478, 2369 or 2378 when 4 long) and 20 on the right of R9 (crossing
    # at R9C8, a 6-9). R9 being 4 long (1469, 1478, 2369, 2378) would share
    # both 6 and 9 (or 7 and 8) or none of them with any combo of C8.
    for reg_id in puzzle.get_regions():
      row_spires = []
      col_spires = []
      for side in ["left","right"]:
        row_spires += puzzle.get_region_spire_ids(reg_id,side)
      for side in ["top","bottom"]:
        col_spires += puzzle.get_region_spire_ids(reg_id,side)
      for key1 in row_spires:
        for key2 in col_spires:
          for key in [key1,key2]:
            puzzle.update_spire(*key)
          spire1 = puzzle.spires[key1]
          spire2 = puzzle.spires[key2]
          coords1 = puzzle.get_side_coords(*key1)
          coords2 = puzzle.get_side_coords(*key2)
          cross = (key1[1],key2[1])
          k1 = coords1.index(cross)
          k2 = coords2.index(cross)
          cross_cands = set(puzzle.get_candidate_digits(*cross))
          fits1 = set()
          fits2 = set()
          # (L1, combo1, L2, combo2) of every pair that fits
          fitting_pairs = []
          for L1 in spire1.get_cur_lengths():
            for combo1 in spire1.killer_combos[L1]:
              for L2 in spire2.get_cur_lengths():
                for combo2 in spire2.killer_combos[L2]:
                  shared = set(combo1) & set(combo2)
                  if k1 < L1 and k2 < L2:
                    ok = len(shared) == 1 and shared <= cross_cands
                  else:
                    ok = not shared
                  if ok:
                    fits1.add((L1,frozenset(combo1)))
                    fits2.add((L2,frozenset(combo2)))
                    fitting_pairs.append((L1,frozenset(combo1),L2,frozenset(combo2)))
          flag = False
          for key,spire,fits in [(key1,spire1,fits1),(key2,spire2,fits2)]:
            for L in list(spire.get_cur_lengths()):
              keep_combos = [combo for combo in spire.killer_combos[L] if (L,frozenset(combo)) in fits]
              rm_combos = [combo for combo in spire.killer_combos[L] if (L,frozenset(combo)) not in fits]
              if rm_combos:
                spire.set_combos(L,keep_combos)
                self.post_rm_killer_combos(*key,rm_combos)
                flag = True
          if flag:
            self.message = KILLER_COMBOS_CROSSING_MESSAGE
            mark_spire_clue(self,puzzle,*key1)
            mark_spire_clue(self,puzzle,*key2)
            return True
          if self.remove_by_fitting_pairs(puzzle,reg_id,coords1,coords2,fitting_pairs):
            self.message = KILLER_COMBOS_CROSSING_DIGITS_MESSAGE
            mark_spire_clue(self,puzzle,*key1)
            mark_spire_clue(self,puzzle,*key2)
            return True
    return False

  def remove_by_fitting_pairs(self,puzzle,reg_id,coords1,coords2,fitting_pairs):
    # Issue #129 (h4nv): each pair of combos that fits says which digits the
    # two spires have and in which cells. A cell of the region can only be d
    # if some pair allows it: the cell is in a spire whose combo has d, or in
    # neither spire while neither combo has d (all cells of both spires are in
    # the region, so a digit of a combo is nowhere else in it).
    # E.g. 22 on the right of R7 (R7C7-9) and 14 at the bottom of C7
    # (R7C7-R9C7) in the bottom right box: R7C7 = 5 (R7: 589, C7: 356),
    # 6 (679, 356) or 7 (679, 347). The 6 is always in one of the spires, so
    # R8C8, R8C9, R9C8 and R9C9 can't be 6.
    if not fitting_pairs:
      return False
    flag = False
    for cell in sorted(puzzle.get_region_coords(reg_id)):
      if puzzle.is_solved(*cell):
        continue
      for d in puzzle.get_candidate_digits(*cell):
        allowed = False
        for L1,combo1,L2,combo2 in fitting_pairs:
          in1 = cell in coords1[:L1]
          in2 = cell in coords2[:L2]
          if (in1 and d in combo1) or (in2 and d in combo2) or (not in1 and not in2 and d not in combo1 and d not in combo2):
            allowed = True
            break
        if not allowed:
          puzzle.unset_candidate(*cell,d)
          self.post_unset_candidate(*cell,d)
          flag = True
    return flag


KILLER_COMBOS_CROSSING_MESSAGE = "Killer Combos Crossing: a row spire and a column spire of the same region share exactly the digit of their crossing cell"
KILLER_COMBOS_CROSSING_DIGITS_MESSAGE = "Killer Combos Crossing: the pairs of combos of a row spire and a column spire of the same region that fit leave a digit only in the spires (or only outside them)"


class KillerComboCombos2(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo Combos: Inferences from interaction between two spires in the same row/column",
      difficulty=difficulty
    )  
    
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerComboCombos2(): difficulty is 3, 5, 7, or 9")
    
  def check_tech(self,puzzle):
    
    flag = False
    
    for side in ["top","left"]:
      oppside = opposite_side(side)
      for i in range(puzzle.puzzle_size):
        if puzzle.get_clue(side,i)>0 and puzzle.get_clue(oppside,i)>0:
          spire1 = puzzle.spires[(side,i)]
          spire2 = puzzle.spires[(oppside,i)]
          killers1 = spire1.get_all_combos()
          killers2 = spire2.get_all_combos()
          if len(killers1) * len(killers2) <= self.max_n_combos:
            n_changes = len(self.last_changes)
            combined_combos = set()
            uncombined_combos_1 = set()
            uncombined_combos_2 = set()
            for combo1 in killers1:
              for combo2 in killers2:
                if combos_fit_in_line(combo1, combo2, puzzle_size=puzzle.puzzle_size):
                  combined_combos.add(frozenset(combo1.union(combo2)))
                  uncombined_combos_1.add(frozenset(combo1))
                  uncombined_combos_2.add(frozenset(combo2))
                        
            if len(uncombined_combos_1) < spire1.get_n_combos():
              for L in spire1.killer_combos.keys():
                keep_combos = []
                rm_combos = []
                for item in spire1.killer_combos[L]:
                  if item in uncombined_combos_1:
                    keep_combos.append(item)
                  else:
                    rm_combos.append(item)
                if rm_combos:
                  spire1.set_combos(L,keep_combos)
                  self.post_rm_killer_combos(side,i,rm_combos)
              flag = True
                    
            if len(uncombined_combos_2) < spire2.get_n_combos():
              for L in spire2.killer_combos.keys():
                keep_combos = []
                rm_combos = []
                for item in spire2.killer_combos[L]:
                  if item in uncombined_combos_2:
                    keep_combos.append(item)
                  else:
                    rm_combos.append(item)
                if rm_combos:
                  spire2.set_combos(L,keep_combos)
                  self.post_rm_killer_combos(oppside,i,rm_combos)
              flag = True

            # issue #120: the clues of both spires
            if self.visible_since(n_changes):
              self.mark_clue(side,i)
              self.mark_clue(oppside,i)
                  
    return flag



class LastCellOutOfSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Region has n-1 in-spire cells adding up to x<(house total) => nth cell must be (house total) - x",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    for side in ["top","bottom","left","right"]:
      head_regions = puzzle.get_side_head_regions(side)
      
      for reg_id in head_regions:
        if len(puzzle.get_region_coords(reg_id))==(n-1):
          spire_sum = 0
          spire_cells = set()
          spire_ids = set()
          for i in range(n):
            theclue = puzzle.get_clue(side,i)
            if theclue>0:
              thecoords = puzzle.get_side_coords(side,i)
              if puzzle.region_grid[thecoords[0]] == reg_id:
                spire_ids.add((side,i))
                spire_sum += theclue
                for cell in thecoords:
                  if puzzle.region_grid[cell]==reg_id:
                    spire_cells.add(cell)
                  else:
                    break
          if len(spire_cells)==(n-1) and spire_sum<puzzle.house_sum:
            d = puzzle.house_sum - spire_sum
            flag = False
            for cell in puzzle.get_region_coords(reg_id):
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True
            for sid in spire_ids:
              if not puzzle.spires[sid].is_known_height():
                puzzle.set_max(*sid,puzzle.get_min(*sid))
                self.post_set_max(*sid,puzzle.get_min(*sid))
                flag = True
                
            if flag:
              # issue #120: the clues of the region on this side, whose sum it used
              for sid in spire_ids:
                self.mark_clue(*sid)
              return True
              
    return False 


# a line end without a clue acts as a spire of height 0 with clue 0
def spire_max(spire):
  return spire.get_max() if spire is not None else 0

def spire_clue(spire):
  return spire.clue if spire is not None else 0

def spire_lengths(spire):
  # the heights that still have killer combos
  if spire is None:
    return [0]
  return [L for L in spire.get_cur_lengths() if spire.killer_combos[L]]


def killer_combos2(cage_size, target_sum, allowed_digits):
  return [
      set(comb)
      for comb in itertools.combinations(allowed_digits, cage_size)
      if sum(comb) == target_sum
  ]    

@functools.lru_cache(maxsize=1 << 14)
def sandwich_pairs(line_masks,lengths1,lengths2,remain_sum):
  # The sandwiches of a line (line_masks: the candidates of its cells as
  # bitmasks) between two spires of these possible heights:
  #   ((L1, L2, the killer combos of the sandwich), ...) for each pair of heights
  #   the heights of both spires that are in a pair whose sandwich can hold a
  #   combo (or whose spires would overlap)
  # Performance: the trial & error copies ask for the same lines again and again
  n = len(line_masks)
  pairs = []
  possible1,possible2 = set(),set()
  for L1 in lengths1:
    for L2 in lengths2:
      cell_masks = line_masks[L1:n-L2]
      allowed = functools.reduce(int.__or__,cell_masks,0)
      all_combos = tuple(
        frozenset(combo)
        for combo in killer_combos2(len(cell_masks),remain_sum,[d for d in range(1,n+1) if allowed >> d & 1])
      )
      pairs.append((L1,L2,all_combos))
      if L1 + L2 > n or any(masks_fit_combo(digit_mask(combo),cell_masks) for combo in all_combos):
        possible1.add(L1)
        possible2.add(L2)
  return tuple(pairs),frozenset(possible1),frozenset(possible2)


@functools.lru_cache(maxsize=1 << 14)
def combos_side_by_side(killers1,killers2):
  # The pairs of combos without a common digit: (the digits of each pair,
  # the combos of the first and of the second spire that are in one of them)
  # Performance: kept like sandwich_pairs()
  pairs = [(combo1,combo2) for combo1 in killers1 for combo2 in killers2 if combo1.isdisjoint(combo2)]
  return (
    frozenset(combo1 | combo2 for combo1,combo2 in pairs),
    frozenset(combo1 for combo1,_ in pairs),
    frozenset(combo2 for _,combo2 in pairs),
  )


class KillerCombosInBetweenSpires(Technique):
  # (issue #91) reads the candidates and the spires only
  watches = ("n_candidate_changes","n_spire_changes")

  def __init__(self,difficulty):
    super().__init__(
      message="Sandwich Sum: the cells of a row/column outside its spires sum to 45 minus its clues",
      difficulty=difficulty
    )
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerCombosInBetweenSpires(): difficulty is 3, 5, 7, or 9")
    
  def check_tech(self,puzzle):
    # Two spires at opposite ends of a row/column: the cells in between them
    # (the "sandwich") hold the digits that are in neither spire, so they sum
    # to 45 minus both clues. The heights of the spires don't need to be known:
    # each possible pair of heights gives a sandwich of its own size, and a cell
    # beyond the maximum height of both spires is in the sandwich either way.
    # Such a cell can only be a digit that fits a killer combo of some sandwich.
    # With a clue on only one end, the rest of the line beyond that spire sums
    # to 45 minus that clue (issue #54): the missing spire has height 0.
    # The same sandwiches also limit the heights (issue #120, this used to be
    # the technique Sandwich Length): a pair of heights whose sandwich has no
    # killer combo its cells can hold is impossible, and a height that is in
    # no possible pair is removed (as a new min/max height). E.g. CoV III, R8
    # with 20 on the left (at most R8C1-3) and 20 on the right: the sandwich
    # sums to 45 - 20 - 20 = 5, so it has at most 2 cells (3 cells are at
    # least 1+2+3 = 6), and the right spire is at least 9 - 3 - 2 = 4 long.
    # Pairs of heights whose spires would overlap (the whole line is one
    # region) have no sandwich, they are never removed.
    flag = False
    
    n = puzzle.puzzle_size
    
    for side in ["top","left"]:
      opp_side = opposite_side(side)
      for i in range(n):
        this_spire = puzzle.spires.get((side,i))
        that_spire = puzzle.spires.get((opp_side,i))
        if this_spire is None and that_spire is None:
          continue
        # Performance: a line is skipped until one of its cells or spires changes
        key = ("KillerCombosInBetweenSpires",self.difficulty,side,i)
        spire_changes = lambda: tuple(spire.n_changes if spire is not None else None for spire in (this_spire,that_spire))
        if puzzle.found_nothing(key,spire_changes()):
          continue
        line = puzzle.side_coords(side,i)
        
        # cells in between the spires whatever their heights
        sure_cells = line[spire_max(this_spire):n-spire_max(that_spire)]
        
        remain_sum = puzzle.house_sum - spire_clue(this_spire) - spire_clue(that_spire)
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in line}
        
        cand_masks = {cell: digit_mask(digits) for cell,digits in cands.items()}

        # the sandwich and its killer combos for each possible pair of heights
        # (as the spires can't reach each other, every sandwich contains sure_cells)
        sandwiches = []
        # (L1, L2, the sandwich's cells, its killer combos) of every pair of heights
        pairs = []
        n_combos = 0
        found,possible1,possible2 = sandwich_pairs(
          tuple(cand_masks[cell] for cell in line),
          tuple(spire_lengths(this_spire)),tuple(spire_lengths(that_spire)),remain_sum
        )
        for L1,L2,all_combos in found:
          in_between_cells = line[L1:n-L2]
          n_combos += len(all_combos)
          sandwiches.append((in_between_cells,all_combos))
          pairs.append((L1,L2,in_between_cells,all_combos))
            
        n_changes = len(self.last_changes)

        # the heights: only those of a pair whose sandwich can hold a combo.
        # That a sandwich is too short or too long for its sum is seen without
        # going through its combos, so this doesn't depend on their number
        # (it was difficulty 3 for any number of combos as Sandwich Length)
        # (no possible pair at all: a contradiction, left to the other techniques)
        if possible1:
          for spire_side,spire,possible in ((side,this_spire,possible1),(opp_side,that_spire,possible2)):
            if spire is None:
              continue
            if min(possible) > spire.get_min():
              puzzle.set_min(spire_side,i,min(possible))
              self.post_set_min(spire_side,i,min(possible))
              flag = True
            if max(possible) < spire.get_max():
              puzzle.set_max(spire_side,i,max(possible))
              self.post_set_max(spire_side,i,max(possible))
              flag = True
            # a height that is known now: its border, in the same step
            if draw_spire_end(self,puzzle,spire_side,i):
              flag = True

        # Issue #139: the digits below are read from the pairs of heights
        # that are still possible, so that heights limited above count in
        # the same step. E.g. CoV I, R6 with 18 on the left (R6C1-3 or
        # R6C1-4) and 23 on the right (R6C5-9): the sandwich sums to
        # 45 - 18 - 23 = 4, height 4 leaves no room for it, and with
        # height 3 the sandwich is R6C4 alone, so R6C4 is 4.
        if possible1:
          kept = [
            k for k,(L1,L2,_,_) in enumerate(pairs)
            if L1 in possible1 and L2 in possible2
          ]
          sandwiches = [sandwiches[k] for k in kept]
          n_combos = sum(len(all_combos) for _,all_combos in sandwiches)
          sure_cells = line[max(possible1):n-max(possible2)]

        # the digits of the cells in every sandwich: only up to max_n_combos
        if n_combos <= self.max_n_combos:
          # Performance: the candidates of each sandwich's cells as bitmasks,
          # made once instead of once per cell, digit and combo (see digit_fits)
          sandwich_masks = [
            ({cell: cand_masks[cell] for cell in in_between_cells},all_combos)
            for in_between_cells,all_combos in sandwiches
          ]
          for cell in sure_cells:
            # the digits of the cell that fit some combo of some sandwich
            fitting = set()
            for masks,all_combos in sandwich_masks:
              other_masks = [mask for other,mask in masks.items() if other != cell]
              for combo in all_combos:
                for d in combo & cands[cell]:
                  if d not in fitting and masks_fit_combo(digit_mask(combo) & ~(1 << d),other_masks):
                    fitting.add(d)
            for d in sorted(cands[cell] - fitting):
              puzzle.unset_candidate(*cell,d)
              self.post_unset_candidate(*cell,d)
              flag = True

        if len(self.last_changes) == n_changes:
          puzzle.remember_nothing_found(key,spire_changes(),LINE_PICKER[(side,i)])

        # issue #120: the clues of the line, and the sandwich as a cage when
        # the heights are known (only one sandwich)
        if self.visible_since(n_changes):
          mark_spire_clue(self,puzzle,side,i)
          mark_spire_clue(self,puzzle,opp_side,i)
          if len(sandwiches) == 1:
            self.mark_cage(sandwiches[0][0])
                      
    return flag
  
  @staticmethod
  def digit_fits(d,cell,in_between_cells,all_combos,cands):
    # can cell be d, with the other cells of the sandwich taking the rest of one of its combos?
    combos = [combo for combo in all_combos if d in combo]
    if not combos:
      return False
    other_masks = [digit_mask(cands[other]) for other in in_between_cells if other != cell]
    return any(masks_fit_combo(digit_mask(combo) & ~(1 << d),other_masks) for combo in combos)



def line_cages(puzzle,line_cells):
  # The sums known inside a row/column from complete regions (issue #101):
  # region sum cages (see region_sum_cages) whose cells all lie in the line
  # and all count the same, as (cells, sum). Weight -1 (e.g. blind spots):
  # the cells sum to -target. Weight +1 (crossing cells): they sum to target.
  line_set = set(line_cells)
  cages = []
  for reg_id in puzzle.get_completed_regions():
    coords = set(puzzle.get_region_coords(reg_id))
    if coords.isdisjoint(line_set):
      continue
    for _,weights,target in region_sum_cages(puzzle,coords):
      if not set(weights) <= line_set:
        continue
      ws = set(weights.values())
      if ws == {-1}:
        cages.append((frozenset(weights),-target))
      elif ws == {1}:
        cages.append((frozenset(weights),target))
  # the same cells can come from several cages (with the same sum)
  return sorted(set(cages),key=lambda cage: (sorted(cage[0]),cage[1]))


def disjoint_cage_sets(cages):
  # every non-empty set of cages that don't share a cell
  sets = []
  def search(k,used,picked):
    if k == len(cages):
      if picked:
        sets.append(list(picked))
      return
    search(k+1,used,picked)
    cells,_ = cages[k]
    if used.isdisjoint(cells):
      search(k+1,used | cells,picked + [cages[k]])
  search(0,frozenset(),[])
  return sets


def virtual_line_cages(line,L1,L2,remain_sum,cages):
  # The virtual cages of a row/column whose spires have heights L1 and L2:
  # its sandwich (summing to remain_sum) minus every set of known sums
  # (cages, see line_cages) inside it, as (cells, sum). Without the
  # sandwich itself, which is a cage of KillerCombosInBetweenSpires.
  n = len(line)
  in_between = set(line[L1:n-L2])
  result = []
  for cage_set in disjoint_cage_sets([cage for cage in cages if cage[0] <= in_between]):
    covered = set().union(*(cells for cells,_ in cage_set))
    rest_cells = [cell for cell in line if cell in in_between and cell not in covered]
    if rest_cells:
      result.append((rest_cells,remain_sum - sum(total for _,total in cage_set)))
  return result


class VirtualSums(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self,difficulty):
    super().__init__(
      message="Virtual Sum: the cells of a row/column outside its spires and outside the known sums of complete regions sum to the rest of 45",
      difficulty=difficulty
    )
    # the same thresholds as KillerCombosInBetweenSpires
    if self.difficulty==5:
      self.max_n_combos = 8
    elif self.difficulty==7:
      self.max_n_combos = 16
    elif self.difficulty==9:
      self.max_n_combos = math.inf
    else:
      raise ValueError("VirtualSums(): difficulty is 5, 7, or 9")

  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  def check_tech(self,puzzle):
    # Issue #101: the sandwich of a row/column (see KillerCombosInBetweenSpires)
    # can contain cells whose sum is already known from a complete region,
    # e.g. its blind spots. Taking those out too, the rest of the sandwich
    # sums to 45 minus the clues minus the known sums: a "virtual" cage.
    # E.g. column 7 with 10 at the top (R1-2C7) and 15 at the bottom (R7-9C7),
    # and a complete region with 20 and 20 on the right whose blind spots are
    # R5-6C7 = 45-20-20 = 5: R3-4C7 sum to 45-10-15-5 = 15.
    # As in the sandwich, every possible pair of spire heights is looked at.
    # A digit is removed from a cell if, for every pair of heights, the cell
    # is in a virtual cage the digit doesn't fit (in a spire or a known sum,
    # the cell isn't restricted by that pair).
    flag = False
    n = puzzle.puzzle_size

    for side in ["top","left"]:
      opp_side = opposite_side(side)
      for i in range(n):
        this_spire = puzzle.spires.get((side,i))
        that_spire = puzzle.spires.get((opp_side,i))
        line = puzzle.get_side_coords(side,i)
        cages = line_cages(puzzle,line)
        if not cages:
          continue
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in line}
        remain_sum = puzzle.house_sum - spire_clue(this_spire) - spire_clue(that_spire)

        # for each pair of heights: the virtual cages and their killer combos
        by_heights = []
        n_combos = 0
        for L1 in spire_lengths(this_spire):
          for L2 in spire_lengths(that_spire):
            if L1 + L2 > n:
              continue
            virtual_cages = []
            for rest_cells,rest_sum in virtual_line_cages(line,L1,L2,remain_sum,cages):
              allowed_digits = set().union(*(cands[cell] for cell in rest_cells))
              all_combos = killer_combos2(len(rest_cells),rest_sum,allowed_digits)
              n_combos += len(all_combos)
              virtual_cages.append((rest_cells,all_combos))
            by_heights.append(virtual_cages)
        if not any(by_heights) or n_combos > self.max_n_combos:
          continue

        n_changes = len(self.last_changes)
        for cell in line:
          for d in sorted(cands[cell]):
            if all(
              any(
                cell in rest_cells and not KillerCombosInBetweenSpires.digit_fits(d,cell,rest_cells,all_combos,cands)
                for rest_cells,all_combos in virtual_cages
              )
              for virtual_cages in by_heights
            ):
              puzzle.unset_candidate(*cell,d)
              self.post_unset_candidate(*cell,d)
              flag = True

        # issue #120: the clues of the line, and the virtual cages when the
        # heights are known (only one pair of heights)
        if self.visible_since(n_changes):
          mark_spire_clue(self,puzzle,side,i)
          mark_spire_clue(self,puzzle,opp_side,i)
          if len(by_heights) == 1:
            for rest_cells,_ in by_heights[0]:
              self.mark_cage(rest_cells)

    return flag



class SandwichCrossing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Sandwich Crossing: a sandwich (or virtual) sum and a spire crossing it in the same region share exactly the digit of their crossing cell",
      difficulty=5
    )

  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  def check_tech(self,puzzle):
    # Issue #101: when the heights of both spires of a row/column are known,
    # its sandwich (see KillerCombosInBetweenSpires) and its virtual cages
    # (see VirtualSums) are cages with known cells. If all cells of such a
    # cage are in one region, it works like a spire for KillerCombosCrossing:
    # a spire from a side across it, headed in the same region, shares a digit
    # with it only in their crossing cell (if the spire reaches it).
    # E.g. column 7 with 10 at the top (R1-2C7) and 15 at the bottom
    # (R7-9C7): R3-6C7 sum to 45-10-15 = 20, all in the region of the 20 on
    # the right of R4 (R4C6-9). The two 20s share exactly the digit of R4C7.
    # Combos of the spire without a fitting combo of the cage are removed, and
    # digits of the cage that are in no fitting combo.
    n = puzzle.puzzle_size
    for side in ["top","left"]:
      opp_side = opposite_side(side)
      cross_sides = ["left","right"] if side == "top" else ["top","bottom"]
      for i in range(n):
        this_spire = puzzle.spires.get((side,i))
        that_spire = puzzle.spires.get((opp_side,i))
        L1s = spire_lengths(this_spire)
        L2s = spire_lengths(that_spire)
        if len(L1s) != 1 or len(L2s) != 1 or L1s[0] + L2s[0] >= n:
          continue
        L1,L2 = L1s[0],L2s[0]
        line = puzzle.get_side_coords(side,i)
        remain_sum = puzzle.house_sum - spire_clue(this_spire) - spire_clue(that_spire)
        line_cage_list = [(line[L1:n-L2],remain_sum)]
        line_cage_list += virtual_line_cages(line,L1,L2,remain_sum,line_cages(puzzle,line))
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in line}

        for cage_cells,cage_sum in line_cage_list:
          reg_id = puzzle.region_grid[cage_cells[0]]
          if any(puzzle.region_grid[cell] != reg_id for cell in cage_cells):
            continue
          allowed_digits = set().union(*(cands[cell] for cell in cage_cells))
          cage_combos = [frozenset(c) for c in killer_combos2(len(cage_cells),cage_sum,allowed_digits)]
          cage_combos = [c for c in cage_combos if is_valid_combo(c,[cands[cell] for cell in cage_cells])]
          for cross_side in cross_sides:
            for key in puzzle.get_region_spire_ids(reg_id,cross_side):
              puzzle.update_spire(*key)
              spire = puzzle.spires[key]
              spire_coords = puzzle.get_side_coords(*key)
              cross = (key[1],i) if side == "top" else (i,key[1])
              k = spire_coords.index(cross)
              cross_cands = cands[cross]
              fits_spire = set()
              fits_cage = set()
              for L in spire.get_cur_lengths():
                for combo in spire.killer_combos[L]:
                  for cage_combo in cage_combos:
                    shared = set(combo) & cage_combo
                    if k < L and cross in cage_cells:
                      ok = len(shared) == 1 and shared <= cross_cands
                    else:
                      ok = not shared
                    if ok:
                      fits_spire.add((L,frozenset(combo)))
                      fits_cage.add(cage_combo)
              flag = False
              for L in list(spire.get_cur_lengths()):
                keep_combos = [combo for combo in spire.killer_combos[L] if (L,frozenset(combo)) in fits_spire]
                rm_combos = [combo for combo in spire.killer_combos[L] if (L,frozenset(combo)) not in fits_spire]
                if rm_combos:
                  spire.set_combos(L,keep_combos)
                  self.post_rm_killer_combos(*key,rm_combos)
                  flag = True
              kept_cage_combos = [set(c) for c in cage_combos if c in fits_cage]
              for cell in cage_cells:
                for d in sorted(cands[cell]):
                  if not KillerCombosInBetweenSpires.digit_fits(d,cell,cage_cells,kept_cage_combos,cands):
                    puzzle.unset_candidate(*cell,d)
                    self.post_unset_candidate(*cell,d)
                    flag = True
              if flag:
                # issue #120: the clues of the line and of the crossing spire, and the cage
                mark_spire_clue(self,puzzle,side,i)
                mark_spire_clue(self,puzzle,opp_side,i)
                mark_spire_clue(self,puzzle,*key)
                self.mark_cage(cage_cells)
                return True
    return False



class RegionEntersSandwich(Technique):
  def __init__(self):
    super().__init__(
      message="Region Enters Sandwich: a region that can't grow to full size without a cell of a row/column takes a cell of its sandwich or joins one of its spires",
      difficulty=5
    )

  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  def check_tech(self,puzzle):
    # Issue #105 (h4nv, hanson): a region with no cell in a row/column that
    # can't reach its full size without one (no growth path avoids the line)
    # takes a cell of the line. That cell is in the sandwich (see
    # KillerCombosInBetweenSpires), or the region is the region of a spire.
    # In the sandwich, the cell is a digit of the sandwich's combo that the
    # region's other cells leave free. A combo of a sandwich (for a pair of
    # spire heights) that allows neither is impossible. Then
    # - the heights of the spires and the digits of the sandwich come from
    #   the combos that are left, and
    # - if the region can't join a spire and the cell it takes can only be
    #   one digit, its other cells can't be that digit.
    # E.g. R1-2C3 can't grow to 9 cells in R1-2, and R3 has 24 on the left
    # (R3C1-3 or R3C1-4) and 20 on the right: the sandwich is a single 1 in
    # R3C4 or R3C5, and R1-2C3 takes it, so R1-2C3 aren't 1. Or the region
    # already holds 1 and 2 and the sandwich is 3 or 1+2: it can only take
    # a 3, so the sandwich is the single cell 3.
    n = puzzle.puzzle_size
    queries = puzzle.path_queries()
    regions = [
      reg_id for reg_id in puzzle.get_regions()
      if 0 < len(puzzle.get_region_coords(reg_id)) < n
    ]

    for side in ["top","left"]:
      opp_side = opposite_side(side)
      for i in range(n):
        this_spire = puzzle.spires.get((side,i))
        that_spire = puzzle.spires.get((opp_side,i))
        if this_spire is None and that_spire is None:
          continue
        line = puzzle.get_side_coords(side,i)
        line_mask = cells_to_mask(line)
        # (found once a region enters the line, which is rare)
        sandwiches = None

        other_regions = [reg_id for reg_id in regions if not queries.region_mask[reg_id] & line_mask]
        for reg_id in queries.regions_not_avoiding(other_regions,line_mask):
          if not queries.paths(reg_id,1):
            continue
          coords = puzzle.get_region_coords(reg_id)

          if sandwiches is None:
            remain_sum = puzzle.house_sum - spire_clue(this_spire) - spire_clue(that_spire)
            cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in line}

            # Performance: the candidates also as bitmasks
            cand_masks = {cell: digit_mask(digits) for cell,digits in cands.items()}

            # the sandwich and its killer combos for each possible pair of heights
            sandwiches = []
            for L1 in spire_lengths(this_spire):
              for L2 in spire_lengths(that_spire):
                cells = line[L1:n-L2] if L1 + L2 <= n else []
                allowed_digits = set().union(*(cands[cell] for cell in cells))
                combos = [
                  combo for combo in killer_combos2(len(cells),remain_sum,allowed_digits)
                  if masks_fit_combo(digit_mask(combo),[cand_masks[cell] for cell in cells])
                ]
                sandwiches.append((L1,L2,cells,combos))

          # the digits a new cell of the region can be: the region's cells
          # still get digits of their own without it (also the cells of its
          # spires up to their minimum heights, which are in the region too)
          reg_cells = set(coords)
          for spire_side in ["top","bottom","left","right"]:
            for key in puzzle.get_region_spire_ids(reg_id,spire_side):
              reg_cells.update(puzzle.get_side_coords(*key)[:puzzle.get_min(*key)])
          reg_cands = [set(puzzle.get_candidate_digits(*cell)) for cell in reg_cells]
          free_digits = {
            d for d in range(1,n+1)
            if digits_fit_distinct([c - {d} for c in reg_cands])
          }
          reachable = [cell for cell in line if queries.has_path(reg_id,CELL_BIT[cell])]
          # whether the region can be the region of a spire: it has the
          # spire's cells, but not the cell after them
          @functools.lru_cache(maxsize=None)
          def joins_spire_of(spire_cells,next_cells):
            return (
              0 < len(spire_cells) < n
              and queries.has_path(reg_id,cells_to_mask(spire_cells),cells_to_mask(next_cells))
            )

          fitting = []        # (L1,L2,cells,combo) that are still possible
          taken_digits = set() # digits of the sandwich cell the region takes
          joins_spire = False
          for L1,L2,cells,combos in sandwiches:
            joins = (
              joins_spire_of(tuple(line[:L1]),tuple(line[L1:L1+1]))
              or joins_spire_of(tuple(line[n-L2:]),tuple(line[n-L2-1:n-L2]))
            )
            # the cells it can take, with the candidates of the others
            taken_cells = [
              (cands[cell] & free_digits,[cand_masks[other] for other in cells if other != cell])
              for cell in reachable if cell in cells
            ]
            for combo in combos:
              fits = joins
              combo_mask = digit_mask(combo)
              for digits,others in taken_cells:
                for d in combo & digits:
                  if fits and d in taken_digits:
                    # (nothing new)
                    continue
                  if masks_fit_combo(combo_mask & ~(1 << d),others):
                    taken_digits.add(d)
                    fits = True
              if fits:
                fitting.append((L1,L2,cells,combo))
                joins_spire = joins_spire or joins

          # (only what the sandwich's combos alone don't tell, see
          # KillerCombosInBetweenSpires)
          plain = [(L1,L2,cells,combo) for L1,L2,cells,combos in sandwiches for combo in combos]
          if not fitting:
            continue
          flag = False

          # heights of the spires
          for spire_side,spire,k in [(side,this_spire,0),(opp_side,that_spire,1)]:
            if spire is None:
              continue
            lengths = [s[k] for s in fitting]
            plain_lengths = [s[k] for s in plain]
            if min(lengths) > max(puzzle.get_min(spire_side,i),min(plain_lengths)):
              puzzle.set_min(spire_side,i,min(lengths))
              self.post_set_min(spire_side,i,min(lengths))
              flag = True
            if max(lengths) < min(puzzle.get_max(spire_side,i),max(plain_lengths)):
              puzzle.set_max(spire_side,i,max(lengths))
              self.post_set_max(spire_side,i,max(lengths))
              flag = True
          if flag:
            self.mark_line_clues(puzzle,side,opp_side,i)
            return True

          # digits of the cells that are in every sandwich left
          sure_cells = [cell for cell in line if all(cell in s[2] for s in fitting)]
          for cell in sure_cells:
            for d in sorted(cands[cell]):
              if not any(
                KillerCombosInBetweenSpires.digit_fits(d,cell,cells,[combo],cands)
                for _,_,cells,combo in plain
                if cell in cells
              ):
                # (the sandwich alone rules it out)
                continue
              if not any(
                KillerCombosInBetweenSpires.digit_fits(d,cell,cells,[combo],cands)
                for _,_,cells,combo in fitting
              ):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True

          # digits in every combo left: the line's digit is in the sandwich,
          # so it isn't in a cell that is in none of the sandwiches left
          # (only digits the sandwich's combos alone don't lock)
          locked = set.intersection(*(set(combo) for _,_,_,combo in fitting))
          if plain:
            locked -= set.intersection(*(set(combo) for _,_,_,combo in plain))
          outside = [cell for cell in line if not any(cell in s[2] for s in fitting)]
          for d in sorted(locked):
            for cell in outside:
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True

          # the digit the region takes from the sandwich
          if not joins_spire and len(taken_digits) == 1:
            d = next(iter(taken_digits))
            for cell in sorted(reg_cells):
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True
          if flag:
            self.mark_line_clues(puzzle,side,opp_side,i)
            return True

    return False

  def mark_line_clues(self,puzzle,side,opp_side,i):
    # issue #120: the clues of the line whose sandwich the region enters
    mark_spire_clue(self,puzzle,side,i)
    mark_spire_clue(self,puzzle,opp_side,i)


class RegionsWithoutFinds:
  # Performance: the sums in a complete region only depend on the clues, its
  # cells and their candidates. A region where a technique found nothing is
  # skipped until one of its candidates changes.
  def __init__(self):
    self.checked = {}

  def key(self,puzzle,coords):
    # (what the region is, its candidates)
    cells = tuple(sorted(coords))
    return (puzzle_clue_key(puzzle),cells), puzzle.candidates[tuple(zip(*cells))].tobytes()

  def has(self,key):
    return self.checked.get(key[0]) == key[1]

  def add(self,key):
    self.checked[key[0]] = key[1]


class BlindSpotSums(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the complete regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self,difficulty):
    super().__init__(
      message="Blind Spot Sum: in a complete region, the cells outside one side's spires sum to 45 minus that side's clues",
      difficulty=difficulty
    )
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("BlindSpotSums(): difficulty is 3, 5, 7, or 9")
    self.without_finds = RegionsWithoutFinds()
    
  def check_tech(self,puzzle):
    # In a complete region the height of every spire starting in it is known:
    # it runs until the line leaves the region. Looking from one side, the
    # region's cells outside that side's spires (its "blind spots", e.g. the
    # cells of a spire without a clue) hold the remaining digits, so they sum
    # to 45 minus that side's clues: a killer cage of their own (issue #37).
    flag = False
    
    for reg_id in puzzle.get_completed_regions():
      coords = set(puzzle.get_region_coords(reg_id))
      region_key = self.without_finds.key(puzzle,coords)
      if self.without_finds.has(region_key):
        continue
      n_changes_before = len(self.last_changes)
      lengths = spire_lengths_in_region(puzzle,coords)
      
      for side in ["top","bottom","left","right"]:
        side_spires = [(i,L) for (spire_side,i),L in lengths.items() if spire_side == side]
        if not side_spires:
          continue
        blind_spots = set(coords)
        for i,L in side_spires:
          blind_spots -= set(puzzle.get_side_coords(side,i)[:L])
        if not blind_spots:
          continue
        blind_spots = sorted(blind_spots)
        target_sum = puzzle.house_sum - sum(puzzle.get_clue(side,i) for i,L in side_spires)
        
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in blind_spots}
        allowed_digits = set().union(*cands.values())
        all_combos = killer_combos2(len(blind_spots),target_sum,allowed_digits)
        if len(all_combos) > self.max_n_combos:
          continue
        
        n_changes = len(self.last_changes)
        for cell in blind_spots:
          other_cands = [cands[other] for other in blind_spots if other != cell]
          for d in sorted(cands[cell]):
            if not any(
              is_valid_combo(combo - {d},other_cands)
              for combo in all_combos
              if d in combo
            ):
              puzzle.unset_candidate(*cell,d)
              self.post_unset_candidate(*cell,d)
              flag = True

        # issue #120: the clues of the side's spires and the blind spots as a cage
        if self.visible_since(n_changes):
          for i,L in side_spires:
            mark_spire_clue(self,puzzle,side,i)
          self.mark_cage(blind_spots)

      if len(self.last_changes) == n_changes_before:
        self.without_finds.add(region_key)
              
    return flag



class SpireOverlapSums(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the complete regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self,difficulty):
    super().__init__(
      message="Spire Overlap Sum: in a complete region, the cells in two of its spires minus the cells in none of them equal the clues minus 45",
      difficulty=difficulty
    )
    if self.difficulty==3:
      self.max_n_combos = 4
    elif self.difficulty==5:
      self.max_n_combos = 8
    elif self.difficulty==7:
      self.max_n_combos = 16
    elif self.difficulty==9:
      self.max_n_combos = math.inf
    else:
      raise ValueError("SpireOverlapSums(): difficulty is 3, 5, 7, or 9")
    self.without_finds = RegionsWithoutFinds()

  def check_tech(self,puzzle):
    # The rule of 45 for spires from different sides (issue #43). Adding up
    # the clues of some spires of a complete region counts every cell once per
    # spire it is in: the cells where a row spire crosses a column spire twice,
    # the cells in none of these spires not at all. As the region's digits sum
    # to 45: (crossing cells) - (cells in none) = clues - 45.
    # E.g. a complete region of R7C4 + R8C1-4 + R9C1-4 with 24 on the left of
    # R8 and 22 at the bottom of C4: R8C4 - (R9C1+R9C2+R9C3) = 46 - 45 = 1,
    # so R8C4 is at least 1+2+3+1 = 7.
    # Spires from one side only never cross: that is BlindSpotSums.
    flag = False

    for reg_id in puzzle.get_completed_regions():
      coords = puzzle.get_region_coords(reg_id)
      region_key = self.without_finds.key(puzzle,coords)
      if self.without_finds.has(region_key):
        continue
      for subset,weights,target_sum in region_sum_cages(puzzle,coords):
        if not any(w > 0 for w in weights.values()):
          # no spires cross: a blind spot sum
          continue
        cells = sorted(weights.keys())
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in cells}
        allowed_digits = set().union(*cands.values())
        groups = {}
        for cell in cells:
          groups[weights[cell]] = groups.get(weights[cell],0) + 1
        n_combos = n_weighted_digit_combos(sorted(groups.items()),target_sum,allowed_digits)
        if n_combos > self.max_n_combos:
          continue
        
        assignments = cage_assignments(cells,weights,cands,target_sum)
        if not assignments:
          raise PuzzleContradiction(
            "region " + str(reg_id) + ": no digits fit the spire overlap sum of " + str(list(subset))
          )
        for k,cell in enumerate(cells):
          fits = {digits[k] for digits in assignments}
          for d in sorted(cands[cell] - fits):
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True
        if flag:
          # issue #120: the clues of the spires whose sums it used
          for side,i in subset:
            mark_spire_clue(self,puzzle,side,i)
          return True
      self.without_finds.add(region_key)

    return flag


class SpireOverlapMinSums(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self):
    super().__init__(
      message="Spire Overlap Minimum: in a region that isn't complete yet, the cells in two of its spires sum to at least the clues minus 45",
      difficulty=5
    )

  def check_tech(self,puzzle):
    # Spire Overlap Sums for a region that isn't complete yet (issue #43).
    # The region's final cells still sum to 45, but the cells in none of the
    # spires aren't known yet, they only add to the crossing cells:
    #   crossing cells = clues - 45 + (cells in none of the spires) >= clues - 45
    # E.g. Crust of Void III: the region with 20 on the right of R1 and R2 and
    # 20 at the top of C8 (each spire at least 3 long) has R1C8 + R2C8 >= 15,
    # so both are 6-9. See region_min_sum_cages for when the crossing cells are known.
    flag = False
    for reg_id in puzzle.get_big_regions():
      if puzzle.is_complete_region(reg_id):
        # exact: Spire Overlap Sums
        continue
      for subset,weights,min_sum,reach in region_min_sum_cages(puzzle,reg_id):
        cells = sorted(weights.keys())
        cands = {cell: puzzle.get_candidate_digits(*cell) for cell in cells}
        assignments = min_sum_assignments(cells,weights,cands,min_sum)
        if not assignments:
          raise PuzzleContradiction(
            "region " + str(reg_id) + ": the cells in two of the spires " + str(list(subset))
            + " can't sum to " + str(min_sum)
          )
        for k,cell in enumerate(cells):
          fits = {digits[k] for digits in assignments}
          for d in sorted(set(cands[cell]) - fits):
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True
        if flag:
          # issue #120: the clues of the spires whose sums it used
          for side,i in subset:
            mark_spire_clue(self,puzzle,side,i)
          return True
    return flag


class SpireOverlapMinSumsInLine(Technique):
  def __init__(self):
    super().__init__(
      message="Spire Overlap Minimum in a line: two regions' minimum spire overlap sums in one row or column force a region to have no cells outside its spires",
      difficulty=7
    )

  def check_tech(self,puzzle):
    # Two cages of Spire Overlap Minimum (of different regions) in one row or
    # column: all their cells need different digits, which can keep a cage
    # from going above its minimum. Then the cells in none of the region's
    # spires sum to 0: the region has no such cells, and can't take any cell
    # its spires can't reach.
    # E.g. Crust of Void III: R1C8 + R2C8 >= 15 and R8C8 + R9C8 >= 15 (other
    # region), all four in C8. They are at most 6+7+8+9 = 30, so both are
    # exactly 15, and both regions consist of their three 20-spires only.
    # The digits that don't fit together are removed as well.
    cages = []
    for reg_id in puzzle.get_big_regions():
      if not puzzle.is_complete_region(reg_id):
        for subset,weights,min_sum,reach in region_min_sum_cages(puzzle,reg_id):
          cages.append((reg_id,subset,weights,min_sum,reach))

    for (reg_a,subset_a,weights_a,min_a,reach_a),(reg_b,subset_b,weights_b,min_b,reach_b) in itertools.permutations(cages,2):
      if reg_a == reg_b:
        continue
      cells = sorted(weights_a.keys()) + sorted(weights_b.keys())
      if len({r for r,c in cells}) > 1 and len({c for r,c in cells}) > 1:
        continue
      # all cells in one line: every digit is different, the cages are checked together
      cands = {cell: puzzle.get_candidate_digits(*cell) for cell in cells}
      weights = {**weights_a,**weights_b}
      n_a = len(weights_a)
      fits = []
      for digits in min_sum_assignments(cells,weights,cands,0):
        sum_a = sum(weights[cell]*d for cell,d in zip(cells[:n_a],digits[:n_a]))
        sum_b = sum(weights[cell]*d for cell,d in zip(cells[n_a:],digits[n_a:]))
        if sum_a >= min_a and sum_b >= min_b:
          fits.append((digits,sum_a))
      if not fits:
        raise PuzzleContradiction(
          "regions " + str(reg_a) + " and " + str(reg_b) + ": the spire overlap sums of "
          + str(list(subset_a)) + " and " + str(list(subset_b)) + " don't fit in one line"
        )

      flag = False
      for k,cell in enumerate(cells):
        possible = {digits[k] for digits,s in fits}
        for d in sorted(set(cands[cell]) - possible):
          puzzle.unset_candidate(*cell,d)
          self.post_unset_candidate(*cell,d)
          flag = True

      if max(s for digits,s in fits) == min_a:
        # the cells in none of the spires of region a sum to 0: there are none
        size = len(puzzle.get_region_coords(reg_a))
        for coord in sorted(get_cells_within_n_steps(puzzle,reg_a,puzzle.puzzle_size-size)):
          if coord not in reach_a:
            puzzle.disconnect_from_reg(coord,reg_a)
            self.post_disconnect_from_reg(coord,reg_a)
            flag = True
        # and the crossing cells sum to exactly min_a: a spire with all of them
        # keeps only the killer combos that allow this. E.g. the 20 at the
        # bottom of C8 with R8C8 + R9C8 = 15: R7C8 (+ R6C8) = 5.
        for side,i in subset_a:
          coords = puzzle.get_side_coords(side,i)
          if not all(cell in coords[:puzzle.get_min(side,i)] for cell in weights_a):
            continue
          puzzle.update_spire(side,i)
          thespire = puzzle.spires[(side,i)]
          for L in list(thespire.get_cur_lengths()):
            spire_cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in coords[:L]}
            keep_combos = []
            rm_combos = []
            for combo in thespire.killer_combos[L]:
              if combo_fits_cage(combo,coords[:L],spire_cands,weights_a,min_a):
                keep_combos.append(combo)
              else:
                rm_combos.append(combo)
            if rm_combos:
              thespire.set_combos(L,keep_combos)
              self.post_rm_killer_combos(side,i,rm_combos)
              flag = True

      if flag:
        # issue #120: the clues of the spires of both cages
        for side,i in list(subset_a) + list(subset_b):
          mark_spire_clue(self,puzzle,side,i)
        return True
    return False



def distinct_digits_fit_under(digit_sets,max_sum):
  # can each set give a different digit, with the digits summing to at most max_sum?
  digit_sets = [sorted(digits) for digits in sorted(digit_sets,key=len)]
  n = len(digit_sets)
  failed = set()
  def search(k,used,budget):
    if k == n:
      return True
    if (k,used,budget) in failed:
      return False
    for d in digit_sets[k]:
      if d > budget:
        break
      if not used & (1 << d):
        if search(k+1,used | (1 << d),budget-d):
          return True
    failed.add((k,used,budget))
    return False
  return max_sum >= 0 and search(0,0,max_sum)


class BlindSpotMax(Technique):
  def __init__(self):
    super().__init__(
      message="Blind Spot Max: the cells of a region outside one side's spires sum to at most (house total) minus that side's clues",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    # The blind spot sums (see BlindSpotSums) for regions that are not
    # complete yet: looking from one side, the spires starting in the region
    # use up their clues of the region's 45. The region's cells that can't be
    # in one of these spires sum to at most the rest, whatever cells the region
    # still gets: a cell that later turns out to be in a spire whose first cell
    # joins the region later is paid for by that spire's clue (issue #39).
    # E.g. a region with 20 and 20 on the right of R8 and R9, and R7C8 outside
    # these spires: R7C8 is at most 45-20-20 = 5.
    flag = False
    n = puzzle.puzzle_size
    
    for reg_id in puzzle.get_regions():
      coords = puzzle.get_region_coords(reg_id)
      if len(coords) >= n:
        continue
      
      for side in ["top","bottom","left","right"]:
        # spires of this side starting in the region
        spire_sum = sum(puzzle.get_clue(*key) for key in puzzle.get_region_spire_ids(reg_id,side))
        if spire_sum == 0:
          continue
        max_sum = puzzle.house_sum - spire_sum
        
        # the region's cells that are beyond the maximum height of these spires
        # (cells in other lines are never in them)
        blind_spots = []
        for i in range(n):
          side_coords = puzzle.side_coords(side,i)
          if puzzle.get_clue(side,i) > 0 and side_coords[0] in coords:
            line_cells = side_coords[puzzle.get_max(side,i):]
          else:
            line_cells = side_coords
          blind_spots.extend(cell for cell in line_cells if cell in coords)
        if not blind_spots:
          continue
        
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in blind_spots}
        n_changes = len(self.last_changes)
        for cell in blind_spots:
          other_cands = [cands[other] for other in blind_spots if other != cell]
          for d in sorted(cands[cell],reverse=True):
            if distinct_digits_fit_under([digits - {d} for digits in other_cands],max_sum-d):
              # smaller digits fit as well
              break
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True

        # issue #120: the clues of the side's spires in the region and the blind spots as a cage
        if self.visible_since(n_changes):
          for i in range(n):
            if puzzle.get_clue(side,i) > 0 and puzzle.side_coords(side,i)[0] in coords:
              self.mark_clue(side,i)
          self.mark_cage(blind_spots)
              
    return flag



# Performance: with more ways than this to pick the digits of a side's spires,
# nearly anything is still possible
MAX_COMBO_PICKS = 3000

def digits_left_by_spires(puzzle,spire_ids,lengths={}):
  # The spires (of one side, headed in the same region) take the digits of one
  # killer combo each, without a common digit. Returns every set of digits (as
  # a bitmask) that this can leave for the region's other cells, None if there
  # are too many. lengths: the heights known from a complete region
  left_over = {digit_mask(range(1,puzzle.puzzle_size+1))}
  for key in spire_ids:
    puzzle.update_spire(*key)
    spire = puzzle.spires[key]
    combos = [
      digit_mask(combo)
      for L in spire.get_cur_lengths() if L == lengths.get(key,L)
      for combo in spire.killer_combos[L]
    ]
    left_over = {digits & ~combo for digits in left_over for combo in combos if combo & digits == combo}
    if len(left_over) > MAX_COMBO_PICKS:
      return None
  return left_over


class OffSpireCells(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  def __init__(self):
    super().__init__(
      message="Off-Spire Cells: a region can't take cells outside one side's spires that don't fit the digits these spires leave",
      difficulty=5
    )

  def check_tech(self,puzzle):
    # Issue #145: the cells of a region outside one side's spires hold exactly
    # the digits that these spires leave. Another region whose cells (beyond
    # the maximum heights of the spires) can't have digits of that kind,
    # together with the off-spire cells the region already has, is another
    # region.
    # E.g. Mozzarella Crust 05 (5x5): the 8 at the bottom of C2 is 3+5 (R4-5C2),
    # so the other cells of its region (R3C3, R4C3 and one more) are 1, 2 and
    # 4. R2C3 is 3 or 5, so it can't be that one.
    n = puzzle.puzzle_size
    for reg_id in puzzle.get_regions():
      coords = puzzle.get_region_coords(reg_id)
      if len(coords) >= n:
        continue
      others = None
      for side in ["top","bottom","left","right"]:
        spire_ids = puzzle.get_region_spire_ids(reg_id,side)
        if not spire_ids:
          continue
        left_over = digits_left_by_spires(puzzle,spire_ids)
        if left_over is None:
          continue
        # (cells up to the maximum height can be in the spire)
        in_spires = set()
        for key in spire_ids:
          in_spires.update(puzzle.side_coords(*key)[:puzzle.get_max(*key)])
        off_spire = [cell for cell in coords if cell not in in_spires]

        if others is None:
          # the regions that could still join
          disconnected = puzzle.get_disconnected_regions(reg_id)
          others = {int(puzzle.region_grid[cell]) for cell in get_cells_within_n_steps(puzzle,reg_id,n-len(coords))}
          others = sorted(others - {0,reg_id} - set(disconnected))

        flag = False
        for other in others:
          joining = [cell for cell in puzzle.get_region_coords(other) if cell not in in_spires]
          if not joining:
            continue
          cands = [digit_mask(puzzle.get_candidate_digits(*cell)) for cell in off_spire + joining]
          if not any(masks_fit_combo(digits,cands) for digits in left_over):
            puzzle.disconnect_regions(reg_id,other)
            self.post_disconnect_regions(reg_id,other)
            flag = True
        if flag:
          # issue #120: the side's clues and the off-spire cells the region has
          for key in spire_ids:
            mark_spire_clue(self,puzzle,*key)
          if off_spire:
            self.mark_cage(off_spire)
          return True
    return False


@functools.lru_cache(maxsize=1 << 12)
def crossing_pairs(options1,options2,k1,k2,cross_cands):
  # For two crossing spires with these options (height, digits as a bitmask):
  # the pairs of options that fit, as (L1,digits1,L2,digits2), and the options
  # of each spire that are in one of them. The spires cross in cell k1 of the
  # first and cell k2 of the second one, cross_cands are its candidates.
  # Performance: mostly asked again for the same options, since a step only
  # changes a few spires.
  pairs = []
  for L1,digits1 in options1:
    for L2,digits2 in options2:
      shared = digits1 & digits2
      if k1 < L1 and k2 < L2:
        fits = shared.bit_count() == 1 and shared & cross_cands
      else:
        fits = not shared
      if fits:
        pairs.append((L1,digits1,L2,digits2))
  return tuple(pairs),frozenset(pair[:2] for pair in pairs),frozenset(pair[2:] for pair in pairs)


class CalculatedClue(Technique):
  # only candidates, digits, killer combos and the spire's own cells: skipped
  # once all digits are solved
  only_digits = True

  watches = ("n_candidate_changes","n_region_changes","n_spire_changes")

  # Performance: spires that could still be nearly anything are left out
  MAX_OPTIONS = 400

  def __init__(self):
    super().__init__(
      message=CALCULATED_CLUE_MESSAGE,
      difficulty=5
    )

  def check_tech(self,puzzle):
    # Issue #142: what a spire without a clue can be. The digits of its region
    # are those of the region's other spires on the same side (one killer
    # combo each, without a common digit), its own and those of the region's
    # other cells. Every height and set of digits that leaves enough digits for
    # all of them is an option of the spire. In a complete region they often
    # have a single sum (45 minus the side's clues), else a range of sums.
    # E.g. Crust of Cubical: the region of R1-2C4-6, R3C4 and R3C6 has two
    # clues at the top, C5 has none. C5 is 45, 46 or 145, so its clue would be
    # 9 or 10, and the 4 is always in it: R4-7C5 can't be 4.
    n = puzzle.puzzle_size
    for reg_id in puzzle.get_regions():
      coords = puzzle.get_region_coords(reg_id)
      options = {}
      for side in ["top","bottom","left","right"]:
        for i in range(n):
          if puzzle.get_clue(side,i) == 0 and puzzle.side_coords(side,i)[0] in coords:
            found = self.spire_options(puzzle,reg_id,side,i)
            if found is not None:
              options[(side,i)] = found
      for key,found in options.items():
        if self.use_options(puzzle,reg_id,key,found):
          self.mark_step(puzzle,key,found)
          return True
      if options and self.check_crossings(puzzle,reg_id,options):
        return True
    return False

  def spire_options(self,puzzle,reg_id,side,i):
    # every (height, digits as a bitmask) the spire without a clue can have,
    # None if nothing (or too little) is known about it
    n = puzzle.puzzle_size
    spire_ids = puzzle.get_region_spire_ids(reg_id,side)
    if not spire_ids:
      return None
    coords = set(puzzle.get_region_coords(reg_id))
    complete = len(coords) >= n
    lengths = spire_lengths_in_region(puzzle,coords) if complete else {}

    # the digits that the side's clues can leave for the rest of the region,
    # and the region's cells that are in none of these spires
    left_over = digits_left_by_spires(puzzle,spire_ids,lengths)
    if left_over is None:
      return None
    outside = set(coords)
    for key in spire_ids:
      outside -= set(puzzle.side_coords(*key)[:lengths.get(key,puzzle.get_max(*key))])

    line = puzzle.side_coords(side,i)
    digits_of = candidate_tables(puzzle)[1]
    cands = {(r,c): digits_of[n*r + c] for r,c in outside | set(line)}
    disconnected = puzzle.get_disconnected_regions(reg_id)
    options = set()
    for L in range(1,n+1):
      reg = puzzle.region_grid[line[L-1]]
      if reg != reg_id and (complete or reg in disconnected):
        # the spire can't get this far
        break
      if L < n and line[L] in coords:
        # the spire doesn't end here
        continue
      spire_cands = [cands[cell] for cell in line[:L]]
      other_cands = [cands[cell] for cell in outside if cell not in line[:L]]
      for digits in left_over:
        for combo in itertools.combinations([d for d in range(1,n+1) if digits >> d & 1],L):
          mask = digit_mask(combo)
          if (L,mask) in options:
            continue
          if masks_fit_combo(mask,spire_cands) and masks_fit_combo(digits & ~mask,other_cands):
            options.add((L,mask))
      if len(options) > self.MAX_OPTIONS:
        return None
    if not options:
      raise PuzzleContradiction("no digits fit spire " + str((side,i)) + " (without a clue)")
    return options

  def use_options(self,puzzle,reg_id,key,options):
    # what follows from the spire's options, returns whether that changed anything
    n = puzzle.puzzle_size
    line = puzzle.get_side_coords(*key)
    min_len = min(L for L,digits in options)
    max_len = max(L for L,digits in options)
    flag = False

    # the cells up to the minimum height are in the region
    for cell in line[:min_len]:
      reg = puzzle.region_grid[cell]
      if reg == 0:
        puzzle.add_to_region(reg_id,cell)
        self.post_add_to_region(reg_id,cell)
        return True
      if reg != reg_id:
        self.post_combine_regions(reg_id,reg)
        puzzle.combine_regions([reg_id,reg])
        return True

    # the border after the maximum height, once the spire has reached it
    if (
      max_len < n
      and all(puzzle.region_grid[cell] == reg_id for cell in line[:max_len])
      and puzzle.possible_connection(*line[max_len-1],*line[max_len])
    ):
      reg = puzzle.region_grid[line[max_len]]
      if reg == 0:
        puzzle.disconnect_from_reg(line[max_len],reg_id)
        self.post_disconnect_from_reg(line[max_len],reg_id)
      else:
        puzzle.disconnect_regions(reg_id,reg)
        self.post_disconnect_regions(reg_id,reg)
      flag = True

    # the digits of the line: in the spire a digit of the option that leaves
    # digits for its other cells, beyond it a digit that isn't in the option
    cands = [digit_mask(puzzle.get_candidate_digits(*cell)) for cell in line]
    for k,cell in enumerate(line):
      if puzzle.is_solved(*cell):
        continue
      for d in puzzle.get_candidate_digits(*cell):
        bit = 1 << d
        if not any(
          digits & bit and masks_fit_combo(digits & ~bit,cands[:k] + cands[k+1:L]) if k < L else not digits & bit
          for L,digits in options
        ):
          flag = self.unset(puzzle,cell,d) or flag

    # digits in every option are in the spire, so nowhere else in the region
    in_all = functools.reduce(lambda a,b: a & b, (digits for L,digits in options))
    for cell in sorted(set(puzzle.get_region_coords(reg_id)) - set(line)):
      if puzzle.is_solved(*cell):
        continue
      for d in puzzle.get_candidate_digits(*cell):
        if in_all >> d & 1:
          flag = self.unset(puzzle,cell,d) or flag
    return flag

  def check_crossings(self,puzzle,reg_id,options):
    # as in Killer Combos Crossing, but at least one of the two crossing
    # spires has no clue: they share exactly the digit of the crossing cell if
    # both reach it, else none
    spires = dict(options)
    for side in ["top","bottom","left","right"]:
      for key in puzzle.get_region_spire_ids(reg_id,side):
        puzzle.update_spire(*key)
        spire = puzzle.spires[key]
        spires[key] = {(L,digit_mask(combo)) for L in spire.get_cur_lengths() for combo in spire.killer_combos[L]}
    row_spires = [key for key in spires if key[0] in ("left","right")]
    col_spires = [key for key in spires if key[0] in ("top","bottom")]

    for key1,key2 in itertools.product(row_spires,col_spires):
      if key1 not in options and key2 not in options:
        continue
      # (the spire without a clue that the step is about)
      own_key = key1 if key1 in options else key2
      cross = (key1[1],key2[1])
      coords1 = puzzle.get_side_coords(*key1)
      coords2 = puzzle.get_side_coords(*key2)
      k1 = coords1.index(cross)
      k2 = coords2.index(cross)
      cross_cands = digit_mask(puzzle.get_candidate_digits(*cross))
      pairs,fitting1,fitting2 = crossing_pairs(frozenset(spires[key1]),frozenset(spires[key2]),k1,k2,cross_cands)
      if not pairs:
        raise PuzzleContradiction("spires " + str(key1) + " and " + str(key2) + " can't cross")

      flag = False
      for key,fitting in [(key1,fitting1),(key2,fitting2)]:
        if key not in options:
          flag = self.remove_combos(puzzle,key,fitting) or flag
        elif len(fitting) < len(spires[key]):
          flag = self.use_options(puzzle,reg_id,key,fitting) or flag
        spires[key] = fitting
        if flag:
          self.mark_step(puzzle,own_key,spires[own_key],key1,key2)
          return True

      # a cell of the region can only be a digit that some pair allows there
      # (position in the two lines -> these digits as a bitmask)
      possible_at = {}
      for cell in sorted(puzzle.get_region_coords(reg_id)):
        if puzzle.is_solved(*cell):
          continue
        pos1 = coords1.index(cell) if cell in coords1 else puzzle.puzzle_size
        pos2 = coords2.index(cell) if cell in coords2 else puzzle.puzzle_size
        # (in a spire: a digit of its combo, in neither: a digit of neither combo)
        possible = possible_at.get((pos1,pos2))
        if possible is None:
          possible = 0
          for L1,digits1,L2,digits2 in pairs:
            if pos1 < L1 or pos2 < L2:
              possible |= (digits1 if pos1 < L1 else -1) & (digits2 if pos2 < L2 else -1)
            else:
              possible |= ~(digits1 | digits2)
          possible_at[(pos1,pos2)] = possible
        for d in puzzle.get_candidate_digits(*cell):
          if not possible >> d & 1:
            flag = self.unset(puzzle,cell,d) or flag
      if flag:
        self.mark_step(puzzle,own_key,spires[own_key],key1,key2)
        return True
    return False

  def remove_combos(self,puzzle,key,fitting):
    # keeps the killer combos of a spire with a clue that are in fitting
    spire = puzzle.spires[key]
    flag = False
    for L in list(spire.get_cur_lengths()):
      keep = [combo for combo in spire.killer_combos[L] if (L,digit_mask(combo)) in fitting]
      removed = [combo for combo in spire.killer_combos[L] if combo not in keep]
      if removed:
        spire.set_combos(L,keep)
        self.post_rm_killer_combos(*key,removed)
        flag = True
    return flag

  def mark_step(self,puzzle,key,options,*crossing):
    # the message with the spire and its possible sums, and (issue #120) the
    # clues they come from and the spire as a cage
    sums = [sum(d for d in range(1,puzzle.puzzle_size+1) if digits >> d & 1) for L,digits in options]
    sums = str(min(sums)) if min(sums) == max(sums) else str(min(sums)) + " to " + str(max(sums))
    self.message = CALCULATED_CLUE_MESSAGE + " (" + str(key) + ": " + sums + ")"
    # (looked up again: the step can have combined the region with another one)
    reg_id = puzzle.region_grid[puzzle.side_coords(*key)[0]]
    for spire_id in puzzle.get_region_spire_ids(reg_id,key[0]):
      mark_spire_clue(self,puzzle,*spire_id)
    for spire_id in crossing:
      mark_spire_clue(self,puzzle,*spire_id)
    self.mark_cage(puzzle.side_coords(*key)[:min(L for L,digits in options)])


CALCULATED_CLUE_MESSAGE = "Calculated Clue: the possible sums of a spire without a clue, from the other clues of its region"


def region_min_sum_outside(puzzle,reg_id,line_cells):
  # A lower bound for the sum of the region's cells outside these cells:
  # looking from one side, its spires with a known height whose cells are
  # all in the region and outside the line count with their clues, its other
  # cells with their smallest digit. (The region can only get more cells,
  # which only adds to the sum.) The best side counts.
  n = puzzle.puzzle_size
  coords = set(puzzle.get_region_coords(reg_id))
  outside = coords - set(line_cells)
  digit = {}
  for cell in outside:
    if puzzle.is_solved(*cell):
      digit[cell] = int(puzzle.solution[cell])
    else:
      digit[cell] = min(puzzle.get_candidate_digits(*cell))
  best = sum(digit.values())
  for side in ["top","bottom","left","right"]:
    total = 0
    covered = set()
    for i in range(n):
      clue = puzzle.get_clue(side,i)
      if clue <= 0:
        continue
      height = puzzle.get_min(side,i)
      if height != puzzle.get_max(side,i):
        continue
      cells = set(puzzle.side_coords(side,i)[:height])
      if cells <= outside:
        total += clue
        covered |= cells
    total += sum(d for cell,d in digit.items() if cell not in covered)
    best = max(best,total)
  return best


class ThirdRegionInLine(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Third Region in Line: the spire and the region at the other end of its line can't sum to 45, so a third region has cells in the line",
      difficulty=5
    )

  def check_tech(self,puzzle):
    # Issue #146 (Hanson, Toddler Crust): a row with a spire from one side
    # and a region at the other end. The line's cells are the spire's (its
    # clue), the region's (at most 45 minus what its cells outside the line
    # sum to at least, see region_min_sum_outside) and those of other regions.
    # If the first two can't make 45, a third region has cells in the line.
    # If only one region can be that third region (a cell of it, or a single
    # cell whose only other neighbouring region it is), it is neither the
    # spire's region nor the region at the other end.
    # E.g. 5x5, 7 on the right of R1 (R1C4-5) and a region R1C1 + R2C1 +
    # R3C1-2 with the 7 on the left of R3 (R3C1-2): it has at most
    # 15 - 7 - 1 = 7 in R1, and 7 + 7 < 15. Between them are R1C2 and R1C3,
    # which can only be in the region of the 7 at the top of C3 (R1C3, R2C2,
    # R2C3): it is disconnected from the 7 on the right of R1.
    flag = False
    n = puzzle.puzzle_size
    for side in ["top","bottom","left","right"]:
      for i in range(n):
        clue = puzzle.get_clue(side,i)
        if clue <= 0:
          continue
        line = puzzle.side_coords(side,i)
        R_spire = int(puzzle.region_grid[line[0]])
        R_end = int(puzzle.region_grid[line[-1]])
        if R_end == R_spire or len(puzzle.get_region_coords(R_end)) < 2:
          continue
        max_end = puzzle.house_sum - region_min_sum_outside(puzzle,R_end,line)
        if clue + max_end >= puzzle.house_sum:
          continue

        # the regions that can be the third one
        third = set()
        for cell in line:
          R = int(puzzle.region_grid[cell])
          if R in (R_spire,R_end):
            continue
          if len(puzzle.get_region_coords(R)) > 1:
            third.add(R)
            continue
          # a single cell joins a neighbouring region, or a new region with
          # free cells: if it has a free neighbour, any region can be it
          owners = set()
          for neigh in puzzle.get_avail_neighs(*cell):
            R2 = int(puzzle.region_grid[neigh])
            if len(puzzle.get_region_coords(R2)) == 1:
              owners = None
              break
            owners.add(R2)
          if owners is None:
            third = None
            break
          third |= owners - {R_spire,R_end}
        if third is None or len(third) != 1:
          continue

        D = third.pop()
        n_changes = len(self.last_changes)
        for R in (R_spire,R_end):
          if R not in puzzle.get_disconnected_regions(D):
            puzzle.disconnect_regions(D,R)
            self.post_disconnect_regions(D,R)
            flag = True
        if len(self.last_changes) > n_changes:
          # issue #120: the spire's clue and the region at the other end
          self.mark_clue(side,i)
          self.mark_cage(puzzle.get_region_coords(R_end))
    return flag


# class SmotheredRegion(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Smothered Region: At max height, spire would cover another region => leads to contradiction",
#       difficulty=5
#     )  
#     
#   def check_tech(self,puzzle):
#     for side,i in puzzle.spires.keys():
#       puzzle.update_spire(side,i)
#       for reg_id in puzzle.get_big_regions():
#         cells_in_reach = basic.get_cells_n_steps_away(puzzle,reg_id,1)
#       
#       
#       thespire = puzzle.spires[(side,i)]
#       if not thespire.is_known_height():
#         cur_max = thespire.get_max()
#         thecoords = puzzle.get_side_coords(side,i)
#         theregion = puzzle.region_grid[thecoords[0]]
#         reg_at_max_height = puzzle.region_grid[thecoords[cur_max-1]]
#         
#         if reg_at_max_height in puzzle.get_disconnected_regions(theregion):
#           thespire.set_max(cur_max-1)
#           puzzle.set_max(side,i,cur_max-1)
#           self.post_set_max(side,i,cur_max-1)
#           return True
#           
#     return False




def is_mutually_disjoint(x):
  return sum(len(item) for item in x) == len(set().union(*x))



class KillerInteractions(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo n-way Interactions (n>=3): Inferences from interaction between spires in the same region",
      difficulty=difficulty
    )  
      
    if self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerInteractions(): difficulty is 5, 7, or 9")
    
  def check_tech(self,puzzle):
    
    for side in ["top","bottom","left","right"]:
      for reg_id in puzzle.get_side_head_regions(side):
        
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        if len(region_spires)>=3:
          
          for n in range(3,len(region_spires)+1):
            for spire_combo in itertools.combinations(region_spires,n):
              combo_list = [
                puzzle.spires[spire].get_all_combos()
                for spire in spire_combo
              ]
              n_total_combos = math.prod([
                len(combo_list[i])
                for i in range(n)
              ])
              if n_total_combos <= self.max_n_combos:
                all_valid_combos = [set() for _ in range(n)]
                for combocombo in itertools.product(*combo_list):
                  if is_mutually_disjoint(combocombo):
                    for k in range(n):
                      all_valid_combos[k].add(frozenset(combocombo[k]))
                      
                flag = False
                for k in range(n):
                  thespire = puzzle.spires[spire_combo[k]]
                  for L in thespire.killer_combos.keys():
                    keep_combos = [
                      item
                      for item in thespire.killer_combos[L]
                      if item in all_valid_combos[k]
                    ]
                    rm_combos = [
                      item
                      for item in thespire.killer_combos[L]
                      if item not in all_valid_combos[k]
                    ]
                    if rm_combos:
                      thespire.set_combos(L,keep_combos)
                      self.post_rm_killer_combos(*spire_combo[k],rm_combos)
                      flag = True
                    
                if flag:
                  # issue #120: the clues of the spires that interact
                  for key in spire_combo:
                    mark_spire_clue(self,puzzle,*key)
                  return True
        
    return False  



class CornerSums(Technique):
  def __init__(self):
    super().__init__(
      message="Sums in Corner Rectangles: One side sum is larger => one of spires must be taller",
      difficulty=5
    )  
    
  def mark_corner_clues(self,puzzle,side1,rows,side2,cols):
    # issue #120: the clues of both sides of the rectangle, whose sums it compared
    for m in rows:
      mark_spire_clue(self,puzzle,side1,int(m))
    for k in cols:
      mark_spire_clue(self,puzzle,side2,int(k))

  def check_tech(self,puzzle):
    size = puzzle.puzzle_size
    
    for corner in [["left","top",(0,0)],["right","top",(0,size-1)],["left","bottom",(size-1,0)],["right","bottom",(size-1,size-1)]]:
      side1 = corner[0]
      side2 = corner[1]
      corner_cell = corner[2]
      reg_id = puzzle.region_grid[corner_cell]
      if len(puzzle.get_region_coords(reg_id))==size:
        continue
      i = corner_cell[0]
      j = corner_cell[1]
      stepi = 1 if i==0 else -1
      stepj = 1 if j==0 else -1
      max_width = puzzle.get_min(side1,i)
      max_height = puzzle.get_min(side2,j)
      for w in range(1,max_width+1):
        for h in range(1,max_height+1):
          steps_h = np.arange(i,i+stepi*h,stepi)
          steps_w = np.arange(j,j+stepj*w,stepj)
          rectangle = set([
            (m,n)
            for m in steps_h
            for n in steps_w
          ])
          if any([puzzle.region_grid[cell] != reg_id for cell in rectangle]):
            continue
          
          clues1 = [puzzle.get_clue(side1,m) for m in steps_h]
          clues2 = [puzzle.get_clue(side2,n) for n in steps_w]
          sumclues1 = sum(clues1)
          sumclues2 = sum(clues2)
          # a missing clue (0) stands for an unknown sum of at least the rectangle's
          # part of its spire, so on the larger side it only makes the sum a lower
          # bound (still fine), but the smaller side needs all its clues
          
          if sumclues2 > sumclues1 and all(clue > 0 for clue in clues1):
            possible_growth_regs = set()
            for n in steps_w:
              thecell = (i+stepi*h,n)
              if puzzle.region_grid[thecell] == reg_id:
                possible_growth_regs = set()
                break
              if not puzzle.is_disconnected_from_reg(thecell,reg_id):
                possible_growth_regs.add(puzzle.region_grid[thecell])
            if len(possible_growth_regs)==1:
              self.post_combine_regions(reg_id,list(possible_growth_regs)[0])
              puzzle.combine_regions([reg_id,list(possible_growth_regs)[0]])
              self.mark_corner_clues(puzzle,side1,steps_h,side2,steps_w)
              return True
            
          if sumclues1 > sumclues2 and all(clue > 0 for clue in clues2):
            possible_growth_regs = set()
            for m in steps_h:
              thecell = (m,j+stepj*w)
              if puzzle.region_grid[thecell] == reg_id:
                possible_growth_regs = set()
                break
              if not puzzle.is_disconnected_from_reg(thecell,reg_id):
                possible_growth_regs.add(puzzle.region_grid[thecell])
            if len(possible_growth_regs)==1:
              self.post_combine_regions(reg_id,list(possible_growth_regs)[0])
              puzzle.combine_regions([reg_id,list(possible_growth_regs)[0]])
              self.mark_corner_clues(puzzle,side1,steps_h,side2,steps_w)
              return True
      
        
    return False  




















