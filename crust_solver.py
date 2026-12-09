
# change to the directory where you saved the files
import os
os.chdir('C:\\Users\\Admin\\Dropbox\\crust_solver')

# built-in packages that are used
import itertools
import builtins
from collections import deque

# numpy and matplotlib need to be installed (e.g. 'pip install numpy' in a Windows powershell)
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

# these import the solver functions
# (you don't install these, they are .py files in the src/ folder)
from src.crustpuzzle.crustpuzzle import CrustPuzzle
import src.techniques.classic as classic
import src.techniques.spires as spires
import src.techniques.regionbuilding.basic as basic
import src.techniques.regionbuilding.finalregions as fregs
import src.techniques.regionbuilding.paths as paths
import src.techniques.misc as misc

# this reads in the puzzle's information from txt file
#   (see txt files in examples folder for how to format)
filename = "examples\\cyboogie_classic_crust_04.txt"
with open(filename, "r") as file:
    exec(file.read())

# creates the initial unsolved puzzle
puzzle = CrustPuzzle(
  top=top,
  bottom=bottom,
  left=left,
  right=right
)

# list of techniques
# order of list => order in which techniques are checked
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
  paths.AllPathsLead(), # 3
  basic.OnePossibleGrowthPath(), # 3
  paths.PathChecking(3), # 3
  paths.HeightChecking(3), # 3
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
  paths.PathChecking(5), # 5
  paths.HeightChecking(5), # 5
  misc.GeometricForcing(5), #5
  classic.Jellyfish(), # 7
  fregs.Seeding2(), # 7
  spires.KillerCombosInSpire(7), # 7
  spires.KillerCombosInBetweenSpires(7), # 7
  spires.KillerLockedDigits(7), # 7
  spires.KillerComboCombos(7), # 7
  spires.KillerComboCombos2(7), # 7
  spires.KillerForcing(7), # 7
  spires.KillerInteractions(7), # 7
  paths.PathChecking(7), # 7
  misc.GeometricForcing(7), #7
  spires.KillerCombosInSpire(9), # 9
  spires.KillerCombosInBetweenSpires(9), # 9
  spires.KillerLockedDigits(9), # 9
  spires.KillerComboCombos(9), # 9
  spires.KillerComboCombos2(9), # 9
  spires.KillerForcing(9), # 9
  spires.KillerInteractions(9), # 9
  misc.TryCombiningRegions(), #9
  misc.TryDisconnectingRegions(), #9
  misc.Bifurcation(), #9
  paths.PathChecking(9), # 9
  misc.GeometricForcing(9), #9
]

# this command plots the current state of the puzzle with matplotlib
puzzle.draw()

# the main loop: tries techniques in order until it finds 
progress = True
while progress:
  progress = False
  for tech in list_of_techniques:
    #print("trying " + type(tech).__name__ + "....",flush=True)
    if tech.apply(puzzle):
      tech.msg() # comment this out if you don't want text output of the steps being taken
      progress = True
      break

# gives a breakdown of each technique used, how many times used, and their difficulty levels
for tech in list_of_techniques:
  if tech.n_uses>0:
    print(type(tech).__name__ + ": "+str(tech.n_uses)+" times (difficulty = "+str(tech.difficulty)+")",flush=True)

# here is a function which allows you to run the solver one step at a time
# and display the current grid
def do_a_run():
  for tech in list_of_techniques:
    if tech.apply(puzzle):
      tech.msg()
      progress = True
      break
  puzzle.draw()




