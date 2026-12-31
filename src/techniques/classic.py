
import itertools
import numpy as np
import builtins
from src.techniques.headclasses import *
from src.techniques.helpers import cells_within_n_steps_mask, digit_masks, candidate_tables
from src.crustpuzzle.crustpuzzle import CELL_BIT, LINE_PICKER, cell_picker, cells_to_mask, mask_to_cells
from itertools import combinations


# Naked Singles
class NakedSingles(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # a new naked single needs a candidate to be removed first (issue #91)
  watches = ("n_candidate_changes",)

  def __init__(self):
    super().__init__(
      message="Classic technique: naked singles",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag=False
    n = puzzle.puzzle_size
    # Performance: the solution is read once as a list and the candidates
    # from the puzzle's kept lists (reading single entries of the numpy
    # arrays is slow). Solving a cell changes only that cell's solution, and
    # the kept lists of the other cells follow their unset candidates.
    solution = puzzle.solution.tolist()
    for i in range(n):
      for j in range(n):
        if not solution[i][j] > 0:
          digits = puzzle._candidate_list(i,j)
          if len(digits)==1:
            d = digits[0]
            puzzle.solve_digit(i,j,d)
            self.post_solved(i,j,d)
            flag = True
    return flag



# Naked Doubles
def get_naked_doubles(puzzle, cells):
  res = {}
  for c in cells:
    digs = tuple(puzzle.get_candidate_digits(*c))
    if len(digs)==2:
      if not digs in res:
        res[tuple(digs)] = 1
      else:
        res[tuple(digs)] += 1
  cur_keys = set(res.keys())
  for key in cur_keys:
    if res[key]!=2:
      del res[key]
  return list(res)

class NakedDoubles(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Classic technique: naked doubles",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    # Performance: a row, column or region is skipped until one of its cells changes
    flag = False
    n = puzzle.puzzle_size
    
    # by row
    for i in range(n):
      row_cells = [(i,j) for j in range(n)]
      key = ("NakedDoubles","row",i)
      if puzzle.found_nothing(key,None):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_doubles(puzzle,row_cells)
      for pair in doubs:
        # the two cells of the pair (issue #120: their candidates are marked)
        pair_cells = [cell for cell in row_cells if tuple(puzzle.get_candidate_digits(*cell)) == pair]
        for cell in row_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,pair_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,None,LINE_PICKER[("left",i)])
    
    # by column
    for j in range(n):
      col_cells = [(i,j) for i in range(n)]
      key = ("NakedDoubles","column",j)
      if puzzle.found_nothing(key,None):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_doubles(puzzle,col_cells)
      for pair in doubs:
        # the two cells of the pair (issue #120: their candidates are marked)
        pair_cells = [cell for cell in col_cells if tuple(puzzle.get_candidate_digits(*cell)) == pair]
        for cell in col_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,pair_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,None,LINE_PICKER[("top",j)])

    
    # by region
    for reg_id in puzzle.get_regions():
      reg_cells = puzzle.get_region_coords(reg_id)
      key = ("NakedDoubles","region",reg_id)
      if len(reg_cells) < 2 or puzzle.found_nothing(key,reg_cells):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_doubles(puzzle,reg_cells)
      for pair in doubs:
        # the two cells of the pair (issue #120: their candidates are marked)
        pair_cells = [cell for cell in reg_cells if tuple(puzzle.get_candidate_digits(*cell)) == pair]
        for cell in reg_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,pair_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,reg_cells,cell_picker(reg_cells,n))
    
    return flag




# Naked Triples
def get_naked_triples(puzzle, cells):
  n = puzzle.puzzle_size
  res = {}
  for c in cells:
    digs = tuple(puzzle.get_candidate_digits(*c))
    if len(digs)==2:
      for d in range(1,n+1):
        if d not in digs:
          tmp = list(digs) + [d]
          tmp.sort()
          tmp = tuple(tmp)
          if not tmp in res:
            res[tmp] = 1
          else:
            res[tmp] += 1
    if len(digs)==3:
      if not digs in res:
        res[digs] = 1
      else:
        res[digs] += 1
  cur_keys = set(res.keys())
  for key in cur_keys:
    if res[key]!=3:
      del res[key]
  return list(res)

  
class NakedTriples(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Classic technique: naked triples",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    # Performance: a row, column or region is skipped until one of its cells changes
    flag = False
    n = puzzle.puzzle_size
    
    # by row
    for i in range(n):
      row_cells = [(i,j) for j in range(n)]
      key = ("NakedTriples","row",i)
      if puzzle.found_nothing(key,None):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_triples(puzzle,row_cells)
      for pair in doubs:
        # the three cells of the triple (issue #120: their candidates are marked)
        triple_cells = [
          cell for cell in row_cells
          if not puzzle.is_solved(*cell) and set(puzzle.get_candidate_digits(*cell)).issubset(set(pair))
        ]
        for cell in row_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,triple_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,None,LINE_PICKER[("left",i)])
    
    # by column
    for j in range(n):
      col_cells = [(i,j) for i in range(n)]
      key = ("NakedTriples","column",j)
      if puzzle.found_nothing(key,None):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_triples(puzzle,col_cells)
      for pair in doubs:
        # the three cells of the triple (issue #120: their candidates are marked)
        triple_cells = [
          cell for cell in col_cells
          if not puzzle.is_solved(*cell) and set(puzzle.get_candidate_digits(*cell)).issubset(set(pair))
        ]
        for cell in col_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,triple_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,None,LINE_PICKER[("top",j)])

    
    # by region
    for reg_id in puzzle.get_regions():
      reg_cells = puzzle.get_region_coords(reg_id)
      key = ("NakedTriples","region",reg_id)
      if len(reg_cells) < 3 or puzzle.found_nothing(key,reg_cells):
        continue
      n_changes = len(self.last_changes)
      doubs = get_naked_triples(puzzle,reg_cells)
      for pair in doubs:
        # the three cells of the triple (issue #120: their candidates are marked)
        triple_cells = [
          cell for cell in reg_cells
          if not puzzle.is_solved(*cell) and set(puzzle.get_candidate_digits(*cell)).issubset(set(pair))
        ]
        for cell in reg_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              self.post_unset_candidate(*cell,pair)
              flag=True
              for d in pair:
                self.mark_candidates(puzzle,triple_cells,d)
      if len(self.last_changes) == n_changes:
        puzzle.remember_nothing_found(key,reg_cells,cell_picker(reg_cells,n))
    
    return flag


# Solved in Region
class SolvedInRegion(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # reads the candidates, the solution and the regions (issue #91)
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Remove candidates: digits can't repeat in regions",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for R in puzzle.regions:
      # solved digit -> its cell
      solved_cells = {}
      for coord in R:
        if puzzle.is_solved(*coord):
          solved_cells[puzzle.solution[coord]] = coord
      for coord in R:
        if not puzzle.is_solved(*coord):
          for d,solved_cell in solved_cells.items():
            if puzzle.is_candidate(*coord,d):
              puzzle.unset_candidate(*coord,d)
              self.post_unset_candidate(*coord,d)
              # issue #120: the solved digit that removes it
              self.mark_digit(*solved_cell)
              flag = True
    return flag



# Locked Sets (by row, column, jigsaw region)
class LockedSets(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Digits locked in intersection of row or column with jigsaw region.",
      difficulty=3
    )
  
  def check_tech(self,puzzle):
    flag = False
    n = puzzle.puzzle_size
    # Performance: the numpy arrays are read once as lists (reading single
    # entries is slow). Only candidates change in here: each removal is made
    # in the list as well, so later rows, columns and regions see it, as
    # they did when they read the array.
    cand = puzzle.candidates.tolist()
    solution = puzzle.solution.tolist()
    region_grid = puzzle.region_grid.tolist()
    def unset(cell,d):
      puzzle.unset_candidate(*cell,d)
      cand[cell[0]][cell[1]][d-1] = 0
      self.post_unset_candidate(*cell,d)
    
    # by row
    for i in range(n):
      solved_in_row = {d for d in solution[i] if d > 0}
      for d in range(1,n+1):
        if d not in solved_in_row:
          in_regs = set()
          for j in range(n):
            if cand[i][j][d-1] == 1:
              in_regs.add(region_grid[i][j])
          if 0 not in in_regs:
            if len(in_regs)==1:
              reg = list(in_regs)[0]
              for cell in puzzle.get_region_coords(reg):
                if cell[0]!=i:
                  if cand[cell[0]][cell[1]][d-1] == 1:
                    unset(cell,d)
                    flag = True
                    # issue #120: the locked candidates
                    self.mark_candidates(puzzle,[(i,j) for j in range(n)],d)
                    
    # by column
    for j in range(n):
      solved_in_col = {solution[i][j] for i in range(n) if solution[i][j] > 0}
      for d in range(1,n+1):
        if d not in solved_in_col:
          in_regs = set()
          for i in range(n):
            if cand[i][j][d-1] == 1:
              in_regs.add(region_grid[i][j])
          if 0 not in in_regs:
            if len(in_regs)==1:
              reg = list(in_regs)[0]
              for cell in puzzle.get_region_coords(reg):
                if cell[1]!=j:
                  if cand[cell[0]][cell[1]][d-1] == 1:
                    unset(cell,d)
                    flag = True
                    # issue #120: the locked candidates
                    self.mark_candidates(puzzle,[(i,j) for i in range(n)],d)
                    
    # by region
    for reg_id in puzzle.get_regions():
      if puzzle.is_complete_region(reg_id):
        solved_in_region = {solution[r][c] for r,c in puzzle.get_region_coords(reg_id) if solution[r][c] > 0}
        for d in range(1,n+1):
          if d not in solved_in_region:
            in_rows = set()
            in_cols = set()
            for cell in puzzle.get_region_coords(reg_id):
              if cand[cell[0]][cell[1]][d-1]:
                in_rows.add(cell[0])
                in_cols.add(cell[1])
            if len(in_rows)==1:
              r = list(in_rows)[0]
              for c in range(n):
                if region_grid[r][c]!=reg_id:
                  if cand[r][c][d-1] == 1:
                    unset((r,c),d)
                    flag = True
                    # issue #120: the locked candidates
                    self.mark_candidates(puzzle,puzzle.get_region_coords(reg_id),d)
            if len(in_cols)==1:
              c = list(in_cols)[0]
              for r in range(n):
                if region_grid[r][c]!=reg_id:
                  if cand[r][c][d-1] == 1:
                    unset((r,c),d)
                    flag = True
                    # issue #120: the locked candidates
                    self.mark_candidates(puzzle,puzzle.get_region_coords(reg_id),d)
                    
    return flag


class SeenByAllPlaces(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only (the reach search
  # of region_is_complete_for_digit too)
  watches = ("n_candidate_changes","n_region_changes")

  # All places for a digit d in a row, column or region see the same cell:
  # the house's d is in one of them, so that cell can't be d.
  # This is locked sets (pointing and claiming) for regions of any shape:
  # the places don't have to share a region with the cell, it can see some
  # of them through its row or column and the others through its region.
  # E.g. Crust of Void IV: in column 8, the 2 can only be in R5C8 or R6C8.
  # R6C9 sees R5C8 (same region) and R6C8 (same row), so it can't be 2.
  # Regions count once they are complete or pseudo complete for d (see
  # region_is_complete_for_digit).
  def __init__(self):
    super().__init__(
      message="Classic Technique: all places for a digit in a house see the cell",
      difficulty=3
    )

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    houses = [("row " + str(i), [(i,j) for j in range(n)], None) for i in range(n)]
    houses += [("column " + str(j), [(i,j) for i in range(n)], None) for j in range(n)]
    houses += [
      ("region " + str(reg_id), sorted(puzzle.get_region_coords(reg_id)), reg_id)
      for reg_id in puzzle.get_regions()
    ]
    # Performance: the grid only changes right before returning, so the
    # numpy arrays are read once as lists (reading single entries of a numpy
    # array is slow, and this loop reads every cell for every digit and
    # house). The cells are bitmasks (bit n*i+j, so their order is the order
    # of sorted cells): the cells all places see are one AND per place
    # instead of an intersection of sets.
    places_by_digit, solved_by_digit = digit_masks(puzzle)
    grid = puzzle.region_grid.tolist()
    all_cells = [(i,j) for i in range(n) for j in range(n)]
    house_masks = [cells_to_mask(house) for _,house,_ in houses]
    # the cells each cell sees (as in peers_among)
    row_masks = [cells_to_mask((i,j) for j in range(n)) for i in range(n)]
    col_masks = [cells_to_mask((i,j) for i in range(n)) for j in range(n)]
    reg_masks = {}
    for i,j in all_cells:
      if grid[i][j] != 0:
        reg_masks[grid[i][j]] = reg_masks.get(grid[i][j],0) | CELL_BIT[(i,j)]
    peer_mask = {}
    for i,j in all_cells:
      seen = row_masks[i] | col_masks[j]
      if grid[i][j] != 0:
        seen |= reg_masks[grid[i][j]]
      peer_mask[CELL_BIT[(i,j)]] = seen & ~CELL_BIT[(i,j)]
    for d in range(1,n+1):
      # the cells that are d, and the unsolved cells that can still be d
      # (as is_solved and is_candidate)
      d_mask, solved_d = places_by_digit[d], solved_by_digit[d]
      for (name, house, reg_id), house_mask in zip(houses, house_masks):
        if house_mask & solved_d:
          continue
        places_mask = house_mask & d_mask
        # (a single place is a hidden single, handled there)
        if places_mask.bit_count() < 2:
          continue
        common = -1
        rest = places_mask
        while rest:
          low = rest & -rest
          rest ^= low
          common &= peer_mask[low]
        targets_mask = common & d_mask
        if not targets_mask:
          continue
        # cheap checks first: the reach search is only needed for a possible elimination
        if reg_id is not None and not region_is_complete_for_digit(puzzle, reg_id, d):
          continue
        places = [cell for cell in house if CELL_BIT[cell] & places_mask]
        targets = sorted(mask_to_cells(targets_mask))
        for cell in targets:
          puzzle.unset_candidate(*cell,d)
          self.post_unset_candidate(*cell,d)
        # issue #120: the places that all see the cells
        self.mark_candidates(puzzle,places,d)
        self.message = (
          "Classic Technique: in " + name + " the " + str(d) + " can only be in "
          + ", ".join(str(cell) for cell in places) + ", which all see "
          + ", ".join(str(cell) for cell in targets)
        )
        return True
    return False



class HiddenSingles(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # reads the regions too: complete regions are houses (issue #91)
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Classic Technique: Hidden Singles",
      difficulty=1
    )

  def find_singles(self,puzzle):
    # (cell, digit) of every hidden single in a row, column or complete region
    n = puzzle.puzzle_size
    found = []
    # Performance: the places of the digits are read as bitmasks; nothing
    # changes while the singles are found
    places = candidate_tables(puzzle)[0]
    solved = digit_masks(puzzle)[1]
    row = (1 << n) - 1
    col = sum(1 << (n*i) for i in range(n))
    houses = [row << (n*r) for r in range(n)] + [col << c for c in range(n)]
    for reg_id in puzzle.get_completed_regions():
      houses.append(cells_to_mask(puzzle.get_region_coords(reg_id)))
    for house in houses:
      for d in range(1,n+1):
        cells = places[d] & house
        if cells.bit_count() == 1 and not solved[d] & house:
          found.append((divmod(cells.bit_length() - 1,n),d))

    return found

  def check_tech(self,puzzle):
    # all hidden singles in one step, like naked singles (issue #90). They are
    # all found first, so a step only lists those that were there when it
    # started. Solving one never makes another one wrong; if two of them
    # clash, the grid has no solution and solve_digit() says so.
    flag = False
    for cell,d in self.find_singles(puzzle):
      if puzzle.solution[cell] == d:
        # (the same single in another house)
        continue
      puzzle.solve_digit(*cell,d)
      self.post_solved(*cell,d)
      flag = True
    return flag



### FISHIES ####################################################################
class Fish(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates only
  watches = ("n_candidate_changes",)

  def __init__(self,message,difficulty,fishsize):
    super().__init__(
      message=message,
      difficulty=difficulty
    ) 
    self.fishsize = fishsize
    
  def possible(self,puzzle):
    # whether some digit has the same places in as many rows (columns) as it
    # has places there.
    # Performance: with the places as bitmasks this is quick to see, and
    # there mostly is no fish at all.
    n = puzzle.puzzle_size
    row = (1 << n) - 1
    col = sum(1 << (n*i) for i in range(n))
    for places in candidate_tables(puzzle)[0][1:]:
      for lines in (
        [places >> (n*i) & row for i in range(n)],
        [places >> j & col for j in range(n)],
      ):
        lines = [line for line in lines if line.bit_count() == self.fishsize]
        if len(lines) >= self.fishsize and any(lines.count(line) == self.fishsize for line in lines):
          return True
    return False

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    if not self.possible(puzzle):
      return False
    
    # by row
    positions = {}
    for d in range(1,n+1):
      for row in range(n):
        positions[(d,row)] = []
    
    # Performance: the candidates are read once as a list (reading single
    # entries of the numpy array is slow); nothing changes while they are read
    cand = puzzle.candidates.tolist()
    for d in range(1,n+1):
      for row in range(n):
        for col in range(n):
          if cand[row][col][d-1] == 1:
            positions[(d,row)].append(col)
    
    for d in range(1,n+1):
      count_dict = {}
      for row in range(n):
        pos = tuple(positions[(d,row)])
        if len(pos)==self.fishsize:
          if pos in count_dict.keys():
            count_dict[pos]+=1
          else:
            count_dict[pos]=1
    
      for item in count_dict.keys():
        if count_dict[item]==self.fishsize:
          flag = False
          for row in range(n):
            if tuple(positions[(d,row)])!=item:
              if set(positions[(d,row)]) & set(item):
                for col in item:
                  if puzzle.is_candidate(row,col,d):
                    puzzle.unset_candidate(row,col,d)
                    self.post_unset_candidate(row,col,d)
                    flag = True
          if flag:
            # issue #120: the candidates of the fish (its base rows)
            for row in range(n):
              if tuple(positions[(d,row)])==item:
                self.mark_candidates(puzzle,[(row,col) for col in item],d)
            return True
          
    # by col
    positions = {}
    for d in range(1,n+1):
      for col in range(n):
        positions[(d,col)] = []
    
    # (read again: the rows above return as soon as they change a candidate,
    # so these are the same as the array)
    cand = puzzle.candidates.tolist()
    for d in range(1,n+1):
      for col in range(n):
        for row in range(n):
          if cand[row][col][d-1] == 1:
            positions[(d,col)].append(row)
    
    for d in range(1,n+1):
      count_dict = {}
      for col in range(n):
        pos = tuple(positions[(d,col)])
        if len(pos)==self.fishsize:
          if pos in count_dict.keys():
            count_dict[pos]+=1
          else:
            count_dict[pos]=1
    
      for item in count_dict.keys():
        if count_dict[item]==self.fishsize:
          flag = False
          for col in range(n):
            if tuple(positions[(d,col)])!=item:
              if set(positions[(d,col)]) & set(item):
                for row in item:
                  if puzzle.is_candidate(row,col,d):
                    puzzle.unset_candidate(row,col,d)
                    self.post_unset_candidate(row,col,d)
                    flag = True
          if flag:
            # issue #120: the candidates of the fish (its base columns)
            for col in range(n):
              if tuple(positions[(d,col)])==item:
                self.mark_candidates(puzzle,[(row,col) for row in item],d)
            return True
    return False

class XWing(Fish):
  def __init__(self):
    super().__init__(
      message="Classic Technique: X-Wing",
      difficulty=3,
      fishsize=2
    )
    
class Swordfish(Fish):
  def __init__(self):
    super().__init__(
      message="Classic Technique: Swordfish",
      difficulty=5,
      fishsize=3
    )
    
class Jellyfish(Fish):
  def __init__(self):
    super().__init__(
      message="Classic Technique: Jellyfish",
      difficulty=7,
      fishsize=4
    )
################################################################################


### JIGSAW FISH ################################################################

class JigsawGrid:
  # What JigsawFishState reads of the puzzle, for all digits at once.
  # Performance: a jigsaw fish technique looks at every digit in rows and in
  # columns (18 states) while the puzzle doesn't change, so the numpy arrays
  # are read once as lists (reading single entries of numpy arrays is slow),
  # and the final regions of each cell are found once.
  def __init__(self, puzzle):
    n = puzzle.puzzle_size
    self.read_digits(puzzle)
    self.region_grid = puzzle.region_grid.tolist()
    self.reg_options = {}
    if not puzzle.final_regions:
      # Issue #144: before the final regions are known, a cell's region is
      # the one it is in now. Regions can still merge, but a cell never
      # leaves its region, so the columns as base still work (see
      # JigsawFish). The regions as base need all the cells a region can
      # still take in: only complete regions can be a base.
      self.regions = [int(r) for r in puzzle.get_regions()]
      self.base_regions = {int(r) for r in puzzle.get_completed_regions()}
      for i in range(n):
        for j in range(n):
          self.reg_options[(i,j)] = {self.region_grid[i][j]}
      return
    self.regions = [int(r) for r in puzzle.final_regions]
    final_set = set(self.regions)
    self.base_regions = final_set
    region_candidates = puzzle.region_candidates.tolist()
    # cell -> final regions the cell belongs to, or can still end up in
    for i in range(n):
      for j in range(n):
        reg_id = self.region_grid[i][j]
        if reg_id in final_set:
          self.reg_options[(i,j)] = {reg_id}
        else:
          self.reg_options[(i,j)] = {
            self.regions[k] for k in range(n) if region_candidates[i][j][k]
          }


  def read_digits(self, puzzle):
    # the part that changes with the digits and candidates
    self.solution = puzzle.solution.tolist()
    self.cand = puzzle.candidates.tolist()
    self._places = {}

  def places(self, d):
    # (the unsolved cells where d is a candidate, the cells solved as d)
    found = self._places.get(d)
    if found is None:
      d_cells = []
      solved_cells = []
      for i,(solution_row,cand_row) in enumerate(zip(self.solution,self.cand)):
        for j,digit in enumerate(solution_row):
          if digit > 0:
            if digit == d:
              solved_cells.append((i,j))
          elif cand_row[j][d-1] == 1:
            d_cells.append((i,j))
      found = self._places[d] = (d_cells,solved_cells)
    return found


class JigsawFishState:
  # where digit d can go, and which final regions/lines still need it
  def __init__(self, puzzle, d, by_row, grid):
    n = puzzle.puzzle_size
    self.by_row = by_row
    self.line_name = "rows" if by_row else "columns"
    # the cells where d can go, and the cells where it is already placed: a
    # region may already have its d there, even if the cell isn't known to
    # belong to the region yet
    self.d_cells, self.solved_cells = grid.places(d)
    self.reg_of = {c: grid.reg_options[c] for c in self.d_cells + self.solved_cells}
    solved_regions = {grid.region_grid[i][j] for i,j in self.solved_cells}
    self.open_regions = [r for r in grid.regions if r not in solved_regions]
    # the regions that can be a base (see JigsawGrid)
    self.base_regions = [r for r in self.open_regions if r in grid.base_regions]
    solved_lines = {self.line(c) for c in self.solved_cells}
    self.open_lines = [k for k in range(n) if k not in solved_lines]
    # Performance: the fish searches below try many combinations of regions
    # or lines, so the lines of each region's cells (cells where d can go or
    # is placed) and the regions of each line's cells are collected once
    self.open_lines_set = set(self.open_lines)
    self.open_regions_set = set(self.open_regions)
    # (only of the regions that can be a base: before the final regions are
    # known, most regions can't, see JigsawGrid)
    base_set = set(self.base_regions)
    self.lines_of_region = {}
    for c in self.d_cells + self.solved_cells:
      for r in self.reg_of[c]:
        if r in base_set:
          self.lines_of_region.setdefault(r,set()).add(self.line(c))
    self.regions_of_line = {}
    for c in self.d_cells:
      self.regions_of_line.setdefault(self.line(c),set()).update(self.reg_of[c])

  def line(self, c):
    return c[0] if self.by_row else c[1]

  def region_base_fishes(self, fishsize):
    # k regions whose d can only be in k lines: they take all k d's of these lines
    empty = set()
    for base in combinations(self.base_regions, fishsize):
      cover = set().union(*(self.lines_of_region.get(r,empty) for r in base))
      if len(cover) == fishsize and cover <= self.open_lines_set:
        yield list(base), cover

  def line_base_fishes(self, fishsize):
    # k lines whose d can only be in k regions: they take all k d's of these regions
    empty = set()
    # a line whose d can be in more than k regions is in no such base
    lines = [k for k in self.open_lines if len(self.regions_of_line.get(k,empty)) <= fishsize]
    for base in combinations(lines, fishsize):
      cover = set().union(*(self.regions_of_line.get(k,empty) for k in base))
      if len(cover) == fishsize and cover <= self.open_regions_set:
        yield list(base), cover


def jigsaw_fish_state(puzzle, d, by_row):
  # Performance (issue #144): the jigsaw fish techniques run one after the
  # other on the same puzzle, and each looks at the same states (every digit
  # in rows and in columns). They are kept on the puzzle until it changes:
  # every change of the candidates, digits, regions and region candidates
  # counts in these counters, setting the final regions in none.
  # (the region candidates are only read once there are final regions: until
  # then only the cells of the regions matter)
  region_changes = puzzle.n_region_changes if puzzle.final_regions else puzzle.n_region_cell_changes
  key = (puzzle.n_candidate_changes, region_changes, tuple(puzzle.final_regions))
  cache = getattr(puzzle, "_jigsaw_cache", None)
  if cache is None or cache[0] != key:
    if cache is not None and cache[0][1:] == key[1:]:
      # Only digits or candidates changed, mostly of a few digits: the states
      # of the others are still right (see below). The regions are the same.
      grid = cache[1]
      grid.read_digits(puzzle)
      cache = (key, grid, {}, {**cache[3], **cache[2]})
    else:
      cache = (key, JigsawGrid(puzzle), {}, {})
    puzzle._jigsaw_cache = cache
  _,grid,states,earlier = cache
  st = states.get((d,by_row))
  if st is None:
    st = earlier.get((d,by_row))
    if st is None or (st.d_cells,st.solved_cells) != grid.places(d):
      st = JigsawFishState(puzzle, d, by_row, grid)
    states[(d,by_row)] = st
  return st


class JigsawFish(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # A fish for one digit d between rows (or columns) and the final regions,
  # which also works while the regions are still being built.
  # - Regions as base: if every cell where d can go in k regions (including
  #   cells that can still join them) lies in the same k columns, those
  #   regions take all k d's of these columns. So d is removed from every other
  #   cell in these columns that can't belong to one of the regions.
  # - Columns as base: if every cell where d can go in k columns can only
  #   belong to the same k regions, these columns take all k d's of the regions.
  #   So d is removed from every other cell that can only belong to these regions.
  # (the same for rows)
  # Before the final regions are known (issue #144), the regions are the
  # current ones: k columns whose d can only be in cells of k regions need k
  # d's, one in each of k different final regions, so these regions get their
  # d in these columns, even if some of them merge with other regions later.
  # E.g. Vica's CC31: the 8s of two columns can only be in a light green and
  # a red region, so the light green region can't have an 8 outside them.
  # Only complete regions are a base then (their cells are known).
  def __init__(self,message,difficulty,fishsize):
    super().__init__(message=message,difficulty=difficulty)
    self.base_message = message
    self.fishsize = fishsize

  # (issue #144) reads the candidates, the solved digits, the regions and the
  # region candidates (all counted in these), and the final regions, which
  # count in none of them: see _watched_counts
  watches = ("n_candidate_changes","n_region_changes")

  def _watched_counts(self,puzzle):
    # (as the key in jigsaw_fish_state)
    region_changes = puzzle.n_region_changes if puzzle.final_regions else puzzle.n_region_cell_changes
    return (puzzle.n_candidate_changes, region_changes, tuple(puzzle.final_regions))

  def check_tech(self,puzzle):
    # (the puzzle only changes right before returning)
    for d in range(1,puzzle.puzzle_size+1):
      for by_row in (False, True):
        st = jigsaw_fish_state(puzzle, d, by_row)

        for base, cover in st.region_base_fishes(self.fishsize):
          targets = [c for c in st.d_cells if st.line(c) in cover and not (st.reg_of[c] & set(base))]
          if targets:
            self.eliminate(puzzle, d, targets)
            # issue #120: the candidates of the fish (the places of d in its regions)
            self.mark_candidates(puzzle, [c for c in st.d_cells if st.reg_of[c] & set(base)], d)
            self.message = (
              self.base_message + " (digit " + str(d) + ": regions " + str(base)
              + " only have it in " + st.line_name + " " + str(sorted(cover)) + ")"
            )
            return True

        for base, cover in st.line_base_fishes(self.fishsize):
          targets = [c for c in st.d_cells if st.line(c) not in base and st.reg_of[c] <= cover]
          if targets:
            self.eliminate(puzzle, d, targets)
            # issue #120: the candidates of the fish (the places of d in its lines)
            self.mark_candidates(puzzle, [c for c in st.d_cells if st.line(c) in base], d)
            self.message = (
              self.base_message + " (digit " + str(d) + ": " + st.line_name + " " + str(base)
              + " only have it in regions " + str(sorted(cover)) + ")"
            )
            return True

    return False

  def eliminate(self, puzzle, d, cells):
    for c in cells:
      puzzle.unset_candidate(*c,d)
      self.post_unset_candidate(*c,d)


class JigsawLockedSets(JigsawFish):
  def __init__(self):
    super().__init__(message="Jigsaw Fish: Locked Sets", difficulty=3, fishsize=1)

class JigsawXWing(JigsawFish):
  def __init__(self):
    super().__init__(message="Jigsaw Fish: X-Wing", difficulty=3, fishsize=2)

class JigsawSwordfish(JigsawFish):
  def __init__(self):
    super().__init__(message="Jigsaw Fish: Swordfish", difficulty=5, fishsize=3)

class JigsawJellyfish(JigsawFish):
  def __init__(self):
    super().__init__(message="Jigsaw Fish: Jellyfish", difficulty=7, fishsize=4)


class JigsawFishRegionGrowth(Technique):
  # If k regions take all k d's of k lines (regions as base, see JigsawFish),
  # every other region must get its d outside these lines. For such a region
  # with 6-8 cells, only the ways to grow to 9 cells that reach such a d are
  # left; cells that all of them need must belong to the region.
  # (as in NeedCellToReachDigit, but knowing that d can't come from these lines)
  def __init__(self,message,difficulty,fishsize):
    super().__init__(message=message,difficulty=difficulty)
    self.base_message = message
    self.fishsize = fishsize

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    if not puzzle.final_regions:
      return False
    # (the puzzle only changes right before returning)
    for d in range(1,puzzle.puzzle_size+1):
      for by_row in (False, True):
        st = jigsaw_fish_state(puzzle, d, by_row)
        for base, cover in st.region_base_fishes(self.fishsize):
          for reg_id in st.open_regions:
            if reg_id in base:
              continue
            region = puzzle.get_region_coords(reg_id)
            if not (n-3) <= len(region) <= (n-1):
              continue

            def gives_d(cell):
              # the cell can be the region's d: it is d already, or d is a candidate outside the lines
              return puzzle.solution[cell] == d or (
                not puzzle.is_solved(*cell) and puzzle.is_candidate(*cell,d) and st.line(cell) not in cover
              )

            if any(gives_d(c) for c in region):
              continue
            paths = [path for path in puzzle.get_growth_paths(reg_id) if any(gives_d(c) for c in path)]
            if not paths:
              continue
            need_cells = set.intersection(*(set(path) for path in paths)) - set(region)
            if not need_cells:
              continue
            for new_cell in sorted(need_cells):
              if puzzle.region_grid[new_cell] == 0:
                puzzle.add_to_region(reg_id, new_cell)
                self.post_add_to_region(reg_id, new_cell)
              elif puzzle.region_grid[new_cell] != reg_id:
                self.post_combine_regions(reg_id, puzzle.region_grid[new_cell])
                puzzle.combine_regions([reg_id, puzzle.region_grid[new_cell]])
            self.message = (
              self.base_message + " (digit " + str(d) + ": regions " + str(base)
              + " take it in " + st.line_name + " " + str(sorted(cover))
              + ", so region " + str(reg_id) + " must reach it elsewhere)"
            )
            return True
    return False


class JigsawLockedSetsRegionGrowth(JigsawFishRegionGrowth):
  def __init__(self):
    super().__init__(message="Jigsaw Fish + region growth: Locked Sets", difficulty=5, fishsize=1)

class JigsawXWingRegionGrowth(JigsawFishRegionGrowth):
  def __init__(self):
    super().__init__(message="Jigsaw Fish + region growth: X-Wing", difficulty=5, fishsize=2)

class JigsawSwordfishRegionGrowth(JigsawFishRegionGrowth):
  def __init__(self):
    super().__init__(message="Jigsaw Fish + region growth: Swordfish", difficulty=5, fishsize=3)

class JigsawJellyfishRegionGrowth(JigsawFishRegionGrowth):
  def __init__(self):
    super().__init__(message="Jigsaw Fish + region growth: Jellyfish", difficulty=7, fishsize=4)
################################################################################


### Y-WING #####################################################################
def sees(puzzle, a, b):
  # two different cells see each other if they share a row, a column
  # or a region (regions as far as they are known so far)
  if a == b:
    return False
  if a[0] == b[0] or a[1] == b[1]:
    return True
  return puzzle.region_grid[a] != 0 and puzzle.region_grid[a] == puzzle.region_grid[b]


def peers_among(puzzle, cells):
  # for each of the cells: the other cells among them that it sees (as in
  # sees()). Performance: grouped by row, column and region, instead of
  # calling sees() for every pair of cells.
  grid = puzzle.region_grid.tolist()
  by_row, by_col, by_reg = {}, {}, {}
  for cell in cells:
    by_row.setdefault(cell[0], set()).add(cell)
    by_col.setdefault(cell[1], set()).add(cell)
    R = grid[cell[0]][cell[1]]
    if R != 0:
      by_reg.setdefault(R, set()).add(cell)
  peers = {}
  for cell in cells:
    seen = by_row[cell[0]] | by_col[cell[1]]
    R = grid[cell[0]][cell[1]]
    if R != 0:
      seen |= by_reg[R]
    seen.discard(cell)
    peers[cell] = seen
  return peers


class YWing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # Pivot cell with candidates {X,Y} sees two "pincer" cells with candidates
  # {X,Z} and {Y,Z}. Whichever digit the pivot gets, one of the pincers must
  # be Z, so Z can be removed from every cell that sees both pincers.
  def __init__(self):
    super().__init__(
      message="Classic Technique: Y-Wing",
      difficulty=5
    )

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    bivalue = {
      (i,j): {int(d) for d in puzzle.get_candidate_digits(i,j)}
      for i in range(n)
      for j in range(n)
      if not puzzle.is_solved(i,j) and len(puzzle.get_candidate_digits(i,j)) == 2
    }

    for pivot, pivot_digs in bivalue.items():
      # pincers: bivalue cells seeing the pivot that share exactly one digit with it
      pincers = [
        cell
        for cell, digs in bivalue.items()
        if sees(puzzle, pivot, cell) and len(digs & pivot_digs) == 1
      ]
      for k, a in enumerate(pincers):
        for b in pincers[k+1:]:
          x = bivalue[a] & pivot_digs
          y = bivalue[b] & pivot_digs
          z = bivalue[a] - pivot_digs
          if x == y or z != bivalue[b] - pivot_digs:
            continue
          z = list(z)[0]
          flag = False
          for i in range(n):
            for j in range(n):
              cell = (i,j)
              if cell in (pivot, a, b) or puzzle.is_solved(i,j):
                continue
              if puzzle.is_candidate(i,j,z) and sees(puzzle, cell, a) and sees(puzzle, cell, b):
                puzzle.unset_candidate(i,j,z)
                self.post_unset_candidate(i,j,z)
                flag = True
          if flag:
            # issue #120: the candidates of the wing
            for cell in (pivot, a, b):
              for d in bivalue[cell] if cell != pivot else pivot_digs:
                self.mark_candidate(*cell,d)
            self.message = (
              "Classic Technique: Y-Wing (pivot " + str(pivot) + " " + str(sorted(pivot_digs))
              + ", pincers " + str(a) + " " + str(sorted(bivalue[a]))
              + " and " + str(b) + " " + str(sorted(bivalue[b])) + ")"
            )
            return True

    return False
################################################################################


### XYZ-WING ###################################################################
class XYZWing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # Pivot cell with candidates {X,Y,Z} sees two "pincer" cells with candidates
  # {X,Z} and {Y,Z}. Whichever digit the pivot gets, the pivot or one of the
  # pincers must be Z, so Z can be removed from every cell that sees the
  # pivot and both pincers.
  def __init__(self):
    super().__init__(
      message="Classic Technique: XYZ-Wing",
      difficulty=5
    )

  def check_tech(self,puzzle):
    unsolved = [
      (i,j) for i in range(puzzle.puzzle_size) for j in range(puzzle.puzzle_size) if not puzzle.is_solved(i,j)
    ]
    digits = {cell: {int(d) for d in puzzle.get_candidate_digits(*cell)} for cell in unsolved}

    for pivot in unsolved:
      pivot_digs = digits[pivot]
      if len(pivot_digs) != 3:
        continue
      # pincers: bivalue cells seeing the pivot whose candidates are part of the pivot's
      pincers = [
        cell
        for cell in unsolved
        if len(digits[cell]) == 2 and digits[cell] <= pivot_digs and sees(puzzle, pivot, cell)
      ]
      for k, a in enumerate(pincers):
        for b in pincers[k+1:]:
          if digits[a] == digits[b]:
            continue
          z = list(digits[a] & digits[b])[0]
          flag = False
          for cell in unsolved:
            if cell in (pivot, a, b) or not puzzle.is_candidate(*cell,z):
              continue
            if sees(puzzle, cell, pivot) and sees(puzzle, cell, a) and sees(puzzle, cell, b):
              puzzle.unset_candidate(*cell,z)
              self.post_unset_candidate(*cell,z)
              flag = True
          if flag:
            # issue #120: the candidates of the wing
            for cell in (pivot, a, b):
              for d in digits[cell]:
                self.mark_candidate(*cell,d)
            self.message = (
              "Classic Technique: XYZ-Wing (pivot " + str(pivot) + " " + str(sorted(pivot_digs))
              + ", pincers " + str(a) + " " + str(sorted(digits[a]))
              + " and " + str(b) + " " + str(sorted(digits[b])) + ")"
            )
            return True

    return False
################################################################################


### W-WING #####################################################################
class WWing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # Two cells P and Q with the same two candidates {X,Y} that don't see each
  # other. A row, column or region that needs an X, where every cell that can
  # still be X sees P or Q: if P and Q were both X, the house would have no
  # place left for its X. So one of P and Q is Y, and Y is removed from every
  # cell that sees both.
  # With exactly two cells for X in the house this is the classic W-Wing (the
  # two cells are a strong link). The cells can also be a group, e.g. in
  # Crust of Void IV: R3C5 and R4C8 are both 14, and in row 1 the 1 can only
  # be in R1C5 or R1C7 (same region as R3C5) or in R1C8 (same column as R4C8).
  def __init__(self):
    super().__init__(
      message="Classic Technique: W-Wing",
      difficulty=5
    )

  def x_houses(self, puzzle, x):
    # houses that need an x that isn't solved yet, with the cells that can
    # still be x, and the region id for regions (None for rows and columns).
    # Regions count once they are complete or pseudo complete for x (see
    # region_is_complete_for_digit), otherwise x could still be in a cell
    # that isn't known to belong to the region yet. That check searches the
    # cells the region can reach, so it is left to check_tech, which only
    # needs it for the few houses that pass the cheap checks.
    n = puzzle.puzzle_size
    houses = [("row " + str(i), [(i,j) for j in range(n)], None) for i in range(n)]
    houses += [("column " + str(j), [(i,j) for i in range(n)], None) for j in range(n)]
    houses += [
      ("region " + str(reg_id), puzzle.get_region_coords(reg_id), reg_id)
      for reg_id in puzzle.get_regions()
    ]
    result = []
    for name, house, reg_id in houses:
      if any(puzzle.solution[cell] == x for cell in house):
        continue
      cells = [cell for cell in house if not puzzle.is_solved(*cell) and puzzle.is_candidate(*cell,x)]
      if cells:
        result.append((name, sorted(cells), reg_id))
    return result

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    bivalue = {
      (i,j): frozenset(int(d) for d in puzzle.get_candidate_digits(i,j))
      for i in range(n)
      for j in range(n)
      if not puzzle.is_solved(i,j) and len(puzzle.get_candidate_digits(i,j)) == 2
    }
    # peers[cell]: the cells that cell sees (see sees())
    peers = peers_among(puzzle, [(i,j) for i in range(n) for j in range(n)])
    pairs = [
      (p, q)
      for p, q in itertools.combinations(sorted(bivalue), 2)
      if bivalue[p] == bivalue[q] and q not in peers[p]
    ]
    if not pairs:
      return False

    houses = {}
    # (x, reg_id) -> whether the region is (pseudo) complete for x
    complete = {}
    for p, q in pairs:
      for x in sorted(bivalue[p]):
        y = min(bivalue[p] - {x})
        if x not in houses:
          houses[x] = self.x_houses(puzzle, x)
        for name, cells, reg_id in houses[x]:
          # (p and q can't be among the cells: neither of them sees itself or the other)
          if not all(cell in peers[p] or cell in peers[q] for cell in cells):
            continue
          if reg_id is not None:
            if (x, reg_id) not in complete:
              complete[(x, reg_id)] = region_is_complete_for_digit(puzzle, reg_id, x)
            if not complete[(x, reg_id)]:
              continue
          flag = False
          for i in range(n):
            for j in range(n):
              cell = (i,j)
              if cell in (p, q) or puzzle.is_solved(i,j) or not puzzle.is_candidate(i,j,y):
                continue
              if cell in peers[p] and cell in peers[q]:
                puzzle.unset_candidate(i,j,y)
                self.post_unset_candidate(i,j,y)
                flag = True
          if flag:
            # issue #120: the candidates of the wing: both digits of P and Q,
            # and the places of x in the house
            for cell in (p, q):
              for d in bivalue[p]:
                self.mark_candidate(*cell,d)
            self.mark_candidates(puzzle,cells,x)
            self.message = (
              "Classic Technique: W-Wing (" + str(p) + " and " + str(q) + " are both "
              + str(sorted(bivalue[p])) + "; in " + name + " the " + str(x)
              + " can only be in " + ", ".join(str(cell) for cell in cells)
              + ", which all see one of them, so they can't both be " + str(x)
              + ": one of them is " + str(y) + ")"
            )
            return True

    return False
################################################################################


### X-CHAINS ###################################################################
def can_be_d(puzzle, cell, d):
  return puzzle.solution[cell] == d or (not puzzle.is_solved(*cell) and puzzle.is_candidate(*cell,d))


def region_is_complete_for_digit(puzzle, reg_id, d):
  # A complete region holds its d. An incomplete region still needs a d too:
  # if none of the cells it can still reach can be d, its d must be among its
  # current cells, so for d it is "pseudo complete".
  region = puzzle.get_region_coords(reg_id)
  if puzzle.is_complete_region(reg_id):
    return True
  # (the cells 1 to puzzle_size-len(region) steps away, and the cells that
  # can_be_d(), as bitmasks)
  reachable = cells_within_n_steps_mask(puzzle, reg_id, puzzle.puzzle_size-len(region))
  places, solved = digit_masks(puzzle)
  return not reachable & (places[d] | solved[d])


def strong_link_houses(puzzle, d):
  n = puzzle.puzzle_size
  # houses where d is not solved yet and has exactly two candidate cells left:
  # one of the two cells must be d (a "strong link").
  # Regions count once they are complete or pseudo complete for d (see
  # region_is_complete_for_digit), otherwise d could still be in a cell
  # that isn't known to belong to the region yet.
  # Performance: a bitmask of cells per house and digit instead of looking at
  # each cell of each house
  places, solved = (masks[d] for masks in digit_masks(puzzle))
  row = (1 << n) - 1
  column = sum(1 << n*i for i in range(n))
  houses = [row << n*i for i in range(n)] + [column << j for j in range(n)]
  found = [house & places for house in houses if not house & solved]
  for reg_id in puzzle.get_regions():
    region = cells_to_mask(puzzle.get_region_coords(reg_id))
    # cheap checks first: the reach search is only needed for a possible strong link
    if (region & places).bit_count() == 2 and not region & solved:
      if region_is_complete_for_digit(puzzle, reg_id, d):
        found.append(region & places)
  return [tuple(sorted(mask_to_cells(cells))) for cells in found if cells.bit_count() == 2]


def format_chain(chain):
  # e.g. (0,1)=(0,5)-(3,5)=(3,2): "=" strong link, "-" weak link
  text = "(" + str(chain[0][0]) + "," + str(chain[0][1]) + ")"
  for k, cell in enumerate(chain[1:]):
    text += ("=" if k % 2 == 0 else "-") + "(" + str(cell[0]) + "," + str(cell[1]) + ")"
  return text


class XChain(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # A chain of cells for one digit d, with links that alternate between
  # strong (the two cells are the only places for d in a row, column or
  # complete region: one of them is d) and weak (the two cells see each other:
  # at most one of them is d). It starts and ends with a strong link.
  # If the first cell isn't d, the next one is, so the one after isn't, ...
  # so the last cell is d. So the first or the last cell is d, and d can be
  # removed from every cell that sees both ends.
  # min_links/max_links: the number of links in the chain (always odd).
  # With 3 links, these are the skyscraper, the 2-string kite, the turbot fish etc.
  def __init__(self,message,difficulty,min_links,max_links=None):
    super().__init__(message=message,difficulty=difficulty)
    self.base_message = message
    self.min_links = min_links
    self.max_links = max_links

  def find_chains(self, puzzle, d):
    # shortest chains from every start cell (breadth-first search);
    # a state is (cell, whether the last link was strong)
    cells = [
      (i,j) for i in range(puzzle.puzzle_size) for j in range(puzzle.puzzle_size)
      if not puzzle.is_solved(i,j) and puzzle.is_candidate(i,j,d)
    ]
    strong = {cell: set() for cell in cells}
    for a, b in strong_link_houses(puzzle, d):
      strong[a].add(b)
      strong[b].add(a)
    weak = peers_among(puzzle, cells)

    chains = []
    for start in cells:
      parent = {}
      frontier = []
      for nxt in sorted(strong[start]):
        parent[(nxt,True)] = (start,None)
        frontier.append((nxt,True))
      n_links = 1
      while frontier and (self.max_links is None or n_links <= self.max_links):
        if n_links % 2 == 1 and n_links >= self.min_links:
          for state in frontier:
            end = state[0]
            if end == start:
              continue
            chain = [end]
            while state[0] != start or state[1] is not None:
              state = parent[state]
              chain.append(state[0])
            chains.append(chain[::-1])
        next_frontier = []
        for cell, last_strong in frontier:
          neighbours = weak[cell] if last_strong else strong[cell]
          for nxt in sorted(neighbours):
            state = (nxt, not last_strong)
            if state not in parent and nxt != start:
              parent[state] = (cell, last_strong)
              next_frontier.append(state)
        frontier = next_frontier
        n_links += 1
    return chains

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    for d in range(1,n+1):
      chains = sorted(self.find_chains(puzzle, d), key=len)
      for chain in chains:
        first, last = chain[0], chain[-1]
        flag = False
        for i in range(n):
          for j in range(n):
            cell = (i,j)
            if cell in (first, last) or puzzle.is_solved(i,j) or not puzzle.is_candidate(i,j,d):
              continue
            if sees(puzzle, cell, first) and sees(puzzle, cell, last):
              puzzle.unset_candidate(i,j,d)
              self.post_unset_candidate(i,j,d)
              flag = True
        if flag:
          # issue #120: the candidates of the chain
          self.mark_candidates(puzzle,chain,d)
          self.message = (
            self.base_message + " (digit " + str(d) + ", " + str(len(chain)-1)
            + " links: " + format_chain(chain) + ")"
          )
          return True
    return False


class ShortXChain(XChain):
  def __init__(self):
    super().__init__(
      message="Classic Technique: X-Chain",
      difficulty=5,
      min_links=3,
      max_links=3
    )


class LongXChain(XChain):
  def __init__(self):
    super().__init__(
      message="Classic Technique: Long X-Chain",
      difficulty=7,
      min_links=5
    )
################################################################################


### FINNED X-WING ##############################################################
class FinnedXWing(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # For a digit d (shown here for rows, columns work the same way):
  # base row A has d only in two columns (the cover columns); base row B has
  # d in one or both cover columns plus extra cells outside them (the fins).
  # If no fin is d, it's an X-Wing and d is removed from the rest of the cover
  # columns. If a fin is d, every cell that sees it can't be d. So d can be
  # removed from any cell in a cover column (outside the base rows) that sees
  # every fin. (This also covers "sashimi" X-Wings, where row B has only one
  # of the cover columns.)
  def __init__(self):
    super().__init__(
      message="Classic Technique: Finned X-Wing",
      difficulty=5
    )

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    places = candidate_tables(puzzle)[0]
    row = (1 << n) - 1
    col = sum(1 << (n*i) for i in range(n))
    
    for by_row in (True, False):
      line_name = "rows" if by_row else "columns"
      def cell(line, pos):
        return (line,pos) if by_row else (pos,line)

      for d in range(1,n+1):
        # (read as bitmasks, see candidate_tables; nothing changes before
        # returning)
        if by_row:
          lines = [places[d] >> (n*line) & row for line in range(n)]
        else:
          lines = [places[d] >> line & col for line in range(n)]
        if not any(mask.bit_count() == 2 for mask in lines):
          continue
        positions = {
          line: {pos for pos in range(n) if mask >> (pos if by_row else n*pos) & 1}
          for line,mask in enumerate(lines)
        }
        for a in range(n):
          if len(positions[a]) != 2:
            continue
          cover = positions[a]
          for b in range(n):
            if b == a:
              continue
            fins = positions[b] - cover
            if not fins or not (positions[b] & cover):
              continue
            fin_cells = [cell(b,f) for f in sorted(fins)]
            flag = False
            for pos in sorted(cover):
              for line in range(n):
                if line in (a,b):
                  continue
                target = cell(line,pos)
                if puzzle.is_solved(*target) or not puzzle.is_candidate(*target,d):
                  continue
                if all(sees(puzzle, target, fin) for fin in fin_cells):
                  puzzle.unset_candidate(*target,d)
                  self.post_unset_candidate(*target,d)
                  flag = True
            if flag:
              # issue #120: the candidates of the X-Wing and its fins
              self.mark_candidates(puzzle,[cell(a,pos) for pos in positions[a]] + [cell(b,pos) for pos in positions[b]],d)
              self.message = (
                "Classic Technique: Finned X-Wing (digit " + str(d) + ", base "
                + line_name + " " + str(a) + " and " + str(b)
                + ", cover " + ("columns " if by_row else "rows ") + str(sorted(cover))
                + ", fin(s) " + ", ".join(str(f) for f in fin_cells) + ")"
              )
              return True

    return False
################################################################################















# Naked Quads

class NakedQuads(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self):
    super().__init__(
      message="Classic technique: naked quads",
      difficulty=5
    )

  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    # four cells of a row, column or region with only four candidates between
    # them: those four digits go there and nowhere else in the row, column or
    # region. E.g. Crust of Void III: R1C8, R2C8, R8C8 and R9C8 are all 6789.
    houses = [[(i,j) for j in range(n)] for i in range(n)]
    houses += [[(i,j) for i in range(n)] for j in range(n)]
    houses += [sorted(puzzle.get_region_coords(reg_id)) for reg_id in puzzle.get_regions()]
    for cells in houses:
      # only cells with 2 to 4 candidates can be part of a quad
      cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in cells}
      free = [cell for cell in cells if 1 < len(cands[cell]) <= 4]
      for quad in itertools.combinations(free,4):
        digits = cands[quad[0]] | cands[quad[1]] | cands[quad[2]] | cands[quad[3]]
        if len(digits) != 4:
          continue
        flag = False
        for cell in cells:
          if cell in quad:
            continue
          for d in sorted(digits & set(puzzle.get_candidate_digits(*cell))):
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True
        if flag:
          # issue #120: the candidates of the quad
          for d in digits:
            self.mark_candidates(puzzle,quad,d)
          return True
    return False




# Naked Quints and bigger

class NakedSubsets(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # (issue #91) reads the candidates and the regions only
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self,size,difficulty):
    # size: 5 or more cells (pairs to quads are NakedDoubles, NakedTriples, NakedQuads)
    super().__init__(
      message="Classic technique: naked subsets of " + str(size) + " cells",
      difficulty=difficulty
    )
    self.size = size

  def check_tech(self,puzzle):
    # k cells of a row, column or region with only k candidates between them:
    # those k digits go there and nowhere else in the row, column or region,
    # as for naked quads. In rows, columns and complete regions this is the
    # other side of a hidden subset of the remaining cells, which is found
    # first; in a region that isn't complete yet it isn't (issue #129, h4nv):
    # e.g. a region of 8 cells where R1C7, R3C7, R4C7 (28 at the top of C7
    # with R2C7 = 9: 478 or 568) and R2C8, R2C9 (20 on the right of R2: 47 or
    # 56) only have 4-8 between them: R1C8 and R1C9 can't be 4-8.
    k = self.size
    n = puzzle.puzzle_size
    houses = [("row " + str(i), [(i,j) for j in range(n)]) for i in range(n)]
    houses += [("column " + str(j), [(i,j) for i in range(n)]) for j in range(n)]
    houses += [("region " + str(reg_id), sorted(puzzle.get_region_coords(reg_id))) for reg_id in puzzle.get_regions()]
    for name,cells in houses:
      cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in cells if not puzzle.is_solved(*cell)}
      # with k free cells or fewer there is no other cell to remove digits from
      if len(cands) <= k:
        continue
      free = [cell for cell in cands if 1 < len(cands[cell]) <= k]
      for subset in itertools.combinations(free,k):
        digits = set().union(*(cands[cell] for cell in subset))
        if len(digits) != k:
          continue
        flag = False
        for cell in cands:
          if cell in subset:
            continue
          for d in sorted(digits & cands[cell]):
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            flag = True
        if flag:
          self.message = (
            "Classic technique: naked subset: in " + name + " the cells "
            + ", ".join(str(cell) for cell in subset) + " only have the digits "
            + format_digits(digits) + " between them"
          )
          # issue #120: the candidates of the subset
          for d in digits:
            self.mark_candidates(puzzle,subset,d)
          return True
    return False


# Hidden Pairs / Triples / Quads

HIDDEN_SUBSET_NAMES = {2: "pair", 3: "triple", 4: "quad"}

class HiddenSubsets(Technique):
  # only candidates, digits and killer combos: skipped once all digits are solved
  only_digits = True

  # reads the regions too: complete regions are houses, as for hidden singles (issue #91)
  watches = ("n_candidate_changes","n_region_cell_changes")

  def __init__(self,size,difficulty):
    # size: 2 (pairs), 3 (triples) or 4 (quads)
    super().__init__(
      message="Classic technique: hidden " + HIDDEN_SUBSET_NAMES[size] + "s",
      difficulty=difficulty
    )
    self.size = size

  def check_tech(self,puzzle):
    # k digits of a row, column or complete region that can only go in the same
    # k cells: these cells are those k digits, so their other candidates are
    # removed. E.g. X-Chain BOSS (issue #22): in row 7
    # the 6 and the 9 can only be in R7C8 and R7C9, so these two cells lose
    # their 3, 4 and 7 (a naked subset of the row's 5 other free cells, too
    # big for the naked techniques).
    # Only houses that must have every digit: a region that isn't complete yet
    # can still get a digit from a cell that joins it later (see HiddenSingles).
    n = puzzle.puzzle_size
    k = self.size
    houses = [("row " + str(i), [(i,j) for j in range(n)]) for i in range(n)]
    houses += [("column " + str(j), [(i,j) for i in range(n)]) for j in range(n)]
    houses += [
      ("region " + str(reg_id), sorted(puzzle.get_region_coords(reg_id)))
      for reg_id in puzzle.get_regions()
      if puzzle.is_complete_region(reg_id)
    ]
    # Performance: the arrays are read once as lists (nothing changes before
    # returning), and the places of a digit are a bitmask over the house's
    # free cells
    solution = puzzle.solution.tolist()
    candidates = puzzle.candidates.tolist()
    for name,cells in houses:
      free = [(i,j) for i,j in cells if not solution[i][j] > 0]
      # with k free cells or fewer there is nothing else in them to remove
      if len(free) <= k:
        continue
      # digit -> the cells it can still go in (digits solved in the house have none)
      places = [0]*(n+1)
      for idx,(i,j) in enumerate(free):
        for d0,is_cand in enumerate(candidates[i][j]):
          if is_cand:
            places[d0+1] |= 1 << idx
      # a digit with more than k places can't be part of one
      digits = [d for d in range(1,n+1) if places[d] and places[d].bit_count() <= k]
      for subset in itertools.combinations(digits,k):
        subset_mask = 0
        for d in subset:
          subset_mask |= places[d]
        if subset_mask.bit_count() != k:
          continue
        subset_cells = {cell for idx,cell in enumerate(free) if subset_mask >> idx & 1}
        cands = {cell: set(puzzle.get_candidate_digits(*cell)) for cell in subset_cells}
        removed = False
        for cell in sorted(subset_cells):
          for d in sorted(cands[cell] - set(subset)):
            puzzle.unset_candidate(*cell,d)
            self.post_unset_candidate(*cell,d)
            removed = True
        if removed:
          self.message = (
            "Classic technique: hidden " + HIDDEN_SUBSET_NAMES[k] + ": in " + name
            + " the digits " + format_digits(subset) + " can only be in "
            + ", ".join(str(cell) for cell in sorted(subset_cells))
          )
          # issue #120: the candidates of the subset
          for d in subset:
            self.mark_candidates(puzzle,sorted(subset_cells),d)
          return True
    return False
