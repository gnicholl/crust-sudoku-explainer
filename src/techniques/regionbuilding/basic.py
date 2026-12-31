
import numpy as np
from src.techniques.headclasses import *
from src.techniques.helpers import get_cells_n_steps_away, get_cells_within_n_steps, get_disconnected_groups, reach_layer_masks
from src.crustpuzzle.crustpuzzle import mask_to_cells, ALL_CELLS

### HELPERS ####################################################################


################################################################################




class RegionIsComplete(Technique):
  def __init__(self):
    super().__init__(
      message="Region is complete: disconnect from all other cells+regions",
      difficulty=1
    )
    self.complete_regions = set()
    
  # (issue #96) reads the regions and the disconnections only (and its own
  # complete_regions, which only changes in check_tech)
  watches = ("n_region_changes",)

  def check_tech(self,puzzle):
    n=puzzle.puzzle_size
    flag = False
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id))==n:
        if reg_id not in self.complete_regions:
          self.complete_regions.add(reg_id)
          
          # disconnect from unassigned cells
          for i in range(n):
            for j in range(n):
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
def only_way_out(puzzle,cells):
  # the only cell next to these cells that could still join them, or None
  neighbours = set()
  for cell in cells:
    neighbours = neighbours.union(puzzle.get_avail_neighs(*cell))
  if len(neighbours)==1:
    return list(neighbours)[0]
  return None

def grow_through(tech,puzzle,reg_id,neigh):
  # region reg_id takes in cell neigh (or the region neigh belongs to)
  neigh_reg = puzzle.region_grid[neigh]
  if neigh_reg==0:
    puzzle.add_to_region(reg_id,neigh)
    tech.post_add_to_region(reg_id,neigh)
  elif neigh_reg != reg_id:
    puzzle.combine_regions([reg_id,neigh_reg])
    tech.post_combine_regions(reg_id,neigh_reg)

# The one way out techniques take every region (sub-region) with one way out
# in one step (issue #90). The regions are found first, so a step only lists
# those that had one way out when it started, and each is checked again right
# before it grows: growing an earlier one can have changed it (e.g. two
# regions with the same way out are combined by the first of them).
# They read nothing but the regions and the cell connections (issue #91).

class OneWayOut(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  watches = ("n_region_changes",)

  def __init__(self):
    super().__init__(
      message="One way out: only one possible way for region to expand",
      difficulty=1
    )

  def has_one_way_out(self,puzzle,reg_id):
    thecoords = puzzle.get_region_coords(reg_id)
    return 0 < len(thecoords) < puzzle.puzzle_size and only_way_out(puzzle,thecoords) is not None

  def check_tech(self,puzzle):
    found = [reg_id for reg_id in puzzle.get_regions() if self.has_one_way_out(puzzle,reg_id)]
    flag = False
    for reg_id in found:
      if self.has_one_way_out(puzzle,reg_id):
        grow_through(self,puzzle,reg_id,only_way_out(puzzle,puzzle.get_region_coords(reg_id)))
        flag = True
    return flag

class OneWayOutSubregion(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  watches = ("n_region_changes",)

  def __init__(self):
    super().__init__(
      message="One way out: only one possible way for sub-region to expand",
      difficulty=1
    )

  def subregions_with_one_way_out(self,puzzle,reg_id):
    # the sub-regions (separate groups of cells) of region reg_id with one way out
    thecoords = puzzle.get_region_coords(reg_id)
    if len(thecoords)>=puzzle.puzzle_size:
      return []
    subgroups = get_disconnected_groups(thecoords)
    if len(subgroups)<=1:
      return []
    return [g for g in subgroups if only_way_out(puzzle,g) is not None]

  def check_tech(self,puzzle):
    found = [
      (reg_id,g)
      for reg_id in puzzle.get_regions()
      for g in self.subregions_with_one_way_out(puzzle,reg_id)
    ]
    flag = False
    for reg_id,g in found:
      # (still a sub-region of its own, with one way out)
      if g in self.subregions_with_one_way_out(puzzle,reg_id):
        grow_through(self,puzzle,reg_id,only_way_out(puzzle,g))
        flag = True
    return flag

class OneWayOut2(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # (issue #91) reads the regions and connections only
  watches = ("n_region_changes",)

  def __init__(self):
    super().__init__(
      message="One Way Out: only one possible cell two steps away from region",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    for reg_id in puzzle.get_regions():
      cur_ncells = len(puzzle.get_region_coords(reg_id))
      if cur_ncells<=(n-2):
        # (one search for both distances, as bitmasks: only their number of
        # cells is needed, and the cells themselves once there is one way out)
        grow1_mask,grow2_mask = reach_layer_masks(puzzle,reg_id,2)
        if (grow1_mask.bit_count() + cur_ncells) < n:
          if grow2_mask.bit_count()==1:
            grow1_cells = mask_to_cells(grow1_mask)
            new_cell = ALL_CELLS[grow2_mask.bit_length() - 1]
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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="One Way Out: all escape routes pass through these cells",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id))<puzzle.puzzle_size:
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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Regions with the same digit must be disconnected",
      difficulty=1
    )
    
  # (issue #96) reads the solved digits, the regions and the disconnections.
  # Once the final regions are set it finds nothing any more, so setting them
  # needs no counter.
  watches = ("n_solution_changes","n_region_changes")

  def check_tech(self,puzzle):
    flag = False
    if not puzzle.final_regions:
      regions = puzzle.get_regions()
      # disconnecting two regions doesn't solve any digits, so look them up once
      solved = {R: set(puzzle.get_solved_in_region(R)) for R in regions}
      for R1 in regions:
        # only the pairs (R1,R2) are disconnected below, so this stays up to date for R1
        disconnected = set(puzzle.get_disconnected_regions(R1))
        for R2 in regions:
          if R2 > R1:
            if R2 not in disconnected:
              shared = solved[R1] & solved[R2]
              if shared:
                puzzle.disconnect_regions(R1,R2)
                self.post_disconnect_regions(R1,R2)
                flag = True
    return flag

  
class SharedDigits2(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Cell can't connect to region if all candidates are solved in that region",
      difficulty=3
    )
    
  # (issue #96) reads the candidates, the solved digits (counted in the
  # candidate changes too), the regions and the disconnections
  watches = ("n_candidate_changes","n_region_changes")

  def check_tech(self,puzzle):
    # the puzzle only changes right before returning, so look these up once
    big_regions = puzzle.get_big_regions()
    disconnected = {R: set(puzzle.get_disconnected_regions(R)) for R in big_regions}
    solved = {R: set(puzzle.get_solved_in_region(R)) for R in big_regions}
    for i in range(puzzle.puzzle_size):
      for j in range(puzzle.puzzle_size):
        if not puzzle.is_solved(i,j):
          thecandidates = set(puzzle.get_candidate_digits(i,j))
          cell_reg = puzzle.region_grid[i,j]
          for reg_id in big_regions:
            # a region can't be disconnected from itself
            if reg_id == cell_reg:
              continue
            if cell_reg not in disconnected[reg_id]:
              remaining_digs = thecandidates - solved[reg_id]
              if not remaining_digs:
                puzzle.disconnect_regions(reg_id,cell_reg)
                self.post_disconnect_regions(reg_id,cell_reg)
                return True
    return False  
################################################################################

### CLUE SUMS ##################################################################
SIDES = ("top","bottom","left","right")

class CluesExceedHouseSum(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Clues exceed 45: regions whose spires from one side sum to more than 45 must be disconnected",
      difficulty=3
    )

  # reads the regions and the disconnections (the clues don't change)
  watches = ("n_region_changes",)

  def check_tech(self,puzzle):
    # Issue #143: the spires from one side that start in a region lie in
    # different lines, so they share no cell, and each runs until its line
    # leaves the region. So their clues sum to at most 45 (the house total).
    # Two regions whose spires from one side sum to more than that together
    # can't be one region: e.g. the 12, 24 and 2 at the bottom of a region
    # with R9C7-9 and the 8 at the bottom of R9C6 (12+24+2+8 = 46).
    # PathBreaksClues finds this too, but only late in its difficulty.
    n = puzzle.puzzle_size
    # region -> side -> [(i, clue)] of the spires starting in it
    heads = {}
    for side in SIDES:
      for i in range(n):
        clue = puzzle.get_clue(side,i)
        if clue > 0:
          R = int(puzzle.region_grid[puzzle.side_coords(side,i)[0]])
          heads.setdefault(R,{}).setdefault(side,[]).append((i,clue))
    sums = {
      R: {side: sum(clue for i,clue in spires) for side,spires in by_side.items()}
      for R,by_side in heads.items()
    }

    flag = False
    regions = sorted(heads)
    for R1 in regions:
      # only the pairs (R1,R2) are disconnected below, so this stays up to date for R1
      disconnected = set(puzzle.get_disconnected_regions(R1))
      for R2 in regions:
        if R2 <= R1 or R2 in disconnected:
          continue
        too_big = [
          side for side in SIDES
          if sums[R1].get(side,0) + sums[R2].get(side,0) > puzzle.house_sum
        ]
        if too_big:
          puzzle.disconnect_regions(R1,R2)
          self.post_disconnect_regions(R1,R2)
          flag = True
          # issue #120: the clues that sum to more than 45
          for side in too_big:
            for R in (R1,R2):
              for i,clue in heads[R].get(side,()):
                self.mark_clue(side,i)
    return flag
################################################################################

### REACHABLE DIGITS ###########################################################
class OnlyDigitInReach(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Only one reachable cell containing a digit missing from region => cell contained in region",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    # Performance: the candidates are read once as a list (reading single
    # entries of the numpy array is slow); nothing changes before returning
    cand = puzzle.candidates.tolist()
    
    for reg_id in puzzle.get_regions():
      # a complete region has all digits and can't grow (issue #120)
      if puzzle.is_complete_region(reg_id):
        continue
      
      # determine if any digits missing from region
      cur_digs = set()
      for r,c in puzzle.get_region_coords(reg_id):
        cur_digs.update(d+1 for d,is_cand in enumerate(cand[r][c]) if is_cand)
        if len(cur_digs)==n:
          break
      
      if len(cur_digs)<n:
        
        missing_digs = set(range(1,n+1)) - cur_digs
        cur_len = len(puzzle.get_region_coords(reg_id))
        reachable_cells = get_cells_within_n_steps(puzzle,reg_id,n-cur_len)
        for d in missing_digs:
          # (only whether there is exactly one such cell matters: stop at two)
          cells_with_d = []
          for cell in reachable_cells:
            if cand[cell[0]][cell[1]][d-1]:
              cells_with_d.append(cell)
              if len(cells_with_d) > 1:
                break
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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="All paths connecting region to missing digit travel through the same cell(s)",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    n = puzzle.puzzle_size
    
    for reg_id in puzzle.get_regions():
      
      thecoords = puzzle.get_region_coords(reg_id)
      cur_len = len(thecoords)
      if (n-3)<=cur_len<=(n-1):
        
        # determine if any digits missing from region
        cur_digs = set()
        for coord in thecoords:
          cur_digs = cur_digs.union(puzzle.get_candidate_digits(*coord))
          if len(cur_digs)==n:
            break
        
        if len(cur_digs)<n:
          
          missing_digs = set(range(1,(n+1))) - cur_digs
          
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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  # every surrounded region in one step, found first and checked again before
  # it is combined, like the one way out techniques (issues #90, #91)
  watches = ("n_region_changes",)

  def __init__(self):
    super().__init__(
      message="Surrounded: One region is surrounded on all sides by another; combine them!",
      difficulty=1
    )

  def surrounding_region(self,puzzle,reg_id):
    # the region that all cells next to region reg_id belong to, or None
    # (a complete region can't be combined with another one, issue #120)
    if puzzle.is_complete_region(reg_id):
      return None
    grow1_cells = mask_to_cells(reach_layer_masks(puzzle,reg_id,1)[0])
    all_regs = set([puzzle.region_grid[cell] for cell in grow1_cells])
    if len(all_regs)==1 and 0 not in all_regs:
      return list(all_regs)[0]
    return None

  def check_tech(self,puzzle):
    found = [reg_id for reg_id in puzzle.get_regions() if self.surrounding_region(puzzle,reg_id) is not None]
    flag = False
    for reg_id in found:
      new_reg = self.surrounding_region(puzzle,reg_id)
      if new_reg is not None:
        puzzle.combine_regions([reg_id,new_reg])
        self.post_combine_regions(reg_id,new_reg)
        flag = True
    return flag
  
class Surrounded2(Technique):
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="Surrounded: Regardless of spire height(s), region must be connected to neighbouring spire.",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    for side in ['top','bottom','left','right']:
      for reg_id in puzzle.get_side_head_regions(side):
        # a complete region can't be combined with another one (issue #120)
        if puzzle.is_complete_region(reg_id):
          continue
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        hyp_reg = set(puzzle.get_region_coords(reg_id))
        exclude_cells = set()
        for spire_id in region_spires:
          hyp_reg = hyp_reg.union(
            puzzle.get_side_coords(*spire_id)[0:puzzle.get_max(*spire_id)]
          )
          # the cell right after the spire can't be in the region, but we only
          # know which cell that is if the spire height is known exactly:
          # if the spire is shorter than its max height, the cell after the max
          # can still join the region (by going around the end of the spire)
          if puzzle.get_min(*spire_id) == puzzle.get_max(*spire_id) < puzzle.puzzle_size:
            exclude_cells.add(puzzle.get_side_coords(*spire_id)[puzzle.get_max(*spire_id)])
        if len(hyp_reg) < puzzle.puzzle_size:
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
  # issue #120: nothing to do once all regions are found
  builds_regions = True

  def __init__(self):
    super().__init__(
      message="One Possible Growth Path: Only one possible way for region to grow to n cells.",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    # Performance: this only needs to know whether a region has exactly one
    # path, so each region's search stops at its second path, and regions
    # after the first one found aren't searched at all.
    queries = puzzle.path_queries()
    for reg_id in puzzle.get_regions():
      if len(puzzle.get_region_coords(reg_id)) < puzzle.puzzle_size:
        # (None: more than one)
        paths = queries.paths_if_few(reg_id,1)
        if paths:
          for cell in mask_to_cells(paths[0]):
            if puzzle.region_grid[cell]==0:
              puzzle.add_to_region(reg_id,cell)
              self.post_add_to_region(reg_id,cell)             
            elif puzzle.region_grid[cell]!=reg_id:
              self.post_combine_regions(reg_id,puzzle.region_grid[cell])
              puzzle.combine_regions([reg_id,puzzle.region_grid[cell]])
          return True
            
    return False



