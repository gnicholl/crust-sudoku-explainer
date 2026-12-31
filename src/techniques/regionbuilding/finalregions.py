
import numpy as np
from src.techniques.headclasses import *

### HELPERS ####################################################################

def get_disconnected_region_sets(puzzle):
  # region id -> set of the regions it is disconnected from
  # (the same as puzzle.get_disconnected_regions(), for all regions at once)
  disconnected = {}
  for pair in puzzle.disregions:
    for R in pair:
      disconnected.setdefault(R,set()).update(pair - {R})
  return disconnected


def mutually_disconnected_combos(regs,k,disconnected):
  # every combination of k regions out of regs whose regions are all
  # disconnected from each other, in the same order as
  # itertools.combinations(regs,k) lists them.
  #
  # Performance: there can be millions of combinations, but only very few
  # of them are mutually disconnected. Building them one region at a time,
  # and only from regions disconnected from all regions chosen so far,
  # skips the others without looking at them.
  if k < 0:
    return
  def extend(chosen,candidates):
    if len(chosen) == k:
      yield tuple(chosen)
      return
    for idx,R in enumerate(candidates):
      if len(chosen) + len(candidates) - idx < k:
        return
      yield from extend(
        chosen + [R],
        [S for S in candidates[idx+1:] if S in disconnected.get(R,())]
      )
  yield from extend([],list(regs))

################################################################################



### SEEDING ####################################################################
class NineDisconnectedRegions(Technique):
  # (not skipped once all regions are found, issue #120: it then sets them
  # as the final regions, which the jigsaw techniques read)
  def __init__(self):
    super().__init__(
      message="Nine disconnected regions determined.",
      difficulty=3
    )
  
  # (issue #96) reads the regions and their disconnections only. Once the
  # final regions are set it finds nothing any more.
  watches = ("n_region_changes",)

  # for every combo of n regions (9 in a 9x9 puzzle), check if all disconnected
  def check_tech(self,puzzle):
    if puzzle.final_regions:
      return False
    
    n = puzzle.puzzle_size
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < n:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    disconnected = get_disconnected_region_sets(puzzle)
    for reg_combo in mutually_disconnected_combos(big_regs - complete_regs, n-n_complete, disconnected):
      self.message = str(n) + " disconnected regions determined."
      puzzle.set_final_regions(list(complete_regs) + list(reg_combo))
      return True
    return False


class Seeding1(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Seeding: 8 regions + 1 cell make up 9 disconnected regions",
      difficulty=5
    )
  
  def check_tech(self,puzzle):
    
    if puzzle.final_regions:
      return False
    
    n = puzzle.puzzle_size
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < n-1:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    onecell_regs = set(puzzle.get_onecell_regions())
    
    disconnected = get_disconnected_region_sets(puzzle)
    for reg_combo in mutually_disconnected_combos(big_regs - complete_regs, n-1-n_complete, disconnected):
      for cell in onecell_regs:
        # (no region in the combination: the others are all complete)
        flag = True
        for reg_id in reg_combo:
          if cell not in disconnected.get(reg_id,()):
            flag = False
            break
        if flag:
          self.message = "Seeding: " + str(n-1) + " regions + 1 cell make up " + str(n) + " disconnected regions"
          puzzle.set_final_regions(list(complete_regs) + list(reg_combo) + [cell])
          return True
            
    return False

class Seeding2(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Seeding: 7 regions + 2 cells make up 9 disconnected regions",
      difficulty=7
    )
  
  def check_tech(self,puzzle):
    
    if puzzle.final_regions:
      return False
    
    n = puzzle.puzzle_size
    big_regs = set(puzzle.get_big_regions())
    if len(big_regs) < n-2:
      return False
    
    complete_regs = set(puzzle.get_completed_regions())
    n_complete = len(complete_regs)
    
    onecell_regs = set(puzzle.get_onecell_regions())
    
    disconnected = get_disconnected_region_sets(puzzle)
    for reg_combo in mutually_disconnected_combos(big_regs - complete_regs, n-2-n_complete, disconnected):
      for cell1 in onecell_regs:
        for cell2 in onecell_regs:
          if cell2>cell1:
            if cell1 in disconnected.get(cell2,()):
              # (no region in the combination: the others are all complete)
              flag = True
              for reg_id in reg_combo:
                if cell1 not in disconnected.get(reg_id,()):
                  flag = False
                  break
                if cell2 not in disconnected.get(reg_id,()):
                  flag = False
                  break
              if flag:
                self.message = "Seeding: " + str(n-2) + " regions + 2 cells make up " + str(n) + " disconnected regions"
                puzzle.set_final_regions(list(complete_regs) + list(reg_combo) + [cell1,cell2])
                return True
            
    return False
################################################################################  


            
              

class OnlyPossibleRegionConnection(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Only one region is reachable by the cell",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False  
  
    flag = False
    n = puzzle.puzzle_size
    for i in range(n):
      for j in range(n):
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
