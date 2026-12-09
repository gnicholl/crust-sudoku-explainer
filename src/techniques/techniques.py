
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from collections import deque

# helpers ######################################################################

def min_cells_2(puzzle,cells,clue):
  res = 1
  for ncells in range(1,len(cells)+1):
    list_of_cells = [np.where(puzzle.candidates[cells[k]])[0] + 1 for k in range(ncells)]
    for item in itertools.product(*list_of_cells):
      if (builtins.sum(item)==clue) & (len(set(item))==len(item)):
        return res
    res = res+1
  return -1

def killer_combos(puzzle,side,i):
  clue = puzzle.get_clue(side,i)
  thecoords = puzzle.get_side_coords(side,i)
  theregion = puzzle.region_grid[thecoords[0]]
  # remove digits solved in the region but NOT in the spire
  rm_digits = []
  for coord in puzzle.regions[theregion-1]:
    if puzzle.is_solved(*coord):
      if coord not in thecoords:
        rm_digits.append(puzzle.solution[coord])
  rm_digits = set(rm_digits)
  start = puzzle.get_min(side,i)
  stop = puzzle.get_max(side,i)
  bycell = [set() for k in range(stop)]
  for ncells in range(start,stop+1):
    possible_digits = [np.where(puzzle.candidates[thecoords[k]])[0] + 1 for k in range(ncells)]
    for combo in itertools.product(*possible_digits):
      if not (set(combo) & rm_digits):
        if (builtins.sum(combo)==clue) & (len(set(combo))==len(combo)):
          for j in range(len(combo)):
            bycell[j] = bycell[j].union([combo[j]])
  return bycell

def killer_combos_locked_digs(puzzle,side,i):
  clue = puzzle.get_clue(side,i)
  thecoords = puzzle.get_side_coords(side,i)
  theregion = puzzle.region_grid[thecoords[0]]
  # remove digits solved in the region but NOT in the spire
  rm_digits = []
  for coord in puzzle.regions[theregion-1]:
    if puzzle.is_solved(*coord):
      if coord not in thecoords:
        rm_digits.append(puzzle.solution[coord])
  rm_digits = set(rm_digits)
  start = puzzle.get_min(side,i)
  stop = puzzle.get_max(side,i)
  n_combos = 0
  n_per_digit = np.zeros(9,dtype=int)
  for ncells in range(start,stop+1):
    possible_digits = [np.where(puzzle.candidates[thecoords[k]])[0] + 1 for k in range(ncells)]
    for combo in itertools.product(*possible_digits):
      if not (set(combo) & rm_digits):
        if (builtins.sum(combo)==clue) & (len(set(combo))==len(combo)):
          for d in set(combo):
            n_per_digit[d-1]+=1
          n_combos+=1
  return np.where(n_per_digit==n_combos)[0]+1


def num_leading_dups(lst):
  if not lst:
    return 0

  count = 0
  head = lst[0]

  for i in range(len(lst)):
    if lst[i]==head:
      count = count + 1
    else:
      break
  return count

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


# Asks whether a hypothetical region would
# cause there to be a group of isolated cells
# that is not a multiple of 9 (i.e. would be impossible
# to construct valid regions in the remaining space)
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
          
          for nr,nc in one_step_from(cur_r, cur_c):
            if (nr,nc) not in blocked and (nr,nc) not in visited:
              visited.add((nr,nc))
              Q.append((nr,nc))
              
        if ((component_size+len(hyp_reg)) % 9) != 0:
          return True
  return False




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
  
def smother_regions(puzzle,hyp_reg,excl_reg):
  for reg_id in puzzle.get_regions():
    if reg_id not in excl_reg:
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




def min_regsum_with_spires(puzzle,coords):
  res = 0
  for side in ["top","bottom","left","right"]:
    regsum = 0
    coords_copy = set(coords)
    for i in range(9):
      theclue = puzzle.get_clue(side,i)
      if theclue>0:
        side_coords = puzzle.get_side_coords(side,i)
        side_coords = [side_coords[k] for k in range(puzzle.get_min(side,i))]
        if coords_copy & set(side_coords):
          regsum = regsum + theclue
          coords_copy = coords_copy - set(side_coords)
    if coords_copy:
      # coordinates unassigned to a spire => add the minimum candidate value
      for c in coords_copy:
        regsum = regsum + min(np.where(puzzle.candidates[c]>0)[0]+1)
    # if region has <9 cells, then add on a minimum amount for them
    if len(set(coords))<9:
      digits = [1,2,3,4,5,6,7,8,9]
      regsum = regsum + sum([digits[k] for k in range(9-len(set(coords)))])
    res = max(res,regsum)
  return res
  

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
  

def contains_all_digits(puzzle,hyp_reg,excl_reg):
  all_digs = set()
  cur_len = len(hyp_reg)
  for cell in hyp_reg:
    all_digs = all_digs.union(puzzle.get_candidate_digits(*cell))
  
  if len(all_digs)==9:
    return True    
  
  elif cur_len==9:
    return False
  
  else:
    for n in range(1,9-cur_len+1):
      new_cells = get_cells_n_steps_away2(puzzle,hyp_reg,n,excl_reg)
      for cell in new_cells:
        all_digs = all_digs.union(puzzle.get_candidate_digits(*cell))
        if len(all_digs)==9:
          return True
        
  return False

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
  

def shortest_path(puzzle,r_from,r_to,list_of_tests=["length","isolated","spiresum","smothered","missdigs","orthconnect"]):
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
                  else:
                    raise ValueError("shortest_path: list_of_tests can contain: 'length','isolated','spiresum'")
                      
                  if not pass_all_tests:
                    break
                  
                if pass_all_tests:
                  Q.append(cur_path + [append_set])

  return None



################################################################################




class Technique:
  def __init__(self,message,difficulty):
    self.difficulty = difficulty
    self.message = message
    self.n_uses = 0
    
  def msg(self):
    print(self.message,flush=True)
    
  def check_tech(self,puzzle):
    return False
  
  def apply(self,puzzle):
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    return False
  
class OneTimeTechnique(Technique):
  def __init__(self,message,difficulty):
    super().__init__(message,difficulty)
    self.already_used = False
    
  def apply(self,puzzle):
    if self.already_used:
      return False
    self.already_used = True
    if self.check_tech(puzzle):
      self.n_uses = self.n_uses + 1
      return True
    return False

# one-time techniques

# start region building
class StartingSpires(OneTimeTechnique):
  def __init__(self):
    super().__init__(
      message="Initial region construction",
      difficulty=1
    )
    self.already_used = False
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        theclue = puzzle.get_clue(side,i)
        if theclue>0:
          thecoords = puzzle.get_side_coords(side,i)
          thecoords = [thecoords[k] for k in range(puzzle.get_min(side,i))]
          puzzle.add_region(thecoords)
          flag = True
    return flag

# corner clues (3 4 or 5)
class SmallCluesInCorners(OneTimeTechnique):
  def __init__(self):
    super().__init__(
      message="Small clues in the corners",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    flag = False
    for d in [3,4,5]:
      if ((puzzle.bottom[0]==d) & (puzzle.left[7]==d)) | ((puzzle.bottom[1]==d) & (puzzle.left[8]==d)):
        if not puzzle.is_solved(8,0):
          puzzle.solve_digit(8,0,d)
          flag=True
      if (puzzle.top[0]==d & puzzle.left[1]==d) | (puzzle.top[1]==d & puzzle.left[0]==d):
        if not puzzle.is_solved(0,0):
          puzzle.solve_digit(0,0,d)
          flag=True
      if (puzzle.bottom[8]==d & puzzle.right[7]==d) | (puzzle.bottom[7]==d & puzzle.right[8]==d):
        if not puzzle.is_solved(8,8):
          puzzle.solve_digit(8,8,d)
          flag=True
      if (puzzle.top[8]==d & puzzle.right[1]==d) | (puzzle.top[7]==d & puzzle.right[0]==d):
        if not puzzle.is_solved(0,8):
          puzzle.solve_digit(0,8,d)
          flag=True
    return flag
  
  
  
  
  

class SumMatchesClue(Technique):
  def __init__(self):
    super().__init__(
      message="Sum equals clue => spire height determined",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        theclue = puzzle.get_clue(side,i)
        thecoords = puzzle.get_side_coords(side,i)
        if theclue>0:
          for j in range(1,9):
            digs = [puzzle.solution[thecoords[k]] for k in range(j)]
            if not any(digs[k]==0 for k in range(j)):
              if (builtins.sum(digs) == theclue):
                if puzzle.possible_connection(*thecoords[j-1], *thecoords[j]):
                  puzzle.set_disconnected(*thecoords[j-1], *thecoords[j])
                  puzzle.set_min(side,i,j)
                  puzzle.set_max(side,i,j)
                  return True
    return False
  
  
  
  
class SpireHeightKnown(Technique):
  def __init__(self):
    super().__init__(
      message="Min spire height = max spire height => draw border",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        if puzzle.get_clue(side,i)>0:
          if puzzle.get_min(side,i)==puzzle.get_max(side,i):
            L = puzzle.get_max(side,i)
            thecoords = puzzle.get_side_coords(side,i)
            if L<9:
              if puzzle.possible_connection(*thecoords[L-1], *thecoords[L]):
                if puzzle.region_grid[thecoords[L]] == 0:
                  puzzle.set_disconnected(*thecoords[L-1], *thecoords[L])
                else:
                  puzzle.disconnect_regions(
                    puzzle.region_grid[thecoords[L-1]],
                    puzzle.region_grid[thecoords[L]]
                  )
                return True
    return False
  
class SpireHeightKnown2(Technique):
  def __init__(self):
    super().__init__(
      message="Border drawn => Spire height known",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        
        if puzzle.get_clue(side,i)>0:
          
          if puzzle.get_min(side,i)!=puzzle.get_max(side,i):
            thecoords = puzzle.get_side_coords(side,i)
            n_in_reg = num_leading_dups([puzzle.region_grid[thecoords[k]] for k in range(9)])
            
            if puzzle.is_disconnected(*thecoords[n_in_reg-1],*thecoords[n_in_reg]):
              puzzle.set_min(side,i,n_in_reg)
              puzzle.set_max(side,i,n_in_reg)
              return True
          
    return False

  
  
class KillerCombosExtendSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Kiler combos => spire must be taller",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(0,9):
        theclue = puzzle.get_clue(side,i)
        thecoords = puzzle.get_side_coords(side,i)
  
        if theclue>0:
          minrange = min_cells_2(
            puzzle,
            [thecoords[j] for j in range(puzzle.get_max(side,i))],
            theclue
          )
          if minrange>puzzle.get_min(side,i):
            puzzle.set_min(side,i,minrange)
            init_reg = puzzle.region_grid[thecoords[0]]
            for j in range(1,puzzle.get_min(side,i)):
              new_reg = puzzle.region_grid[thecoords[j]]
              if new_reg == 0:
                puzzle.add_to_region(init_reg,thecoords[j])
              elif new_reg != init_reg:
                puzzle.combine_regions([init_reg,new_reg])
            return True
    return False    
  
  
class KillerCombosShortenSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Killer combos => spire can't be at current max height",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(0,9):
        theclue = puzzle.get_clue(side,i)
        if theclue>0:
          combos = killer_combos(puzzle,side,i)
          cur_height = puzzle.get_max(side,i)
          if not combos[cur_height-1]:
            puzzle.set_max(side,i,cur_height-1)
            return True
    
    return False


class OneWayOut(Technique):
  def __init__(self):
    super().__init__(
      message="One way out: only one possible way for region to expand",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for i in range(len(puzzle.regions)):
      if len(puzzle.regions[i])<9:
        neighbours = set()
        for cell in puzzle.regions[i]:
          neighbours = neighbours.union(puzzle.get_avail_neighs(*cell))
        if len(neighbours)==1:
          neigh = list(neighbours)[0]
          neigh_reg = puzzle.region_grid[neigh]
          if neigh_reg==0:
            puzzle.add_to_region(i+1,neigh)
          elif neigh_reg != (i+1):
            puzzle.combine_regions([i+1,neigh_reg])
          return True
    return False
  




class SmotheredFives(Technique):
  def __init__(self):
    super().__init__(
      message="Smothered Fives: Two-cell 5 clue can't be trapped by two-cell 3 or 4 clue.",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(0,9):
        if puzzle.get_clue(side,i)==5:
          if puzzle.get_min(side,i)==2:
            thecoords = puzzle.get_side_coords(side,i)[0:2]
            neighbours = puzzle.get_avail_neighs(*thecoords[0])
            neighbours = neighbours.union(puzzle.get_avail_neighs(*thecoords[1]))
            if i>0:
              next_clue = puzzle.get_clue(side,i-1)
              next_coords = puzzle.get_side_coords(side,i-1)
              if not puzzle.is_solved(*next_coords[0]):
                if next_clue in [3,4]:
                  if set(next_coords[0:2])==neighbours:
                    puzzle.solve_digit(*next_coords[0], next_clue)
                    return True
            if i<8:
              next_clue = puzzle.get_clue(side,i+1)
              next_coords = puzzle.get_side_coords(side,i+1)
              if not puzzle.is_solved(*next_coords[0]):
                if next_clue in [3,4]:
                  if set(next_coords[0:2])==neighbours:
                    puzzle.solve_digit(*next_coords[0], next_clue)
                    return True
    return False

class KillerComboEliminations(Technique):
  def __init__(self):
    super().__init__(
      message="Eliminate candidates based on killer combinations",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(0,9):
        if puzzle.get_clue(side,i)>0:
          killers = killer_combos(puzzle,side,i)
          thecoords = puzzle.get_side_coords(side,i)
          theregion = puzzle.region_grid[thecoords[0]]
          n_in_reg = num_leading_dups([puzzle.region_grid[thecoords[k]] for k in range(9)])
          for j in range(n_in_reg):
            for d in range(1,10):
              if puzzle.candidates[thecoords[j]][d-1]==1:
                if d not in killers[j]:
                  puzzle.candidates[thecoords[j]][d-1]=0
                  flag = True
    return flag

class ClassicNakedSingles(Technique):
  def __init__(self):
    super().__init__(
      message="Classic technique: naked singles",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for i in range(9):
      for j in range(9):
        if not puzzle.is_solved(i,j):
          if builtins.sum(puzzle.candidates[i,j])==1:
            d = np.where(puzzle.candidates[i,j])[0][0] + 1
            puzzle.solve_digit(i,j,d)
            return True
    return False

  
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

  
class ClassicNakedDoubles(Technique):
  def __init__(self):
    super().__init__(
      message="Classic technique: naked doubles",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    flag = False
    
    # by row
    for i in range(9):
      row_cells = [(i,j) for j in range(9)]
      doubs = get_naked_doubles(puzzle,row_cells)
      for pair in doubs:
        for cell in row_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              flag=True
    
    # by column
    for j in range(9):
      col_cells = [(i,j) for i in range(9)]
      doubs = get_naked_doubles(puzzle,col_cells)
      for pair in doubs:
        for cell in col_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              flag=True

    
    # by region
    for reg_id in puzzle.get_regions():
      reg_cells = puzzle.get_region_coords(reg_id)
      doubs = get_naked_doubles(puzzle,reg_cells)
      for pair in doubs:
        for cell in reg_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if pair != cands:
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              flag=True
    
    return flag


def get_naked_triples(puzzle, cells):
  res = {}
  for c in cells:
    digs = tuple(puzzle.get_candidate_digits(*c))
    if len(digs)==2:
      for d in range(1,10):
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

  
class ClassicNakedTriples(Technique):
  def __init__(self):
    super().__init__(
      message="Classic technique: naked triples",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    flag = False
    
    # by row
    for i in range(9):
      row_cells = [(i,j) for j in range(9)]
      doubs = get_naked_triples(puzzle,row_cells)
      for pair in doubs:
        for cell in row_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              flag=True
    
    # by column
    for j in range(9):
      col_cells = [(i,j) for i in range(9)]
      doubs = get_naked_triples(puzzle,col_cells)
      for pair in doubs:
        for cell in col_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              flag=True

    
    # by region
    for reg_id in puzzle.get_regions():
      reg_cells = puzzle.get_region_coords(reg_id)
      doubs = get_naked_triples(puzzle,reg_cells)
      for pair in doubs:
        for cell in reg_cells:
          cands = tuple(puzzle.get_candidate_digits(*cell))
          if not set(cands).issubset(set(pair)):
            if set(pair) & set(cands):
              puzzle.unset_candidate(*cell,pair[0])
              puzzle.unset_candidate(*cell,pair[1])
              puzzle.unset_candidate(*cell,pair[2])
              flag=True
    
    return flag



class SolvedInRegion(Technique):
  def __init__(self):
    super().__init__(
      message="Remove candidates: digits can't repeat in regions",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for R in puzzle.regions:
      solved_list = []
      for coord in R:
        if puzzle.is_solved(*coord):
          solved_list.append(puzzle.solution[coord])
      for coord in R:
        if not puzzle.is_solved(*coord):
          for d in solved_list:
            if puzzle.candidates[coord][d-1]==1:
              puzzle.candidates[coord][d-1] = 0
              flag = True
    return flag


class OneWayIn(Technique):
  def __init__(self):
    super().__init__(
      message="One way in: unassigned cell has only one possible region surrounding it",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for i in range(9):
      for j in range(9):
        if puzzle.region_grid[i,j]==0:
          neighbours = puzzle.get_avail_neighs(i,j)
          if len(neighbours)==1:
            nb = list(neighbours)[0]
            if puzzle.region_grid[nb]!=0:
              puzzle.add_to_region(puzzle.region_grid[nb],(i,j))
              return True
    return False


class SharedDigits(Technique):
  def __init__(self):
    super().__init__(
      message="Regions with the same digit must be different regions",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    if not puzzle.final_regions:
      for R1 in range(1,len(puzzle.regions)+1):
        for R2 in range(1,len(puzzle.regions)+1):
          if R1!=R2:
            if R2 not in puzzle.get_disconnected_regions(R1):
              if set(puzzle.get_solved_in_region(R1)) & set(puzzle.get_solved_in_region(R2)):
                puzzle.disconnect_regions(R1,R2)
                flag = True
    return flag
  
class SharedDigits2(Technique):
  def __init__(self):
    super().__init__(
      message="Solved cell can't connect to regions which already have that digit.",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    for i in range(9):
      for j in range(9):
        if puzzle.is_solved(i,j):
          if puzzle.region_grid[i,j]==0:
            for reg_id in puzzle.get_regions():
              if puzzle.solution[i,j] in puzzle.get_solved_in_region(reg_id):
                if not puzzle.is_disconnected_from_reg((i,j),reg_id):
                  puzzle.disconnect_from_reg((i,j),reg_id)
                  return True
    return False



# Region Connection Techniques #################################################
class RegionConnection(Technique):
  def __init__(self,message,difficulty):
    super().__init__(message,difficulty)    
    
  def check_tech(self,puzzle):
    flag = False
    for reg1 in puzzle.get_regions():
      for reg2 in puzzle.get_regions():
        if (reg2 > reg1):
          if reg2 not in puzzle.get_disconnected_regions(reg1):
            if self.check_regions(puzzle,reg1,reg2):
              puzzle.disconnect_regions(reg1,reg2)
              flag = True
    return flag
  
  def check_regions(self,puzzle,reg1,reg2):
    return False

class RC_NumberOfCells(RegionConnection):
  def __init__(self):
    super().__init__(
      message="Two regions must be disconnected if combined size of regions > 9",
      difficulty=1
    )
    
  def check_regions(self,puzzle,reg1,reg2):
    ncells1 = len(puzzle.get_region_coords(reg1))
    ncells2 = len(puzzle.get_region_coords(reg2))
    return ((ncells1+ncells2)>9)


class RC_ShortestPathBasic(RegionConnection):
  def __init__(self):
    super().__init__(
      message="Two regions must be disconnected if size of regions + shortest path between > 9",
      difficulty=3
    )  
    
  def check_regions(self,puzzle,reg1,reg2):
    pathlen = puzzle.shortest_path(reg1,reg2)
    if pathlen==-1:
      return True
    pathlen = pathlen + len(puzzle.regions[reg1-1]) + len(puzzle.regions[reg2-1])
    if pathlen > 9:
      return True
    return False


class RC_ShortestPathAdvanced(RegionConnection):
  def __init__(self):
    super().__init__(
      message="Two regions must be disconnected if can't combine into a 9-cell region without causing isolated group(s) of cells",
      difficulty=5
    )  
    
  def check_regions(self,puzzle,reg1,reg2):
    if puzzle.shortest_path_advanced2(reg1,reg2) is None:
      return True
    return False
  
class RC_ShortestPathExtraAdvanced(RegionConnection):
  def __init__(self):
    super().__init__(
      message="Two regions must be disconnected if combined sum >45",
      difficulty=5
    )  
    
  def check_regions(self,puzzle,reg1,reg2):
    if shortest_path(puzzle,reg1,reg2,["length","isolated","spiresum","smothered","missdigs","orthconnect"]) is None:
      return True
    return False
################################################################################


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
    
    if len(puzzle.get_regions()) < 9:
      return False
    
    for reg_combo in itertools.combinations(puzzle.get_regions(), 9):
      all_pairs = []
      for pair in puzzle.disregions:
        if pair.issubset(set(reg_combo)):
          all_pairs.append(pair)
      if len(all_pairs)==36:
        puzzle.set_final_regions(list(reg_combo))
        return True
    return False



class OnlyPossibleRegionConnection(Technique):
  def __init__(self):
    super().__init__(
      message="Disconnected with 8 out of 9 final regions",
      difficulty=3
    )
  
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False
    
    for reg in puzzle.get_regions():
      if reg not in puzzle.final_regions:
        possible_regs = set(puzzle.final_regions) - set(puzzle.get_disconnected_regions(reg))
        if len(possible_regs)==1:
          puzzle.combine_regions([list(possible_regs)[0], reg])
          return True
    return False

# classic technique: intersections
class ClassicIntersections(Technique):
  def __init__(self):
    super().__init__(
      message="Intersection of row or column with jigsaw region.",
      difficulty=3
    )
  
  def check_tech(self,puzzle):
    flag = False
    
    # by row
    for i in range(9):
      for d in range(1,10):
        if d not in puzzle.get_solved_in_row(i):
          in_regs = set()
          for j in range(9):
            if puzzle.is_candidate(i,j,d):
              in_regs.add(puzzle.region_grid[i,j])
          if 0 not in in_regs:
            if len(in_regs)==1:
              reg = list(in_regs)[0]
              for cell in puzzle.get_region_coords(reg):
                if cell[0]!=i:
                  if puzzle.is_candidate(*cell,d):
                    puzzle.unset_candidate(*cell,d)
                    flag = True
                    
    # by column
    for j in range(9):
      for d in range(1,10):
        if d not in puzzle.get_solved_in_col(j):
          in_regs = set()
          for i in range(9):
            if puzzle.is_candidate(i,j,d):
              in_regs.add(puzzle.region_grid[i,j])
          if 0 not in in_regs:
            if len(in_regs)==1:
              reg = list(in_regs)[0]
              for cell in puzzle.get_region_coords(reg):
                if cell[1]!=j:
                  if puzzle.is_candidate(*cell,d):
                    puzzle.unset_candidate(*cell,d)
                    flag = True 
                    
    # by region
    for reg_id in puzzle.get_regions():
      if puzzle.is_complete_region(reg_id):
        for d in range(1,10):
          if d not in puzzle.get_solved_in_region(reg_id):
            in_rows = set()
            in_cols = set()
            for cell in puzzle.get_region_coords(reg_id):
              if puzzle.candidates[cell][d-1]:
                in_rows.add(cell[0])
                in_cols.add(cell[1])
            if len(in_rows)==1:
              r = list(in_rows)[0]
              for c in range(9):
                if puzzle.region_grid[r,c]!=reg_id:
                  if puzzle.is_candidate(r,c,d):
                    puzzle.unset_candidate(r,c,d)
                    flag = True 
            if len(in_cols)==1:
              c = list(in_cols)[0]
              for r in range(9):
                if puzzle.region_grid[r,c]!=reg_id:
                  if puzzle.is_candidate(r,c,d):
                    puzzle.unset_candidate(r,c,d)
                    flag = True             
                
        
    return flag




class ShortestPathBasic_Cells(Technique):
  def __init__(self):
    super().__init__(
      message="Cell can't connect to region if size of region + shortest path between + 1 > 9",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False
    
    flag = False
    for i in range(9):
      for j in range(9):
        if puzzle.region_grid[i,j]==0:
        
          # make cell a temporary region
          puzzle.add_region([(i,j)])
          tmp_reg = len(puzzle.regions)
          
          for R in puzzle.final_regions:
            
            idx = puzzle.get_freg_index(R)
            if puzzle.region_candidates[i,j][idx] != 0:
          
              # compute path length
              pathlen = puzzle.shortest_path(tmp_reg,R)
              if pathlen==-1:
                puzzle.disconnect_regions(tmp_reg,R)
                puzzle.region_candidates[i,j][idx] = 0
                flag = True
              else:
                pathlen = pathlen + 1 + len(puzzle.regions[R-1])
                if pathlen>9:
                  puzzle.disconnect_regions(tmp_reg,R)
                  puzzle.region_candidates[i,j][idx] = 0
                  flag = True
                
          # delete the temporary region
          puzzle.del_last_reg()
              
    return flag
          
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
            flag = True
            
          elif puzzle.region_grid[i,j] not in puzzle.final_regions:
            puzzle.combine_regions([reg_id, puzzle.region_grid[i,j]])
            flag = True
    
    return flag       
      
      
      
class ShortestPathAdvanced_Cells(Technique):
  def __init__(self):
    super().__init__(
      message="Cell can't connect to region without causing isolated groups of cells",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    if not puzzle.final_regions:
      return False
    
    flag = False
    for i in range(9):
      for j in range(9):
        if puzzle.region_grid[i,j]==0:
        
          # make cell a temporary region
          puzzle.add_region([(i,j)])
          tmp_reg = len(puzzle.regions)
          
          for R in puzzle.final_regions:
            
            idx = puzzle.get_freg_index(R)
            if puzzle.region_candidates[i,j][idx] != 0:
          
              # compute path length
              path=shortest_path(
                puzzle, tmp_reg, R,
                list_of_tests=["length","isolated","spiresum","smothered","missdigs","orthconnect"]
              )
              if path is None:
                puzzle.disconnect_regions(tmp_reg,R)
                puzzle.region_candidates[i,j][idx] = 0
                flag = True
                
          # delete the temporary region
          puzzle.del_last_reg()
              
    return flag
 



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
            puzzle.add_to_region(reg_id, list(cells_with_d)[0])
            return True
    
    return False   



class ClassicHiddenSingles(Technique):
  def __init__(self):
    super().__init__(
      message="Classic Technique: Hidden Singles",
      difficulty=3
    )  
    
  def check_tech(self,puzzle):
    # by row
    for r in range(9):
      d_count = sum(puzzle.candidates[r,])
      d_solved = puzzle.get_solved_in_row(r)
      for d in range(1,10):
        if d not in d_solved:
          if d_count[d-1]==1:
            puzzle.solve_digit(
              i=r,
              j=np.where(puzzle.candidates[r,:,d-1])[0][0],
              d=d
            )
            return True
        
    
    # by col
    for c in range(9):
      d_count = sum(puzzle.candidates[:,c])
      d_solved = puzzle.get_solved_in_col(c)
      for d in range(1,10):
        if d not in d_solved:
          if d_count[d-1]==1:
            puzzle.solve_digit(
              i=np.where(puzzle.candidates[:,c,d-1])[0][0],
              j=c,
              d=d
            )
            return True
          
    # by region
    for reg_id in puzzle.get_regions():
      if puzzle.is_complete_region(reg_id):
        d_solved = puzzle.get_solved_in_region(reg_id)
        for d in range(1,10):
          if d not in d_solved:
            d_count = 0
            for cell in puzzle.get_region_coords(reg_id):
              d_count = d_count + puzzle.candidates[cell][d-1]
            if d_count==1:
              for cell in puzzle.get_region_coords(reg_id):
                if puzzle.candidates[cell][d-1]:
                  puzzle.solve_digit(*cell,d)
                  return True
    
    return False  


class KillerLockedDigits(Technique):
  def __init__(self):
    super().__init__(
      message="Killer Clue: All killer combinations contain the same digit(s); remove from rest of row/col",
      difficulty=3
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(0,9):
        theclue = puzzle.get_clue(side,i)
        if theclue>0:
          locked_digs = killer_combos_locked_digs(puzzle,side,i)
          if locked_digs.size>0:
            thecoords = puzzle.get_side_coords(side,i)
            thecoords = [thecoords[k] for k in range(puzzle.get_max(side,i),9)]
            for d in locked_digs:
              for cell in thecoords:
                if puzzle.is_candidate(*cell,d):
                  puzzle.unset_candidate(*cell,d)
                  flag = True
    return flag  




class LockedInReachable(Technique):
  def __init__(self):
    super().__init__(
      message="Cells that could possibly contain region's missing digit locked to row or column.",
      difficulty=7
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



# improve my subregion parts code:
  # compute shortest path between subregions, then use that disprove cell connections

# only way out for PART of a region

# disprove possible paths if they would disconnect two parts of a region
 # -> helper: use floodfill to find all disconnected subregions
 # -> then compute shortest path between-> if you can't then your hypothetical region can't be valid






  # when checking if cell can be connected to a region, also
  # check if other regions are cut off from missing digits. e.g. green region blocks 3s in pink region

  # when checking if cell can be connected, if region has 9 cells,
  #   check if it is fully orthogonally connected
  
  # check if connecting cell would cause two parts of a region to be disconnected
 
# check if connecting cell would cause spire to be above maximum

# classic: x wing




# BOTH THE IDEAS BELOW NEED A FUNCTION "check_if_house_is_valid"
  # killer combos, account for candidates in entire row or column
  # e.g. the 26 clue: only valid killer combos in that column
  # for the 26 clue are 2789 or 3689
  
  








# if no cells in a region contain digit d,
# try to find available cells where that digit is a
# candidate. If only one, that cell must be in the region.
# ----> difficulty 7?
# ALSO: use this rule to find incorrect shortest paths. e.g. check if final path contains all digits as candidates somewhere
# ALSO: can use reachable cells with the digit to create a locked set!
#  ---> e.g. the left 13 region needs to reach a 3, the only reachable 3s are in column 3
# ALSO: check if growing a region to a particular cell would cut off another region from a digit


# if a region contains 9 cells, close it off!

# in region disconnects, account for spire sum (e.g. the 15 clue, 5-height spire not possible bc killer combos)



# classic technique: hidden singles (esp. within a region)


# region not possible if it would cut off two parts of another region


# ******advanced killer--> remove killer combos that would cause a conflict in the row or column
#    ---> e.g. 26 clue must contain a 2 or 3, which means can't contain a 4 and must contain 8 and 9.
#    ----> also must contain a 6 or 7 ---> makes a naked double with another cell


# **** advanced x wing with jigsaw regions




# eventually it seems like you just need trial and error :(
# make a technique where it makes a copy of the puzzle and does a few "mock runs"?



# 
# # 1b. Clues = 3 to 9
# def trick_small_clues():
#   flag = False
#   for side in ["top","bottom","left","right"]:
#     for i in range(9):
#       theclue = get_clue(side,i)
#       if 3<=theclue<=9:
#         thecoords = get_side_coords(side,i)
#         if candidates[thecoords[1]][theclue-1]==1:
#           candidates[thecoords[1]][theclue-1] = 0
#           flag=True
#   return flag
    

################################################################################
