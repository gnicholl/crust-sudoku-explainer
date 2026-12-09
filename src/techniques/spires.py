
import math
import numpy as np
import itertools
import builtins
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from collections import deque
from src.techniques.headclasses import *
import src.techniques.regionbuilding.basic as basic

# helpers ######################################################################

def opposite_side(side):
  if side=="top":
    return "bottom"
  if side=="bottom":
    return "top"
  if side=="left":
    return "right"
  if side=="right":
    return "left"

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
      if (len(set(combo))==len(combo)):
        if not (set(combo) & rm_digits):
          if (builtins.sum(combo)==clue):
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
      if len(set(combo))==len(combo):
        if not (set(combo) & rm_digits):
          if (builtins.sum(combo)==clue):
            for d in set(combo):
              n_per_digit[d-1]+=1
            n_combos+=1
  return np.where(n_per_digit==n_combos)[0]+1


def killer_combos_in_line(puzzle,side,i):
  if side in ["left","right"]:
    mode="row"
  elif side in ["top","bottom"]:
    mode="col"
  else:
    return
  
  oppside = opposite_side(side)
  clue1 = puzzle.get_clue(side,i)
  clue2 = puzzle.get_clue(oppside,i)
  thecoords = puzzle.get_side_coords(side,i)
  thecoords_backward = puzzle.get_side_coords(oppside,i)
  
  if mode=="row":
    solved_in_line = puzzle.get_solved_in_row(i)
  else:
    solved_in_line = puzzle.get_solved_in_col(i)
  if clue1>0:
    rm_digs1 = puzzle.get_solved_in_region(puzzle.region_grid[thecoords[0]])
    rm_digs1 = set(rm_digs1) - set(solved_in_line)
    
  if clue2>0:
    rm_digs2 = puzzle.get_solved_in_region(puzzle.region_grid[thecoords[8]])
    rm_digs2 = set(rm_digs2) - set(solved_in_line)
  
  valid_digs = [set() for _ in range(9)]
  possible_digits = [np.where(puzzle.candidates[thecoords[k]])[0] + 1 for k in range(9)]
  for combo in itertools.product(*possible_digits):
    # all digits should be distinct
    if len(set(combo))!=len(combo):
      continue
    
    # only want combos where sums match clues
    if clue1>0:
      flag = False
      for n in range(puzzle.get_min(side,i),puzzle.get_max(side,i)+1):
        subgrp = set([combo[k] for k in range(n)])
        if not (subgrp & rm_digs1):
          if sum(subgrp)==clue1:
            flag = True
            break
      if not flag:
        continue
    # only want combos where sums match clues
    if clue2>0:
      flag = False
      for n in range(puzzle.get_min(oppside,i),puzzle.get_max(oppside,i)+1):
        subgrp = set([combo[8-k] for k in range(n)])
        if not (subgrp & rm_digs2):
          if sum(subgrp)==clue2:
            flag = True
            break
      if not flag:
        continue      
      
      # if got this far, then it is a valid combo
    for k in range(9):
      valid_digs[k].add(combo[k])
  return valid_digs
    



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




################################################################################



# start region building
class StartingSpires(OneTimeTechnique):
  def __init__(self):
    super().__init__(
      message="Initial region construction",
      difficulty=1
    )
    self.already_used = False
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        theclue = puzzle.get_clue(side,i)
        if theclue>0:
          thecoords = puzzle.get_side_coords(side,i)
          thecoords = [thecoords[k] for k in range(puzzle.get_min(side,i))]
          puzzle.add_region(thecoords)
    for i in range(9):
      for j in range(9):
        if puzzle.region_grid[i,j]==0:
          puzzle.add_region(set([(i,j)]))
    return True

# Small clues
class SmallClues(OneTimeTechnique):
  def __init__(self):
    super().__init__(
      message="Small clues (<=9)",
      difficulty=1
    )
    self.already_used = False
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        theclue = puzzle.get_clue(side,i)
        thecoords = puzzle.get_side_coords(side,i)
        if theclue in [1,2]:
          if not puzzle.is_solved(*thecoords[0]):
            puzzle.solve_digit(*thecoords[0],theclue)
            self.post_solved(*thecoords[0],theclue)
            flag = True
        elif theclue in [3,4,5,6,7,8,9]:
          for d in range(theclue+1,10):
            if puzzle.is_candidate(*thecoords[0],d):
              puzzle.unset_candidate(*thecoords[0],d)
              self.post_unset_candidate(*thecoords[0],d)
              flag = True
          if puzzle.is_candidate(*thecoords[1],theclue):
            puzzle.unset_candidate(*thecoords[1],theclue)
            self.post_unset_candidate(*thecoords[1],theclue)
            flag = True
    return flag
  
class LastCellInSum(Technique):
  def __init__(self):
    super().__init__(
      message="Last Cell in Sum: set cell to total minus the sum of the other cells",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      thespire = puzzle.spires[(side,i)]
      theclue = thespire.get_clue()
      thecoords = puzzle.get_side_coords(side,i)
      if thespire.is_known_height():
        n_cells = thespire.get_min()
        n_solved = sum([
          puzzle.is_solved(*thecoords[k])
          for k in range(n_cells)
        ])
        if n_solved == n_cells - 1:
          sum_so_far = sum([
            puzzle.solution[thecoords[k]]
            for k in range(n_cells)
          ])
          for k in range(n_cells):
            if not puzzle.is_solved(*thecoords[k]):
              puzzle.solve_digit(*thecoords[k],theclue-sum_so_far)
              self.post_solved(*thecoords[k],theclue-sum_so_far)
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
      if ((puzzle.bottom[0]==d) and (puzzle.left[7]==d)) | ((puzzle.bottom[1]==d) and (puzzle.left[8]==d)):
        if not puzzle.is_solved(8,0):
          puzzle.solve_digit(8,0,d)
          self.post_solved(8,0,d)
          flag=True
      if (puzzle.top[0]==d and puzzle.left[1]==d) | (puzzle.top[1]==d and puzzle.left[0]==d):
        if not puzzle.is_solved(0,0):
          puzzle.solve_digit(0,0,d)
          self.post_solved(0,0,d)
          flag=True
      if (puzzle.bottom[8]==d and puzzle.right[7]==d) | (puzzle.bottom[7]==d and puzzle.right[8]==d):
        if not puzzle.is_solved(8,8):
          puzzle.solve_digit(8,8,d)
          self.post_solved(8,8,d)
          flag=True
      if (puzzle.top[8]==d and puzzle.right[1]==d) | (puzzle.top[7]==d and puzzle.right[0]==d):
        if not puzzle.is_solved(0,8):
          puzzle.solve_digit(0,8,d)
          self.post_solved(0,8,d)
          flag=True
    return flag
  

class SumMatchesClue(Technique):
  def __init__(self):
    super().__init__(
      message="Sum equals clue => spire height determined",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        theclue = puzzle.get_clue(side,i)
        thecoords = puzzle.get_side_coords(side,i)
        if theclue>0:
          for j in range(1,9):
            spire_reg = puzzle.region_grid[thecoords[0]]
            subcoords = [thecoords[k] for k in range(j)]
            digs = [puzzle.solution[thecoords[k]] for k in range(j)]
            if not any(digs[k]==0 for k in range(j)):
              if (builtins.sum(digs) == theclue):
                for cell in subcoords:
                  if puzzle.region_grid[cell]==0:
                    puzzle.add_to_region(spire_reg,cell)
                    self.post_add_to_region(spire_reg,cell)
                    flag = True
                  elif puzzle.region_grid[cell]!=spire_reg:
                    self.post_combine_regions(spire_reg,puzzle.region_grid[cell])
                    puzzle.combine_regions([spire_reg,puzzle.region_grid[cell]])
                
                if puzzle.possible_connection(*thecoords[j-1], *thecoords[j]):
                  if puzzle.region_grid[thecoords[j]] == 0:
                    puzzle.disconnect_from_reg(thecoords[j],puzzle.region_grid[thecoords[j-1]])
                    self.post_disconnect_from_reg(thecoords[j],puzzle.region_grid[thecoords[j-1]])
                  else:
                    puzzle.disconnect_regions(
                      puzzle.region_grid[thecoords[j-1]],
                      puzzle.region_grid[thecoords[j]]
                    )
                    self.post_disconnect_regions(
                      puzzle.region_grid[thecoords[j-1]],
                      puzzle.region_grid[thecoords[j]]                      
                    )
                  if puzzle.get_min(side,i)!=j:
                    puzzle.set_min(side,i,j)
                    self.post_set_min(side,i,j)
                  if puzzle.get_max(side,i)!=j:
                    puzzle.set_max(side,i,j)
                    self.post_set_max(side,i,j)
                  flag = True
    return flag
  
  
  
  
class HeightKnown(Technique):
  def __init__(self):
    super().__init__(
      message="Min spire height = max spire height => draw border",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        if puzzle.get_clue(side,i)>0:
          if puzzle.is_known_length(side,i):
            L = puzzle.get_max(side,i)
            thecoords = puzzle.get_side_coords(side,i)
            if L<9:
              if puzzle.possible_connection(*thecoords[L-1], *thecoords[L]):
                if puzzle.region_grid[thecoords[L]] == 0:
                  puzzle.disconnect_from_reg(thecoords[L],puzzle.region_grid[thecoords[L-1]])
                  self.post_disconnect_from_reg(thecoords[L],puzzle.region_grid[thecoords[L-1]])
                else:
                  puzzle.disconnect_regions(
                    puzzle.region_grid[thecoords[L-1]],
                    puzzle.region_grid[thecoords[L]]
                  )
                  self.post_disconnect_regions(
                    puzzle.region_grid[thecoords[L-1]],
                    puzzle.region_grid[thecoords[L]]                    
                  )
                flag = True
    return flag
  
class HeightKnown2(Technique):
  def __init__(self):
    super().__init__(
      message="Border drawn => Spire height known",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        
        if puzzle.get_clue(side,i)>0:
          
          if puzzle.get_min(side,i)!=puzzle.get_max(side,i):
            thecoords = puzzle.get_side_coords(side,i)
            n_in_reg = num_leading_dups([puzzle.region_grid[thecoords[k]] for k in range(9)])
            
            if puzzle.is_disconnected(*thecoords[n_in_reg-1],*thecoords[n_in_reg]):
              
              if puzzle.get_min(side,i)!=n_in_reg:
                puzzle.set_min(side,i,n_in_reg)
                self.post_set_min(side,i,n_in_reg)
                
              if puzzle.get_max(side,i)!=n_in_reg:
                puzzle.set_max(side,i,n_in_reg)
                self.post_set_max(side,i,n_in_reg)
                
              flag = True
          
    return flag

class ImpossibleHeight2(Technique):
  def __init__(self):
    super().__init__(
      message="Impossible Height: Cell in same region is at max height+1 => max height is impossible",
      difficulty=3
    )  
    
  def check_tech(self,puzzle):
    for side,i in puzzle.spires.keys():
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      if not thespire.is_known_height():
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        cur_max = thespire.get_max()
        if puzzle.region_grid[thecoords[cur_max]] == theregion:
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          return True
          
    return False
  
class ImpossibleHeight(Technique):
  def __init__(self):
    super().__init__(
      message="Impossible Height: Max height would connect to a disconnected cell/region",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      if not thespire.is_known_height():
        cur_max = thespire.get_max()
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        reg_at_max_height = puzzle.region_grid[thecoords[cur_max-1]]
        
        if reg_at_max_height in puzzle.get_disconnected_regions(theregion):
          puzzle.set_max(side,i,cur_max-1)
          self.post_set_max(side,i,cur_max-1)
          flag = True
          
    return flag

class ConnectionExtendsHeight(Technique):
  def __init__(self):
    super().__init__(
      message="Connected cells => sets minimum spire height",
      difficulty=1
    )  
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      for i in range(9):
        if puzzle.get_clue(side,i)>0:
          thecoords = puzzle.get_side_coords(side,i)
          cur_min = puzzle.get_min(side,i)
          if puzzle.is_connected(*thecoords[cur_min-1],*thecoords[cur_min]):
            puzzle.set_min(side,i,cur_min+1)
            self.post_set_min(side,i,cur_min+1)
            return True
          
    return False
  
  
class KillerCombosAdjustHeight(Technique):
  def __init__(self):
    super().__init__(
      message="All valid killer combos are above min height or below max height => update min/max height",
      difficulty=1
    )
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
        puzzle.update_spire(side,i)
        
        thespire = puzzle.spires[(side,i)]
        cur_lengths = thespire.get_cur_lengths()
        cur_min = thespire.min_len
        cur_max = thespire.max_len
        new_min = thespire.max_len
        new_max = thespire.min_len
        to_remove = set()
        for L in cur_lengths:
          if thespire.get_n_combos_per_len(L)==0:
            to_remove.add(L)
          else:
            new_min = min(new_min,L)
            new_max = max(new_max,L)
          
        for L in to_remove:  
          thespire.remove_length(L)
            
        if new_min > thespire.min_len:
          puzzle.set_min(side,i,new_min)
          self.post_set_min(side,i,new_min)
          
          thecoords = puzzle.get_side_coords(side,i)
          theregion = puzzle.region_grid[thecoords[0]]
          for k in range(cur_min,new_min):
            if puzzle.region_grid[thecoords[k]] != theregion:
              self.post_combine_regions(theregion,puzzle.region_grid[thecoords[k]])
              puzzle.combine_regions([theregion,puzzle.region_grid[thecoords[k]]])
          flag = True
          
        if new_max < thespire.max_len:
          puzzle.set_max(side,i,new_max)
          self.post_set_max(side,i,new_max)
          flag = True
            
    return flag    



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
                    self.post_solved(*next_coords[0], next_clue)
                    return True
            if i<8:
              next_clue = puzzle.get_clue(side,i+1)
              next_coords = puzzle.get_side_coords(side,i+1)
              if not puzzle.is_solved(*next_coords[0]):
                if next_clue in [3,4]:
                  if set(next_coords[0:2])==neighbours:
                    puzzle.solve_digit(*next_coords[0], next_clue)
                    self.post_solved(*next_coords[0], next_clue)
                    return True
    return False





def is_valid_combo(combo, cell_cands):

        n = len(cell_cands)
        if n == 0:
            return True

        # Stack stores tuples of (current_cell_index, frozenset_of_available_digits)
        stack = [(0, frozenset(combo))]

        while stack:
            cell_idx, remaining_digits = stack.pop()

            # All cells have been assigned a valid digit
            if cell_idx == n:
                return True

            # Only check digits that are BOTH still available AND valid for this cell
            possible_digits = remaining_digits & cell_cands[cell_idx]

            for digit in possible_digits:
                # Create a new set without the chosen digit and push the next state
                stack.append((cell_idx + 1, remaining_digits - {digit}))

        return False


class KillerCombosInSpire(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combos in Spire",
      difficulty=difficulty
    )
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16

    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerCombosInSpire(): difficulty is 3, 5 or 7")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    flag = False
    for side,i in puzzle.spires.keys():
      
      puzzle.update_spire(side,i)
      thespire = puzzle.spires[(side,i)]
      
      if thespire.get_n_combos() <= self.max_n_combos:
          
        # step 1: remove killer combos if they include digits solved elsewhere in the region
        thecoords = puzzle.get_side_coords(side,i)
        theregion = puzzle.region_grid[thecoords[0]]
        solved_digits = set(puzzle.get_solved_in_region(theregion)) - set(puzzle.get_solved_in_spire(side,i))
        
        for L in thespire.get_cur_lengths():
          keep_combos = []
          rm_combos = []
          for combo in thespire.killer_combos[L]:
            if not (combo & solved_digits):
              keep_combos.append(combo)
            else:
              rm_combos.append(combo)
          if rm_combos:
            thespire.killer_combos[L] = keep_combos
            self.post_rm_killer_combos(side,i,rm_combos)
            flag = True
        
          
        # step 2: remove invalid killer combos based on candidates in cells
        for L in thespire.get_cur_lengths():
          keep_combos = []
          rm_combos = []
          thecands = [
            set(puzzle.get_candidate_digits(*thecoords[j]))
            for j in range(L)
          ]
          for combo in thespire.killer_combos[L]:
            if is_valid_combo(combo,thecands):
              keep_combos.append(combo)
            else:
              rm_combos.append(combo)
          if rm_combos:
            thespire.killer_combos[L] = keep_combos
            self.post_rm_killer_combos(side,i,rm_combos)
            flag = True
              
        # step 3: remove invalid candidates
        for k in range(puzzle.get_min(side,i)):
          for d in puzzle.get_candidate_digits(*thecoords[k]):
            digit_is_possible = False
                
            for L in thespire.get_cur_lengths():
              remaining_cands = [
                set(puzzle.get_candidate_digits(*thecoords[j])) - {d}
                for j in range(L)
                if j != k
              ]
              for combo in thespire.killer_combos[L]:
                if d in combo:
                  remaining_combo = [
                    digit
                    for digit in combo
                    if digit != d
                  ]
                  if is_valid_combo(remaining_combo,remaining_cands):
                    digit_is_possible = True
                    break
                
              if digit_is_possible:
                break
                  
            if not digit_is_possible:
              puzzle.unset_candidate(*thecoords[k],d)
              self.post_unset_candidate(*thecoords[k],d)
              flag = True
                      
    return flag






class KillerLockedDigits(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Locked in Killer Combos: All killer combinations contain the same digit(s); remove from rest of row/col/region",
      difficulty=difficulty
    )  
    
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerLockedDigits(): difficulty is 3, 5 or 7")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    flag = False
    
    for side,i in puzzle.spires.keys():
      
      thespire = puzzle.spires[(side,i)]
      
      if thespire.get_n_combos() <= self.max_n_combos:
        
        locked_digs = thespire.get_locked_digits()
        
        if locked_digs:
          # remove locked digits from rest of row/column
          thecoords = puzzle.get_side_coords(side,i)
          out_of_spire_cells = [thecoords[k] for k in range(puzzle.get_max(side,i),9)]
          for d in locked_digs:
            for cell in out_of_spire_cells:
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True
                
          # remove locked digits from rest of region
          exclude_cells = set([thecoords[k] for k in range(puzzle.get_max(side,i))])
          theregion = puzzle.region_grid[thecoords[0]]
          other_region_cells = puzzle.get_region_coords(theregion) - exclude_cells
          for d in locked_digs:
            for cell in other_region_cells:
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True          
        
    return flag  


class KillerForcing(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Forcing: Killer combo causes contradiction in the rest of the row or column.",
      difficulty=difficulty
    )  

    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
    
    elif self.difficulty==5:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerForcing(): difficulty is 3, 5, 7 or 8")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    flag = False
    
    for side,i in puzzle.spires.keys():
      
      thespire = puzzle.spires[(side,i)]
      thecoords = puzzle.get_side_coords(side,i)
      
      if 1 < thespire.get_n_combos() <= self.max_n_combos:
        
        for combo in thespire.get_all_combos():
          
          # remove combo digits from each cell
          height = len(combo)
          free_cells = [
            cell
            for cell in thecoords[height:]
            if not puzzle.is_solved(*cell)
          ]
          
          if free_cells:
            free_cell_cands = {}
            for cell in free_cells:
              free_cell_cands[cell] = set(puzzle.get_candidate_digits(*cell)) - combo
              
            # if num candidates in k cells < k => contradiction
            for k in range(1,len(free_cells)+1):
              for kcells in itertools.combinations(free_cells,k):
                thecandidates = set()
                thecandidates.update(*[
                  free_cell_cands[cell]
                  for cell in kcells
                ])
                if len(thecandidates) < k:
                  thespire.killer_combos[height] = [
                    item
                    for item in thespire.killer_combos[height]
                    if item != combo
                  ]
                  self.post_rm_killer_combos(side,i,[combo])
                  return True
        
    return False  



# class KillerCombosInLine(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Killer Combos: Remove candidates based on killer combos in entire row or column",
#       difficulty=5
#     )  
#     
#   def check_tech(self,puzzle):
#     flag = False
#     sides = [["left","right"],["top","bottom"]]
#     for side in sides:
#       for i in range(9):
#         if puzzle.get_clue(side[0],i)>0 or puzzle.get_clue(side[1],i)>0:
#           killercombos = killer_combos_in_line(puzzle,side[0],i)
#           thecoords = puzzle.get_side_coords(side[0],i)
#           for k in range(9):
#             cur_candidates = set(np.where(puzzle.candidates[thecoords[k]])[0] + 1)
#             for d in cur_candidates-killercombos[k]:
#               puzzle.unset_candidate(*thecoords[k],d)
#               self.post_unset_candidate(*thecoords[k],d)
#               flag = True
#         
#     return flag 


def min_cells(clue):
  if clue==0:
    return 0
  
  all_digs = [9,8,7,6,5,4,3,2,1]
  res = 1
  for i in range(0,9):
    if clue > sum(all_digs[0:(i+1)]):
      res = res + 1
  return res


class MinimumCellsOutOfSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Minimum Number of Out-of-Spire Cells: spire sums < 45 => minimum number of out-of-spire cells => restricts height",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      head_regions = puzzle.get_side_head_regions(side)
      
      for reg_id in head_regions:
        spire_sum = 0
        spire_cells = set()
        for i in range(9):
          theclue = puzzle.get_clue(side,i)
          if theclue>0:
            thecoords = puzzle.get_side_coords(side,i)
            if puzzle.region_grid[thecoords[0]] == reg_id:
              spire_sum += theclue
              for cell in thecoords:
                if puzzle.region_grid[cell]==reg_id:
                  spire_cells.add(cell)
                else:
                  break
        remainder = 45 - spire_sum
        n_allowed = 9 - len(spire_cells) - min_cells(remainder)
        
        for i in range(9):
          theclue = puzzle.get_clue(side,i)
          if theclue>0:
            thecoords = puzzle.get_side_coords(side,i)
            if puzzle.region_grid[thecoords[0]] == reg_id:
              cur_max = puzzle.get_max(side,i)
              cur_min = puzzle.get_min(side,i)
              if (cur_max - cur_min)  > n_allowed:
                self.post_set_max(side,i,cur_min+n_allowed)
                puzzle.set_max(side,i,cur_min+n_allowed)
                return True
        
    return False 


class SpiresMustMeet(Technique):
  def __init__(self):
    super().__init__(
      message="Spires Must Meet: Opposite clues sum to 45 => spires must meet in the middle",
      difficulty=3
    )
    
  def check_tech(self,puzzle):
    
    for sides in [["left","right"],["top","bottom"]]:
      for i in range(9):
        side1 = sides[0]
        side2 = sides[1]
        clue1 = puzzle.get_clue(side1,i)
        clue2 = puzzle.get_clue(side2,i)
        if min(clue1,clue2)>0 and clue1+clue2==45:
          thecoords1 = puzzle.get_side_coords(side1,i)
          thecoords2 = puzzle.get_side_coords(side2,i)
          reg1 = puzzle.region_grid[thecoords1[0]]
          reg2 = puzzle.region_grid[thecoords2[0]]
          max_hgt1 = puzzle.get_max(side1,i)
          max_hgt2 = puzzle.get_max(side2,i)
          flag = False
          for j in range(max_hgt1,9):
            if puzzle.region_grid[thecoords1[j]] != reg2:
              flag = True
              if puzzle.region_grid[thecoords1[j]] == 0:
                puzzle.add_to_region(reg2,thecoords1[j])
                self.post_add_to_region(reg2,thecoords1[j]) 
              else:
                self.post_combine_regions(reg2,puzzle.region_grid[thecoords1[j]])
                puzzle.combine_regions([reg2,puzzle.region_grid[thecoords1[j]]])
          for j in range(max_hgt2,9):
            if puzzle.region_grid[thecoords2[j]] != reg1:
              flag = True
              if puzzle.region_grid[thecoords2[j]] == 0:
                puzzle.add_to_region(reg1,thecoords2[j])
                self.post_add_to_region(reg1,thecoords2[j]) 
              else:
                self.post_combine_regions(reg1,puzzle.region_grid[thecoords2[j]])
                puzzle.combine_regions([reg1,puzzle.region_grid[thecoords2[j]]]) 
          if flag:
            return True
        
    return False 


class KillerComboCombos(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo Combos: Inferences from interaction between two spires in the same region",
      difficulty=difficulty
    )  
    
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerComboCombos(): difficulty is 3, 5, 7, or 9")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    
    flag = False
    
    for side in ["top","bottom","left","right"]:
      for reg_id in puzzle.get_side_head_regions(side):
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        
        if len(region_spires)>1:
          for j in range(len(region_spires)):
            for k in range(len(region_spires)):
              if k > j:
                spire1 = puzzle.spires[region_spires[j]]
                spire2 = puzzle.spires[region_spires[k]]
                killers1 = spire1.get_all_combos()
                killers2 = spire2.get_all_combos()
                if len(killers1) * len(killers2) <= self.max_n_combos:
                  combined_combos = set()
                  uncombined_combos_1 = set()
                  uncombined_combos_2 = set()
                  for combo1 in killers1:
                    for combo2 in killers2:
                      if combo1.isdisjoint(combo2):
                        combined_combos.add(frozenset(combo1.union(combo2)))
                        uncombined_combos_1.add(frozenset(combo1))
                        uncombined_combos_2.add(frozenset(combo2))
                  
                  # see if we can remove some combos
                  if len(uncombined_combos_1) < spire1.get_n_combos():
                    for L in spire1.killer_combos.keys():
                      keep_combos = []
                      rm_combos = []
                      for item in spire1.killer_combos[L]:
                        if item in uncombined_combos_1:
                          keep_combos.append(item)
                        else:
                          rm_combos.append(item)
                      if rm_combos:
                        spire1.killer_combos[L] = keep_combos
                        self.post_rm_killer_combos(*region_spires[j],rm_combos)
                    flag = True
                    
                  if len(uncombined_combos_2) < spire2.get_n_combos():
                    for L in spire2.killer_combos.keys():
                      keep_combos = []
                      rm_combos = []
                      for item in spire2.killer_combos[L]:
                        if item in uncombined_combos_2:
                          keep_combos.append(item)
                        else:
                          rm_combos.append(item)
                      if rm_combos:
                        spire2.killer_combos[L] = keep_combos
                        self.post_rm_killer_combos(*region_spires[k],rm_combos)
                    flag = True
                        
                  # see if minimum cells added by combos would cause region to reach 9 cells
                  cur_min = spire1.get_min() + spire2.get_min()
                  new_min = min([
                    len(x)
                    for x in combined_combos
                  ])
                  cells_added = new_min - cur_min
                  if len(puzzle.get_region_coords(reg_id)) + cells_added >=9:
                    for other_reg_id in puzzle.get_regions():
                      if other_reg_id != reg_id:
                        if not other_reg_id in puzzle.get_disconnected_regions(reg_id):
                          if not set(spire1.cells) & puzzle.get_region_coords(other_reg_id):
                            if not set(spire2.cells) & puzzle.get_region_coords(other_reg_id):
                              puzzle.disconnect_regions(reg_id,other_reg_id)
                              self.post_disconnect_regions(reg_id,other_reg_id)
                              flag = True
                  
    return flag  



class KillerComboCombos2(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo Combos: Inferences from interaction between two spires in the same row/column",
      difficulty=difficulty
    )  
    
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerComboCombos2(): difficulty is 3, 5, 7, or 9")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    
    flag = False
    
    for side in ["top","left"]:
      oppside = opposite_side(side)
      for i in range(9):
        if puzzle.get_clue(side,i)>0 and puzzle.get_clue(oppside,i)>0:
          spire1 = puzzle.spires[(side,i)]
          spire2 = puzzle.spires[(oppside,i)]
          killers1 = spire1.get_all_combos()
          killers2 = spire2.get_all_combos()
          if len(killers1) * len(killers2) <= self.max_n_combos:
            combined_combos = set()
            uncombined_combos_1 = set()
            uncombined_combos_2 = set()
            for combo1 in killers1:
              for combo2 in killers2:
                if combo1.isdisjoint(combo2):
                  combined_combos.add(frozenset(combo1.union(combo2)))
                  uncombined_combos_1.add(frozenset(combo1))
                  uncombined_combos_2.add(frozenset(combo2))
                        
            if len(uncombined_combos_1) < spire1.get_n_combos():
              for L in spire1.killer_combos.keys():
                keep_combos = []
                rm_combos = []
                for item in spire1.killer_combos[L]:
                  if item in uncombined_combos_1:
                    keep_combos.append(item)
                  else:
                    rm_combos.append(item)
                if rm_combos:
                  spire1.killer_combos[L] = keep_combos
                  self.post_rm_killer_combos(side,i,rm_combos)
              flag = True
                    
            if len(uncombined_combos_2) < spire2.get_n_combos():
              for L in spire2.killer_combos.keys():
                keep_combos = []
                rm_combos = []
                for item in spire2.killer_combos[L]:
                  if item in uncombined_combos_2:
                    keep_combos.append(item)
                  else:
                    rm_combos.append(item)
                if rm_combos:
                  spire2.killer_combos[L] = keep_combos
                  self.post_rm_killer_combos(oppside,i,rm_combos)
              flag = True
                  
    return flag



class LastCellOutOfSpire(Technique):
  def __init__(self):
    super().__init__(
      message="Region has 8 in-spire cells adding up to x<45 => 9th cell must be 45 - x",
      difficulty=5
    )
    
  def check_tech(self,puzzle):
    for side in ["top","bottom","left","right"]:
      head_regions = puzzle.get_side_head_regions(side)
      
      for reg_id in head_regions:
        if len(puzzle.get_region_coords(reg_id))==8:
          spire_sum = 0
          spire_cells = set()
          spire_ids = set()
          for i in range(9):
            theclue = puzzle.get_clue(side,i)
            if theclue>0:
              thecoords = puzzle.get_side_coords(side,i)
              if puzzle.region_grid[thecoords[0]] == reg_id:
                spire_ids.add((side,i))
                spire_sum += theclue
                for cell in thecoords:
                  if puzzle.region_grid[cell]==reg_id:
                    spire_cells.add(cell)
                  else:
                    break
          if len(spire_cells)==8 and spire_sum<45:
            d = 45 - spire_sum
            flag = False
            for cell in puzzle.get_region_coords(reg_id):
              if puzzle.is_candidate(*cell,d):
                puzzle.unset_candidate(*cell,d)
                self.post_unset_candidate(*cell,d)
                flag = True
            for sid in spire_ids:
              if not puzzle.spires[sid].is_known_height():
                puzzle.set_max(*sid,puzzle.get_min(*sid))
                self.post_set_max(*sid,puzzle.get_min(*sid))
                flag = True
                
            if flag:
              return True
              
    return False 


def killer_combos2(cage_size, target_sum, allowed_digits):
  return [
      set(comb)
      for comb in itertools.combinations(allowed_digits, cage_size)
      if sum(comb) == target_sum
  ]    

class KillerCombosInBetweenSpires(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combos in between two completed spires",
      difficulty=difficulty
    )
    if self.difficulty==3:
      # this represents the naive number of combos for a 9 (or 36) clue
      self.max_n_combos = 4
      
    elif self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerCombosInBetweenSpires(): difficulty is 3, 5, 7, or 9")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    flag = False
    
    for side in ["top","left"]:
      opp_side = opposite_side(side)
      for i in range(9):
        if (side,i) in puzzle.spires.keys() and (opp_side,i) in puzzle.spires.keys():
          this_spire = puzzle.spires[(side,i)]
          that_spire = puzzle.spires[(opp_side,i)]
          if this_spire.is_known_height() and that_spire.is_known_height():
            
            spire_sum = this_spire.clue + that_spire.clue
            remain_sum = 45 - spire_sum
            
            n_spire_cells = this_spire.get_max() + that_spire.get_max()
            n_remain_cells = 9 - n_spire_cells
            
            in_between_cells = set(puzzle.get_side_coords(side,i)[this_spire.get_min():]) & set(puzzle.get_side_coords(opp_side,i)[that_spire.get_min():])
            
            allowed_digits = set()
            for cell in in_between_cells:
              allowed_digits = allowed_digits | set(puzzle.get_candidate_digits(*cell))
            
            all_combos = killer_combos2(n_remain_cells,remain_sum,allowed_digits)
            
            if len(all_combos) <= self.max_n_combos:
          
              # step 1: remove invalid killer combos based on candidates in cells
              thecands = [
                set(puzzle.get_candidate_digits(*cell))
                for cell in in_between_cells
              ]
              all_combos = [
                combo for combo in all_combos
                if is_valid_combo(combo,thecands)
              ]
              
              # step 2: remove invalid candidates
              for cell in in_between_cells:
                for d in puzzle.get_candidate_digits(*cell):
                  digit_is_possible = False
                      
                  remaining_cands = [
                    set(puzzle.get_candidate_digits(*other_cell)) - {d}
                    for other_cell in in_between_cells
                    if other_cell != cell
                  ]
                  
                  for combo in all_combos:
                    if d in combo:
                      remaining_combo = [
                        digit
                        for digit in combo
                        if digit != d
                      ]
                      if is_valid_combo(remaining_combo,remaining_cands):
                        digit_is_possible = True
                        break
                    
                  if digit_is_possible:
                    break
                      
                  if not digit_is_possible:
                    puzzle.unset_candidate(*cell,d)
                    self.post_unset_candidate(*cell,d)
                    flag = True
                      
    return flag



# class SmotheredRegion(Technique):
#   def __init__(self):
#     super().__init__(
#       message="Smothered Region: At max height, spire would cover another region => leads to contradiction",
#       difficulty=5
#     )  
#     
#   def check_tech(self,puzzle):
#     for side,i in puzzle.spires.keys():
#       puzzle.update_spire(side,i)
#       for reg_id in puzzle.get_big_regions():
#         cells_in_reach = basic.get_cells_n_steps_away(puzzle,reg_id,1)
#       
#       
#       thespire = puzzle.spires[(side,i)]
#       if not thespire.is_known_height():
#         cur_max = thespire.get_max()
#         thecoords = puzzle.get_side_coords(side,i)
#         theregion = puzzle.region_grid[thecoords[0]]
#         reg_at_max_height = puzzle.region_grid[thecoords[cur_max-1]]
#         
#         if reg_at_max_height in puzzle.get_disconnected_regions(theregion):
#           thespire.set_max(cur_max-1)
#           puzzle.set_max(side,i,cur_max-1)
#           self.post_set_max(side,i,cur_max-1)
#           return True
#           
#     return False




def is_mutually_disjoint(x):
  return sum(len(item) for item in x) == len(set().union(*x))



class KillerInteractions(Technique):
  def __init__(self,difficulty):
    super().__init__(
      message="Killer Combo n-way Interactions (n>=3): Inferences from interaction between spires in the same region",
      difficulty=difficulty
    )  
      
    if self.difficulty==5:
      # this represents the naive number of combos for a 14 (or 31) clue
      self.max_n_combos = 8
      
    elif self.difficulty==7:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = 16
      
    elif self.difficulty==9:
      # 23 is the maximum number of combos (seen for clues 21 to 24)
      self.max_n_combos = math.inf
      
    else:
      raise ValueError("KillerInteractions(): difficulty is 5, 7, or 9")
    self.message += " (difficulty " + str(self.difficulty) + ")"
    
  def check_tech(self,puzzle):
    
    for side in ["top","bottom","left","right"]:
      for reg_id in puzzle.get_side_head_regions(side):
        
        region_spires = puzzle.get_region_spire_ids(reg_id,side)
        if len(region_spires)>=3:
          
          for n in range(3,len(region_spires)+1):
            for spire_combo in itertools.combinations(region_spires,n):
              combo_list = [
                puzzle.spires[spire].get_all_combos()
                for spire in spire_combo
              ]
              n_total_combos = math.prod([
                len(combo_list[i])
                for i in range(n)
              ])
              if n_total_combos <= self.max_n_combos:
                all_valid_combos = [set() for _ in range(n)]
                for combocombo in itertools.product(*combo_list):
                  if is_mutually_disjoint(combocombo):
                    for k in range(n):
                      all_valid_combos[k].add(frozenset(combocombo[k]))
                      
                flag = False
                for k in range(n):
                  thespire = puzzle.spires[spire_combo[k]]
                  for L in thespire.killer_combos.keys():
                    keep_combos = [
                      item
                      for item in thespire.killer_combos[L]
                      if item in all_valid_combos[k]
                    ]
                    rm_combos = [
                      item
                      for item in thespire.killer_combos[L]
                      if item not in all_valid_combos[k]
                    ]
                    if rm_combos:
                      thespire.killer_combos[L] = keep_combos
                      self.post_rm_killer_combos(*spire_combo[k],rm_combos)
                      flag = True
                    
                if flag:
                  return True
        
    return False  



class CornerSums(Technique):
  def __init__(self):
    super().__init__(
      message="Sums in Corner Rectangles: One side sum is larger => one of spires must be taller",
      difficulty=5
    )  
    
  def check_tech(self,puzzle):
    
    for corner in [["left","top",(0,0)],["right","top",(0,8)],["left","bottom",(8,0)],["right","bottom",(8,8)]]:
      side1 = corner[0]
      side2 = corner[1]
      corner_cell = corner[2]
      reg_id = puzzle.region_grid[corner_cell]
      if len(puzzle.get_region_coords(reg_id))==9:
        continue
      i = corner_cell[0]
      j = corner_cell[1]
      stepi = 1 if i==0 else -1
      stepj = 1 if j==0 else -1
      max_width = puzzle.get_min(side1,i)
      max_height = puzzle.get_min(side2,j)
      for w in range(1,max_width+1):
        for h in range(1,max_height+1):
          steps_h = np.arange(i,i+stepi*h,stepi)
          steps_w = np.arange(j,j+stepj*w,stepj)
          rectangle = set([
            (m,n)
            for m in steps_h
            for n in steps_w
          ])
          if any([puzzle.region_grid[cell] != reg_id for cell in rectangle]):
            continue
          
          sumclues1 = sum([puzzle.get_clue(side1,m) for m in steps_h])
          sumclues2 = sum([puzzle.get_clue(side2,n) for n in steps_w])
          
          if sumclues2 > sumclues1:
            possible_growth_regs = set()
            for n in steps_w:
              thecell = (i+stepi*h,n)
              if puzzle.region_grid[thecell] == reg_id:
                possible_growth_regs = set()
                break
              if not puzzle.is_disconnected_from_reg(thecell,reg_id):
                possible_growth_regs.add(puzzle.region_grid[thecell])
            if len(possible_growth_regs)==1:
              self.post_combine_regions(reg_id,list(possible_growth_regs)[0])
              puzzle.combine_regions([reg_id,list(possible_growth_regs)[0]])
              return True
            
          if sumclues1 > sumclues2:
            possible_growth_regs = set()
            for m in steps_h:
              thecell = (m,j+stepj*w)
              if puzzle.region_grid[thecell] == reg_id:
                possible_growth_regs = set()
                break
              if not puzzle.is_disconnected_from_reg(thecell,reg_id):
                possible_growth_regs.add(puzzle.region_grid[thecell])
            if len(possible_growth_regs)==1:
              self.post_combine_regions(reg_id,list(possible_growth_regs)[0])
              puzzle.combine_regions([reg_id,list(possible_growth_regs)[0]])
              return True
      
        
    return False  




















