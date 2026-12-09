
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from collections import deque
from src.techniques.headclasses import *
import copy
from src.crustpuzzle.crustpuzzle import CrustPuzzle

# helpers ######################################################################

def get_cells_n_steps_away(puzzle,reg_id,n,blockcells):
  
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

def get_paths_containing_d(puzzle,reg_id,d):
  
  target_size = 9
  start_cells = puzzle.get_region_coords(reg_id)
  initial_region = frozenset(start_cells)
  
  def get_neighbours(cell):
    all_neighbours = puzzle.get_avail_neighs(*cell)
    all_neighbours = all_neighbours.union(puzzle.get_connected_neighs(*cell))
    return all_neighbours
  
  initial_frontier = set()
  for cell in initial_region:
    for nb in get_neighbours(cell):
      if nb not in initial_region:
        if not puzzle.is_disconnected_from_reg(nb,reg_id):
          initial_frontier.add(nb)
          
  results = []
  seen_states = {initial_region}
  Q = deque([(initial_region,initial_frontier)])
  while Q:
    current_region, frontier = Q.popleft()
    for next_cell in frontier:
      new_region = current_region | {next_cell}
      if new_region in seen_states:
        continue
      seen_states.add(new_region)
      if len(new_region)==target_size:
        results.append(set(new_region) - set(start_cells))
        continue
      new_frontier = set(frontier)
      new_frontier.remove(next_cell)
      for nb in get_neighbours(next_cell):
        if nb not in new_region:
          if not puzzle.is_disconnected_from_reg(nb,reg_id):
            new_frontier.add(nb)
      Q.append((new_region,new_frontier))
      
  return results

################################################################################

class LockedInReachable(Technique):
  def __init__(self):
    super().__init__(
      message="Cells that could possibly contain region's missing digit locked to row or column.",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      cur_len = len(puzzle.get_region_coords(reg_id))
      if cur_len<9:
        all_coords = puzzle.get_region_coords(reg_id)
        for n in range(1,9-cur_len+1):
          all_coords = all_coords.union(get_cells_n_steps_away(puzzle,reg_id,n,{}))
        count_row = np.zeros((9,9),dtype=int)
        count_col = np.zeros((9,9),dtype=int)
        for cell in all_coords:
          for d in range(9):
            count_row[cell[0],d] += puzzle.candidates[cell][d]
            count_col[cell[1],d] += puzzle.candidates[cell][d]
        for d in range(9):
          # by row
          appears_in = np.where(count_row[:,d])[0]
          if (appears_in.size)==1:
            flag = False
            i = appears_in[0]
            for j in range(9):
              if (i,j) not in all_coords:
                if puzzle.is_candidate(i,j,d+1):
                  puzzle.unset_candidate(i,j,d+1)
                  flag = True
            if flag:
              return True
          
          # by column
          appears_in = np.where(count_col[:,d])[0]
          if (appears_in.size)==1:
            flag = False
            j = appears_in[0]
            for i in range(9):
              if (i,j) not in all_coords:
                if puzzle.is_candidate(i,j,d+1):
                  puzzle.unset_candidate(i,j,d+1)
                  flag = True
            if flag:
              return True
    
    return False  


# solved_digs = puzzle.get_solved_in_region(19)
# all_paths = get_paths_containing_d(puzzle,19,6)
# d=6
# 
# # get rid of paths that would cause multiple 
# 
# res = set()
# for path in all_paths:
#   for cell in path:
#     hyp_canditates = set(puzzle.get_candidate_digits(*cell)) - set(solved_digs)
#     if len(hyp_candidates)==1 and d in hyp_candidates:
#       res.add(cell)
#       break
# 
# 
# 
# class LockedInReachable2(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Cells that could possibly contain region's missing digit locked to row or column (hard).",
#       difficulty=7
#     )  
#     
#   def check_tech(self,puzzle):
    
    
    

class KillerCombosOutOfSpires(Technique):
  def __init__(self):
    super().__init__(
      message="Killer Combos: Maximum sum of cells not contained in spires restricts digits",
      difficulty=7
    )  
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_regions():
      thecoords = puzzle.get_region_coords(reg_id)
      for side in ["top","bottom","left","right"]:
        in_spire_coords = set()
        spire_total = 0
        for i in range(9):
          cur_coords = puzzle.get_side_coords(side,i)
          cur_coords = [cur_coords[k] for k in range(puzzle.get_min(side,i))]
          cur_coords = set(cur_coords) & thecoords
          if cur_coords:
            in_spire_coords = in_spire_coords.union(cur_coords)
            spire_total += puzzle.get_clue(side,i)
        out_spire_coords = list(thecoords - in_spire_coords)
        out_max = 45 - spire_total
        out_candidates = [puzzle.get_candidate_digits(*cell) for cell in out_spire_coords]
        bycell = [set() for k in range(len(out_candidates))]
        for combo in itertools.product(*out_candidates):
          if (len(set(combo))==len(combo)):
            if (sum(combo)<=out_max):
              for j in range(len(combo)):
                bycell[j] = bycell[j].union([combo[j]])
        flag = False
        for k in range(len(out_candidates)):
          if bycell[k] != set(out_candidates[k]):
            flag = True
            for d in set(out_candidates[k]) - bycell[k]:
              puzzle.unset_candidate(*out_spire_coords[k],d)
              self.post_unset_candidate(*out_spire_coords[k],d)
        if flag:
          return True
        
    return False







import src.techniques.classic as classic
import src.techniques.spires as spires
import src.techniques.regionbuilding.basic as basic
import src.techniques.regionbuilding.finalregions as fregs
import src.techniques.regionbuilding.paths as paths
import src.techniques.misc as misc
def gen_techniques():
  list_of_techniques = [
    classic.NakedSingles(), # 1
    classic.HiddenSingles(), # 1
    classic.SolvedInRegion(), # 1
    spires.StartingSpires(), # 1
    spires.SmallClues(), # 1
    spires.LastCellInSum(), # 1
    spires.SumMatchesClue(), # 1
    spires.ConnectionExtendsHeight(), # 1
    spires.HeightKnown(), # 1
    spires.HeightKnown2(), # 1
    spires.KillerCombosAdjustHeight(), # 1
    spires.ImpossibleHeight(), # 1
    basic.RegionIsComplete(), # 1
    basic.OneWayOut(), # 1
    basic.OneWayOutSubregion(), # 1
    basic.Surrounded(), # 1
    basic.SharedDigits(), # 1
    fregs.OnlyPossibleRegionConnection(), # 1
    fregs.OnlyPossibleRegionForCell(), # 1
    basic.OneWayOut2(), # 3
    classic.NakedDoubles(), # 3
    classic.LockedSets(), # 3
    classic.NakedTriples(), # 3
    spires.ImpossibleHeight2(), # 3
    spires.SpiresMustMeet(), # 3
    classic.XWing(), # 3
    basic.SharedDigits2(), # 3
    spires.SmallCluesInCorners(), # 3
    spires.KillerCombosInSpire(3), # 3 
    spires.KillerCombosInBetweenSpires(3), # 3
    spires.KillerLockedDigits(3), # 3
    spires.KillerComboCombos(3), # 3
    spires.KillerComboCombos2(3), # 3
    fregs.NineDisconnectedRegions(), # 3
    spires.SmotheredFives(), # 3
    paths.AllPathsLead(), # 3
    basic.OnePossibleGrowthPath(), # 3
    paths.PathChecking(3), # 3
    paths.HeightChecking(3), # 3
    fregs.Seeding1(), # 5
    classic.Swordfish(), # 5
    basic.OnlyDigitInReach(), # 5
    spires.LastCellOutOfSpire(), # 5
    spires.MinimumCellsOutOfSpire(), # 5
    misc.LockedInReachable(), # 5
    basic.NeedCellToReachDigit(), # 5
    spires.KillerCombosInSpire(5), # 5
    spires.KillerCombosInBetweenSpires(5), # 5
    spires.KillerLockedDigits(5), # 5
    spires.KillerComboCombos(5), # 5
    spires.KillerComboCombos2(5), # 5
    spires.KillerInteractions(5), # 5
    paths.PathChecking(5), # 5
    paths.HeightChecking(5), # 5
    classic.Jellyfish(), # 7
    fregs.Seeding2(), # 7
    spires.KillerCombosInSpire(7), # 7
    spires.KillerCombosInBetweenSpires(7), # 7
    spires.KillerLockedDigits(7), # 7
    spires.KillerComboCombos(7), # 7
    spires.KillerComboCombos2(7), # 7
    spires.KillerInteractions(7), # 7
    #misc.KillerCombosOutOfSpires(), # 7
    paths.PathChecking(7), # 7
    spires.KillerComboCombos(9), # 9
    spires.KillerComboCombos2(9), # 9
    spires.KillerInteractions(9), # 9
    paths.PathChecking(9) #9
  ]

  return list_of_techniques




class TrialAndError(Technique):
  def __init__(self,max_iter=100):
    super().__init__(
      message="Trial and Error: Attempt to extend region, find contradiction",
      difficulty=9
    ) 
    self.max_iter=max_iter
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_big_regions():
      print("trial & error --- trying region "+str(reg_id),flush=True)
      for coord in paths.get_cells_n_steps_away(puzzle,reg_id,1,{}):
        print("--- trying coord "+str(coord))
        puzzle_copy = copy.deepcopy(puzzle)
        if puzzle.region_grid[coord] == 0:
          puzzle_copy.add_to_region(reg_id,coord)
        else:
          puzzle_copy.combine_regions([reg_id,puzzle.region_grid[coord]])
        list_of_techniques = gen_techniques()
        progress = True
        m = 0
        while progress and (m<self.max_iter):
          if not puzzle_copy.is_valid_state():
            break
          progress = False
          m += 1
          print("------- trying iter "+str(m),flush=True)
          for tech in list_of_techniques:
            if tech.apply(puzzle_copy):
              progress = True
              break
        if not puzzle_copy.is_valid_state():
          self.message="Trial and Error: Attempt to extend region, find contradiction"
          self.message = self.message + " (" + str(m) + " iters)"
          if puzzle.region_grid[coord] == 0:
            puzzle.disconnect_from_reg(coord,reg_id)
            self.post_disconnect_from_reg(coord,reg_id)
          else:
            puzzle.disconnect_regions(reg_id,puzzle.region_grid[coord])
            self.post_disconnect_regions(reg_id,puzzle.region_grid[coord])
          return True
    
    return False  





def quick_copy(puzzle):
  puzzle_copy = CrustPuzzle(
    top=puzzle.top,
    bottom=puzzle.bottom,
    left=puzzle.left,
    right=puzzle.right
  )
  puzzle_copy.candidates = puzzle.candidates.copy()
  puzzle_copy.solution = puzzle.solution.copy()
  puzzle_copy.regions = puzzle.regions.copy()
  puzzle_copy.final_regions = puzzle.final_regions.copy()
  puzzle_copy.region_grid = puzzle.region_grid.copy()
  puzzle_copy.region_candidates = puzzle.region_candidates.copy()
  puzzle_copy.cell_connections = puzzle.cell_connections.copy()
  puzzle_copy.disregions = puzzle.disregions.copy()
  puzzle_copy.top_min = puzzle.top_min.copy()
  puzzle_copy.left_min = puzzle.left_min.copy()
  puzzle_copy.right_min = puzzle.right_min.copy()
  puzzle_copy.bottom_min = puzzle.bottom_min.copy()
  puzzle_copy.top_max = puzzle.top_max.copy()
  puzzle_copy.left_max = puzzle.left_max.copy()
  puzzle_copy.right_max = puzzle.right_max.copy()
  puzzle_copy.bottom_max = puzzle.bottom_max.copy()
  puzzle_copy.spires = copy.deepcopy(puzzle.spires)
  return puzzle_copy

def geometric_techs():
  list_of_techniques = [
    spires.ImpossibleHeight(), # 1
    basic.RegionIsComplete(), # 1
    basic.OneWayOut(), # 1
    basic.OneWayOutSubregion(), # 1
    basic.Surrounded(), # 1 
    fregs.OnlyPossibleRegionConnection(), # 1
    fregs.OnlyPossibleRegionForCell(), # 1
    basic.OneWayOut2(), # 3
    basic.Surrounded2(), #3
    spires.ImpossibleHeight2(), # 3
    fregs.NineDisconnectedRegions(), # 3
    basic.OnePossibleGrowthPath(), # 3
  ]
  return list_of_techniques



class GeometricForcing(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Geometric Forcing: Attempt to extend region, find contradiction",
      difficulty=difficulty
    )
    if self.difficulty==5:
      self.max_iter=5
      self.min_reg_size=8
    elif self.difficulty==7:
      self.max_iter=10
      self.min_reg_size=7
    elif self.difficulty==9:
      self.max_iter=30
      self.min_reg_size=2
    else:
      raise ValueError("GeometricForcing(): bad difficulty level")
    
  def check_tech(self,puzzle):
    for reg_id in puzzle.get_big_regions():
      if not (self.min_reg_size <= len(puzzle.get_region_coords(reg_id)) <= 8):
        continue
      print("Geometric Forcing --- trying region "+str(reg_id),flush=True)
      for coord in paths.get_cells_n_steps_away(puzzle,reg_id,1,{}):
        print("--- trying coord "+str(coord),flush=True)
        puzzle_copy = quick_copy(puzzle)
        if puzzle.region_grid[coord] == 0:
          puzzle_copy.add_to_region(reg_id,coord)
        else:
          puzzle_copy.combine_regions([reg_id,puzzle.region_grid[coord]])
        list_of_techniques = geometric_techs()
        progress = True
        m = 0
        while progress and (m<self.max_iter):
          if not puzzle_copy.is_valid_state():
            break
          progress = False
          m += 1
          print("------- trying iter "+str(m),flush=True)
          for tech in list_of_techniques:
            if tech.apply(puzzle_copy):
              progress = True
              break
        if not puzzle_copy.is_valid_state():
          self.message="Geometric Forcing: Attempt to extend region, find contradiction"
          self.message = self.message + " (" + str(m) + " iters)"
          if puzzle.region_grid[coord] == 0:
            puzzle.disconnect_from_reg(coord,reg_id)
            self.post_disconnect_from_reg(coord,reg_id)
          else:
            puzzle.disconnect_regions(reg_id,puzzle.region_grid[coord])
            self.post_disconnect_regions(reg_id,puzzle.region_grid[coord])
          return True
    
    return False  




class TryCombiningRegions(Technique):
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Combining Regions: Attempt to combine two regions => find contradiction",
      difficulty=9
    )
    self.max_iter = max_iter
    
  def gen_techs(self):
    list_of_techniques = [
      classic.NakedSingles(), # 1
      classic.HiddenSingles(), # 1
      classic.SolvedInRegion(), # 1
      spires.StartingSpires(), # 1
      spires.SmallClues(), # 1
      spires.LastCellInSum(), # 1
      spires.SumMatchesClue(), # 1
      spires.ConnectionExtendsHeight(), # 1
      spires.HeightKnown(), # 1
      spires.HeightKnown2(), # 1
      spires.KillerCombosAdjustHeight(), # 1
      spires.ImpossibleHeight(), # 1
      basic.RegionIsComplete(), # 1
      basic.OneWayOut(), # 1
      basic.OneWayOutSubregion(), # 1
      basic.Surrounded(), # 1 
      basic.SharedDigits(), # 1
      fregs.OnlyPossibleRegionConnection(), # 1
      fregs.OnlyPossibleRegionForCell(), # 1
      basic.OneWayOut2(), # 3
      basic.Surrounded2(), #3
      classic.NakedDoubles(), # 3
      classic.LockedSets(), # 3
      classic.NakedTriples(), # 3
      spires.ImpossibleHeight2(), # 3
      spires.SpiresMustMeet(), # 3
      classic.XWing(), # 3
      basic.SharedDigits2(), # 3
      spires.SmallCluesInCorners(), # 3
      spires.KillerCombosInSpire(3), # 3 
      spires.KillerCombosInBetweenSpires(3), # 3
      spires.KillerLockedDigits(3), # 3
      spires.KillerComboCombos(3), # 3
      spires.KillerComboCombos2(3), # 3
      spires.KillerForcing(3), # 3
      fregs.NineDisconnectedRegions(), # 3
      spires.SmotheredFives(), # 3
      fregs.Seeding1(), # 5
      classic.Swordfish(), # 5
      basic.OnlyDigitInReach(), # 5
      spires.LastCellOutOfSpire(), # 5
      spires.CornerSums(), #5
      spires.MinimumCellsOutOfSpire(), # 5
      misc.LockedInReachable(), # 5
      basic.NeedCellToReachDigit(), # 5
      spires.KillerCombosInSpire(5), # 5
      spires.KillerCombosInBetweenSpires(5), # 5
      spires.KillerLockedDigits(5), # 5
      spires.KillerComboCombos(5), # 5
      spires.KillerComboCombos2(5), # 5
      spires.KillerForcing(5), # 5
      spires.KillerInteractions(5), # 5
    ]
    return list_of_techniques
    
  def check_tech(self,puzzle):
    for reg1 in puzzle.get_big_regions():
      if not (2 <= len(puzzle.get_region_coords(reg1)) <= 8):
        continue
      print("TryCombiningRegions --- trying region "+str(reg1))
      for reg2 in puzzle.get_big_regions():
        if reg1==reg2:
          continue
        if not (2 <= len(puzzle.get_region_coords(reg2)) <= 8):
          continue
        if reg2 in puzzle.get_disconnected_regions(reg1):
          continue
        print("--- trying to combine with "+str(reg2))
        puzzle_copy = quick_copy(puzzle)
        puzzle_copy.combine_regions([reg1,reg2])
        list_of_techniques = self.gen_techs()
        progress = True
        m = 0
        while progress and (m<self.max_iter):
          if not puzzle_copy.is_valid_state():
            break
          progress = False
          m += 1
          print("------- trying iter "+str(m))
          for tech in list_of_techniques:
            if tech.apply(puzzle_copy):
              progress = True
              break
        if not puzzle_copy.is_valid_state():
          self.message="TryCombiningRegions: Attempt to combine two large regions => find contradiction"
          self.message = self.message + " (" + str(m) + " iters)"
          puzzle.disconnect_regions(reg1,reg2)
          self.post_disconnect_regions(reg1,reg2)
          return True
    
    return False  



class TryDisconnectingRegions(Technique):
  def __init__(self,max_iter=50):
    super().__init__(
      message="Try Disconnecting Regions: Attempt to disconnect two regions => find contradiction",
      difficulty=9
    )
    self.max_iter = max_iter
    
  def gen_techs(self):
    list_of_techniques = [
      classic.NakedSingles(), # 1
      classic.HiddenSingles(), # 1
      classic.SolvedInRegion(), # 1
      spires.StartingSpires(), # 1
      spires.SmallClues(), # 1
      spires.LastCellInSum(), # 1
      spires.SumMatchesClue(), # 1
      spires.ConnectionExtendsHeight(), # 1
      spires.HeightKnown(), # 1
      spires.HeightKnown2(), # 1
      spires.KillerCombosAdjustHeight(), # 1
      spires.ImpossibleHeight(), # 1
      basic.RegionIsComplete(), # 1
      basic.OneWayOut(), # 1
      basic.OneWayOutSubregion(), # 1
      basic.Surrounded(), # 1 
      basic.SharedDigits(), # 1
      fregs.OnlyPossibleRegionConnection(), # 1
      fregs.OnlyPossibleRegionForCell(), # 1
      basic.OneWayOut2(), # 3
      basic.Surrounded2(), #3
      classic.NakedDoubles(), # 3
      classic.LockedSets(), # 3
      classic.NakedTriples(), # 3
      spires.ImpossibleHeight2(), # 3
      spires.SpiresMustMeet(), # 3
      classic.XWing(), # 3
      basic.SharedDigits2(), # 3
      spires.SmallCluesInCorners(), # 3
      spires.KillerCombosInSpire(3), # 3 
      spires.KillerCombosInBetweenSpires(3), # 3
      spires.KillerLockedDigits(3), # 3
      spires.KillerComboCombos(3), # 3
      spires.KillerComboCombos2(3), # 3
      spires.KillerForcing(3), # 3
      fregs.NineDisconnectedRegions(), # 3
      spires.SmotheredFives(), # 3
      fregs.Seeding1(), # 5
      classic.Swordfish(), # 5
      basic.OnlyDigitInReach(), # 5
      spires.LastCellOutOfSpire(), # 5
      spires.CornerSums(), #5
      spires.MinimumCellsOutOfSpire(), # 5
      misc.LockedInReachable(), # 5
      basic.NeedCellToReachDigit(), # 5
      spires.KillerCombosInSpire(5), # 5
      spires.KillerCombosInBetweenSpires(5), # 5
      spires.KillerLockedDigits(5), # 5
      spires.KillerComboCombos(5), # 5
      spires.KillerComboCombos2(5), # 5
      spires.KillerForcing(5), # 5
      spires.KillerInteractions(5), # 5
    ]
    return list_of_techniques
    
  def check_tech(self,puzzle):
    for reg1 in puzzle.get_big_regions():
      if not (2 <= len(puzzle.get_region_coords(reg1)) <= 8):
        continue
      print("TryCombiningRegions --- trying region "+str(reg1))
      for reg2 in puzzle.get_big_regions():
        if reg1==reg2:
          continue
        if not (2 <= len(puzzle.get_region_coords(reg2)) <= 8):
          continue
        if reg2 in puzzle.get_disconnected_regions(reg1):
          continue
        print("--- trying to disconnect from "+str(reg2))
        puzzle_copy = quick_copy(puzzle)
        puzzle_copy.disconnect_regions(reg1,reg2)
        list_of_techniques = self.gen_techs()
        progress = True
        m = 0
        while progress and (m<self.max_iter):
          if not puzzle_copy.is_valid_state():
            break
          progress = False
          m += 1
          print("------- trying iter "+str(m))
          for tech in list_of_techniques:
            if tech.apply(puzzle_copy):
              progress = True
              break
        if not puzzle_copy.is_valid_state():
          self.message="TryDisconnectingRegions: Attempt to disconnect two regions => find contradiction"
          self.message = self.message + " (" + str(m) + " iters)"
          puzzle.combine_regions([reg1,reg2])
          self.post_combine_regions(reg1,reg2)
          return True
    
    return False  

class Bifurcation(Technique):
  def __init__(self,max_iter=50):
    super().__init__(
      message="Bifurcation: Cells with two digits => try each digit to find contradiction",
      difficulty=9
    )
    self.max_iter = max_iter
    
  def gen_techs(self):
    list_of_techniques = [
      classic.NakedSingles(), # 1
      classic.HiddenSingles(), # 1
      classic.SolvedInRegion(), # 1
      spires.StartingSpires(), # 1
      spires.SmallClues(), # 1
      spires.LastCellInSum(), # 1
      spires.SumMatchesClue(), # 1
      spires.ConnectionExtendsHeight(), # 1
      spires.HeightKnown(), # 1
      spires.HeightKnown2(), # 1
      spires.KillerCombosAdjustHeight(), # 1
      spires.ImpossibleHeight(), # 1
      basic.RegionIsComplete(), # 1
      basic.OneWayOut(), # 1
      basic.OneWayOutSubregion(), # 1
      basic.Surrounded(), # 1 
      basic.SharedDigits(), # 1
      fregs.OnlyPossibleRegionConnection(), # 1
      fregs.OnlyPossibleRegionForCell(), # 1
      basic.OneWayOut2(), # 3
      basic.Surrounded2(), #3
      classic.NakedDoubles(), # 3
      classic.LockedSets(), # 3
      classic.NakedTriples(), # 3
      spires.ImpossibleHeight2(), # 3
      spires.SpiresMustMeet(), # 3
      classic.XWing(), # 3
      basic.SharedDigits2(), # 3
      spires.SmallCluesInCorners(), # 3
      spires.KillerCombosInSpire(3), # 3 
      spires.KillerCombosInBetweenSpires(3), # 3
      spires.KillerLockedDigits(3), # 3
      spires.KillerComboCombos(3), # 3
      spires.KillerComboCombos2(3), # 3
      spires.KillerForcing(3), # 3
      fregs.NineDisconnectedRegions(), # 3
      spires.SmotheredFives(), # 3
      fregs.Seeding1(), # 5
      classic.Swordfish(), # 5
      basic.OnlyDigitInReach(), # 5
      spires.LastCellOutOfSpire(), # 5
      spires.CornerSums(), #5
      spires.MinimumCellsOutOfSpire(), # 5
      misc.LockedInReachable(), # 5
      basic.NeedCellToReachDigit(), # 5
      spires.KillerCombosInSpire(5), # 5
      spires.KillerCombosInBetweenSpires(5), # 5
      spires.KillerLockedDigits(5), # 5
      spires.KillerComboCombos(5), # 5
      spires.KillerComboCombos2(5), # 5
      spires.KillerForcing(5), # 5
      spires.KillerInteractions(5), # 5
    ]
    return list_of_techniques
    
  def check_tech(self,puzzle):
    for i in range(9):
      for j in range(9):
        cands = set(puzzle.get_candidate_digits(i,j))
        if len(cands)==2:
          print("Bifurcation --- trying cell "+str((i,j)),flush=True)
          for d in cands:
            print("--- trying digit "+str(d))
            puzzle_copy = quick_copy(puzzle)
            puzzle_copy.solve_digit(i,j,d)
            list_of_techniques = self.gen_techs()
            progress = True
            m = 0
            while progress and (m<self.max_iter):
              if not puzzle_copy.is_valid_state():
                break
              progress = False
              m += 1
              print("------- trying iter "+str(m))
              for tech in list_of_techniques:
                if tech.apply(puzzle_copy):
                  progress = True
                  break
            if not puzzle_copy.is_valid_state():
              self.message="Bifurcation: Cells with two digits => try each digit to find contradiction"
              self.message = self.message + " (" + str(m) + " iters)"
              puzzle.unset_candidate(i,j,d)
              self.post_unset_candidate(i,j,d)
              return True
    
    return False  











