
import numpy as np
import itertools
import builtins
from collections import deque
from src.techniques.headclasses import *

# helpers ######################################################################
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
def get_cells_n_steps_away2(puzzle,hyp_reg,n,excl_reg):
  
  Q = deque()
  visited = {}
  
  for r,c in hyp_reg:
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
        if not puzzle.is_disconnected_from_reg((nr,nc),excl_reg[0]):
          if not puzzle.is_disconnected_from_reg((nr,nc),excl_reg[1]):
            visited[(nr,nc)] = dist+1
            Q.append((nr,nc,dist+1))
        
  return res


def is_region_orth_connected(coords):
  visited = set()
  Q = deque()
  
  start_point = list(coords)[0]
  visited.add(start_point)
  Q.append(start_point)
  
  while Q:
    cur_point = Q.popleft()
    for neigh in one_step_from(*cur_point):
      if (neigh in coords) & (neigh not in visited):
          Q.append(neigh)
          visited.add(neigh)
  
  return visited==coords
  



def shortest_path(puzzle,r_from,r_to,list_of_tests):
  Q = deque()
  avoid_regs = set(
    [r_from] + 
    puzzle.get_disconnected_regions(r_from) +
    puzzle.get_disconnected_regions(r_to)
  )
  r_from_cells = puzzle.get_region_coords(r_from)
  r_to_cells = puzzle.get_region_coords(r_to)
  
  for coord in r_from_cells:
    Q.append([{coord}])
    
  while Q:
    cur_path = Q.popleft()
    cur_cells = cur_path[-1]
      
    for cell in cur_cells:
      if cell in r_to_cells:
        res = set.union(*cur_path)
        res = res.union(r_to_cells)
        res = res.union(r_from_cells)
        return res      
      
    for cell in cur_cells:
      for neigh in puzzle.get_avail_neighs(*cell):
        if neigh not in set.union(*cur_path):
          neigh_reg = puzzle.region_grid[neigh]
          if neigh_reg not in avoid_regs:
            if not puzzle.is_disconnected_from_reg(neigh,r_from):
              if not puzzle.is_disconnected_from_reg(neigh,r_to):
                next_path = set.union(*cur_path)
                if neigh_reg==0:
                  append_set = {neigh}
                  next_path.add(neigh)
                else:
                  append_set = puzzle.get_region_coords(neigh_reg)
                  next_path = next_path.union(append_set)
                next_path = next_path.union(r_to_cells)
                next_path = next_path.union(r_from_cells)
                
                # conditions that need to be met to be a valid path
                pass_all_tests = True
                for test in list_of_tests:
                  if test=="length":
                    pass_all_tests = len(next_path)<=9
                  elif test=="isolated":
                    pass_all_tests = not region_causes_isolated_cells(puzzle,next_path)
                  elif test=="spiresum":
                    pass_all_tests = min_regsum_with_spires(puzzle,next_path)<=45
                  elif test=="smothered":
                    pass_all_tests = not smother_regions(puzzle,next_path,excl_reg=[r_from,r_to])
                  elif test=="missdigs":
                    pass_all_tests = contains_all_digits(puzzle,next_path,excl_reg=[r_from,r_to])
                  elif test=="orthconnect":
                    if len(next_path)==9:
                      pass_all_tests = is_region_orth_connected(next_path)
                  elif test=="cutoff":
                      pass_all_tests = not cuts_off_subregions(puzzle,next_path)
                  else:
                    raise ValueError("shortest_path: list_of_tests can contain: 'length','isolated','spiresum','smothered','missdigs','orthconnect','cutoff'")
                      
                  if not pass_all_tests:
                    break
                  
                if pass_all_tests:
                  Q.append(cur_path + [append_set])

  return None




################################################################################







def min_sum_exceeds_45(puzzle,hyp_reg):

  for side in ["top","bottom","left","right"]:
    regsum = 0
    coords_copy = set(hyp_reg)
    for i in range(9):
      theclue = puzzle.get_clue(side,i)
      if theclue>0:
        side_coords = puzzle.get_side_coords(side,i)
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
        regsum = regsum + min(puzzle.get_candidate_digits(*c))
    if regsum > 45:
      return True
    
  return False


def max_sum_lessthan_45(puzzle,hyp_reg):

  for side in ["top","bottom","left","right"]:
    regsum = 0
    coords_copy = set(hyp_reg)
    for i in range(9):
      theclue = puzzle.get_clue(side,i)
      if theclue>0:
        side_coords = puzzle.get_side_coords(side,i)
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
        regsum = regsum + max(puzzle.get_candidate_digits(*c))
    if regsum < 45:
      return True
    
  return False





import math


class PathChecking(Technique):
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
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    elif self.difficulty==7:
      self.max_naive_paths = 15
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    elif self.difficulty==9:
      self.max_naive_paths = 50
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    else:
      raise ValueError("bad!")
    self.message += " (difficulty: " + str(self.difficulty) + ")"
    
  def apply_path_checks(self,puzzle,coords):
    
    for func in self.check_funcs:
      if func(puzzle,coords):
        return True
      
    return False
  
  def get_valid_paths(self,puzzle,reg_id,naive_paths):
    return [
      path
      for path in naive_paths
      if not self.apply_path_checks(puzzle,path.union(puzzle.get_region_coords(reg_id)))
    ]
    
  def check_tech(self,puzzle):
    flag = False
    
    if puzzle.need_to_update_paths:
      puzzle.init_growth_paths()
      puzzle.need_to_update_paths = False
    
    for reg1 in puzzle.get_regions():
      if 0<len(puzzle.get_region_coords(reg1)) < 9:
        # see if same cells appear in all paths
        if len(puzzle.growth_paths[reg1][0]) <= self.max_naive_paths:
          all_valid_paths = self.get_valid_paths(puzzle,reg1,puzzle.growth_paths[reg1][0])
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
        master_path_dict = puzzle.growth_paths[reg1]
        for reg2 in puzzle.get_regions():
          if (reg2>reg1) and reg2 not in puzzle.get_disconnected_regions(reg1):
            if reg2 not in master_path_dict.keys():
              puzzle.disconnect_regions(reg1,reg2)
              self.post_disconnect_regions(reg1,reg2)
              flag = True
            else:
              if len(master_path_dict[reg2]) <= self.max_naive_paths:
                all_valid_paths = self.get_valid_paths(puzzle,reg1,master_path_dict[reg2])
                if len(all_valid_paths)==0:
                  puzzle.disconnect_regions(reg1,reg2)
                  self.post_disconnect_regions(reg1,reg2)
                  flag = True
            
    return flag
 

 
 
import copy
 
class HeightChecking(Technique):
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
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    elif self.difficulty==7:
      self.max_naive_paths = 15
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    elif self.difficulty==9:
      self.max_naive_paths = 50
      self.check_funcs = [region_causes_isolated_cells,smother_regions,spire_too_tall,cuts_off_subregions,min_sum_exceeds_45,max_sum_lessthan_45,region_missing_digits,region_clears_digit]
    else:
      raise ValueError("bad!")
    self.message += " (difficulty: " + str(self.difficulty) + ")"
    
  def apply_path_checks(self,puzzle,coords):
    
    for func in self.check_funcs:
      if func(puzzle,coords):
        return True
      
    return False
  
  def get_valid_paths(self,puzzle,reg_id,naive_paths):
    return [
      path
      for path in naive_paths
      if not self.apply_path_checks(puzzle,path.union(puzzle.get_region_coords(reg_id)))
    ]
    
  def check_tech(self,puzzle):
    flag = False
    
    if puzzle.need_to_update_paths:
      puzzle.init_growth_paths()
      puzzle.need_to_update_paths = False
    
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
        if len(coords_in_hyp_reg) > 9:
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          flag = True
          break
        
        # if region has 9 cells, check if that region is valid
        if len(coords_in_hyp_reg) == 9:
          if self.apply_path_checks(puzzle,coords_in_hyp_reg):
            puzzle.set_max(side,i,cur_max-1)
            self.post_set_max(side,i,cur_max-1)
            flag = True
            break
      
        # for all other big regions, check if there are any valid paths
        # ALSO: paths must contain ALL or NONE of the cells in the hypothetical region
        for reg_id in set(puzzle.get_big_regions()) - all_regions:
          if len(puzzle.get_region_coords(reg_id)) < 9:
            naive_paths = [
              path
              for path in puzzle.growth_paths[reg_id][0]
              if ((path & coords_in_hyp_reg) == set())
              or ((path & coords_in_hyp_reg) == coords_in_hyp_reg)
            ]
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
  def __init__(self):
    super().__init__(
      message="All Paths Lead Through: All paths out from region pass through the same other region => combine them",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    if puzzle.need_to_update_paths:
      puzzle.init_growth_paths()
      puzzle.need_to_update_paths = False
    
    for reg1 in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg1)) < 9:
        
        # num paths = total paths => region is always in the path => combine
        for reg2 in puzzle.growth_paths[reg1].keys():
          if reg2>0:
            if len(puzzle.growth_paths[reg1][reg2]) == len(puzzle.growth_paths[reg1][0]):
              self.post_combine_regions(reg1,reg2)
              puzzle.combine_regions([reg1,reg2]) 
              return True
            
    return False
            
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
def region_causes_isolated_cells(puzzle,hyp_reg):
  blocked = set(hyp_reg)
  visited = set()

  for path_cell in hyp_reg:
    for r,c in one_step_from(*path_cell):
      if (r,c) not in blocked and (r,c) not in visited:

        component_size = 0
        Q = deque([(r,c)])
        visited.add((r,c))

        while Q:
          cur_r, cur_c = Q.popleft()
          component_size += 1

          all_neighbours = puzzle.get_avail_neighs(cur_r, cur_c)
          all_neighbours = all_neighbours.union(puzzle.get_connected_neighs(cur_r, cur_c))
          for nr,nc in all_neighbours:
            if (nr,nc) not in blocked and (nr,nc) not in visited:
              visited.add((nr,nc))
              Q.append((nr,nc))

        if component_size % 9 != 0:
          return True
  return False


def smother_regions(puzzle,hyp_reg):
  for reg_id in puzzle.get_regions():
    if not (puzzle.get_region_coords(reg_id) & hyp_reg):
      cur_len = len(puzzle.get_region_coords(reg_id))
      if cur_len < 9:
        all_cells = set()
        for n in range(1,9-cur_len+1):
          all_cells = all_cells.union(get_cells_n_steps_away(puzzle,reg_id,n,hyp_reg))
          if (cur_len + len(all_cells))>=9:
            break
        if (cur_len + len(all_cells))<9:
          return True
  return False
###################################################



# region would be missing digits ##################
def region_missing_digits(puzzle,hyp_reg):
  remaining_digs = set(range(1,10))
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
  # set of all relevant rows/columns in region
  rows = set()
  cols = set()
  for cell in hyp_reg:
    rows.add(cell[0])
    cols.add(cell[1])
    
  for d in range(1,10):
    # all cells in each row containing digit
    row_cells_with_d = {}
    for r in rows:
      row_cells_with_d[r] = set()
      for c in range(9):
        if puzzle.is_candidate(r,c,d):
          row_cells_with_d[r].add((r,c))
          
    # all cells in each column containing digit
    col_cells_with_d = {}
    for c in cols:
      col_cells_with_d[c] = set()
      for r in range(9):
        if d in puzzle.get_candidate_digits(r,c):
          col_cells_with_d[c].add((r,c))
          
    # now find cells in region containing each digit by row and column
    REG_row_cells_with_d = {}
    REG_col_cells_with_d = {}
    for r in rows:
      REG_row_cells_with_d[r] = set()
    for c in cols:
      REG_col_cells_with_d[c] = set()
    for cell in hyp_reg:
      if puzzle.is_candidate(*cell,d):
        REG_row_cells_with_d[cell[0]].add(cell)
        REG_col_cells_with_d[cell[1]].add(cell)
        
    # count number of rows where all d-cells contained in region
    count = 0
    for r in rows:
      if row_cells_with_d[r] == REG_row_cells_with_d[r]:
        count+=1
        
    if count>1:
      return True
        
    # count number of cols where all d-cells contained in region
    count = 0
    for c in cols:
      if col_cells_with_d[c] == REG_col_cells_with_d[c]:
        count+=1
        
    if count>1:
      return True
    
  return False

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
  
# asks whether 
def cuts_off_subregions(puzzle,hyp_reg):
  # get regions associated with hyp_reg
  avoid_regs = set()
  for cell in hyp_reg:
    if puzzle.region_grid[cell]>0:
      avoid_regs.add(puzzle.region_grid[cell])
  
  for reg_id in puzzle.get_regions():
    if reg_id in avoid_regs:
      continue
    subregions = get_disconnected_groups(puzzle.get_region_coords(reg_id))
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
    side_coords = puzzle.get_side_coords(side,i)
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






















































