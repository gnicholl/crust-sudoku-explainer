
import gc
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from collections import deque


# helpers ######################################################################
def min_cells(clue):
  if clue==0:
    return 0
  
  all_digs = [9,8,7,6,5,4,3,2,1]
  res = 1
  for i in range(0,9):
    if clue > builtins.sum(all_digs[0:(i+1)]):
      res = res + 1
  return res
  
def max_cells(clue):
  all_digs = [1,2,3,4,5,6,7,8,9]
  res = 0
  for i in range(0,9):
    if clue >= builtins.sum(all_digs[0:(i+1)]):
      res = res + 1
  return res

def one_step_from(i,j):
  res = []
  if (i-1>=0):
    res.append((i-1,j))
  if (i+1<=8):
    res.append((i+1,j))
  if (j-1>=0):
    res.append((i,j-1))
  if (j+1<=8):
    res.append((i,j+1))
  return res

# cells as bits of an int (cell (i,j) -> bit 9*i+j), used to store sets of
# cells compactly where performance matters
ALL_CELLS = [(i,j) for i in range(9) for j in range(9)]
CELL_BIT = {cell: 1 << (9*cell[0] + cell[1]) for cell in ALL_CELLS}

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
################################################################################

class PuzzleContradiction(Exception):
  # raised when the puzzle reaches a state that no solution can have,
  # e.g. a spire whose minimum height is larger than its maximum height.
  # On the real puzzle this means the clues have no solution; inside a
  # trial & error copy it means the assumption that was tried is wrong.
  pass

# CrustPuzzle class ############################################################

class CrustPuzzle:
  def __init__(self,top=[0]*9,bottom=[0]*9,left=[0]*9,right=[0]*9,givens="0"*81):
    
    # puzzle states
    self.candidates = np.ones((9,9,9),dtype=int)
    self.solution = np.zeros((9,9),dtype=int)
    self.regions = []
    self.final_regions = []
    self.region_grid = np.zeros((9,9),dtype=int)
    self.region_candidates = np.ones((9,9,9),dtype=int)
    self.cell_connections = np.zeros((9,9,9,9),dtype=int)
    self.disregions = []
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
    self.top_min = [min_cells(top[i]) if top[i]>0 else 0 for i in range(9)]
    self.left_min = [min_cells(left[i]) if left[i]>0 else 0  for i in range(9)]
    self.right_min = [min_cells(right[i]) if right[i]>0 else 0  for i in range(9)]
    self.bottom_min = [min_cells(bottom[i]) if bottom[i]>0 else 0  for i in range(9)]
    
    # maximum height of each spire
    self.top_max = [max_cells(top[i]) if top[i]>0 else 0  for i in range(9)]
    self.left_max = [max_cells(left[i]) if left[i]>0 else 0  for i in range(9)]
    self.right_max = [max_cells(right[i]) if right[i]>0 else 0  for i in range(9)]
    self.bottom_max = [max_cells(bottom[i]) if bottom[i]>0 else 0  for i in range(9)]
    
    # dictionary of all spires
    self.spires = {}
    for side in ["top","left","right","bottom"]:
      for i in range(9):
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
            max_len=self.get_max(side,i)
          )
  
    # cells are connected to themselves
    for i in range(9):
      for j in range(9):
        self.cell_connections[i,j,i,j] = 1
        
    # cells must be disconnected if 9 or more steps away
    for i in range(9):
      for j in range(9):
        for i2 in range(9):
          for j2 in range(9):
            if (i > i2) | (j > j2):
              if (abs(i-i2) + abs(j-j2)) > 8:
                self.cell_connections[i,j,i2,j2] = -1
                self.cell_connections[i2,j2,i,j] = -1
                
    # "solve" given digits
    givens = [[int(givens[i+9*j]) for i in range(9)] for j in range(9)]
    for i in range(9):
      for j in range(9):
        if givens[i][j]>0:
          self.solve_digit(i,j,givens[i][j])
    
  def cleanup_disregions(self):
    for R in range(1,len(self.regions)+1):
      if not self.regions[R-1]:
        for i in range(len(self.disregions)-1,-1,-1):
          if R in self.disregions[i]:
            del self.disregions[i]
            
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
    
  def get_completed_regions(self):
    return [
      R
      for R in self.get_regions()
      if len(self.get_region_coords(R)) == 9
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
    return len(self.get_region_coords(reg_id))==9
  
  def get_clue(self,side,i):
    if not (0<=i<=8):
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
    if side=="bottom":
      return [(8-j,i) for j in range(9)]
    if side=="top":
      return [(j,i) for j in range(9)]
    if side=="left":
      return [(i,j) for j in range(9)]
    if side=="right":
      return [(i,8-j) for j in range(9)]
    
  def get_side_head_regions(self,side):
    head_regions = set()
    for i in range(9):
      thecoords = self.get_side_coords(side,i)
      if self.region_grid[thecoords[0]] > 0:
        head_regions.add(self.region_grid[thecoords[0]])
    return head_regions
  
  def get_region_spire_ids(self,reg_id,side):
    return [
      (side,i)
      for i in range(9)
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
    
  def get_candidate_digits(self,i,j):
    return list(np.where(self.candidates[i,j])[0] + 1)
  
  def solve_digit(self,i,j,d):
    if not (1 <= d <= 9 and self.is_candidate(i,j,d)):
      raise PuzzleContradiction(
        "cell " + str((i,j)) + " would have to be " + str(d)
        + " (candidates: " + str(self.get_candidate_digits(i,j)) + ")"
      )
    # set solution to d
    self.solution[i,j] = d
    for k in range(1,10):
      if k!=d:
        self.unset_candidate(i,j,k)
    
    # eliminate d as possibility in rest of row
    for r in range(0,9):
      if r!=i:
        self.unset_candidate(r,j,d)
        
    # eliminate d as possibility in rest of column
    for c in range(0,9):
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
    return [self.solution[row,j] for j in range(9) if self.solution[row,j]>0]
  
  def get_solved_in_col(self,col):
    return [self.solution[i,col] for i in range(9) if self.solution[i,col]>0]
  
  def get_solved_in_spire(self,side,i):
    return [
      self.solution[cell]
      for cell in self.get_side_coords(side,i)[0:self.get_min(side,i)]
      if self.solution[cell]>0
    ]
  
  def is_connected(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==1
  
  def is_disconnected(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==-1
  
  def possible_connection(self,i,j,i2,j2):
    return self.cell_connections[i,j,i2,j2]==0
  
  def is_disconnected_from_reg(self,coord,reg_id):
    for cell in self.get_region_coords(reg_id):
      if self.is_disconnected(*coord,*cell):
        return True
    return False
  
  def set_final_regions(self,reglist):
    # list of the final region ids
    self.final_regions = reglist
    
    # cells where we already know the region assignment
    for i in range(9):
      for j in range(9):
        if self.region_grid[i,j] in self.final_regions:
          idx = self.get_freg_index(self.region_grid[i,j])
          for k in range(9):
            if k!=idx:
              self.region_candidates[i,j,k] = 0
    
    # use cell disconnections to update region candidates
    for i in range(9):
      for j in range(9):
        for R in self.final_regions:
          if self.is_disconnected_from_reg((i,j),R):
            idx = self.get_freg_index(R)
            self.region_candidates[i,j,idx] = 0
  
  def set_connected(self,i,j,i2,j2):
    self.cell_connections[i,j,i2,j2] = 1
    self.cell_connections[i2,j2,i,j] = 1
    
  def set_disconnected(self,i,j,i2,j2):
    self.cell_connections[i,j,i2,j2] = -1
    self.cell_connections[i2,j2,i,j] = -1
    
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
        
  def get_disconnected_regions(self,reg_id):
    res = []
    for pair in self.disregions:
      if reg_id in pair:
        pair_copy = pair.copy()
        pair_copy.remove(reg_id)
        res.append(list(pair_copy)[0])
    return res
  
  def disconnect_regions(self,reg1,reg2):
    if set([reg1,reg2]) not in self.disregions:
      self.disregions.append(set([reg1,reg2]))
      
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
        raise ValueError("combine_regions: trying to combine two final regions")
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
    for i in range(9):
      for j in range(9):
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
      for i in range(9):
        for j in range(9):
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
      for k in range(9):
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
  def get_avail_neighs(self,i,j):
    neighbours = set()
    for cell in one_step_from(i,j):
      if self.possible_connection(i,j,*cell):
        neighbours = neighbours.union({cell})      
    return neighbours
  
  def get_connected_neighs(self,i,j):
    neighbours = set()
    for cell in one_step_from(i,j):
      if self.is_connected(i,j,*cell):
        neighbours = neighbours.union({cell})      
    return neighbours
  
  def get_reg_avail_neighs(self,reg_id):
    neighbours = set()
    for cell in self.get_region_coords(reg_id):
      neighbours = neighbours.union(self.get_avail_neighs(*cell))
    return neighbours
  
  def is_valid_state(self):
    
    # check there are no repeat solved digits
    # solved digits in row don't repeat
    for row in range(9):
      solved_digs = self.solution[row,:][self.solution[row,:]!=0]
      if len(solved_digs) != len(set(solved_digs)):
        return False
    # solved digits in column don't repeat
    for col in range(9):
      solved_digs = self.solution[:,col][self.solution[:,col]!=0]
      if len(solved_digs) != len(set(solved_digs)):
        return False
    # solved digits in region don't repeat
    for reg_id in self.get_regions():
      solved_list = []
      solved_set = set()
      for cell in self.get_region_coords(reg_id):
        if self.solution[cell]>0:
          solved_list.append(self.solution[cell])
          solved_set.add(self.solution[cell])
      if len(solved_list) != len(solved_set):
        return False
    ##########################################  
    
    # regions must have 9 or fewer cells
    for reg_id in self.get_regions():
      if len(self.get_region_coords(reg_id)) > 9:
        return False
      
    # check if regions have < 9 cells but no available ways to grow   
    for reg_id in self.get_regions():
      if len(self.get_region_coords(reg_id)) < 9:
        if not self.get_reg_avail_neighs(reg_id):
          return False
        
    # check if any cells have no possible candidates
    for i in range(9):
      for j in range(9):
        if sum(self.candidates[i,j])==0:
          return False
        
    # check if any spire's minimum height is above its maximum height
    for side,i in self.spires.keys():
      if self.get_min(side,i) > self.get_max(side,i):
        return False

    # check if any spires go beyond maximum height
    for side,i in self.spires.keys():
      thecoords = self.get_side_coords(side,i)
      n_in_reg = 0
      head_reg = self.region_grid[thecoords[0]]
      # region 0 means "no region yet", not a region the spire runs through
      if head_reg == 0:
        continue
      for cell in thecoords:
        if self.region_grid[cell]==head_reg:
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
    
    target_size = 9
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
        if len(new_region)>9:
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
    neighbours = {
      cell: self.get_avail_neighs(*cell).union(self.get_connected_neighs(*cell))
      for cell in ALL_CELLS
    }
    # disconnected_mask[nb] = cells c with cell_connections[c,nb] == -1
    is_disconnected = self.cell_connections == -1
    disconnected_mask = {
      (i2,j2): cells_to_mask((int(i),int(j)) for i,j in np.argwhere(is_disconnected[:,:,i2,j2]))
      for i2,j2 in ALL_CELLS
    }
    region_of = {cell: self.region_grid[cell] for cell in ALL_CELLS}
    region_cells = {R: self.get_region_coords(R) for R in self.get_regions()}
    region_mask = {R: cells_to_mask(cells) for R,cells in region_cells.items()}
    return neighbours, disconnected_mask, region_of, region_cells, region_mask
  
  def get_growth_paths_to_all(self,reg_id,tables=None):
    # Finds every way region reg_id can grow to 9 cells.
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
    # The frontier (cells that could be added next) is still a set of
    # coordinates built exactly as before, so paths are found in the same order.
    
    if tables is None:
      tables = self._growth_path_tables()
    neighbours, disconnected_mask, region_of, region_cells, region_mask = tables
    
    target_size = 9
    start_cells = self.get_region_coords(reg_id)
    initial_region = frozenset(start_cells)
    start_mask = cells_to_mask(start_cells)
    
    initial_frontier = set()
    for cell in initial_region:
      for nb in neighbours[cell]:
        if nb not in initial_region:
          if not self.is_disconnected_from_reg(nb,reg_id):
            initial_frontier.add(nb)
            
    results = {}
    results[0] = []
    seen_states = {start_mask}
    Q = deque([(start_mask,initial_frontier)])
    while Q:
      current_mask, frontier = Q.popleft()
      for next_cell in frontier:
        next_cell_reg = region_of[next_cell]
        if next_cell_reg == 0:
          add_cells = {next_cell}
          add_mask = CELL_BIT[next_cell]
        else:
          add_cells = region_cells[next_cell_reg]
          add_mask = region_mask[next_cell_reg]
        new_mask = current_mask | add_mask
        n_cells = new_mask.bit_count()
        if n_cells > target_size or new_mask in seen_states:
          continue
        seen_states.add(new_mask)
        if n_cells == target_size:
          path = new_mask & ~start_mask
          regs_in_this = {region_of[c] for c in mask_to_cells(path)}
          regs_in_this.add(reg_id)
          for R in regs_in_this - {reg_id}:
            results.setdefault(R,[]).append(path)
          results[0].append(path)
          continue
        new_frontier = set(frontier) - add_cells
        for c in add_cells:
          for nb in neighbours[c]:
            # nb can join unless it is already in the region,
            # or some cell of the region is disconnected from it
            if not (new_mask & (CELL_BIT[nb] | disconnected_mask[nb])):
              new_frontier.add(nb)
        Q.append((new_mask,new_frontier))
        
    return results
  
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
        self.growth_paths[reg_id] = self.get_growth_paths_to_all(reg_id,tables)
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
    
    # make copy of region grid and mask single cells
    region_grid_copy = self.region_grid.copy().astype(float)
    for i in range(9):
      for j in range(9):
        if self.region_grid[i,j]==0:
          region_grid_copy[i,j] = np.nan
    
    for reg_id in self.get_onecell_regions():
      cell = list(self.get_region_coords(reg_id))[0]
      region_grid_copy[cell] = np.nan
      
    unique_vals = sorted(set([region_grid_copy[i,j] for i in range(9) for j in range(9) if not np.isnan(region_grid_copy[i,j])]))
    mapping = {val: i for i, val in enumerate(unique_vals, start=1)}
    for i in range(9):
      for j in range(9):
        if not np.isnan(region_grid_copy[i,j]):
          region_grid_copy[i,j] = mapping[region_grid_copy[i,j]]
    
    # plots the regions as colours
    fig = plt.matshow(
      region_grid_copy,
      cmap=ListedColormap(list(plt.colormaps['tab20'].colors))
    )
    axis_x_2 = fig.axes.secondary_xaxis('bottom')
    axis_y_2 = fig.axes.secondary_yaxis('right')
    
    fig.axes.set_xticks(range(9),self.top)
    fig.axes.set_yticks(range(9),self.left)
    axis_x_2.set_xticks(range(9),self.bottom)
    axis_y_2.set_yticks(range(9),self.right)
    
    fig.axes.set_xticks(np.arange(-0.5, 9, 1), minor=True)
    fig.axes.set_yticks(np.arange(-0.5, 9, 1), minor=True)
    fig.axes.grid(which='minor', color='black', linestyle=':', linewidth=1)
    
    for i in range(9):
      for j in range(9):
        if self.is_solved(i,j):
          fig.axes.text(j, i, str(self.solution[i,j]), ha="center", va="center", color="black", fontsize=25)
    
    # loop through cell_connections matrix
    for i in range(9):
      for j in range(9):
        if (j+1)<=8:
          if self.is_disconnected(i,j,i,j+1):
            plt.plot([j+0.5,j+0.5],[i-0.5,i+0.5],color="black")
        if (i+1)<=8:
          if self.is_disconnected(i,j,i+1,j):
            plt.plot([j-0.5,j+0.5],[i+0.5,i+0.5],color="black")
    
    # show candidate dots
    x = []
    y = []
    for i in range(9):
      for j in range(9):
        offsets = [(j+b,i+a) for a in [-0.25,0,0.25] for b in [-0.25,0,0.25]]
        for d in range(9):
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
  def __init__(self,clue,cells,cell_candidates,min_len,max_len):
    if len(cells) != max_len or len(cell_candidates) != max_len:
      raise ValueError("Spire().__init__(): required that len(cells)==len(cell_candidates)==max_len")
    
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
  
  def get_killer_combos(self, cage_size, target_sum, allowed_digits):
    return [
        set(comb)
        for comb in itertools.combinations(allowed_digits, cage_size)
        if sum(comb) == target_sum
    ]    
    
  def get_locked_digits(self):
    locked_digs = set(range(1,10))
    for L in self.killer_combos.keys():
      for combo in self.killer_combos[L]:
        locked_digs = locked_digs & combo
        if not locked_digs:
          return set()
    return locked_digs
  
  def get_missing_digits(self):
    missing_digs = set(range(1,10))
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
    
  
  


# allowed_digits = range(1,10)  
# for target_sum in range(1,46):
#   n_combos = 0
#   for n_cells in range(1,10):
#     n_combos += len([
#       set(comb)
#       for comb in itertools.combinations(allowed_digits, n_cells)
#       if sum(comb) == target_sum      
#     ])
#   print(str(target_sum)+": "+str(n_combos))







