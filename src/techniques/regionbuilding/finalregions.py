
import numpy as np
import math
from collections import deque
import itertools
from src.techniques.headclasses import *

### HELPERS ####################################################################

################################################################################



### SEEDING ####################################################################
class NineDisconnectedRegions(Technique):
  def __init__(self):
    super().__init__(
      message="Nine disconnected regions determined.",
      difficulty=3
    )
  
  # for every combo of 9 regions, check if all disconnected
  def check_tech(self,puzzle):
    if puzzle.final_regions:
      return False
    
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < 9:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    for reg_combo in itertools.combinations(big_regs - complete_regs, 9-n_complete):
      all_pairs = []
      for pair in puzzle.disregions:
        if pair.issubset(set(reg_combo)):
          all_pairs.append(pair)
      if len(all_pairs)==math.comb(9-n_complete,2):
        puzzle.set_final_regions(list(complete_regs) + list(reg_combo))
        return True
    return False


class Seeding1(Technique):
  def __init__(self):
    super().__init__(
      message="Seeding: 8 regions + 1 cell make up 9 disconnected regions",
      difficulty=5
    )
  
  def check_tech(self,puzzle):
    
    if puzzle.final_regions:
      return False
    
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < 8:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    onecell_regs = set(puzzle.get_onecell_regions())
    
    for reg_combo in itertools.combinations(big_regs - complete_regs, 8-n_complete):
      all_pairs = []
      for pair in puzzle.disregions:
        if pair.issubset(set(reg_combo)):
          all_pairs.append(pair)
      if len(all_pairs)==math.comb(8-n_complete,2):
        for cell in onecell_regs:
          for reg_id in reg_combo:
            flag = True
            if cell not in puzzle.get_disconnected_regions(reg_id):
              flag = False
              break
          if flag:
            puzzle.set_final_regions(list(complete_regs) + list(reg_combo) + [cell])
            return True
              
    return False

class Seeding2(Technique):
  def __init__(self):
    super().__init__(
      message="Seeding: 7 regions + 2 cells make up 9 disconnected regions",
      difficulty=7
    )
  
  def check_tech(self,puzzle):
    
    if puzzle.final_regions:
      return False
    
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < 7:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    onecell_regs = set(puzzle.get_onecell_regions())
    
    for reg_combo in itertools.combinations(big_regs - complete_regs, 7-n_complete):
      all_pairs = []
      for pair in puzzle.disregions:
        if pair.issubset(set(reg_combo)):
          all_pairs.append(pair)
      if len(all_pairs)==math.comb(7-n_complete,2):
        for cell1 in onecell_regs:
          for cell2 in onecell_regs:
            if cell2>cell1:
              if cell1 in puzzle.get_disconnected_regions(cell2):
                for reg_id in reg_combo:
                  flag = True
                  if cell1 not in puzzle.get_disconnected_regions(reg_id):
                    flag = False
                    break
                  if cell2 not in puzzle.get_disconnected_regions(reg_id):
                    flag = False
                    break
                if flag:
                  puzzle.set_final_regions(list(complete_regs) + list(reg_combo) + [cell1,cell2])
                  return True
              
    return False
################################################################################  


            
              

class OnlyPossibleRegionConnection(Technique):
  def __init__(self):
    super().__init__(
      message="Disconnected with 8 out of 9 final regions",
      difficulty=1
    )
  
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False
    
    for reg in puzzle.get_regions():
      if reg not in puzzle.final_regions:
        possible_regs = set(puzzle.final_regions) - set(puzzle.get_disconnected_regions(reg))
        if len(possible_regs)==1:
          puzzle.combine_regions([list(possible_regs)[0], reg])
          self.post_combine_regions(list(possible_regs)[0], reg)
          return True
    return False
  
class OnlyPossibleRegionForCell(Technique):
  def __init__(self):
    super().__init__(
      message="Only one region is reachable by the cell",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False  
  
    flag = False
    for i in range(9):
      for j in range(9):
        if sum(puzzle.region_candidates[i,j])==1:
          idx = np.where(puzzle.region_candidates[i,j])[0][0]
          reg_id = puzzle.final_regions[idx]
          
          if puzzle.region_grid[i,j]==0:
            puzzle.add_to_region(reg_id,(i,j))
            self.post_add_to_region(reg_id,(i,j))
            flag = True
            
          elif puzzle.region_grid[i,j] not in puzzle.final_regions:
            puzzle.combine_regions([reg_id, puzzle.region_grid[i,j]])
            self.post_combine_regions(reg_id, puzzle.region_grid[i,j])
            flag = True
    
    return flag       
