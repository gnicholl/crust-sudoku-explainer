
import numpy as np
import math
from collections import deque
import itertools
from src.techniques.headclasses import *

### HELPERS ####################################################################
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

def get_cells_n_steps_away(puzzle,reg_id,n,blockcells={}):
  
  Q = deque()
  visited = {}
  
  for r,c in puzzle.get_region_coords(reg_id):
    Q.append((r,c,0))
    visited[(r,c)] = 0
    
  res = set()
  
  while Q:
    r,c,dist = Q.popleft()
    
    if dist==n:
      res.add((r,c))
      continue
    
    all_neighbours = puzzle.get_avail_neighs(r,c)
    all_neighbours = all_neighbours.union(puzzle.get_connected_neighs(r,c))
    for nr,nc in all_neighbours:
      if (nr,nc) not in visited:
        if (nr,nc) not in blockcells:
          if not puzzle.is_disconnected_from_reg((nr,nc),reg_id):
            visited[(nr,nc)] = dist+1
            Q.append((nr,nc,dist+1))
        
  return res

def get_disconnected_groups(coords):
  visited = set()
  subgroups = []
  remaining_cells = set(coords)
  while remaining_cells:
    start_cell = remaining_cells.pop()
    if start_cell in visited:
      continue
    
    current_subgroup = set()
    Q = deque([start_cell])
    while Q:
      cur_cell = Q.popleft()
      current_subgroup.add(cur_cell)
      for next_cell in one_step_from(*cur_cell):
        if next_cell not in visited:
          if next_cell in remaining_cells:
            visited.add(next_cell)
            Q.append(next_cell)
    subgroups.append(current_subgroup)
    
  return subgroups
################################################################################




class RegionIsComplete(Technique):
  def __init__(self):
    super().__init__(
      message="Region has nine cells: disconnect from all other cells+regions",
      difficulty=1
    )
    self.complete_regions = set()
    
  def check_tech(self,puzzle):
    flag = False
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id))==9:
        if reg_id not in self.complete_regions:
          self.complete_regions.add(reg_id)
          
          # disconnect from unassigned cells
          for i in range(9):
            for j in range(9):
              if puzzle.region_grid[i,j] == 0:
                if not puzzle.is_disconnected_from_reg((i,j),reg_id):
                  puzzle.disconnect_from_reg((i,j),reg_id)
                  self.post_disconnect_from_reg((i,j),reg_id)
                  flag = True
          
          # disconnect from other regions
          for other_reg_id in puzzle.get_regions():
            if other_reg_id != reg_id:
              if not other_reg_id in puzzle.get_disconnected_regions(reg_id):
                puzzle.disconnect_regions(reg_id,other_reg_id)
                self.post_disconnect_regions(reg_id,other_reg_id)
                flag = True
                
    return flag  



### ONE WAY OUT ################################################################
class OneWayOut(Technique):
  def __init__(self):
    super().__init__(
      message="One way out: only one possible way for region to expand",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id))<9:
        neighbours = set()
        for cell in puzzle.get_region_coords(reg_id):
          neighbours = neighbours.union(puzzle.get_avail_neighs(*cell))
        if len(neighbours)==1:
          neigh = list(neighbours)[0]
          neigh_reg = puzzle.region_grid[neigh]
          if neigh_reg==0:
            puzzle.add_to_region(reg_id,neigh)
            self.post_add_to_region(reg_id,neigh)
          elif neigh_reg != reg_id:
            puzzle.combine_regions([reg_id,neigh_reg])
            self.post_combine_regions(reg_id,neigh_reg)
          return True
    return False

class OneWayOutSubregion(Technique):
  def __init__(self):
    super().__init__(
      message="One way out: only one possible way for sub-region to expand",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      thecoords = puzzle.get_region_coords(reg_id)
      if len(thecoords)<9:
        subgroups = get_disconnected_groups(thecoords)
        if len(subgroups)>1:
          for g in range(len(subgroups)):
            neighbours = set()
            for cell in subgroups[g]:
              neighbours = neighbours.union(puzzle.get_avail_neighs(*cell))
            if len(neighbours)==1:
              neigh = list(neighbours)[0]
              neigh_reg = puzzle.region_grid[neigh]
              if neigh_reg==0:
                puzzle.add_to_region(reg_id,neigh)
                self.post_add_to_region(reg_id,neigh)
              elif neigh_reg != reg_id:
                puzzle.combine_regions([reg_id,neigh_reg])
                self.post_combine_regions(reg_id,neigh_reg)
              return True
    return False

class OneWayOut2(Technique):
  def __init__(self):
    super().__init__(
      message="One Way Out: only one possible cell two steps away from region",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      cur_ncells = len(puzzle.get_region_coords(reg_id))
      if cur_ncells<=7:
        grow1_cells = get_cells_n_steps_away(puzzle,reg_id,1,{})
        grow2_cells = get_cells_n_steps_away(puzzle,reg_id,2,{})
        if (len(grow1_cells) + cur_ncells) < 9:
          if len(grow2_cells)==1:
            new_cell = list(grow2_cells)[0]
            if puzzle.region_grid[new_cell]==0:
              puzzle.add_to_region(reg_id,new_cell)
              self.post_add_to_region(reg_id,new_cell)
              # if only one way possible connecting cell, then also add that cell
              if not puzzle.get_connected_neighs(*new_cell):
                connector_cells = grow1_cells & puzzle.get_avail_neighs(*new_cell)
                if len(connector_cells)==1:
                  con_cell = list(connector_cells)[0]
                  puzzle.add_to_region(reg_id,con_cell)
                  self.post_add_to_region(reg_id,con_cell) 
            else:
              self.post_combine_regions(reg_id,puzzle.region_grid[new_cell])
              puzzle.combine_regions([reg_id,puzzle.region_grid[new_cell]])
            return True
    return False
  
class OneWayOut3(Technique):
  def __init__(self):
    super().__init__(
      message="One Way Out: all escape routes pass through these cells",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id))<9:
        all_paths = puzzle.get_growth_paths(reg_id)
        shared_cells = all_paths[0]
        for path in all_paths:
          shared_cells = shared_cells & path
          if not shared_cells:
            break
        if shared_cells:
          reglist = set()
          for cell in shared_cells:
            if puzzle.region_grid[cell]==0:
              puzzle.add_to_region(reg_id,cell)
              self.post_add_to_region(reg_id,cell) 
            else:
              reglist.add(puzzle.region_grid[cell])
          for R in reglist:
            self.post_combine_regions(reg_id,R)
            puzzle.combine_regions([reg_id,R])
          return True
        
    return False

  

################################################################################



### SHARED DIGITS ##############################################################
class SharedDigits(Technique):
  def __init__(self):
    super().__init__(
      message="Regions with the same digit must be disconnected",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    if not puzzle.final_regions:
      for R1 in puzzle.get_regions():
        for R2 in puzzle.get_regions():
          if R2 > R1:
            if R2 not in puzzle.get_disconnected_regions(R1):
              if set(puzzle.get_solved_in_region(R1)) & set(puzzle.get_solved_in_region(R2)):
                puzzle.disconnect_regions(R1,R2)
                self.post_disconnect_regions(R1,R2)
                flag = True
    return flag

  
class SharedDigits2(Technique):
  def __init__(self):
    super().__init__(
      message="Cell can't connect to region if all candidates are solved in that region",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for i in range(9):
      for j in range(9):
        if not puzzle.is_solved(i,j):
          thecandidates = set(puzzle.get_candidate_digits(i,j))
          cell_reg = puzzle.region_grid[i,j]
          for reg_id in puzzle.get_big_regions():
            if cell_reg not in puzzle.get_disconnected_regions(reg_id):
              solvedinreg = set(puzzle.get_solved_in_region(reg_id))
              remaining_digs = thecandidates - solvedinreg
              if not remaining_digs:
                puzzle.disconnect_regions(reg_id,cell_reg)
                self.post_disconnect_regions(reg_id,cell_reg)
                return True
    return False  
################################################################################

### REACHABLE DIGITS ###########################################################
class OnlyDigitInReach(Technique):
  def __init__(self):
    super().__init__(
      message="Only one reachable cell containing a digit missing from region => cell contained in region",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      
      # determine if any digits missing from region
      cur_digs = set()
      for coord in puzzle.get_region_coords(reg_id):
        cur_digs = cur_digs.union(set(np.where(puzzle.candidates[coord])[0]+1))
        if len(cur_digs)==9:
          break
      
      if len(cur_digs)<9:
        
        missing_digs = set([1,2,3,4,5,6,7,8,9]) - cur_digs
        cur_len = len(puzzle.get_region_coords(reg_id))
        reachable_cells = set()
        for n in range(1,9-cur_len+1):
          reachable_cells = reachable_cells.union(get_cells_n_steps_away(puzzle,reg_id,n,{}))
        for d in missing_digs:
          cells_with_d = set()
          for cell in reachable_cells:
            if puzzle.candidates[cell][d-1]:
              cells_with_d.add(cell)
          if len(cells_with_d)==1:
            new_cell = list(cells_with_d)[0]
            if puzzle.region_grid[new_cell]==0:
              puzzle.add_to_region(reg_id, new_cell)
              self.post_add_to_region(reg_id, new_cell)
            else:
              self.post_combine_regions(reg_id,puzzle.region_grid[new_cell])
              puzzle.combine_regions([reg_id,puzzle.region_grid[new_cell]])
            return True
    
    return False   


class NeedCellToReachDigit(Technique):
  def __init__(self):
    super().__init__(
      message="All paths connecting region to missing digit travel through the same cell(s)",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      
      thecoords = puzzle.get_region_coords(reg_id)
      cur_len = len(thecoords)
      if 6<=cur_len<=8:
        
        # determine if any digits missing from region
        cur_digs = set()
        for coord in thecoords:
          cur_digs = cur_digs.union(puzzle.get_candidate_digits(*coord))
          if len(cur_digs)==9:
            break
        
        if len(cur_digs)<9:
          
          missing_digs = set(range(1,10)) - cur_digs
          
          for d in missing_digs:
            # get all paths containing digit d
            paths_with_digit = []
            for path in puzzle.get_growth_paths(reg_id):
              for cell in path:
                if puzzle.is_candidate(*cell,d):
                  paths_with_digit.append(path)
                  break

            if paths_with_digit:
              # find cells that belong to all paths -> add these to region
              need_cells = set(paths_with_digit.pop(0))
              for path in paths_with_digit:
                need_cells = need_cells & set(path)
                if not need_cells:
                  break
              if need_cells:
                for new_cell in need_cells:
                  if puzzle.region_grid[new_cell]==0:
                    puzzle.add_to_region(reg_id, new_cell)
                    self.post_add_to_region(reg_id, new_cell)
                  elif puzzle.region_grid[new_cell] != reg_id:
                    self.post_combine_regions(reg_id,puzzle.region_grid[new_cell])
                    puzzle.combine_regions([reg_id,puzzle.region_grid[new_cell]])
                return True
    
    return False   
################################################################################




class Surrounded(Technique):
  def __init__(self):
    super().__init__(
      message="Surrounded: One region is surrounded on all sides by another; combine them!",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      grow1_cells = get_cells_n_steps_away(puzzle,reg_id,1,{})
      all_regs = set([puzzle.region_grid[cell] for cell in grow1_cells])
      if len(all_regs)==1:
        if 0 not in all_regs:
          new_reg = list(all_regs)[0]
          puzzle.combine_regions([reg_id,new_reg])
          self.post_combine_regions(reg_id,new_reg)
          return True
    return False 
  
class Surrounded2(Technique):
  def __init__(self):
    super().__init__(
      message="Surrounded: Regardless of spire height(s), region must be connected to neighbouring spire.",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    for side in ['top','bottom','left','right']:
      for reg_id in puzzle.get_side_head_regions(side):
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        hyp_reg = set(puzzle.get_region_coords(reg_id))
        exclude_cells = set()
        for spire_id in region_spires:
          hyp_reg = hyp_reg.union(
            puzzle.get_side_coords(*spire_id)[0:puzzle.get_max(*spire_id)]
          )
          exclude_cells.add(puzzle.get_side_coords(*spire_id)[puzzle.get_max(*spire_id)])
        if len(hyp_reg) < 9:
          neighbour_cells = set()
          for cell in hyp_reg:
            neighbour_cells = neighbour_cells.union(puzzle.get_avail_neighs(*cell))
            neighbour_cells = neighbour_cells.union(puzzle.get_connected_neighs(*cell))
          neighbour_cells = neighbour_cells - exclude_cells - hyp_reg
          neighbour_regs = set()
          for cell in neighbour_cells:
            neighbour_regs.add(puzzle.region_grid[cell])
          if len(neighbour_regs)==1 and 0 not in neighbour_regs:
            self.post_combine_regions(reg_id,list(neighbour_regs)[0])
            puzzle.combine_regions([reg_id,list(neighbour_regs)[0]])
            return True
            
    return False 


class OnePossibleGrowthPath(Technique):
  def __init__(self):
    super().__init__(
      message="Path Checking: Only one possible way for region to grow to 9 cells.",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    if puzzle.need_to_update_paths:
      puzzle.init_growth_paths()
      puzzle.need_to_update_paths = False
    
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id)) < 9:
        if len(puzzle.growth_paths[reg_id][0]) == 1:
          for cell in puzzle.growth_paths[reg_id][0][0]:
            if puzzle.region_grid[cell]==0:
              puzzle.add_to_region(reg_id,cell)
              self.post_add_to_region(reg_id,cell)             
            elif puzzle.region_grid[cell]!=reg_id:
              self.post_combine_regions(reg_id,puzzle.region_grid[cell])
              puzzle.combine_regions([reg_id,puzzle.region_grid[cell]])
          return True
            
    return False



