
import gc
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from collections import deque, OrderedDict


# helpers ######################################################################

ALL_DIGITS = tuple()
SIDE_COORDS = {}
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
    SIDE_COORDS[("bottom",_i)] = [(n-1-j,_i) for j in range(n)]
    SIDE_COORDS[("top",_i)] = [(j,_i) for j in range(n)]
    SIDE_COORDS[("left",_i)] = [(_i,j) for j in range(n)]
    SIDE_COORDS[("right",_i)] = [(_i,n-1-j) for j in range(n)]
  
  # cells as bits of an int (cell (i,j) -> bit n*i+j), used to store sets of
  # cells compactly where performance matters
  ALL_CELLS[:] = [(i,j) for i in range(n) for j in range(n)]
  CELL_BIT.clear()
  CELL_BIT.update({cell: 1 << (n*cell[0] + cell[1]) for cell in ALL_CELLS})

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

# Growth paths of a region only depend on the puzzle state the region can
# reach while growing to n cells. After a step most regions' surroundings are
# unchanged, so their paths are kept here instead of being searched again.
# Shared by all puzzle objects (also the copies made by trial & error), and
# limited by the total number of stored paths so memory stays bounded.
GROWTH_PATH_CACHE = OrderedDict()
GROWTH_PATH_CACHE_MAX_PATHS = 1_000_000
_growth_path_cache_n_paths = 0

def _cache_growth_paths(key, results):
  global _growth_path_cache_n_paths
  n_paths = len(results[0])
  if n_paths > GROWTH_PATH_CACHE_MAX_PATHS:
    return
  GROWTH_PATH_CACHE[key] = (results, n_paths)
  _growth_path_cache_n_paths += n_paths
  while _growth_path_cache_n_paths > GROWTH_PATH_CACHE_MAX_PATHS:
    _, (_, n_old) = GROWTH_PATH_CACHE.popitem(last=False)
    _growth_path_cache_n_paths -= n_old
################################################################################

class PathsWithRegion:
  # The growth paths of a region that merge with another region R, i.e. the
  # paths in all_paths that contain R's cells (regions join whole), in the
  # same order (see get_growth_paths_to_all). Behaves like a list of these
  # paths. The number of paths is known from the search; the list itself is
  # only made the first time it is read, most of them are only counted.
  __slots__ = ("all_paths", "mask", "n_paths", "_paths")

  def __init__(self, all_paths, mask, n_paths):
    self.all_paths = all_paths
    self.mask = mask
    self.n_paths = n_paths
    self._paths = None

  def paths(self):
    if self._paths is None:
      mask = self.mask
      self._paths = [path for path in self.all_paths if path & mask]
    return self._paths

  def __len__(self):
    return self.n_paths

  def __iter__(self):
    return iter(self.paths())

  def __getitem__(self, index):
    return self.paths()[index]

  def __eq__(self, other):
    return self.paths() == list(other)

################################################################################

class PuzzleContradiction(Exception):
  # raised when the puzzle reaches a state that no solution can have,
  # e.g. a spire whose minimum height is larger than its maximum height.
  # On the real puzzle this means the clues have no solution; inside a
  # trial & error copy it means the assumption that was tried is wrong.
  pass

# CrustPuzzle class ############################################################

class CrustPuzzle:
  def __init__(self,top=None,bottom=None,left=None,right=None,givens=None,puzzle_size=9,given_borders=[]):
    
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
    # disconnected_masks table, kept up to date as connections change
    self._disc_masks = None
    self._disc_masks_owner = None
    self.disregions = []
    # region -> regions it is disconnected from, built from disregions when
    # needed (see _disregion_index_for)
    self._disregion_index = None
    self._disregion_index_owner = None
    #self.growth_paths = []
    self.growth_paths = {}
    self.need_to_update_paths = True
    self.need_to_run_geoforcing = True
    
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
    givens = [[int(givens[i+puzzle_size*j]) for i in range(puzzle_size)] for j in range(puzzle_size)]
    for i in range(puzzle_size):
      for j in range(puzzle_size):
        if givens[i][j]>0:
          self.solve_digit(i,j,givens[i][j])
          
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
    for R in range(1,len(self.regions)+1):
      if not self.regions[R-1]:
        for i in range(len(self.disregions)-1,-1,-1):
          if R in self.disregions[i]:
            del self.disregions[i]
            self._disregion_index = None
            
  def get_regions(self):
    return [i+1 for i in range(len(self.regions)) if self.regions[i]]
  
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
    return np.where(np.array(self.final_regions)==reg_id)[0][0]
  
  def is_complete_region(self,reg_id):
    return len(self.get_region_coords(reg_id))==self.puzzle_size
  
  def get_completed_regions(self):
    return [
      R
      for R in self.get_regions()
      if self.is_complete_region(R)
    ]    
  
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
    
  def get_side_head_regions(self,side):
    head_regions = set()
    for i in range(self.puzzle_size):
      thecoords = self.get_side_coords(side,i)
      if self.region_grid[thecoords[0]] > 0:
        head_regions.add(self.region_grid[thecoords[0]])
    return head_regions
  
  def get_region_spire_ids(self,reg_id,side):
    return [
      (side,i)
      for i in range(self.puzzle_size)
      if self.region_grid[self.get_side_coords(side,i)[0]]==reg_id
      and self.get_clue(side,i)>0
    ]
    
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
      thecoords = self.get_side_coords(side,i)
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
      thecoords = self.get_side_coords(side,i)
      if thespire.min_len != self.get_min(side,i):
        thespire.set_min(self.get_min(side,i))
        flag = True
        
      if thespire.max_len != self.get_max(side,i):
        thespire.set_max(self.get_max(side,i))
        flag = True
        
      for k in range(self.get_max(side,i)):
        if set(self.get_candidate_digits(*thecoords[k])) != thespire.cell_candidates[k]:
          thespire.cell_candidates = [
            set(self.get_candidate_digits(*thecoords[j]))
            for j in range(self.get_max(side,i))
          ]
          flag = True
          break
        
      if flag:
        thespire.filter_combos()
        
    return flag

  def is_solved(self,i,j):
    return self.solution[i,j]>0
  
  def is_region_assigned(self,i,j):
    return self.region_grid[i,j]>0
  
  def is_candidate(self,i,j,d):
    return self.candidates[i,j][d-1]==1
  
  def unset_candidate(self,i,j,d):
    self.candidates[i,j][d-1] = 0
    self._cand_cache.pop((i,j),None)

  def get_candidate_digits(self,i,j):
    # Performance: called millions of times, and reading the numpy array is
    # slow, so each cell's list is kept until one of its candidates is unset
    # (unset_candidate is the only place candidates change) or the array is
    # replaced (e.g. in quick_copy()). Returns a copy, so callers may change it.
    if self._cand_cache_owner is not self.candidates:
      self._cand_cache = {}
      self._cand_cache_owner = self.candidates
    digits = self._cand_cache.get((i,j))
    if digits is None:
      # tolist() and a plain loop are faster than np.where
      digits = [d for d,is_cand in zip(ALL_DIGITS,self.candidates[i,j].tolist()) if is_cand]
      self._cand_cache[(i,j)] = digits
    return list(digits)
  
  def solve_digit(self,i,j,d):
    n = self.puzzle_size
    
    if not (1 <= d <= n and self.is_candidate(i,j,d)):
      raise PuzzleContradiction(
        "cell " + str((i,j)) + " would have to be " + str(d)
        + " (candidates: " + str(self.get_candidate_digits(i,j)) + ")"
      )
    # set solution to d
    self.solution[i,j] = d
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
    res = []
    for coord in self.get_region_coords(reg_id):
      if self.is_solved(*coord):
        res.append(self.solution[coord])
    return res
  
  def get_solved_in_row(self,row):
    return [self.solution[row,j] for j in range(self.puzzle_size) if self.is_solved(row,j)]
  
  def get_solved_in_col(self,col):
    return [self.solution[i,col] for i in range(self.puzzle_size) if self.is_solved(i,col)]
  
  def get_solved_in_spire(self,side,i):
    return [
      self.solution[cell]
      for cell in self.get_side_coords(side,i)[0:self.get_min(side,i)]
      if self.is_solved(*cell)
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
    self.cell_connections[i,j,i2,j2] = 1
    self.cell_connections[i2,j2,i,j] = 1
    self._neigh_cache_owner = None
    if self._disc_masks_owner is self.cell_connections:
      # keep the table of disconnected cells up to date (see disconnected_masks)
      # (bits from CELL_BIT: i, j can be numpy ints, and 1 << numpy int
      # overflows past 64 bits)
      self._disc_masks[self.puzzle_size*i2 + j2] &= ~CELL_BIT[i,j]
      self._disc_masks[self.puzzle_size*i + j] &= ~CELL_BIT[i2,j2]
    
  def set_disconnected(self,i,j,i2,j2):
    self.cell_connections[i,j,i2,j2] = -1
    self.cell_connections[i2,j2,i,j] = -1
    self._neigh_cache_owner = None
    if self._disc_masks_owner is self.cell_connections:
      # keep the table of disconnected cells up to date (see disconnected_masks)
      # (bits from CELL_BIT: i, j can be numpy ints, and 1 << numpy int
      # overflows past 64 bits)
      self._disc_masks[self.puzzle_size*i2 + j2] |= CELL_BIT[i,j]
      self._disc_masks[self.puzzle_size*i + j] |= CELL_BIT[i2,j2]
    
  #def disconnect_cells(self)
    
  def disconnect_from_reg(self,coord,reg_id):
    
    # disconnect coord from all cells in reg_id
    for cell in self.get_region_coords(reg_id):
      self.set_disconnected(*coord,*cell)
      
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
    coords = set(coords)
    if self.regions:
      reglist = []
      for i in range(len(self.regions)):
        if self.regions[i] & coords:
          reglist = reglist + [i]
      if reglist:
        head_reg = reglist[0]
        orig_coords = self.regions[head_reg]
        self.regions[head_reg] = self.regions[head_reg].union(coords)
        for i in range(1,len(reglist)):
          self.regions[head_reg] = self.regions[head_reg].union(self.regions[reglist[i]])
          self.regions[reglist[i]] = set()
          #self.growth_paths[reglist[i]] = []
        for coord in self.regions[head_reg]:
          self.region_grid[coord] = head_reg+1
        for c1 in self.regions[head_reg]:
          for c2 in self.regions[head_reg]:
            self.set_connected(*c1,*c2)
        for other_reg in self.get_regions():
          if other_reg != head_reg:
            for c in self.regions[head_reg]:
              if self.is_disconnected_from_reg(c,other_reg):
                self.disconnect_regions(head_reg+1,other_reg)
                break
          
        # new_coords = self.regions[head_reg] - orig_coords
        # if new_coords:
        #   self.growth_paths[head_reg] = [
        #     path - new_coords
        #     for path in self.growth_paths[head_reg]
        #     if new_coords.issubset(path)
        #   ]
        return

    # if region doesn't need to be combined with anything
    self.regions.append(coords)
    for c in coords:
      self.region_grid[c] = len(self.regions)
    for c1 in coords:
      for c2 in coords:
        self.set_connected(*c1,*c2)
    for other_reg in self.get_regions():
      if other_reg != len(self.regions):
        for c in coords:
          if self.is_disconnected_from_reg(c,other_reg):
            self.disconnect_regions(len(self.regions),other_reg)
            break
    #self.growth_paths.append(self.get_growth_paths(len(self.regions)))
    
        
  def del_last_reg(self):
    coords = self.regions[len(self.regions)-1]
    for c in coords:
      self.region_grid[c] = 0
    self.regions[len(self.regions)-1] = set()
    self.cleanup_disregions()
    self.regions.pop()
    #self.growth_paths.pop()
        
  def _disregion_index_for(self):
    # Performance: get_disconnected_regions() is called very often, and
    # searching all pairs each time is slow. The index is rebuilt after
    # disregions changed (or was replaced, e.g. in quick_copy()), and lists the
    # regions in the same order as the pairs.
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
      
    for c1 in self.get_region_coords(reg1):
      for c2 in self.get_region_coords(reg2):
        self.set_disconnected(*c1,*c2)
        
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
    for c1 in self.get_region_coords(reglist[0]):
      for c2 in self.get_region_coords(reglist[0]):
        self.set_connected(*c1,*c2)
    # make sure new house disconnected to same houses as the old ones
    for r in reglist:
      for R in self.get_disconnected_regions(r):
        if self.regions[R-1]:
          self.disconnect_regions(reglist[0],R)
    # make sure cells disconnected from all cells in the region
    for i in range(self.puzzle_size):
      for j in range(self.puzzle_size):
        if self.is_disconnected_from_reg((i,j),reglist[0]):
          self.disconnect_from_reg((i,j),reglist[0])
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
    # error copies), so the numpy arrays are read once as lists instead of
    # entry by entry (reading single entries of a numpy array is slow)
    solution = self.solution.tolist()

    # check there are no repeat solved digits
    # solved digits in row don't repeat
    for row in range(self.puzzle_size):
      solved_digs = [d for d in solution[row] if d != 0]
      if len(solved_digs) != len(set(solved_digs)):
        return False
    # solved digits in column don't repeat
    for col in range(self.puzzle_size):
      solved_digs = [solution[row][col] for row in range(self.puzzle_size) if solution[row][col] != 0]
      if len(solved_digs) != len(set(solved_digs)):
        return False
    # solved digits in region don't repeat
    for reg_id in self.get_regions():
      solved_list = []
      solved_set = set()
      for i,j in self.get_region_coords(reg_id):
        if solution[i][j]>0:
          solved_list.append(solution[i][j])
          solved_set.add(solution[i][j])
      if len(solved_list) != len(solved_set):
        return False
    ##########################################  
    
    # regions must have n or fewer cells
    for reg_id in self.get_regions():
      if len(self.get_region_coords(reg_id)) > self.puzzle_size:
        return False
      
    # check if regions have < n cells but no available ways to grow   
    for reg_id in self.get_regions():
      if len(self.get_region_coords(reg_id)) < self.puzzle_size:
        if not self.get_reg_avail_neighs(reg_id):
          return False
        
    # check if any cells have no possible candidates
    candidates = self.candidates.tolist()
    for i in range(self.puzzle_size):
      for j in range(self.puzzle_size):
        if sum(candidates[i][j])==0:
          return False
        
    # check if any spire's minimum height is above its maximum height
    for side,i in self.spires.keys():
      if self.get_min(side,i) > self.get_max(side,i):
        return False

    # check if any spires go beyond maximum height
    grid = self.region_grid.tolist()
    for side,i in self.spires.keys():
      thecoords = self.get_side_coords(side,i)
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
  
  
  # def get_growth_paths_to_all(self,reg_id):
  #   
  #   target_size = 9
  #   start_cells = self.get_region_coords(reg_id)
  #   initial_region = frozenset(start_cells)
  #   
  #   def get_neighbours(cell):
  #     all_neighbours = self.get_avail_neighs(*cell)
  #     all_neighbours = all_neighbours.union(self.get_connected_neighs(*cell))
  #     return all_neighbours
  #   
  #   initial_frontier = set()
  #   for cell in initial_region:
  #     for nb in get_neighbours(cell):
  #       if nb not in initial_region:
  #         if not self.is_disconnected_from_reg(nb,reg_id):
  #           initial_frontier.add(nb)
  #           
  #   n_paths = 0
  #   results = {}
  #   seen_states = {initial_region}
  #   Q = deque([(initial_region,initial_frontier)])
  #   while Q:
  #     current_region, frontier = Q.popleft()
  #     for next_cell in frontier:
  #       next_cell_reg = self.region_grid[next_cell]
  #       if next_cell_reg == 0:
  #         add_cells = {next_cell}
  #       else:
  #         add_cells = self.get_region_coords(next_cell_reg)
  #       new_region = current_region | add_cells
  #       if len(new_region)>9:
  #         continue
  #       if new_region in seen_states:
  #         continue
  #       seen_states.add(new_region)
  #       if len(new_region)==target_size:
  #         regs_in_this = set()
  #         for c in new_region:
  #           regs_in_this.add(self.region_grid[c])
  #         for R in regs_in_this - set([reg_id]):
  #           if R in results.keys():
  #             results[R].append(set(new_region) - set(start_cells))
  #           else:
  #             results[R] = [set(new_region) - set(start_cells)]
  #         n_paths += 1
  #         continue
  #       new_frontier = set(frontier) - add_cells
  #       for c in add_cells:
  #         for nb in get_neighbours(c):
  #           if nb not in new_region:
  #             flag = True
  #             for cell in new_region:
  #               if self.is_disconnected(*cell,*nb):
  #                 flag = False
  #                 break
  #             if flag:
  #               new_frontier.add(nb)
  #       Q.append((new_region,new_frontier))
  #       
  #   results[0] = n_paths
  #   return results
  
  def _growth_path_tables(self):
    # lookup tables for get_growth_paths_to_all(); they only depend on the
    # current puzzle state, so they are built once for all regions
    neighbours = {cell: self.get_reach_neighs(*cell) for cell in ALL_CELLS}
    # disconnected_mask[nb] = cells c with cell_connections[c,nb] == -1
    masks = self.disconnected_masks()
    disconnected_mask = {cell: masks[k] for k,cell in enumerate(ALL_CELLS)}
    # plain ints (not numpy ints, which are slower to hash and compare)
    grid = self.region_grid.tolist()
    region_of = {(i,j): grid[i][j] for i,j in ALL_CELLS}
    region_cells = {R: self.get_region_coords(R) for R in self.get_regions()}
    region_mask = {R: cells_to_mask(cells) for R,cells in region_cells.items()}
    # the per-cell tables of the search, made from the tables above by
    # _growth_step_tables() the first time a search needs them
    step_tables = {}
    return neighbours, disconnected_mask, region_of, region_cells, region_mask, step_tables

  def _growth_step_tables(self,tables):
    # Lookup tables for the search in get_growth_paths_to_all() that only
    # depend on the puzzle state, not on the region that grows.
    # Performance: they used to be built in every search. init_growth_paths()
    # searches the paths of every region with the same tables, and
    # OnePossibleGrowthPath stops each search after two paths, so building
    # them took a large part of the time. They are built once per tables now.
    neighbours, disconnected_mask, region_of, region_cells, region_mask, step_tables = tables
    if step_tables:
      return step_tables["steps"]
    target_size = self.puzzle_size
    # cells that already belong to some region
    assigned_mask = 0
    for mask in region_mask.values():
      assigned_mask |= mask

    # per cell (by bit index): the cells added when it joins (the cell, or its
    # whole region), their neighbours, and the cells that can't join any more
    # once they have joined (the cells they are disconnected from;
    # cell_connections is symmetric, so disconnected_mask[c] is also the set
    # of cells c is disconnected from)
    add_mask_of = []
    add_neighbours_of = []
    add_blocks_of = []
    for cell in ALL_CELLS:
      R = region_of[cell]
      add_cells = region_cells[R] if R != 0 else (cell,)
      add_mask_of.append(region_mask[R] if R != 0 else CELL_BIT[cell])
      nb_mask = 0
      blocks = 0
      for c in add_cells:
        blocks |= disconnected_mask[c]
        for nb in neighbours[c]:
          nb_mask |= CELL_BIT[nb]
      add_neighbours_of.append(nb_mask)
      add_blocks_of.append(blocks)
    # region of each cell by bit index, for the cells of finished paths
    region_by_bit = [region_of[cell] for cell in ALL_CELLS]
    # the same looked up by the cell's bit, with the cells of its region
    # (0 for cells without a region)
    region_by_lowbit = {1 << k: R for k,R in enumerate(region_by_bit)}
    region_mask_by_lowbit = {
      1 << k: (region_mask[R] if R != 0 else 0) for k,R in enumerate(region_by_bit)
    }
    # number of cells each cell adds when it joins: a cell in the frontier is
    # never in the region yet, and regions join whole, so this is also the
    # number of new cells
    add_size_of = [mask.bit_count() for mask in add_mask_of]
    # Performance: the cells of the frontier are looked at in two groups,
    # the ones that complete the region (exactly the cells still missing)
    # and the ones that keep it below 9 cells. The two groups give states of
    # different sizes, so they never meet in seen_states, and each group is
    # still looked at in bit order: paths and new states are listed in the
    # same order as when both groups are looked at together.
    # exact_mask[n]: the cells that add exactly n cells when they join
    # below_mask[n]: the cells that add fewer than n cells (the other cells
    # of the frontier would make the region too big)
    exact_mask = [0]*(target_size+1)
    below_mask = [0]*(target_size+1)
    for k,size in enumerate(add_size_of):
      if size <= target_size:
        exact_mask[size] |= 1 << k
      for n in range(size+1,target_size+1):
        below_mask[n] |= 1 << k
    # what a cell adds when it joins, looked up by its bit: one dict lookup
    # instead of finding the bit index (int.bit_length) and several list lookups
    add_mask_by_bit = {1 << k: mask for k,mask in enumerate(add_mask_of)}
    step_by_bit = {
      1 << k: (add_mask_of[k], add_size_of[k], add_blocks_of[k], add_neighbours_of[k])
      for k in range(len(ALL_CELLS))
    }
    steps = (
      assigned_mask, region_by_bit, region_by_lowbit, region_mask_by_lowbit,
      exact_mask, below_mask, add_mask_by_bit, step_by_bit,
    )
    step_tables["steps"] = steps
    return steps

  def _growth_path_key(self,reg_id,tables):
    # Everything get_growth_paths_to_all(reg_id) reads, so equal keys mean
    # equal results.
    # A path adds at least one cell per step and ends at n cells, so from a
    # region of k cells the search adds cells at most n-k steps away, and looks
    # at cells one step further (and rejects them as too big). "reach" is that
    # area, where entering a region always takes the whole region along.
    neighbours, disconnected_mask, region_of, region_cells, region_mask, _ = tables
    start_cells = self.get_region_coords(reg_id)
    start_mask = cells_to_mask(start_cells)
    reach = start_mask
    layer = start_cells
    for _ in range(self.puzzle_size + 1 - len(start_cells)):
      new = 0
      for cell in layer:
        new |= cells_to_mask(neighbours[cell])
      new &= ~reach
      for cell in mask_to_cells(new):
        if region_of[cell] != 0:
          new |= region_mask[region_of[cell]]
      new &= ~reach
      if not new:
        break
      reach |= new
      layer = mask_to_cells(new)
    # cells are listed in a fixed order, so equal states give equal keys
    cells = [cell for cell in ALL_CELLS if reach & CELL_BIT[cell]]
    # cells disconnected from reg_id, as is_disconnected_from_reg() (the
    # connections are symmetric, so these are the cells some cell of the
    # region is disconnected from)
    reg_disconnected = 0
    for cell in start_cells:
      reg_disconnected |= disconnected_mask[cell]
    return (
      # the regions grow to puzzle_size cells, and the cell bits depend on it
      self.puzzle_size,
      reg_id, start_mask, reach,
      # the first frontier also depends on disconnections from reg_id
      tuple(bool(reg_disconnected & CELL_BIT[cell]) for cell in cells),
      tuple(int(region_of[cell]) for cell in cells),
      tuple(cells_to_mask(neighbours[cell]) for cell in cells),
      tuple(disconnected_mask[cell] & reach for cell in cells),
    )
  
  def get_growth_paths_to_all(self,reg_id,tables=None,limit=None):
    # Finds every way region reg_id can grow to n cells.
    # Returns {0: all paths, R: paths that merge with region R, ...},
    # where a path is the bitmask of the cells added to the region
    # (mask_to_cells() turns it into a set of cells).
    #
    # Memory: in an open grid there can be hundreds of thousands of paths
    # per region, for every region. Stored as sets of cells (one copy per
    # list) they took several GB, more than the browser version can use.
    # A bitmask is a single int, and every list shares the same int.
    #
    # Performance: this search visits a huge number of region states, so
    #  - each region state is stored as a bitmask (one bit per cell, an int)
    #    instead of a set of coordinates: combining, comparing and hashing
    #    states is then a single integer operation
    #  - neighbours, disconnected cells and regions are looked up in tables
    #    built once beforehand (the puzzle doesn't change during the search)
    #  - the frontier (cells that could be added next) is a bitmask too, and
    #    what a cell adds when it joins is looked up by its bit index
    #  - each state also keeps the bitmask of cells disconnected from it, so
    #    new neighbours are checked all at once instead of one by one
    
    # With limit, the search stops as soon as it found that many paths, and
    # only results[0] (the paths found so far) is complete.

    if tables is None:
      tables = self._growth_path_tables()
    neighbours, disconnected_mask, region_of, region_cells, region_mask, _ = tables
    (
      assigned_mask, region_by_bit, region_by_lowbit, region_mask_by_lowbit,
      exact_mask, below_mask, add_mask_by_bit, step_by_bit,
    ) = self._growth_step_tables(tables)

    target_size = self.puzzle_size
    start_cells = self.get_region_coords(reg_id)
    initial_region = frozenset(start_cells)
    start_mask = cells_to_mask(start_cells)

    # cells disconnected from reg_id, as is_disconnected_from_reg() (see
    # _growth_path_key)
    reg_disconnected = 0
    for cell in start_cells:
      reg_disconnected |= disconnected_mask[cell]
    initial_frontier = 0
    for cell in initial_region:
      for nb in neighbours[cell]:
        if nb not in initial_region:
          if not reg_disconnected & CELL_BIT[nb]:
            initial_frontier |= CELL_BIT[nb]

    start_blocks = reg_disconnected
    # cells of the regions that already have a key in results
    keyed_cells = 0

    # Performance: results[R] (the paths that merge with region R) used to be
    # a list that every path was added to, once for each region it merges
    # with: in a grid of one-cell regions that is 7 to 8 lists per path. Most
    # of these lists are only ever counted, so the paths are counted per
    # region instead, and a list is only made when it is read (see
    # PathsWithRegion). results keeps its keys in the same order as before.
    results = {}
    all_paths = results[0] = []
    # number of paths per region (0: cells without a region, not used)
    # (a list indexed by region id: faster than a dict for the many updates)
    path_counts = [0]*(max(region_mask, default=0) + 1)
    seen_states = {start_mask}
    # bound methods are looked up once, the loop below runs millions of times
    seen_add = seen_states.add
    add_path = all_paths.append
    # Performance: the states are searched level by level, each level a
    # list (a for loop over a list is faster than taking every state from a
    # deque). New states go to the end of the next level in the order they
    # are found, so states are looked at in the same order as with one queue.
    # A state is (cells, frontier, blocked cells, number of cells missing).
    level = [(start_mask,initial_frontier,start_blocks,target_size - start_mask.bit_count())]
    # (computed once instead of for every path)
    not_start = ~start_mask
    not_keyed = ~keyed_cells
    n_paths_before = 0
    stopped = False
    while level:
      next_level = []
      Q_append = next_level.append
      for current_mask, frontier, blocked, remaining in level:
        # cells that complete the region: each one gives a path
        todo = frontier & exact_mask[remaining]
        while todo:
          lowest = todo & -todo
          todo ^= lowest
          new_mask = current_mask | add_mask_by_bit[lowest]
          if new_mask in seen_states:
            continue
          seen_add(new_mask)
          path = new_mask & not_start
          rest = path & assigned_mask
          if rest & not_keyed:
            # a region without a key yet: the keys are added in the order of
            # this set
            # regions of the path's cells (0 for cells without a region),
            # looking only at the few cells that have a region
            regs_in_this = {reg_id}
            if path & ~assigned_mask:
              regs_in_this.add(0)
            while rest:
              low = rest & -rest
              regs_in_this.add(region_by_bit[low.bit_length() - 1])
              rest ^= low
            # 0 stays in the set so the regions keep their order, but it isn't
            # a key for the paths that merge with a region (#25)
            for R in regs_in_this - {reg_id,0}:
              if R not in results:
                results[R] = None
                keyed_cells |= region_mask[R]
            not_keyed = ~keyed_cells
          # the region of the cell that completes the path is counted here,
          # the regions the state already had once for all its paths, below
          path_counts[region_by_lowbit[lowest]] += 1
          add_path(path)
          if limit is not None and len(all_paths) >= limit:
            break
        else:
          n_new_paths = len(all_paths) - n_paths_before
          if n_new_paths:
            rest = current_mask & not_start & assigned_mask
            while rest:
              low = rest & -rest
              path_counts[region_by_lowbit[low]] += n_new_paths
              rest &= ~region_mask_by_lowbit[low]
          n_paths_before = len(all_paths)
          # cells that keep the region below 9 cells: each one gives a new state
          todo = frontier & below_mask[remaining]
          while todo:
            lowest = todo & -todo
            todo ^= lowest
            add_mask, add_size, add_blocks, add_neighbours = step_by_bit[lowest]
            new_mask = current_mask | add_mask
            if new_mask in seen_states:
              continue
            seen_add(new_mask)
            # a cell can join if it is next to the region and no cell of the
            # region is disconnected from it (also a cell that was in the
            # frontier before this one joined)
            new_blocked = blocked | add_blocks
            Q_append((
              new_mask,
              (frontier | add_neighbours) & ~(new_mask | new_blocked),
              new_blocked,
              remaining - add_size,
            ))
          continue
        # stopped at the limit: only results[0] is complete
        stopped = True
        break
      if stopped:
        break
      level = next_level

    for R in results:
      if R != 0:
        results[R] = PathsWithRegion(all_paths, region_mask[R], path_counts[R])
    return results
  
  def get_first_growth_paths(self,reg_id,limit,tables=None):
    # the first `limit` growth paths of region reg_id (all of them if it has
    # fewer), in the order get_growth_paths_to_all() lists them. Taken from
    # the cache if all paths were found before; otherwise the search stops
    # at the limit (and isn't cached, as it isn't complete).
    if tables is None:
      tables = self._growth_path_tables()
    cached = GROWTH_PATH_CACHE.get(self._growth_path_key(reg_id,tables))
    if cached is not None:
      return cached[0][0][:limit]
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
      return self.get_growth_paths_to_all(reg_id,tables,limit=limit)[0]
    finally:
      if gc_was_enabled:
        gc.enable()

  def init_growth_paths(self):
    
    # Performance: the path search creates millions of short-lived sets.
    # Python's garbage collector would scan them over and over without finding
    # anything to free (they contain no reference cycles and are freed right
    # away anyway), so it is paused during the search.
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
      tables = self._growth_path_tables()
      self.growth_paths = {}
      for reg_id in self.get_regions():
        key = self._growth_path_key(reg_id,tables)
        cached = GROWTH_PATH_CACHE.get(key)
        if cached is not None:
          GROWTH_PATH_CACHE.move_to_end(key)
          self.growth_paths[reg_id] = cached[0]
        else:
          results = self.get_growth_paths_to_all(reg_id,tables)
          _cache_growth_paths(key,results)
          self.growth_paths[reg_id] = results
    finally:
      if gc_was_enabled:
        gc.enable()
        
    # else:
    #   
    #   def mutually_disconnected(coords,head_reg):
    #     regs = set()
    #     regs.add(head_reg)
    #     for cell in coords:
    #       regs.add(self.region_grid[cell])
    #     for r1 in regs:
    #       for r2 in regs:
    #         if r2>r1:
    #           if r2 in self.get_disconnected_regions(r1):
    #             return True
    #     return False
    #   
    #   for reg1 in self.get_regions():
    #     rm_keys = set()
    #     for reg2 in self.growth_paths[reg1].keys():
    #       self.growth_paths[reg1][reg2] = [
    #         path
    #         for path in self.growth_paths[reg1][reg2]
    #         if not mutually_disconnected(path,reg1)
    #       ]
    #       if len(self.growth_paths[reg1][reg2]) == 0 and reg2>0:
    #         rm_keys.add(reg2)
    #         
    #     for reg2 in rm_keys:
    #       del self.growth_paths[reg1][reg2]
      

  def draw(self,show=True):
    plt.close('all')
    n = self.puzzle_size
    
    # make copy of region grid and mask single cells
    region_grid_copy = self.region_grid.copy().astype(float)
    for i in range(n):
      for j in range(n):
        if self.region_grid[i,j]==0:
          region_grid_copy[i,j] = np.nan
    
    for reg_id in self.get_onecell_regions():
      cell = list(self.get_region_coords(reg_id))[0]
      region_grid_copy[cell] = np.nan
      
    unique_vals = sorted(set([
      region_grid_copy[i,j]
      for i in range(n) for j in range(n)
      if not np.isnan(region_grid_copy[i,j])
    ]))
    mapping = {val: i for i, val in enumerate(unique_vals, start=1)}
    for i in range(n):
      for j in range(n):
        if not np.isnan(region_grid_copy[i,j]):
          region_grid_copy[i,j] = mapping[region_grid_copy[i,j]]
    
    # plots the regions as colours
    fig = plt.matshow(
      region_grid_copy,
      cmap=ListedColormap(list(plt.colormaps['tab20'].colors))
    )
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
          fig.axes.text(j, i, str(self.solution[i,j]), ha="center", va="center", color="black", fontsize=25)
    
    # loop through cell_connections matrix
    for i in range(n):
      for j in range(n):
        if (j+1) < n:
          if self.is_disconnected(i,j,i,j+1):
            plt.plot([j+0.5,j+0.5],[i-0.5,i+0.5],color="black")
        if (i+1) < n:
          if self.is_disconnected(i,j,i+1,j):
            plt.plot([j-0.5,j+0.5],[i+0.5,i+0.5],color="black")
    
    # show candidate dots
    x = []
    y = []
    for i in range(n):
      for j in range(n):
        offsets = [(j+b,i+a) for a in [-0.25,0,0.25] for b in [-0.25,0,0.25]]
        for d in range(n):
          if not self.is_solved(i,j):
            if self.candidates[i,j,d]==1:
              x.append(offsets[d][0])
              y.append(offsets[d][1])
    plt.scatter(x,y,color="black",s=2)
    
    if show:
      plt.show()
    return plt.gcf()
 
################################################################################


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
  
  def filter_combos(self):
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
      for L in range(self.min_len,new_min):
        if L in self.killer_combos.keys():
          del self.killer_combos[L]
      self.min_len = new_min
      
    else:
      raise ValueError("Spire().set_min(): new min must be larger than old min")
    
  def set_max(self,new_max):
    if new_max < self.max_len:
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
    
  
  


