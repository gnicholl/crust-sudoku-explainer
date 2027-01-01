
import gc
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from collections import deque
from operator import attrgetter, itemgetter

from src.puzzleinput import DEFAULT_DOT_VALUES, parse_dot, standard_boxes as standard_box_cells


# helpers ######################################################################

ALL_DIGITS = tuple()

# drawing (CrustPuzzle.draw): where in its cell a candidate dot is (digits 1-3
# in the top row, ...), and the colours that mark what the last step changed
CANDIDATE_OFFSETS = (-0.25,0,0.25)
HIGHLIGHT_NEW = "#15a046"       # new digits and region borders
HIGHLIGHT_REMOVED = "#e02424"   # removed candidates
HIGHLIGHT_INVOLVED = "#f08c00"  # cells that joined a region, and what a step is based on:
                                # clues (circled), solved digits, cages (dashed)
HIGHLIGHT_PATTERN = HIGHLIGHT_NEW  # candidates of a pattern (locked candidates, fish, wings ...)
# region colours: tab20 without its oranges, greens and reds (indices 2-7),
# so that the marks above stand out from every region, and the lighter blues
# and purples of tab20b (the darkest ones hide the black candidate dots), so
# that up to 20 regions of 2+ cells have different colours
REGION_PALETTE = (
  tuple(c for k,c in enumerate(plt.colormaps['tab20'].colors) if not 2 <= k <= 7)
  + tuple(c for k,c in enumerate(plt.colormaps['tab20b'].colors) if 1 <= k <= 3 or k >= 17)
)
def cage_outline(cells,inset=0.12):
  # the outline of a cage, drawn inside its cells: (x0,y0,x1,y1) of each line,
  # x is the column and y the row (as in the grid drawing)
  cells = set(cells)
  lines = []

  def end(cell,along,outside,sign):
    # where a side of the cell ends in direction along (sign -1 or +1): at the
    # inset corner if the cage turns there, beyond the cell edge where an
    # inner corner meets the next line, else at the cell edge
    nxt = (cell[0]+along[0],cell[1]+along[1])
    diag = (nxt[0]+outside[0],nxt[1]+outside[1])
    if nxt not in cells:
      return sign*(0.5-inset)
    if diag in cells:
      return sign*(0.5+inset)
    return sign*0.5

  for i,j in cells:
    if (i-1,j) not in cells:
      y = i-0.5+inset
      lines.append((j+end((i,j),(0,-1),(-1,0),-1),y,j+end((i,j),(0,1),(-1,0),1),y))
    if (i+1,j) not in cells:
      y = i+0.5-inset
      lines.append((j+end((i,j),(0,-1),(1,0),-1),y,j+end((i,j),(0,1),(1,0),1),y))
    if (i,j-1) not in cells:
      x = j-0.5+inset
      lines.append((x,i+end((i,j),(-1,0),(0,-1),-1),x,i+end((i,j),(1,0),(0,-1),1)))
    if (i,j+1) not in cells:
      x = j+0.5-inset
      lines.append((x,i+end((i,j),(-1,0),(0,1),-1),x,i+end((i,j),(1,0),(0,1),1)))
  return lines

SIDE_COORDS = {}
# (side,i) -> picks the entries of the row's/column's cells from
# CrustPuzzle.cell_changes, see CrustPuzzle.found_nothing
LINE_PICKER = {}
ALL_CELLS = []
CELL_BIT = {}

def set_globals(n):
  # The lists and dicts are changed in place, not replaced: other modules
  # import them by name (from src.crustpuzzle.crustpuzzle import ALL_CELLS)
  # and would keep the old ones otherwise (issue #66).
  global ALL_DIGITS
  
  ALL_DIGITS = tuple(range(1,n+1))

  # the cells of each row/column, listed from the given side's edge inwards
  SIDE_COORDS.clear()
  for _i in range(n):
    SIDE_COORDS[("bottom",_i)] = tuple((n-1-j,_i) for j in range(n))
    SIDE_COORDS[("top",_i)] = tuple((j,_i) for j in range(n))
    SIDE_COORDS[("left",_i)] = tuple((_i,j) for j in range(n))
    SIDE_COORDS[("right",_i)] = tuple((_i,n-1-j) for j in range(n))
  
  LINE_PICKER.clear()
  LINE_PICKER.update({key: cell_picker(cells,n) for key,cells in SIDE_COORDS.items()})

  # cells as bits of an int (cell (i,j) -> bit n*i+j), used to store sets of
  # cells compactly where performance matters
  ALL_CELLS[:] = [(i,j) for i in range(n) for j in range(n)]
  CELL_BIT.clear()
  CELL_BIT.update({cell: 1 << (n*cell[0] + cell[1]) for cell in ALL_CELLS})

def cell_picker(cells,n):
  # picks the entries of the cells (at least two) from CrustPuzzle.cell_changes
  return itemgetter(*(n*i + j for i,j in cells))

def cells_to_mask(cells):
  mask = 0
  for c in cells:
    mask |= CELL_BIT[c]
  return mask

def mask_to_cells(mask):
  # only visits the bits that are set
  cells = set()
  while mask:
    lowest = mask & -mask
    cells.add(ALL_CELLS[lowest.bit_length() - 1])
    mask ^= lowest
  return cells

ROMAN_TO_INT = {
  "III": 3,
  "IV": 4,
  "V": 5,
  "VI": 6,
  "VII": 7,
  "VIII": 8,
  "IX": 9,
  "X": 10,
  "XI": 11,
  "XII": 12,
  "XIII": 13,
  "XIV": 14,
  "XV": 15,
  "XVI": 16,
  "XVII": 17,
}
INT_TO_ROMAN = {v: k for k, v in ROMAN_TO_INT.items()}
  

################################################################################

SPIRE_CHANGES = attrgetter("n_changes")

class PuzzleContradiction(Exception):
  # raised when the puzzle reaches a state that no solution can have,
  # e.g. a spire whose minimum height is larger than its maximum height.
  # On the real puzzle this means the clues have no solution; inside a
  # trial & error copy it means the assumption that was tried is wrong.
  pass

# CrustPuzzle class ############################################################

class CrustPuzzle:
  def __init__(
    self,
    top=None,bottom=None,left=None,right=None,
    givens=None,
    puzzle_size=9,
    given_borders=[],
    standard_boxes=False,
    two_cell=[],
    max_last_resorts=100
  ):
    
    # size of the puzzle
    self.puzzle_size = puzzle_size
    set_globals(puzzle_size)
    self.house_sum = sum(range(puzzle_size+1))
    
    # default parameter values
    if top is None:
      top = [0]*puzzle_size
    if bottom is None:
      bottom = [0]*puzzle_size
    if left is None:
      left = [0]*puzzle_size
    if right is None:
      right = [0]*puzzle_size
    if givens is None:
      givens = "0"*puzzle_size*puzzle_size
    
    # change counters (issue #91): a technique whose check only reads the
    # candidates (or only the regions) remembers the counters when it found
    # nothing, and skips its check until one of them moved (see
    # Technique.watches). Every change of the candidates or the solution
    # counts in n_candidate_changes; every change of the regions, the cell
    # connections or the disconnected regions in n_region_changes.
    # Every solved digit also counts in n_solution_changes (issue #96), for a
    # technique that reads the solution but not the other candidates.
    self.n_candidate_changes = 0
    self.n_solution_changes = 0
    self.n_region_changes = 0
    # counts only the changes of which cells a region has (every one of them
    # counts in n_region_changes too): most changes of n_region_changes only
    # disconnect regions, which doesn't matter to the digits in a region
    self.n_region_cell_changes = 0
    # cell (n*i+j) -> n_candidate_changes when its candidates or its
    # solution changed last
    self.cell_changes = [0]*(puzzle_size*puzzle_size)
    # see found_nothing
    self._without_finds = {}

    # puzzle states
    self.candidates = np.ones((puzzle_size,puzzle_size,puzzle_size),dtype=int)
    self.solution = np.zeros((puzzle_size,puzzle_size),dtype=int)
    self.regions = []
    self.final_regions = []
    self.region_grid = np.zeros((puzzle_size,puzzle_size),dtype=int)
    self.region_candidates = np.ones((puzzle_size,puzzle_size,puzzle_size),dtype=int)
    self.cell_connections = np.zeros((puzzle_size,puzzle_size,puzzle_size,puzzle_size),dtype=int)
    # get_avail_neighs/get_connected_neighs results, valid as long as
    # cell_connections is neither changed nor replaced (see _neigh_cache_for)
    self._neigh_cache = {}
    self._neigh_cache_owner = None
    # get_candidate_digits results, valid as long as candidates is neither
    # changed nor replaced
    self._cand_cache = {}
    self._cand_cache_owner = None
    # see is_solved
    self._solution_list = None
    self._solution_owner = None
    # disconnected_masks table, kept up to date as connections change
    self._disc_masks = None
    self._disc_masks_owner = None
    self.disregions = []
    # region -> regions it is disconnected from, built from disregions when
    # needed (see _disregion_index_for)
    self._disregion_index = None
    self._disregion_index_owner = None
    # see path_queries()
    self._path_queries = None
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
    self.last_resorts_used = 0
    self.max_last_resorts = max_last_resorts
    
    # once puzzle solver is finished, will store if unique solution is found
    self.digits_unique = None
    self.regions_unique = None
    
    # crust clues
    self.top = top
    self.bottom = bottom
    self.left = left
    self.right = right
    
    # minimum height of each spire
    self.top_min = [self.min_cells(top[i]) if top[i]>0 else 0 for i in range(puzzle_size)]
    self.left_min = [self.min_cells(left[i]) if left[i]>0 else 0  for i in range(puzzle_size)]
    self.right_min = [self.min_cells(right[i]) if right[i]>0 else 0  for i in range(puzzle_size)]
    self.bottom_min = [self.min_cells(bottom[i]) if bottom[i]>0 else 0  for i in range(puzzle_size)]
    
    # maximum height of each spire
    self.top_max = [self.max_cells(top[i]) if top[i]>0 else 0  for i in range(puzzle_size)]
    self.left_max = [self.max_cells(left[i]) if left[i]>0 else 0  for i in range(puzzle_size)]
    self.right_max = [self.max_cells(right[i]) if right[i]>0 else 0  for i in range(puzzle_size)]
    self.bottom_max = [self.max_cells(bottom[i]) if bottom[i]>0 else 0  for i in range(puzzle_size)]
    
    # dictionary of all spires
    self.spires = {}
    for side in ["top","left","right","bottom"]:
      for i in range(puzzle_size):
        if self.get_clue(side,i)>0:

          thecoords = self.get_side_coords(side,i)
          self.spires[(side,i)] = Spire(
            clue=self.get_clue(side,i),
            cells=[
              thecoords[i]
              for i in range(self.get_max(side,i))
            ],
            cell_candidates=[
              self.get_candidate_digits(*thecoords[i])
              for i in range(self.get_max(side,i))
            ],
            min_len=self.get_min(side,i),
            max_len=self.get_max(side,i),
            puzzle_size=puzzle_size
          )
  
    # cells are connected to themselves
    for i in range(puzzle_size):
      for j in range(puzzle_size):
        self.cell_connections[i,j,i,j] = 1
        
    # cells must be disconnected if n or more steps away
    # (all pairs of cells at once, as this also runs for every trial & error copy)
    rows = np.arange(puzzle_size)
    distance = (
      abs(rows[:,None,None,None] - rows[None,None,:,None])
      + abs(rows[None,:,None,None] - rows[None,None,None,:])
    )
    self.cell_connections[distance >= puzzle_size] = -1
    # (connections changed directly, not with set_disconnected)
    self._disc_masks_owner = None
                
    # "solve" given digits
    self.given_digits = givens
    givens = [[int(givens[i+puzzle_size*j]) for i in range(puzzle_size)] for j in range(puzzle_size)]
    for i in range(puzzle_size):
      for j in range(puzzle_size):
        if givens[i][j]>0:
          self.solve_digit(i,j,givens[i][j])
          
    # issue #137: with given_borders=1 the regions are the boxes of a classic
    # sudoku. They are set up here as complete regions, disconnected from each
    # other and final, so no region building technique has anything to do.
    if standard_boxes:
      box_ids = []
      for box in standard_box_cells(puzzle_size):
        self.add_region(box)
        box_ids.append(int(self.region_grid[box[0]]))
      for reg1, reg2 in itertools.combinations(box_ids, 2):
        self.disconnect_regions(reg1, reg2)
      self.set_final_regions(box_ids)

    # initially, each cell is defined as its own region
    for i in range(puzzle_size):
      for j in range(puzzle_size):
        if self.region_grid[i,j]==0:
          self.add_region(set([(i,j)]))
          
    # apply given border clues
    for pair in given_borders:
      self.disconnect_regions(
        self.region_grid[pair[0]],
        self.region_grid[pair[1]]
      )
      
    # two-cell constraints
    self.two_cell_constraints = {}
    self.two_cell_constraints['>'] = []
    self.two_cell_constraints['o'] = []
    self.two_cell_constraints['*'] = []
    self.two_cell_constraints['+'] = []
    for item in two_cell:
      item[0] = item[0].strip()
      
      if item[0]=='>':
        self.two_cell_constraints['>'].append([item[1],item[2]])
        
      elif item[0]=='<':
        self.two_cell_constraints['>'].append([item[2],item[1]])
        
      elif parse_dot(item[0]):
        # kropki dots, with their difference ('o') or ratio ('*')
        symbol, value = parse_dot(item[0])
        self.two_cell_constraints[symbol].append([item[1],item[2],value])
        
      elif item[0].upper() in ROMAN_TO_INT.keys():
        if ROMAN_TO_INT[item[0].upper()] > (2*puzzle_size - 1):
          raise ValueError("two-cell sum for a " + str(puzzle_size) + "x" + str(puzzle_size) + " puzzle must be <= " + str(2*puzzle_size - 1))
        self.two_cell_constraints['+'].append([item[1],item[2],ROMAN_TO_INT[item[0].upper()]])
        
      else:
        raise ValueError("two-cell constraints must be one of '>','<','o','*', or roman numeral between 'III' and 'XVII'")
          
  def min_cells(self,clue):
    if clue==0:
      return 0
    
    all_digs = list(range(self.puzzle_size,0,-1))
    res = 1
    for i in range(0,self.puzzle_size):
      if clue > builtins.sum(all_digs[0:(i+1)]):
        res = res + 1
    return res
    
  def max_cells(self,clue):
    all_digs = list(range(1,self.puzzle_size+1))
    res = 0
    for i in range(0,self.puzzle_size):
      if clue >= builtins.sum(all_digs[0:(i+1)]):
        res = res + 1
    return res
  
  def one_step_from(self,i,j):
    res = []
    if (i-1>=0):
      res.append((i-1,j))
    if (i+1<self.puzzle_size):
      res.append((i+1,j))
    if (j-1>=0):
      res.append((i,j-1))
    if (j+1<self.puzzle_size):
      res.append((i,j+1))
    return res
    
  def cleanup_disregions(self):
    # removes the pairs of disconnected regions that have an empty region
    # (each one counts as a change). Performance: one pass over the pairs,
    # instead of one per empty region; the pairs that are kept stay in
    # their order, in the same list.
    empty = {R for R in range(1,len(self.regions)+1) if not self.regions[R-1]}
    if not empty:
      return
    kept = [pair for pair in self.disregions if pair.isdisjoint(empty)]
    n_removed = len(self.disregions) - len(kept)
    if n_removed:
      self.disregions[:] = kept
      # Performance: the empty regions are taken out of the index instead of
      # building it again (the other regions stay in their order)
      index = self._disregion_index
      if index is not None and self._disregion_index_owner is self.disregions:
        for R in empty:
          for S in index.pop(R,()):
            if S not in empty:
              index[S].remove(R)
      self.n_region_changes += n_removed
            
  # change counter of the spires (issue #94): every change of a spire's
  # height or killer combos, see Spire.n_changes and Technique.watches
  @property
  def n_spire_changes(self):
    return sum(map(SPIRE_CHANGES,self.spires.values()))

  def get_regions(self):
    # Performance: asked very often, so the list is kept until the cells of a
    # region change. Returns a copy, so callers may change it.
    kept = self.__dict__.get("_region_ids")
    if kept is None or kept[0] != self.n_region_cell_changes:
      kept = self._region_ids = (
        self.n_region_cell_changes,
        [R for R,coords in enumerate(self.regions,1) if coords],
      )
    return kept[1].copy()
  
  def region_masks(self):
    # region id -> its cells as a bitmask, for all regions. Kept like
    # get_regions(). Callers must not change it.
    kept = self.__dict__.get("_region_masks")
    if kept is None or kept[0] != self.n_region_cell_changes:
      kept = self._region_masks = (
        self.n_region_cell_changes,
        {R: cells_to_mask(coords) for R,coords in enumerate(self.regions,1) if coords},
      )
    return kept[1]

  def get_region_coords(self,reg_id):
    return self.regions[reg_id-1]
  
  def get_big_regions(self):
    return [
      R
      for R in self.get_regions()
      if len(self.get_region_coords(R)) > 1
    ]
    
  def get_onecell_regions(self):
    return [
      R
      for R in self.get_regions()
      if len(self.get_region_coords(R)) == 1
    ]    
  
  def get_freg_index(self,reg_id):
    return self.final_regions.index(reg_id)
  
  def is_complete_region(self,reg_id):
    return len(self.get_region_coords(reg_id))==self.puzzle_size
  
  def get_completed_regions(self):
    # (kept like get_regions())
    kept = self.__dict__.get("_completed_regions")
    if kept is None or kept[0] != self.n_region_cell_changes:
      n = self.puzzle_size
      kept = self._completed_regions = (
        self.n_region_cell_changes,
        [R for R,coords in enumerate(self.regions,1) if len(coords)==n],
      )
    return kept[1].copy()

  def all_digits_solved(self):
    # every cell has its digit: only the regions can still be missing
    # (Performance: asked before every technique, so the answer is kept until
    # a digit is solved)
    kept = self.__dict__.get("_all_digits_solved")
    if kept is None or kept[0] != self.n_solution_changes:
      kept = self._all_digits_solved = (self.n_solution_changes, bool((self.solution > 0).all()))
    return kept[1]

  def all_regions_complete(self):
    # every cell is in a region of n cells: all regions are found (issue #120)
    # (Performance: kept like all_digits_solved(), until the cells of a region change)
    kept = self.__dict__.get("_all_regions_complete")
    if kept is None or kept[0] != self.n_region_cell_changes:
      complete = all(len(coords) in (0,self.puzzle_size) for coords in self.regions) and bool(self.region_grid.all())
      kept = self._all_regions_complete = (self.n_region_cell_changes, complete)
    return kept[1]
  
  def get_clue(self,side,i):
    if not (0<=i<self.puzzle_size):
      return 0
    if side=="bottom":
      return self.bottom[i]
    if side=="top":
      return self.top[i]
    if side=="left":
      return self.left[i]
    if side=="right":
      return self.right[i]
    
  def get_side_coords(self,side,i):
    # called millions of times: copy the list from the table instead of building it
    coords = SIDE_COORDS.get((side,i))
    n = self.puzzle_size
    if coords is not None:
      return list(coords)
    if side=="bottom":
      return [(n-1-j,i) for j in range(n)]
    if side=="top":
      return [(j,i) for j in range(n)]
    if side=="left":
      return [(i,j) for j in range(n)]
    if side=="right":
      return [(i,n-1-j) for j in range(n)]
    
  def side_coords(self,side,i):
    # get_side_coords() as a tuple that isn't copied, for callers that only
    # read it (millions of calls, e.g. in BlindSpotMax)
    coords = SIDE_COORDS.get((side,i))
    if coords is not None:
      return coords
    return tuple(self.get_side_coords(side,i))

  def get_side_head_regions(self,side):
    head_regions = set()
    for i in range(self.puzzle_size):
      thecoords = self.side_coords(side,i)
      if self.region_grid[thecoords[0]] > 0:
        head_regions.add(self.region_grid[thecoords[0]])
    return head_regions
  
  def get_region_spire_ids(self,reg_id,side):
    # Performance: the spires of all regions are looked up at once and kept
    # until the cells of a region change
    kept = self.__dict__.get("_region_spire_ids")
    if kept is None or kept[0] != self.n_region_cell_changes:
      kept = self._region_spire_ids = (self.n_region_cell_changes,{})
    by_region = kept[1].get(side)
    if by_region is None:
      grid = self.region_grid.tolist()
      by_region = kept[1][side] = {}
      for i in range(self.puzzle_size):
        if self.get_clue(side,i)>0:
          r,c = self.side_coords(side,i)[0]
          by_region.setdefault(grid[r][c],[]).append((side,i))
    return list(by_region.get(reg_id,()))
    
  def get_minmax(self, side,i):
    if side=="bottom":
      return [self.bottom_min[i],self.bottom_max[i]]
    if side=="top":
      return [self.top_min[i],self.top_max[i]]
    if side=="left":
      return [self.left_min[i],self.left_max[i]]
    if side=="right":
      return [self.right_min[i],self.right_max[i]]
    
  def get_min(self, side,i):
    if side=="bottom":
      return self.bottom_min[i]
    if side=="top":
      return self.top_min[i]
    if side=="left":
      return self.left_min[i]
    if side=="right":
      return self.right_min[i]
    
  def get_max(self, side,i):
    if side=="bottom":
      return self.bottom_max[i]
    if side=="top":
      return self.top_max[i]
    if side=="left":
      return self.left_max[i]
    if side=="right":
      return self.right_max[i]
    
  def set_min(self,side,i,new):
    if new > self.get_max(side,i):
      raise PuzzleContradiction(
        "spire " + str((side,i)) + " would need at least " + str(new)
        + " cells but has at most " + str(self.get_max(side,i))
      )
    # Issue #174: a technique that finds the exact height (e.g. HeightKnown2:
    # there is a border after the spire's first cells) can find a smaller one
    # than the spire needs. In a trial & error copy the assumption is wrong then.
    if new < self.get_min(side,i):
      raise PuzzleContradiction(
        "spire " + str((side,i)) + " would end after " + str(new)
        + " cells but needs at least " + str(self.get_min(side,i))
      )
    if side=="bottom":
      self.bottom_min[i] = new
    if side=="top":
      self.top_min[i] = new
    if side=="left":
      self.left_min[i] = new
    if side=="right":
      self.right_min[i] = new
    self.spires[(side,i)].set_min(new)
  
  def set_max(self,side,i,new):
    if new < self.get_min(side,i):
      raise PuzzleContradiction(
        "spire " + str((side,i)) + " would have at most " + str(new)
        + " cells but needs at least " + str(self.get_min(side,i))
      )
    if side=="bottom":
      self.bottom_max[i] = new
    if side=="top":
      self.top_max[i] = new
    if side=="left":
      self.left_max[i] = new
    if side=="right":
      self.right_max[i] = new
    self.spires[(side,i)].set_max(new)
      
  def is_known_length(self,side,i):
    return self.get_min(side,i)==self.get_max(side,i)
  
  def is_spire_solved(self,side,i):
    if self.is_known_length(side,i):
      thecoords = self.side_coords(side,i)
      for k in range(self.get_min(side,i)):
        if not self.is_solved(*thecoords[k]):
          return False
      return True
    else:
      return False

  def update_spire(self,side,i):
    flag = False
    if self.get_clue(side,i)>0:
      thespire = self.spires[(side,i)]
      # Performance: nothing to do if no cell of the line changed since the
      # last time (set_min() and set_max() change the heights of both)
      if max(LINE_PICKER[(side,i)](self.cell_changes)) <= thespire.updated_at:
        return False
      thespire.updated_at = self.n_candidate_changes
      thecoords = self.side_coords(side,i)
      if thespire.min_len != self.get_min(side,i):
        thespire.set_min(self.get_min(side,i))
        flag = True
        
      if thespire.max_len != self.get_max(side,i):
        thespire.set_max(self.get_max(side,i))
        flag = True
        
      # Performance: compared with the kept list of each cell's candidates
      # (_candidate_list), without copying it first
      for k in range(self.get_max(side,i)):
        if set(self._candidate_list(*thecoords[k])) != thespire.cell_candidates[k]:
          thespire.cell_candidates = [
            set(self._candidate_list(*thecoords[j]))
            for j in range(self.get_max(side,i))
          ]
          flag = True
          break
        
      if flag:
        thespire.filter_combos()
        
    return flag

  def is_solved(self,i,j):
    # Performance: called millions of times, and reading single entries of
    # the numpy array is slow, so it is read as a list once and kept until
    # the array is replaced (e.g. in quick_copy()); solve_digit() is the only
    # place that changes it, and it changes the list too
    return self._solution_rows()[i][j] > 0

  def _solution_rows(self):
    # the solution as a list of rows (see is_solved), not to be changed
    if self._solution_owner is not self.solution:
      self._solution_list = self.solution.tolist()
      self._solution_owner = self.solution
    return self._solution_list
  
  def is_region_assigned(self,i,j):
    return self.region_grid[i,j]>0
  
  def is_candidate(self,i,j,d):
    return self.candidates[i,j][d-1]==1
  
  def unset_candidate(self,i,j,d):
    # (solve_digit() unsets many that aren't candidates any more: no change)
    if self.candidates[i,j,d-1]:
      self.candidates[i,j,d-1] = 0
      self.n_candidate_changes += 1
      self.cell_changes[self.puzzle_size*i + j] = self.n_candidate_changes
      self._cand_cache.pop((i,j),None)

  # Performance: a technique that goes through the rows, columns, regions or
  # spires one by one mostly finds nothing in them, and until the next step
  # only a few of them change. It remembers where it found nothing:
  #   key:   the technique's name and what it looked at, e.g. ("NakedDoubles","row",3)
  #   state: what it read besides candidates and solved digits, e.g. the
  #          spire's n_changes or the cells of a region
  #   pick:  the cells whose candidates and digits it read (see cell_picker)
  # found_nothing() is true as long as none of that changed. These are kept on
  # the puzzle, not on the technique, so that trial & error copies start with them.
  def found_nothing(self,key,state):
    entry = self._without_finds.get(key)
    return entry is not None and entry[0] == state and max(entry[1](self.cell_changes)) <= entry[2]

  def remember_nothing_found(self,key,state,pick):
    self._without_finds[key] = (state,pick,self.n_candidate_changes)

  def get_candidate_digits(self,i,j):
    # Performance: called millions of times, and reading the numpy array is
    # slow, so each cell's list is kept until one of its candidates is unset
    # (unset_candidate is the only place candidates change) or the array is
    # replaced (e.g. in quick_copy()). Returns a copy, so callers may change it.
    return list(self._candidate_list(i,j))

  def _candidate_list(self,i,j):
    # get_candidate_digits() without the copy: the kept list, not to be changed
    if self._cand_cache_owner is not self.candidates:
      self._cand_cache = {}
      self._cand_cache_owner = self.candidates
    digits = self._cand_cache.get((i,j))
    if digits is None:
      # tolist() and a plain loop are faster than np.where
      digits = [d for d,is_cand in zip(ALL_DIGITS,self.candidates[i,j].tolist()) if is_cand]
      self._cand_cache[(i,j)] = digits
    return digits
  
  def solve_digit(self,i,j,d):
    n = self.puzzle_size
    
    if not (1 <= d <= n and self.is_candidate(i,j,d)):
      raise PuzzleContradiction(
        "cell " + str((i,j)) + " would have to be " + str(d)
        + " (candidates: " + str(self.get_candidate_digits(i,j)) + ")"
      )
    # set solution to d
    self.solution[i,j] = d
    if self._solution_owner is self.solution:
      self._solution_list[i][j] = int(d)
    self.n_candidate_changes += 1
    self.cell_changes[n*i + j] = self.n_candidate_changes
    self.n_solution_changes += 1
    for k in range(1,n+1):
      if k!=d:
        self.unset_candidate(i,j,k)
    
    # eliminate d as possibility in rest of row
    for r in range(0,n):
      if r!=i:
        self.unset_candidate(r,j,d)
        
    # eliminate d as possibility in rest of column
    for c in range(0,n):
      if c!=j:
        self.unset_candidate(i,c,d)
        
    # eliminate d as possibility in rest of region
    if self.is_region_assigned(i,j):
      for coord in self.get_region_coords(self.region_grid[i,j]):
        if coord!=(i,j):
          self.unset_candidate(*coord,d)
          
  def get_solved_in_region(self,reg_id):
    solution = self._solution_rows()
    return [solution[i][j] for i,j in self.get_region_coords(reg_id) if solution[i][j] > 0]
  
  def get_solved_in_row(self,row):
    return [self.solution[row,j] for j in range(self.puzzle_size) if self.is_solved(row,j)]
  
  def get_solved_in_col(self,col):
    return [self.solution[i,col] for i in range(self.puzzle_size) if self.is_solved(i,col)]
  
  def get_solved_in_spire(self,side,i):
    solution = self._solution_rows()
    return [
      solution[r][c]
      for r,c in self.side_coords(side,i)[0:self.get_min(side,i)]
      if solution[r][c] > 0
    ]
  
  def is_connected(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==1
  
  def is_disconnected(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==-1
  
  def possible_connection(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==0
  
  def is_disconnected_from_reg(self,coord,reg_id):
    # some cell of the region is disconnected from coord
    # (looked up in the table of disconnected cells, see disconnected_masks)
    masks = self.disconnected_masks()
    # (CELL_BIT, not 1 << ...: coord can hold numpy ints)
    bit = CELL_BIT[coord[0],coord[1]]
    for i,j in self.get_region_coords(reg_id):
      if masks[self.puzzle_size*i + j] & bit:
        return True
    return False
  
  def set_final_regions(self,reglist):
    n = self.puzzle_size
    
    # list of the final region ids
    self.final_regions = reglist
    
    # cells where we already know the region assignment
    for i in range(n):
      for j in range(n):
        if self.region_grid[i,j] in self.final_regions:
          idx = self.get_freg_index(self.region_grid[i,j])
          for k in range(n):
            if k!=idx:
              self.region_candidates[i,j,k] = 0
    
    # use cell disconnections to update region candidates
    for i in range(n):
      for j in range(n):
        for R in self.final_regions:
          if self.is_disconnected_from_reg((i,j),R):
            idx = self.get_freg_index(R)
            self.region_candidates[i,j,idx] = 0
  
  def set_connected(self,i,j,i2,j2):
    self.n_region_changes += 1
    self.cell_connections[i,j,i2,j2] = 1
    self.cell_connections[i2,j2,i,j] = 1
    self._neigh_cache_owner = None
    if self._disc_masks_owner is self.cell_connections:
      # keep the table of disconnected cells up to date (see disconnected_masks)
      # (bits from CELL_BIT: i, j can be numpy ints, and 1 << numpy int
      # overflows past 64 bits)
      self._disc_masks[self.puzzle_size*i2 + j2] &= ~CELL_BIT[i,j]
      self._disc_masks[self.puzzle_size*i + j] &= ~CELL_BIT[i2,j2]
    
  def connect_cells(self,cells):
    # set_connected for every pair of the cells
    # Performance: all pairs at once (every trial copy combines regions)
    n = self.puzzle_size
    masks = self.disconnected_masks()
    idx = [n*i + j for i,j in cells]
    others = ~cells_to_mask(cells)
    self.n_region_changes += len(idx)**2
    # (a view of the array, not a copy)
    connections = self.cell_connections.reshape(n*n,n*n)
    pairs = np.ix_(idx,idx)
    if (connections[pairs] == 1).all():
      # nothing new (the starting spires in a trial copy): the tables of the
      # neighbours are still right
      return
    connections[pairs] = 1
    self._neigh_cache_owner = None
    for k in idx:
      masks[k] &= others

  def set_disconnected(self,i,j,i2,j2):
    self.n_region_changes += 1
    self.cell_connections[i,j,i2,j2] = -1
    self.cell_connections[i2,j2,i,j] = -1
    self._neigh_cache_owner = None
    if self._disc_masks_owner is self.cell_connections:
      # keep the table of disconnected cells up to date (see disconnected_masks)
      # (bits from CELL_BIT: i, j can be numpy ints, and 1 << numpy int
      # overflows past 64 bits)
      self._disc_masks[self.puzzle_size*i2 + j2] |= CELL_BIT[i,j]
      self._disc_masks[self.puzzle_size*i + j] |= CELL_BIT[i2,j2]

  def disconnect_cells(self,cells1,cells2):
    # set_disconnected for every cell of cells1 with every cell of cells2.
    # Performance: merging regions disconnects them again from every region
    # they were disconnected from, so most of the pairs are disconnected
    # already: a cell that is disconnected from all of cells2 is skipped
    # (its pairs still count in n_region_changes, as if they were set again).
    cells2 = list(cells2)
    masks = self.disconnected_masks()
    mask2 = cells_to_mask(cells2)
    n = self.puzzle_size
    for c1 in cells1:
      if masks[n*c1[0] + c1[1]] & mask2 == mask2:
        self.n_region_changes += len(cells2)
        continue
      if len(cells2) < 4:
        for c2 in cells2:
          self.set_disconnected(*c1,*c2)
        continue
      # (all of cells2 at once)
      k1 = n*c1[0] + c1[1]
      idx2 = [n*i + j for i,j in cells2]
      self.n_region_changes += len(cells2)
      connections = self.cell_connections.reshape(n*n,n*n)
      connections[k1,idx2] = -1
      connections[idx2,k1] = -1
      self._neigh_cache_owner = None
      masks[k1] |= mask2
      bit1 = CELL_BIT[c1[0],c1[1]]
      for k2 in idx2:
        masks[k2] |= bit1
    
  def disconnect_from_reg(self,coord,reg_id):
    self.n_region_changes += 1
    
    # disconnect coord from all cells in reg_id
    self.disconnect_cells([coord],self.get_region_coords(reg_id))
      
    # if final regions known, update region candidates for coord
    if reg_id in self.final_regions:
      idx = self.get_freg_index(reg_id)
      self.region_candidates[coord][idx] = 0 
    
    # remove growth paths containing coord
    # self.growth_paths[reg_id-1] = [
    #   path
    #   for path in self.growth_paths[reg_id-1]
    #   if coord not in path
    # ]
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
    
  # create new region consisting of all cells in coords
  # --> If overlap with pre-existing regions, they are combined
  def add_region(self,coords):
    self.n_region_changes += 1
    coords = set(coords)
    if self.regions:
      reglist = []
      for i in range(len(self.regions)):
        if self.regions[i] & coords:
          reglist = reglist + [i]
      if reglist:
        head_reg = reglist[0]
        # (the starting spires of a trial copy are in their region already)
        if len(reglist) > 1 or not coords <= self.regions[head_reg]:
          self.n_region_cell_changes += 1
        orig_coords = self.regions[head_reg]
        self.regions[head_reg] = self.regions[head_reg].union(coords)
        for i in range(1,len(reglist)):
          self.regions[head_reg] = self.regions[head_reg].union(self.regions[reglist[i]])
          self.regions[reglist[i]] = set()
          #self.growth_paths[reglist[i]] = []
        for coord in self.regions[head_reg]:
          self.region_grid[coord] = head_reg+1
        self.connect_cells(self.regions[head_reg])
        # (head_reg is an index here, not the id head_reg+1: this skips the
        # region with id head_reg and checks the region itself; kept as it was)
        self._disconnect_like_its_cells(head_reg+1,skip=head_reg)
          
        # new_coords = self.regions[head_reg] - orig_coords
        # if new_coords:
        #   self.growth_paths[head_reg] = [
        #     path - new_coords
        #     for path in self.growth_paths[head_reg]
        #     if new_coords.issubset(path)
        #   ]
        return

    # if region doesn't need to be combined with anything
    self.n_region_cell_changes += 1
    self.regions.append(coords)
    for c in coords:
      self.region_grid[c] = len(self.regions)
    self.connect_cells(coords)
    self._disconnect_like_its_cells(len(self.regions),skip=len(self.regions))
    #self.growth_paths.append(self.get_growth_paths(len(self.regions)))
    
        
  def _disconnect_like_its_cells(self,reg_id,skip):
    # disconnect region reg_id from every region (but skip) that one of its
    # cells is disconnected from, in the order of get_regions()
    # Performance: this was one is_disconnected_from_reg() per cell of reg_id
    # and other region (add_region runs for every starting spire of every
    # trial copy). Now each other region's cells are checked against a mask of
    # reg_id's cells. disconnect_regions() only adds pairs between reg_id and
    # the region it disconnects, so it doesn't change the answer for the
    # regions after it.
    masks = self.disconnected_masks()
    from_some = 0
    for i,j in self.regions[reg_id-1]:
      from_some |= masks[self.puzzle_size*i + j]
    self._disconnect_from_regions(reg_id,[
      other_reg for other_reg,mask in self.region_masks().items()
      if other_reg != skip and from_some & mask
    ])

  def _disconnect_from_regions(self,reg_id,others):
    # disconnect_regions(reg_id,other) for each of the others
    # Performance: mostly they are disconnected already, with all their cells.
    # Then only the counters and flags are set, as disconnect_regions() would
    # (for a final region it also changes the region candidates).
    masks = self.disconnected_masks()
    coords = self.regions[reg_id-1]
    from_all = -1
    for i,j in coords:
      from_all &= masks[self.puzzle_size*i + j]
    known = set(self._disregion_index_for().get(reg_id,()))
    final = self.final_regions
    region_masks = self.region_masks()
    for other in others:
      if (
        other in known and not final
        and not region_masks.get(other,0) & ~from_all
      ):
        self.n_region_changes += 1 + len(coords)*len(self.regions[other-1])
        self.need_to_update_paths = True
        self.need_to_run_geoforcing = True
      else:
        self.disconnect_regions(reg_id,other)
    
  def del_last_reg(self):
    self.n_region_changes += 1
    self.n_region_cell_changes += 1
    coords = self.regions[len(self.regions)-1]
    for c in coords:
      self.region_grid[c] = 0
    self.regions[len(self.regions)-1] = set()
    self.cleanup_disregions()
    self.regions.pop()
    #self.growth_paths.pop()
        
  def _disregion_index_for(self):
    # Performance: get_disconnected_regions() is called very often, and
    # searching all pairs each time is slow. The index is kept up to date
    # by disconnect_regions() and cleanup_disregions(), the only places
    # disregions changes, and built again if disregions was replaced. It
    # lists the regions in the same order as the pairs.
    if self._disregion_index is None or self._disregion_index_owner is not self.disregions:
      index = {}
      for pair in self.disregions:
        for R in pair:
          index.setdefault(R,[]).extend(S for S in pair if S != R)
      self._disregion_index = index
      self._disregion_index_owner = self.disregions
    return self._disregion_index

  def get_disconnected_regions(self,reg_id):
    return list(self._disregion_index_for().get(reg_id,()))
  
  def disconnect_regions(self,reg1,reg2):
    self.n_region_changes += 1
    if reg1 == reg2:
      already_disconnected = set([reg1,reg2]) in self.disregions
    else:
      already_disconnected = reg2 in self._disregion_index_for().get(reg1,())
    if not already_disconnected:
      pair = set([reg1,reg2])
      self.disregions.append(pair)
      # Performance: the index is updated for the new pair (at the end, as
      # _disregion_index_for() would add it) instead of being built again
      index = self._disregion_index
      if index is not None and self._disregion_index_owner is self.disregions:
        for R in pair:
          index.setdefault(R,[]).extend(S for S in pair if S != R)
      
    self.disconnect_cells(self.get_region_coords(reg1),self.get_region_coords(reg2))
        
    if reg2 in self.final_regions:
      idx = self.get_freg_index(reg2)
      for c1 in self.get_region_coords(reg1):
        self.region_candidates[c1][idx] = 0
        
    if reg1 in self.final_regions:
      idx = self.get_freg_index(reg1)
      for c2 in self.get_region_coords(reg2):
        self.region_candidates[c2][idx] = 0
        
    # growth_paths can't contain cells from both regions
    # for reg_id in self.get_regions():
    #   self.growth_paths[reg_id-1] = [
    #     path
    #     for path in self.growth_paths[reg_id-1]
    #     if (not (path & self.get_region_coords(reg1)))
    #     or (not (path & self.get_region_coords(reg2)))
    #   ]       
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
        
  # combine two pre-existing regions
  def combine_regions(self,reglist):
    self.n_region_changes += 1
    self.n_region_cell_changes += 1
    # If a final region is involved, make sure it is the head region.
    # If more than one final region, throw an error.
    if self.final_regions:
      fin_reg_list = []
      oth_reg_list = []
      for reg_id in reglist:
        if reg_id in self.final_regions:
          fin_reg_list.append(reg_id)
        else:
          oth_reg_list.append(reg_id)
      if len(fin_reg_list)>1:
        raise PuzzleContradiction("two final regions would have to be combined: " + str(fin_reg_list))
      if len(fin_reg_list)==1:
        reglist = fin_reg_list + oth_reg_list # make sure final region is first
    
    # add all cells to the head region, blank out the old unused regions
    orig_cells = self.regions[reglist[0]-1]
    for i in range(1,len(reglist)):
      self.regions[reglist[0]-1] = self.regions[reglist[0]-1].union(self.regions[reglist[i]-1])
      self.regions[reglist[i]-1] = set()
      #self.growth_paths[reglist[i]-1] = []
    for coord in self.get_region_coords(reglist[0]):
      self.region_grid[coord] = reglist[0]
    # make sure all coordinates in new house are connected
    self.connect_cells(self.get_region_coords(reglist[0]))
    # make sure new house disconnected to same houses as the old ones
    for r in reglist:
      self._disconnect_from_regions(reglist[0],[R for R in self.get_disconnected_regions(r) if self.regions[R-1]])
    # make sure cells disconnected from all cells in the region
    # Performance: a cell that is disconnected from all of them already is left
    # out (for a final region, disconnect_from_reg() also changes the region
    # candidates of the cell)
    masks = self.disconnected_masks()
    from_some, from_all = 0, -1
    for i,j in self.get_region_coords(reglist[0]):
      mask = masks[self.puzzle_size*i + j]
      from_some |= mask
      from_all &= mask
    rest = from_some if reglist[0] in self.final_regions else from_some & ~from_all
    while rest:
      low = rest & -rest
      rest ^= low
      self.disconnect_from_reg(ALL_CELLS[low.bit_length() - 1],reglist[0])
    # remove empty regions from disregions
    self.cleanup_disregions()
    
    # keep growth paths containing all added cells
    # thecoords = self.get_region_coords(reglist[0])
    # new_cells = thecoords - orig_cells
    # if new_cells:
    #   self.growth_paths[reglist[0]-1] = [
    #     path - new_cells
    #     for path in self.growth_paths[reglist[0]-1]
    #     if new_cells.issubset(path)
    #   ]
    
    # growth paths for other regions must contain all cells in this region or none of them
    # for reg_id in self.get_regions():
    #   if reg_id != reglist[0]:
    #     self.growth_paths[reg_id-1] = [
    #       path
    #       for path in self.growth_paths[reg_id-1]
    #       if ((path & thecoords) == thecoords)
    #       or  ((path & thecoords) == set())
    #     ]       
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
    
    
    
  # add a cell to a pre-existing region
  def add_to_region(self, reg_id, new_coord):
    if new_coord in self.get_region_coords(reg_id):
      return
    self.n_region_changes += 1
    self.n_region_cell_changes += 1
    
    for coord in self.get_region_coords(reg_id):
      # new cell connected to rest of region
      self.set_connected(*coord,*new_coord)
      
      # new cell disconnected to same cells as rest of region, and vice versa
      for i in range(self.puzzle_size):
        for j in range(self.puzzle_size):
          if self.is_disconnected(*coord,i,j):
            self.set_disconnected(*new_coord,i,j)
          elif self.is_disconnected(*new_coord,i,j):
            self.set_disconnected(*coord,i,j)
            
    # append new cell to region
    self.regions[reg_id-1] = self.regions[reg_id-1].union({new_coord})
    
    # set region
    self.region_grid[new_coord] = reg_id
    
    # if added to a final region, set candidates
    if reg_id in self.final_regions:
      idx = self.get_freg_index(reg_id)
      for k in range(self.puzzle_size):
        if k!=idx:
          self.region_candidates[new_coord][k] = 0
          
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
          
    # # only keep growth paths containing the new cell
    # self.growth_paths[reg_id-1] = [
    #   path - set([new_coord])
    #   for path in self.growth_paths[reg_id-1]
    #   if new_coord in path
    # ]
    # 
    # # if new_coords disconnected from another region, trim growth paths which contain it
    # for R in self.get_regions():
    #   if R != reg_id:
    #     if self.is_disconnected_from_reg(new_coord,R):
    #       self.growth_paths[R-1] = [
    #         path
    #         for path in self.growth_paths[R-1]
    #         if new_coord not in path
    #       ]          
    # # growth paths for other regions must contain all cells in this region or none of them
    # thecoords = self.get_region_coords(reg_id)
    # for R in self.get_regions():
    #   if R != reg_id:
    #     self.growth_paths[R-1] = [
    #       path
    #       for path in self.growth_paths[R-1]
    #       if ((path & thecoords) == thecoords)
    #       or  ((path & thecoords) == set())
    #     ]    
    
    
  # from neighbouring cells, returns ones which could be connected, but currently aren't
  # i.e. these are potential "growth paths" for a region
  #
  # Performance: these are called millions of times, and reading single
  # entries of the numpy array is slow, so the results are cached until a
  # connection changes. They return a copy, so callers may change it.
  def _neigh_cache_for(self):
    # also catches cell_connections being replaced, e.g. in quick_copy()
    if self._neigh_cache_owner is not self.cell_connections:
      self._neigh_cache = {}
      self._neigh_cache_owner = self.cell_connections
    return self._neigh_cache

  def get_avail_neighs(self,i,j):
    cache = self._neigh_cache_for()
    key = (i,j,0)
    if key not in cache:
      i,j = int(i),int(j)
      conn = self.cell_connections[i,j]
      cache[key] = {cell for cell in self.one_step_from(i,j) if conn[cell]==0}
    return set(cache[key])

  def get_reach_neighs(self,i,j):
    # get_avail_neighs(i,j).union(get_connected_neighs(i,j)): the neighbours
    # a region with this cell could still grow into or already contains.
    # Cached like those (built the same way, so it is the same set, also in
    # the order it lists its cells), and NOT a copy: callers must not change it.
    cache = self._neigh_cache_for()
    key = (i,j,2)
    neighs = cache.get(key)
    if neighs is None:
      neighs = self.get_avail_neighs(i,j).union(self.get_connected_neighs(i,j))
      cache[key] = neighs
    return neighs

  def disconnected_masks(self):
    # masks[k]: bitmask of the cells c with cell_connections[c, cell k] == -1
    # (cell k = ALL_CELLS[k]), built with numpy in one go instead of reading
    # the array cell by cell. It isn't thrown away when a connection changes
    # (that happens in between lookups, e.g. in combine_regions()), but kept
    # up to date by set_connected() and set_disconnected(), the only places
    # connections change after the puzzle is set up. Built again when
    # cell_connections is replaced (e.g. in quick_copy()).
    # Callers must not change it.
    if self._disc_masks_owner is not self.cell_connections:
      # rows of is_disc_t: cell k, columns: cell c
      n_cells = self.puzzle_size**2
      is_disc_t = (self.cell_connections == -1).reshape(n_cells,n_cells).T
      packed = np.packbits(is_disc_t, axis=1, bitorder="little").tobytes()
      n_bytes = len(packed) // n_cells
      self._disc_masks = [
        int.from_bytes(packed[n_bytes*k:n_bytes*(k+1)],"little") for k in range(n_cells)
      ]
      self._disc_masks_owner = self.cell_connections
    return self._disc_masks
  
  def get_connected_neighs(self,i,j):
    cache = self._neigh_cache_for()
    key = (i,j,1)
    if key not in cache:
      i,j = int(i),int(j)
      conn = self.cell_connections[i,j]
      cache[key] = {cell for cell in self.one_step_from(i,j) if conn[cell]==1}
    return set(cache[key])
  
  def get_reg_avail_neighs(self,reg_id):
    neighbours = set()
    for cell in self.get_region_coords(reg_id):
      neighbours = neighbours.union(self.get_avail_neighs(*cell))
    return neighbours
  
  def is_valid_state(self):
    # Performance: runs before every step (and every step of the trial &
    # error copies). Each part is checked again only if what it reads has
    # changed since it last passed: its change counters (see watches in
    # Technique) are kept with the result, and a step changes the digits,
    # the regions or the spires, rarely all of them.
    checks = (
      ((self.n_solution_changes,self.n_region_cell_changes), self._valid_digits),
      ((self.n_region_changes,), self._valid_regions),
      ((self.n_candidate_changes,), self._valid_candidates),
      ((self.n_spire_changes,self.n_region_changes), self._valid_spires),
    )
    passed = getattr(self,"_valid_passed",None)
    if passed is None:
      passed = self._valid_passed = {}
    for counts,check in checks:
      name = check.__name__
      if passed.get(name) == counts:
        continue
      if not check():
        return False
      passed[name] = counts
    return True

  def _valid_digits(self):
    # no solved digit repeats in a row, column or region
    # Performance: the numpy arrays are read once as lists instead of entry
    # by entry (reading single entries of a numpy array is slow), and the cells
    # are looked at once: (row, column or region, digit) of the digits so far
    grid = self.region_grid.tolist()
    seen = set()
    n_seen = 0
    for i,row in enumerate(self.solution.tolist()):
      for j,d in enumerate(row):
        if d:
          seen.add(("row",i,d))
          seen.add(("col",j,d))
          n_seen += 2
          R = grid[i][j]
          if R:
            seen.add(("reg",R,d))
            n_seen += 1
    return len(seen) == n_seen

  def _valid_regions(self):
    # no region is too big or can't grow any more
    # regions must have n or fewer cells
    region_masks = self.region_masks()
    if max(map(int.bit_count,region_masks.values()),default=0) > self.puzzle_size:
      return False
      
    # check if regions have < n cells but no available ways to grow   
    # Performance: can_grow are the cells with an available neighbour (see
    # get_avail_neighs), read off cell_connections for all cells at once: the
    # connections to the neighbours in one direction are a diagonal of the
    # table of all pairs of cells
    n = self.puzzle_size
    connections = self.cell_connections.reshape(n*n,n*n)
    can_grow = np.zeros(n*n,dtype=bool)
    in_row = np.arange(1,n*n) % n != 0
    can_grow[:-1] |= (connections.diagonal(1) == 0) & in_row
    can_grow[1:] |= (connections.diagonal(-1) == 0) & in_row
    can_grow[:-n] |= connections.diagonal(n) == 0
    can_grow[n:] |= connections.diagonal(-n) == 0
    can_grow = int.from_bytes(np.packbits(can_grow,bitorder="little").tobytes(),"little")
    for mask in region_masks.values():
      if not mask & can_grow and mask.bit_count() < n:
        return False
    return True

  def _valid_candidates(self):
    # every cell has a candidate left
    # check if any cells have no possible candidates
    candidates = self.candidates.tolist()
    for i in range(self.puzzle_size):
      for j in range(self.puzzle_size):
        if sum(candidates[i][j])==0:
          return False
    return True

  def _valid_spires(self):
    # every spire has a height and killer combos that fit
    # check if any spire's minimum height is above its maximum height
    for side,i in self.spires.keys():
      if self.get_min(side,i) > self.get_max(side,i):
        return False

    # check if any spires go beyond maximum height
    grid = self.region_grid.tolist()
    for side,i in self.spires.keys():
      thecoords = self.side_coords(side,i)
      n_in_reg = 0
      head_reg = grid[thecoords[0][0]][thecoords[0][1]]
      # region 0 means "no region yet", not a region the spire runs through
      if head_reg == 0:
        continue
      for r,c in thecoords:
        if grid[r][c]==head_reg:
          n_in_reg+=1
        else:
          break
      if n_in_reg > self.get_max(side,i):
        return False
      
    # check if for each spire, are there any valid killer combos
    for side,i in self.spires.keys():
      if not self.spires[(side,i)].killer_combos:
        return False
    return True
  
  def get_growth_paths(self,reg_id):
    
    target_size = self.puzzle_size
    start_cells = self.get_region_coords(reg_id)
    initial_region = frozenset(start_cells)
    
    def get_neighbours(cell):
      all_neighbours = self.get_avail_neighs(*cell)
      all_neighbours = all_neighbours.union(self.get_connected_neighs(*cell))
      return all_neighbours
    
    initial_frontier = set()
    for cell in initial_region:
      for nb in get_neighbours(cell):
        if nb not in initial_region:
          if not self.is_disconnected_from_reg(nb,reg_id):
            initial_frontier.add(nb)
            
    results = []
    seen_states = {initial_region}
    Q = deque([(initial_region,initial_frontier)])
    while Q:
      current_region, frontier = Q.popleft()
      for next_cell in frontier:
        next_cell_reg = self.region_grid[next_cell]
        if next_cell_reg == 0:
          add_cells = {next_cell}
        else:
          add_cells = self.get_region_coords(next_cell_reg)
        new_region = current_region | add_cells
        if len(new_region)>target_size:
          continue
        if new_region in seen_states:
          continue
        seen_states.add(new_region)
        if len(new_region)==target_size:
          results.append(set(new_region) - set(start_cells))
          continue
        new_frontier = set(frontier) - add_cells
        for c in add_cells:
          for nb in get_neighbours(c):
            if nb not in new_region:
              flag = True
              for cell in new_region:
                if self.is_disconnected(*cell,*nb):
                  flag = False
                  break
              if flag:
                new_frontier.add(nb)
        Q.append((new_region,new_frontier))
        
    return results
  
  
  def _growth_path_tables(self):
    # lookup tables for the growth path searches (see GrowthPathQueries);
    # they only depend on the current puzzle state, so they are built once
    # for all regions
    neighbours = {cell: self.get_reach_neighs(*cell) for cell in ALL_CELLS}
    # disconnected_mask[nb] = cells c with cell_connections[c,nb] == -1
    masks = self.disconnected_masks()
    disconnected_mask = {cell: masks[k] for k,cell in enumerate(ALL_CELLS)}
    # plain ints (not numpy ints, which are slower to hash and compare)
    grid = self.region_grid.tolist()
    region_of = {(i,j): grid[i][j] for i,j in ALL_CELLS}
    region_cells = {R: self.get_region_coords(R) for R in self.get_regions()}
    region_mask = self.region_masks()
    return neighbours, disconnected_mask, region_of, region_cells, region_mask

  def path_queries(self):
    # the GrowthPathQueries for the current regions and connections: the
    # same object until they change, so its answers are reused
    if self.need_to_update_paths or self._path_queries is None:
      self._path_queries = GrowthPathQueries(self,self._path_queries)
      self.need_to_update_paths = False
    return self._path_queries

  def __getstate__(self):
    # Copies and pickles leave out the GrowthPathQueries: its unfinished
    # searches are generators, which can't be copied (issue #86, the step
    # back of the web app copies the puzzle before every step).
    # path_queries() makes a new one when it is needed.
    state = self.__dict__.copy()
    state["_path_queries"] = None
    # (the states of the jigsaw fish are found again when needed)
    state["_jigsaw_cache"] = None
    # (and so is where the techniques found nothing)
    state["_without_finds"] = {}
    return state

  def region_colors(self):
    # region id -> index of its colour, for the regions of 2+ cells (single cells stay white)
    # A region keeps its colour from one drawing to the next, so that a new,
    # grown or merged region doesn't change the colours of the others. The
    # colour goes with the cells, not with the region id: when regions are
    # combined, the region keeps the id of one of its parts, often of a single
    # cell that joined it. So a region takes the colour of the region drawn
    # last time that it shares the most cells with (the larger regions choose
    # first), and a region without one gets the first colour no other region has.
    n_colors = len(REGION_PALETTE)
    # (cells, colour) of the regions drawn last time
    previous = getattr(self,"_region_colors",())
    regions = sorted(
      self.get_big_regions(),
      key=lambda reg_id: (-len(self.get_region_coords(reg_id)), reg_id)
    )
    colors = {}
    for reg_id in regions:
      cells = self.get_region_coords(reg_id)
      used = set(colors.values())
      overlaps = [
        (len(cells & old_cells), color)
        for old_cells,color in previous
        if color not in used and cells & old_cells
      ]
      if overlaps:
        colors[reg_id] = max(overlaps, key=lambda item: (item[0], -item[1]))[1]
    # only then the new regions, so that they don't take a colour another region keeps
    # (preferably one that no region had last time)
    old_colors = {color for _,color in previous}
    for reg_id in regions:
      if reg_id not in colors:
        used = set(colors.values())
        free = sorted(
          (k for k in range(n_colors) if k not in used),
          key=lambda k: (k in old_colors, k)
        )
        colors[reg_id] = free[0] if free else reg_id % n_colors
    # a new tuple, so that copies of the puzzle don't share it
    self._region_colors = tuple(
      (frozenset(self.get_region_coords(reg_id)), color)
      for reg_id,color in colors.items()
    )
    return colors

  def draw(self,show=True,highlight=None):
    # highlight (optional): what the last step changed, marked in the grid,
    # see solver.step_highlight(): new digits and region borders in green,
    # removed candidates as red dots, the cells that joined a region in orange
    # and what the step was based on (issue #120, see solver.add_marks()):
    # clues circled in orange, the solved digits that remove candidates in
    # their region in orange (issue #131), the candidates of a
    # pattern as green dots, cages as orange dashed lines
    plt.close('all')
    n = self.puzzle_size
    hl = highlight or {}
    hl_solved = hl.get("solved",set())
    hl_eliminated = hl.get("eliminated",set())
    hl_borders = hl.get("borders",set())
    hl_regions = hl.get("regions",set())
    hl_clues = hl.get("clues",set())
    hl_candidates = hl.get("candidates",set())
    hl_digits = hl.get("digits",set())
    hl_cages = hl.get("cages",[])
    
    # the regions of 2+ cells as colours, single cells white
    image = np.ones((n,n,3))
    for reg_id,color in self.region_colors().items():
      for cell in self.get_region_coords(reg_id):
        image[cell] = REGION_PALETTE[color]
    fig = plt.matshow(image)
    axis_x_2 = fig.axes.secondary_xaxis('bottom')
    axis_y_2 = fig.axes.secondary_yaxis('right')
    
    fig.axes.set_xticks(range(n),self.top)
    fig.axes.set_yticks(range(n),self.left)
    axis_x_2.set_xticks(range(n),self.bottom)
    axis_y_2.set_yticks(range(n),self.right)
    
    fig.axes.set_xticks(np.arange(-0.5, n, 1), minor=True)
    fig.axes.set_yticks(np.arange(-0.5, n, 1), minor=True)
    fig.axes.grid(which='minor', color='black', linestyle=':', linewidth=1)
    
    for i in range(n):
      for j in range(n):
        if self.is_solved(i,j):
          # new digits in green, the digits that remove candidates in their region in orange
          if (i,j) in hl_solved:
            color = HIGHLIGHT_NEW
          elif (i,j) in hl_digits:
            color = HIGHLIGHT_INVOLVED
          else:
            color = "black"
          fig.axes.text(j, i, str(self.solution[i,j]), ha="center", va="center", color=color, fontsize=25)
    
    # loop through cell_connections matrix
    for i in range(n):
      for j in range(n):
        if (j+1) < n:
          if self.is_disconnected(i,j,i,j+1):
            if ((i,j),(i,j+1)) in hl_borders:
              plt.plot([j+0.5,j+0.5],[i-0.5,i+0.5],color=HIGHLIGHT_NEW,linewidth=3,zorder=3)
            else:
              plt.plot([j+0.5,j+0.5],[i-0.5,i+0.5],color="black")
        if (i+1) < n:
          if self.is_disconnected(i,j,i+1,j):
            if ((i,j),(i+1,j)) in hl_borders:
              plt.plot([j-0.5,j+0.5],[i+0.5,i+0.5],color=HIGHLIGHT_NEW,linewidth=3,zorder=3)
            else:
              plt.plot([j-0.5,j+0.5],[i+0.5,i+0.5],color="black")
    
    # show candidate dots
    x = []
    y = []
    for i in range(n):
      for j in range(n):
        offsets = [(j+b,i+a) for a in CANDIDATE_OFFSETS for b in CANDIDATE_OFFSETS]
        for d in range(n):
          if not self.is_solved(i,j):
            if self.candidates[i,j,d]==1:
              x.append(offsets[d][0])
              y.append(offsets[d][1])
    plt.scatter(x,y,color="black",s=2)
    
    # removed candidates: a red dot where the candidate was
    if hl_eliminated:
      plt.scatter(
        [j + CANDIDATE_OFFSETS[(d-1)%3] for i,j,d in hl_eliminated],
        [i + CANDIDATE_OFFSETS[(d-1)//3] for i,j,d in hl_eliminated],
        color=HIGHLIGHT_REMOVED,s=16,linewidths=0,zorder=4
      )
    
    # candidates of the pattern the step is based on: a green dot
    # (only those that are still candidates)
    shown = [(i,j,d) for i,j,d in hl_candidates if not self.is_solved(i,j) and self.candidates[i,j,d-1]]
    if shown:
      plt.scatter(
        [j + CANDIDATE_OFFSETS[(d-1)%3] for i,j,d in shown],
        [i + CANDIDATE_OFFSETS[(d-1)//3] for i,j,d in shown],
        color=HIGHLIGHT_PATTERN,s=16,linewidths=0,zorder=4
      )

    # cages whose sum the step uses: an orange dashed line inside their cells
    for cage in hl_cages:
      for x0,y0,x1,y1 in cage_outline(cage):
        plt.plot([x0,x1],[y0,y1],color=HIGHLIGHT_INVOLVED,linestyle="--",linewidth=1.8,zorder=3)

    # clues the step is based on: an orange circle around the clue
    labels = {
      "top": fig.axes.get_xticklabels(),
      "left": fig.axes.get_yticklabels(),
      "bottom": axis_x_2.get_xticklabels(),
      "right": axis_y_2.get_yticklabels(),
    }
    for side,i in hl_clues:
      if side in labels and 0 <= i < len(labels[side]):
        labels[side][i].set_bbox(dict(
          boxstyle="circle,pad=0.25",facecolor="none",edgecolor=HIGHLIGHT_INVOLVED,linewidth=2
        ))

    # cells that joined a region: an orange frame inside the cell
    for i,j in hl_regions:
      fig.axes.add_patch(Rectangle(
        (j-0.42,i-0.42),0.84,0.84,
        fill=False,edgecolor=HIGHLIGHT_INVOLVED,linewidth=2.5,zorder=3
      ))
    
    # draw greater-than (>) sign between two cells
    # --> make sure it's pointed the right way!!
    for pair in self.two_cell_constraints['>']:
      x_adj = 0
      y_adj = 0
      if pair[0][0] == pair[1][0]:
        if pair[0][1] > pair[1][1]:
          rotation = 180
          x_adj = -0.1
        else:
          rotation = 0
          x_adj = 0.05
          
      if pair[0][1] == pair[1][1]:
        if pair[0][0] > pair[1][0]:
          rotation = 90
          y_adj = -0.1
        else:
          rotation = 270
          x_adj = -0.08
      
      fig.axes.text(
        (pair[0][1]+pair[1][1])/2 + x_adj, 
        (pair[0][0]+pair[1][0])/2 + y_adj,
        '>',
        ha="center", va="center", color="black", fontsize=13,
        rotation=rotation,
        rotation_mode='anchor',
        zorder=3
      )
      
    # draw roman numeral for two-cell sum
    for cell1,cell2,val in self.two_cell_constraints['+']:
      fig.axes.text(
        (cell1[1]+cell2[1])/2, 
        (cell1[0]+cell2[0])/2,
        INT_TO_ROMAN[val],
        ha="center", va="center", color="black", fontsize=11,
        zorder=3
      )    
      
    # draw kropki dots: white for a difference, black for a ratio
    # (larger and with the value inside if it isn't the usual one)
    for symbol,fill,text_color in (('o',"white","black"),('*',"black","white")):
      for cell1,cell2,value in self.two_cell_constraints[symbol]:
        x = (cell1[1]+cell2[1])/2
        y = (cell1[0]+cell2[0])/2
        show_value = value != DEFAULT_DOT_VALUES[symbol]
        fig.axes.scatter(
          x, y,
          s=130 if show_value else None,
          facecolors=fill,
          edgecolors="black",
          zorder=3
        )
        if show_value:
          fig.axes.text(
            x, y, str(value),
            ha="center", va="center_baseline", color=text_color, fontsize=9,
            zorder=4
          )
    
    if show:
      plt.show()
    return plt.gcf()
 
################################################################################

class GrowthPathQueries:
  # Answers the questions the path techniques ask about the growth paths of
  # the regions (the ways a region can grow to n cells), with searches that
  # stop as soon as the answer is known (issue #80). Listing every path of
  # every region first took about half of the solving time: in an open grid
  # a region can have hundreds of thousands of paths.
  #
  # The answers are about the puzzle as it was when this object was made: the
  # techniques keep using it while they change the puzzle. path_queries()
  # makes a new one after the regions or connections changed.
  #
  # A path is the bitmask of the cells added to the region (mask_to_cells()
  # turns it into a set of cells).

  # Complete regions kept for has_paths() at most
  MAX_KNOWN = 2000

  def __init__(self,puzzle,previous=None):
    # previous: the GrowthPathQueries before the last change of the puzzle
    self.puzzle_size = puzzle.puzzle_size
    self.tables = puzzle._growth_path_tables()
    neighbours, disconnected_mask, region_of, region_cells, region_mask = self.tables
    self.region_mask = region_mask
    # (reg_id, avoid, must) -> [paths found so far, the search that finds
    # more of them (None once it found all)]
    self._found = {}
    # must -> distance table, see _distance_table
    self._distances = {}
    # see _step_tables
    self._steps = None
    # see regions_with_few_paths() in src/techniques/regionbuilding/paths.py
    self.few_paths = {}
    # the complete regions (bitmasks) found so far, see has_paths
    self._known = []
    self._known_set = set()
    # reg_id -> bitmask of the indices in _known of those that contain it
    self._containing = {}
    # bit of a cell -> (its region, the region's cells, the cells that are
    # disconnected from one of them), the cells as bitmasks
    disconnected_mask, region_of, region_cells = self.tables[1:4]
    self._region_by_bit = {}
    for R,cells in region_cells.items():
      blocked = 0
      for cell in cells:
        blocked |= disconnected_mask[cell]
      entry = (R,self.region_mask[R],blocked)
      for cell in cells:
        self._region_by_bit[CELL_BIT[cell]] = entry
    for cell in ALL_CELLS:
      if region_of[cell] == 0:
        self._region_by_bit[CELL_BIT[cell]] = (0,CELL_BIT[cell],disconnected_mask[cell])
    # (reg1, reg2) -> all complete regions (bitmasks) that contain both, for
    # the pairs where a search found all of them; reg2 = 0: all of reg1
    self._complete = {}
    # the same for the puzzle before, see _paths_with
    self._complete_before = {}
    if previous is not None:
      self._take_over(previous)

  def _take_over(self,previous):
    # Keeps what is known from before the last change of the puzzle: regions
    # only merge and get disconnected, so complete regions become impossible,
    # but there are no new ones.
    # Performance: only what changed is looked at, for all complete regions
    # kept at once (a bit per complete region, see _containing).
    region_of_before = previous.tables[2]
    blocked_before = previous._region_by_bit
    if 0 in region_of_before.values() or 0 in self.tables[2].values():
      # (cells without a region don't occur in the solver)
      for mask in previous._known:
        self._remember(mask)
      return
    containing = {}
    impossible = 0
    only_fewer = True
    newly_blocked = []
    for R,cells in self.tables[3].items():
      mask = self.region_mask[R]
      if previous.region_mask.get(R) == mask:
        parts = (R,)
        containing[R] = previous._containing.get(R,0)
      else:
        # the region merged: it is in the complete regions that have all its parts
        parts = {region_of_before[cell] for cell in cells}
        every, some = -1, 0
        for part in parts:
          known = previous._containing.get(part,0)
          every &= known
          some |= known
        containing[R] = every
        impossible |= some & ~every
        if only_fewer and not (R in parts and self._was_connected(previous,parts,mask)):
          only_fewer = False
      before = 0
      for part in parts:
        before |= blocked_before[previous.region_mask[part] & -previous.region_mask[part]][2]
      blocked = self._region_by_bit[mask & -mask][2]
      if before & ~blocked:
        # (a trial can combine regions that were disconnected)
        only_fewer = False
      if blocked & ~before:
        newly_blocked.append((R,blocked & ~before))
    for R,rest in newly_blocked:
      known = containing[R]
      while rest:
        S,cells,_ = self._region_by_bit[rest & -rest]
        rest &= ~cells
        impossible |= known & containing[S]
    if impossible:
      containing = {R: known & ~impossible for R,known in containing.items()}
    n_known = 0
    for known in containing.values():
      n_known |= known
    n_known = n_known.bit_count()
    if len(previous._known) > 500 and 2*n_known < len(previous._known):
      # most of them are impossible by now: only keep the others
      for mask in previous._known:
        self._remember(mask)
    else:
      self._known = list(previous._known)
      self._known_set = set(previous._known_set)
      self._containing = containing
    if only_fewer:
      self._complete_before = {**previous._complete_before,**previous._complete}

  def _was_connected(self,previous,parts,mask):
    # Whether the parts that merged into the region with the cells of mask
    # were next to each other. If not (e.g. two cells of a spire that don't
    # touch), the region can be in complete regions that no search before
    # could find.
    neighbours = previous.tables[0]
    parts = set(parts)
    if any(previous.region_mask[part] & ~mask for part in parts):
      return False
    todo = [parts.pop()]
    while todo and parts:
      for cell in previous.tables[3][todo.pop()]:
        for nb in neighbours[cell]:
          part = previous.tables[2][nb]
          if part in parts:
            parts.remove(part)
            todo.append(part)
    return not parts

  def regions_of(self,path):
    # the regions whose cells are in the path, in ascending order
    region_of = self.tables[2]
    return sorted({region_of[cell] for cell in mask_to_cells(path)} - {0})

  def paths(self,reg_id,limit,avoid=0,must=0):
    # Up to `limit` growth paths of reg_id that contain none of the cells in
    # avoid and all of the cells in must. Fewer than `limit` means these are
    # all of them.
    # A search that stopped at its limit is continued when more paths are
    # asked for (e.g. by a path technique of a higher difficulty).
    key = (reg_id,avoid,must)
    entry = self._found.get(key)
    if entry is None:
      every = self._found.get((reg_id,0,0))
      if (avoid or must) and every is not None and every[1] is None:
        # Performance: all paths of the region are known already (e.g.
        # regions_with_few_paths() asks for them before the paths that merge with each
        # other region), so these are the ones among them, without a search
        # of their own. (In another order than a search would find them;
        # the callers only use them as a set, or their number.)
        entry = self._found[key] = [
          [path for path in every[0] if not path & avoid and path & must == must],
          None,
        ]
      else:
        entry = self._found[key] = [[],self._search(reg_id,avoid,must)]
    found, search = entry
    if len(found) < limit and search is not None:
      # Performance: the search creates millions of short-lived tuples.
      # Python's garbage collector would scan them over and over without
      # finding anything to free, so it is paused during the search.
      gc_was_enabled = gc.isenabled()
      gc.disable()
      try:
        for path in search:
          found.append(path)
          if len(found) >= limit:
            break
        else:
          entry[1] = None
      finally:
        if gc_was_enabled:
          gc.enable()
    return found[:limit]

  def _remember(self,mask):
    # Keeps a complete region for has_paths, if it is possible: it has only
    # whole regions, and no two of its cells are disconnected. (One found
    # before the puzzle changed may not be any more. Regions only merge, so
    # its regions are still next to each other.)
    # Performance: looked at region by region instead of cell by cell
    if len(self._known) >= self.MAX_KNOWN or mask in self._known_set:
      return
    regions = self._regions_if_possible(mask)
    if regions is None:
      return
    bit = 1 << len(self._known)
    self._known.append(mask)
    self._known_set.add(mask)
    containing = self._containing
    for R in regions:
      containing[R] = containing.get(R,0) | bit

  def _regions_if_possible(self,mask):
    # the regions of a complete region, or None if it isn't possible (see _remember)
    region_by_bit = self._region_by_bit
    regions = []
    rest = mask
    while rest:
      R, cells, blocked = region_by_bit[rest & -rest]
      if cells & ~mask or blocked & mask:
        return None
      regions.append(R)
      rest ^= cells
    return regions

  def paths_with(self,reg1,reg2,limit):
    # Up to `limit` growth paths of reg1 that contain reg2 (0: all of reg1).
    # Performance: if all of them were known before the puzzle changed, the
    # ones that are still possible are all there are now, without a search.
    # (In another order than a search would find them, see paths().)
    must = self.region_mask.get(reg2,0)
    key = (reg1,0,must)
    start_mask = self.region_mask[reg1]
    entry = self._found.get(key)
    if entry is None:
      before = self._complete_before.get((reg1,reg2))
      if before is not None:
        entry = self._found[key] = [
          [mask & ~start_mask for mask in before if self._regions_if_possible(mask) is not None],
          None,
        ]
    found = self.paths(reg1,limit,must=must)
    if (reg1,reg2) not in self._complete:
      entry = self._found[key]
      if entry[1] is None:
        self._complete[(reg1,reg2)] = [path | start_mask for path in entry[0]]
    return found

  def has_paths(self,reg1,reg2,n):
    # Whether reg1 has at least n growth paths that contain reg2.
    # Performance: a complete region answers this for every pair of regions
    # in it, and mostly stays possible when the puzzle changes. So the ones
    # found are kept (also for the next GrowthPathQueries), and only pairs
    # that aren't in n of them need a search.
    if (self._containing.get(reg1,0) & self._containing.get(reg2,0)).bit_count() >= n:
      return True
    found = self.paths_with(reg1,reg2,n)
    start_mask = self.region_mask[reg1]
    for path in found:
      self._remember(path | start_mask)
    return len(found) >= n

  def regions_with_fewer_paths(self,reg1,others,n):
    # The regions in others that are in fewer than n growth paths of reg1.
    # Performance: has_paths() for all of them, with the complete regions that
    # are known already looked up here: they answer it for most regions.
    containing = self._containing
    known = containing.get(reg1,0)
    fewer = []
    for reg2 in others:
      if (known & containing.get(reg2,0)).bit_count() < n:
        if not self.has_paths(reg1,reg2,n):
          fewer.append(reg2)
        # (the search can have found more complete regions)
        known = containing.get(reg1,0)
    return fewer

  def has_path(self,reg_id,must,avoid=0):
    # Whether reg_id has a growth path with all of the cells in must and none
    # of the cells in avoid (bitmasks, none of the cells in the region).
    # Performance: mostly known from the complete regions kept for has_paths
    known = self._containing.get(reg_id,0)
    rest = must
    while rest and known:
      R,region,_ = self._region_by_bit[rest & -rest]
      rest &= ~region
      # (R = 0: a cell without a region, these aren't told apart)
      known &= self._containing.get(R,0) if R else 0
    rest = avoid
    while rest and known:
      R,region,_ = self._region_by_bit[rest & -rest]
      rest &= ~region
      known &= ~self._containing.get(R,0)
    if known:
      return True
    found = self.paths(reg_id,1,avoid=avoid,must=must)
    for path in found:
      self._remember(path | self.region_mask[reg_id])
    return bool(found)

  def regions_not_avoiding(self,reg_ids,cells):
    # The regions in reg_ids without a growth path that contains none of the
    # cells (bitmask, none of them in one of the regions).
    # Performance: has_paths_avoiding() for all of them, with the complete
    # regions that have one of the cells looked up once. That only says
    # something about the complete regions known by then (first_known), not
    # about the ones that the searches add.
    first_known = (1 << len(self._known)) - 1
    touching = 0
    rest = cells
    while rest:
      R,region,_ = self._region_by_bit[rest & -rest]
      rest &= ~region
      touching |= self._containing.get(R,0)
    avoiding = first_known & ~touching
    return [
      reg_id for reg_id in reg_ids
      if not self._containing.get(reg_id,0) & avoiding and not self.has_paths_avoiding(reg_id,cells)
    ]

  def has_paths_avoiding(self,reg_id,cells):
    # Whether reg_id has a growth path that contains none of the cells
    # (bitmask, none of them in the region).
    # Performance: mostly known from the complete regions kept for has_paths
    touching = 0
    rest = cells
    while rest:
      R,region,_ = self._region_by_bit[rest & -rest]
      rest &= ~region
      touching |= self._containing.get(R,0)
    if self._containing.get(reg_id,0) & ~touching:
      return True
    found = self.paths(reg_id,1,avoid=cells)
    for path in found:
      self._remember(path | self.region_mask[reg_id])
    return bool(found)

  def paths_if_few(self,reg_id,max_paths):
    # all growth paths of reg_id, or None if there are more than max_paths
    # (Performance: known without a search if enough of the complete regions
    # kept for has_paths contain it)
    if self._containing.get(reg_id,0).bit_count() > max_paths:
      return None
    found = self.paths_with(reg_id,0,max_paths+1)
    if len(found) <= max_paths:
      return found
    start_mask = self.region_mask[reg_id]
    for path in found:
      self._remember(path | start_mask)
    return None

  def paths_all_or_none(self,reg_id,limit,cells):
    # Up to `limit` growth paths of reg_id that contain either all of the
    # cells or none of them (few_paths_at_max_height)
    start_mask = self.region_mask[reg_id]
    rest = cells & ~start_mask
    if not rest:
      return self.paths(reg_id,limit)
    found = self.paths(reg_id,limit,avoid=rest)
    if len(found) < limit and not cells & start_mask:
      # (a path never contains the region's own cells, so if some of the
      # cells are in the region, no path contains all of them)
      found = found + self.paths(reg_id,limit-len(found),must=rest)
    return found

  def regions_in_every_path(self,reg_id):
    # The regions that are in every growth path of reg_id, in ascending order
    # (none if it has no paths). Each region of the first path found is
    # checked by looking for one path without it; a path that is found also
    # rules out every other region it doesn't contain.
    # Performance: the complete regions kept for has_paths answer most of
    # this without a search
    containing = self._containing
    start_mask = self.region_mask[reg_id]
    known = containing.get(reg_id,0)
    if known:
      first = self._known[(known & -known).bit_length() - 1] & ~start_mask
    else:
      found = self.paths(reg_id,1)
      if not found:
        return []
      first = found[0]
      self._remember(first | start_mask)
    candidates = self.regions_of(first)
    in_every_path = []
    for R in list(candidates):
      if R not in candidates:
        continue
      without = containing.get(reg_id,0) & ~containing.get(R,0)
      if without:
        other = self._known[(without & -without).bit_length() - 1]
      else:
        found = self.paths(reg_id,1,avoid=self.region_mask[R])
        if not found:
          in_every_path.append(R)
          continue
        other = found[0] | start_mask
        self._remember(other)
      candidates = [S for S in candidates if other & self.region_mask[S]]
    return in_every_path

  def _step_tables(self):
    # Lookup tables for the steps of the search, per cell (by its bit): what
    # it adds when it joins the region. They only depend on the puzzle
    # state, not on the region that grows, so they are built once for all
    # searches (and not at all if every answer comes from the cache).
    if self._steps is not None:
      return self._steps
    neighbours, disconnected_mask, region_of, region_cells, region_mask = self.tables
    target_size = self.puzzle_size
    # per cell: the cells added when it joins (the cell, or its whole
    # region), their neighbours, and the cells that can't join any more once
    # they have joined (the cells they are disconnected from;
    # cell_connections is symmetric, so disconnected_mask[c] is also the set
    # of cells c is disconnected from)
    add_mask_by_bit = {}
    step_by_bit = {}
    # exact_mask[n]: the cells that add exactly n cells when they join
    # below_mask[n]: the cells that add fewer than n cells (the other cells
    # of the frontier would make the region too big)
    exact_mask = [0]*(target_size+1)
    below_mask = [0]*(target_size+1)
    for cell in ALL_CELLS:
      bit = CELL_BIT[cell]
      R = region_of[cell]
      add_cells = region_cells[R] if R != 0 else (cell,)
      add_mask = region_mask[R] if R != 0 else bit
      nb_mask = 0
      blocks = 0
      for c in add_cells:
        blocks |= disconnected_mask[c]
        for nb in neighbours[c]:
          nb_mask |= CELL_BIT[nb]
      # a cell in the frontier is never in the region yet, and regions join
      # whole, so this is also the number of new cells
      size = add_mask.bit_count()
      add_mask_by_bit[bit] = add_mask
      step_by_bit[bit] = (add_mask, size, blocks, nb_mask)
      if size <= target_size:
        exact_mask[size] |= bit
      for n in range(size+1,target_size+1):
        below_mask[n] |= bit
    self._steps = (exact_mask, below_mask, add_mask_by_bit, step_by_bit)
    return self._steps

  def _distance_table(self,must):
    # bit of a cell -> the smallest number of steps from any cell that joins
    # with it (the cell, or its whole region) to one of the cells in must,
    # going through cells a region could reach. A state that doesn't
    # contain any cell of must yet needs at least (distance - 1) more cells
    # to get there.
    table = self._distances.get(must)
    if table is not None:
      return table
    neighbours = self.tables[0]
    add_mask_by_bit = self._step_tables()[2]
    far = 2*self.puzzle_size*self.puzzle_size
    table = dict.fromkeys(add_mask_by_bit,far)
    layer = mask_to_cells(must)
    seen = set(layer)
    d = 0
    while layer:
      next_layer = []
      for cell in layer:
        bit = CELL_BIT[cell]
        if table[bit] == far:
          # the first cell of its region that is found has the smallest
          # distance: it counts for all cells that join with it
          rest = add_mask_by_bit[bit]
          while rest:
            low = rest & -rest
            rest ^= low
            table[low] = d
        for nb in neighbours[cell]:
          if nb not in seen:
            seen.add(nb)
            next_layer.append(nb)
      layer = next_layer
      d += 1
    self._distances[must] = table
    return table

  def _search(self,reg_id,avoid,must):
    # Depth first search over the states of the region (sets of cells, each
    # one looked at once), so that the first paths are found after a few
    # states. Yields the paths one by one.
    #
    # Performance: this search can visit a huge number of states, so
    #  - each state is a bitmask (one bit per cell, an int) instead of a set
    #    of coordinates: combining, comparing and hashing states is then a
    #    single integer operation
    #  - neighbours, disconnected cells and regions are looked up in tables
    #    built once beforehand (the puzzle doesn't change during the search)
    #  - the frontier (cells that could be added next) is a bitmask too, and
    #    what a cell adds when it joins is looked up by its bit
    #  - each state also keeps the bitmask of cells that can't join any more,
    #    so new neighbours are checked all at once instead of one by one
    #  - the cells of the frontier are looked at in two groups, the ones that
    #    complete the region (exactly the cells still missing) and the ones
    #    that keep it below n cells
    neighbours, disconnected_mask, region_of, region_cells, region_mask = self.tables
    exact_mask, below_mask, add_mask_by_bit, step_by_bit = self._step_tables()
    start_mask = region_mask[reg_id]
    not_start = ~start_mask
    # cells that can't join: the cells to avoid, and the cells some cell of
    # the region is disconnected from
    blocked = avoid
    neighbour_mask = 0
    for cell in region_cells[reg_id]:
      blocked |= disconnected_mask[cell]
      for nb in neighbours[cell]:
        neighbour_mask |= CELL_BIT[nb]
    frontier = neighbour_mask & ~(start_mask | blocked)
    remaining = self.puzzle_size - start_mask.bit_count()
    seen = {start_mask}
    seen_add = seen.add

    if not must:
      stack = [(start_mask,frontier,blocked,remaining)]
      pop = stack.pop
      push = stack.append
      while stack:
        mask, frontier, blocked, remaining = pop()
        # cells that complete the region: each one gives a path
        todo = frontier & exact_mask[remaining]
        while todo:
          low = todo & -todo
          todo ^= low
          new_mask = mask | add_mask_by_bit[low]
          if new_mask in seen:
            continue
          seen_add(new_mask)
          yield new_mask & not_start
        # cells that keep the region below n cells: each one gives a new state
        todo = frontier & below_mask[remaining]
        while todo:
          low = todo & -todo
          todo ^= low
          add_mask, add_size, add_blocks, add_neighbours = step_by_bit[low]
          new_mask = mask | add_mask
          if new_mask in seen:
            continue
          seen_add(new_mask)
          # a cell can join if it is next to the region and no cell of the
          # region is disconnected from it (also a cell that was next to the
          # region before: the old breadth first search kept those in the
          # frontier, and so found paths with cells disconnected from each
          # other)
          new_blocked = blocked | add_blocks
          push((
            new_mask,
            (frontier | add_neighbours) & ~(new_mask | new_blocked),
            new_blocked,
            remaining - add_size,
          ))
      return

    # the same, but only for paths that contain the cells in must: a state
    # is dropped as soon as it can't get all of them any more (one of them
    # is disconnected from it, or it has too few cells left to get there)
    if must & start_mask:
      return
    distance_of = self._distance_table(must)
    n_must = must.bit_count()
    distance = min(distance_of[CELL_BIT[cell]] for cell in region_cells[reg_id])
    if must & blocked or distance - 1 + n_must > remaining:
      return
    stack = [(start_mask,frontier,blocked,remaining,distance)]
    pop = stack.pop
    push = stack.append
    while stack:
      mask, frontier, blocked, remaining, distance = pop()
      todo = frontier & exact_mask[remaining]
      missing = must & ~mask
      if missing:
        # Performance: a cell that completes the region has to bring the
        # cells of must that are still missing, so it joins together with
        # the first of them (it is in the same region, or it is that cell).
        # The other cells would be skipped below anyway.
        todo &= add_mask_by_bit[missing & -missing]
      while todo:
        low = todo & -todo
        todo ^= low
        new_mask = mask | add_mask_by_bit[low]
        if new_mask & must != must or new_mask in seen:
          continue
        seen_add(new_mask)
        yield new_mask & not_start
      todo = frontier & below_mask[remaining]
      while todo:
        low = todo & -todo
        todo ^= low
        add_mask, add_size, add_blocks, add_neighbours = step_by_bit[low]
        new_mask = mask | add_mask
        if new_mask in seen:
          continue
        new_blocked = blocked | add_blocks
        new_remaining = remaining - add_size
        missing = must & ~new_mask
        if missing & new_blocked:
          continue
        if missing == must:
          new_distance = distance_of[low]
          if new_distance > distance:
            new_distance = distance
          if new_distance - 1 + n_must > new_remaining:
            continue
        elif missing.bit_count() > new_remaining:
          continue
        else:
          new_distance = 0
        seen_add(new_mask)
        push((
          new_mask,
          (frontier | add_neighbours) & ~(new_mask | new_blocked),
          new_blocked,
          new_remaining,
          new_distance,
        ))

class Spire:
  def __init__(self,clue,cells,cell_candidates,min_len,max_len,puzzle_size=9):
    if len(cells) != max_len or len(cell_candidates) != max_len:
      raise ValueError("Spire().__init__(): required that len(cells)==len(cell_candidates)==max_len")
    
    self.puzzle_size = puzzle_size
    self.clue = clue
    self.cells = cells
    self.cell_candidates = [
      set(digs)
      for digs in cell_candidates
    ]
    self.min_len = min_len
    self.max_len = max_len
    # counts every change of the heights and the killer combos (issue #94,
    # see CrustPuzzle.n_spire_changes)
    self.n_changes = 0
    # n_candidate_changes at the last CrustPuzzle.update_spire()
    self.updated_at = -1
    
    self.allowed_digits = set()
    for digs in self.cell_candidates:
      self.allowed_digits = self.allowed_digits | digs
    
    self.killer_combos = {}
    for L in range(min_len,max_len+1):
      self.killer_combos[L] = self.get_killer_combos(L,self.clue,self.allowed_digits)
    
    self.locked_digits = self.get_locked_digits()
  
  def copy(self):
    # Performance: much faster than copy.deepcopy() (used for every trial &
    # error copy of the puzzle). The lists and sets that can change are
    # copied; the combos themselves are never changed in place, only
    # filtered into new lists, so they are shared.
    new = Spire.__new__(Spire)
    new.__dict__.update(self.__dict__)
    new.cells = list(self.cells)
    new.cell_candidates = [set(digs) for digs in self.cell_candidates]
    new.allowed_digits = set(self.allowed_digits)
    new.killer_combos = {L: list(combos) for L,combos in self.killer_combos.items()}
    new.locked_digits = set(self.locked_digits)
    new.puzzle_size = self.puzzle_size
    return new

  def get_killer_combos(self, cage_size, target_sum, allowed_digits):
    return [
        set(comb)
        for comb in itertools.combinations(allowed_digits, cage_size)
        if sum(comb) == target_sum
    ]    
    
  def get_locked_digits(self):
    locked_digs = set(range(1,self.puzzle_size+1))
    for L in self.killer_combos.keys():
      for combo in self.killer_combos[L]:
        locked_digs = locked_digs & combo
        if not locked_digs:
          return set()
    return locked_digs
  
  def get_missing_digits(self):
    missing_digs = set(range(1,self.puzzle_size+1))
    for L in self.killer_combos.keys():
      for combo in self.killer_combos[L]:
        missing_digs = missing_digs - combo
        if not missing_digs:
          return set()
    return missing_digs
  
  def set_combos(self,L,combos):
    # the only way to change the killer combos of a height from outside, so
    # that n_changes counts it
    self.killer_combos[L] = combos
    self.n_changes += 1

  def filter_combos(self):
    self.n_changes += 1
    for L in self.killer_combos.keys():
      self.killer_combos[L] = [
        combo
        for combo in self.killer_combos[L]
        if not any([
            (combo & self.cell_candidates[i]) == set()
            for i in range(L)
          ])
      ]
  
  def set_min(self,new_min):
    if new_min > self.min_len:
      self.n_changes += 1
      for L in range(self.min_len,new_min):
        if L in self.killer_combos.keys():
          del self.killer_combos[L]
      self.min_len = new_min
      
    else:
      raise ValueError("Spire().set_min(): new min must be larger than old min")
    
  def set_max(self,new_max):
    if new_max < self.max_len:
      self.n_changes += 1
      for L in range(new_max+1,self.max_len+1):
        if L in self.killer_combos.keys():
          del self.killer_combos[L]
      self.max_len = new_max
      while len(self.cells) > self.max_len:
        self.cells.pop()
        self.cell_candidates.pop()
      
    else:
      raise ValueError("Spire().set_max(): new max must be smaller than old max")  
    
  def get_n_combos(self):
    return sum([
      len(self.killer_combos[L])
      for L in self.killer_combos.keys()
    ])
  
  def get_n_combos_per_len(self,L):
    return len(self.killer_combos[L])
  
  def get_cur_lengths(self):
    return self.killer_combos.keys()
  
  def remove_length(self,L):
    self.n_changes += 1
    del self.killer_combos[L]
    
  def get_min(self):
    return self.min_len
  
  def get_max(self):
    return self.max_len
    
  def is_known_height(self):
    return self.min_len==self.max_len
  
  def get_clue(self):
    return self.clue
  
  def get_all_combos(self):
    res = []
    for L in self.killer_combos.keys():
      for combo in self.killer_combos[L]:
        res.append(combo)
    return res
    
  
  


