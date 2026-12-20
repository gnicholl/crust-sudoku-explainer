---
icon: lucide/rocket
---

# Introduction

You can run the solver directly in your browser: [open the solver](../index.html).

Currently, this is not yet a proper python package.
To use the solver, download `crust_solver.py` and
everything in the `src` folder into the same place on your computer.
You can also download the `examples` folder for example puzzles.

`crust_solver.py` is the main python script which will walk you through
how to load a puzzle from a txt file and then run the solver.
You need Python 3.10 or newer. The only packages you should need to have installed are
`numpy` and `matplotlib`. There is a while loop which will
keep attempting techniques until the puzzle is solved.
Or, you can use the `do_a_run()` function to solve one step at a time
and plot the progress on each step.

This is a very rough and messy work in progress by someone who is not a professional
coder. Advice and feedback is very much appreciated. You can find me as cyboogie
on the SudokuCoach discord.


## Puzzle format

A puzzle is a few lines of text, the same in the browser and in the txt files
of the `examples` folder:

```
title="Inside Crust"
author="Raumplaner"
id="HVVH"
top=[28,5,1,2,9,24,4,16,18]
bottom=[17,8,3,15,6,1,5,2,4]
left=[23,8,4,3,7,5,18,2,20]
right=[10,16,15,2,8,9,3,23,25]
given_borders=[
   [(1,4), (1,5)],
   [(1,3), (2,3)],
   # ... (6 more edges in the full puzzle)
]
```

- `top`, `bottom`, `left`, `right`: the clues outside the grid, from left to right
  (top/bottom) or from top to bottom (left/right), 0 = no clue. The number of clues
  per side is the size of the puzzle (4 to 9).
- `givens` (optional): the given digits, one per cell, row by row, 0 = empty,
  e.g. `givens="000900000..."` with 81 digits for a 9×9 puzzle.
- `given_borders` (optional): region edges that are given in the puzzle. Each
  entry is a pair of neighbouring cells with a region edge between them, written as
  (row, column) and counted from 0 at the top left. `[(1,4), (1,5)]` is the edge
  between the 5th and 6th cell of the 2nd row, `[(1,3), (2,3)]` the edge below the
  4th cell of the 2nd row.
  `given_borders=1` is short for the boxes of a classic sudoku (3×3 in a 9×9 puzzle,
  2×2 in 4×4, 2×3 in 6×6, 2×4 in 8×8). The solver then starts with these boxes as
  its finished regions and skips all region building.
- `two_cell` (optional): constraints between two neighbouring cells, each written
  as `[op, cell1, cell2]` with the cells as (row, column) like in `given_borders`:
    - `'>'`: the digit in cell1 is greater than the digit in cell2
    - `'<'`: the digit in cell1 is less than the digit in cell2
    - `'o'`: a white Kropki dot, the digits differ by 1

  E.g. `two_cell=[['>',(1,1),(0,1)], ['o',(4,4),(4,5)]]`: the 2nd cell of the 2nd row
  is greater than the cell above it, the 5th and 6th cell of the 5th row differ by 1.
- `title`, `author`, `id` (optional): only shown, they have no influence on solving.
  `id` is the puzzle's code on SudokuCoach.

Everything after a `#` is ignored, e.g. to comment out a line.


## What does this solver do?

This solver attempts to solve chaos crust variant sudokus (see Bread Crusts 1 by
Pruz on SudokuCoach for the very first version of this puzzle and its rules).
There is already a solver created by SudokuCoach user Vica which is very
fast and works in your web browser. The purpose of my solver
is not to be "better" at solving but rather to better mimic human logic,
similar to classic sudoku solvers like sudoku explainer (SE) or SudokuCoach's solver.
As such, I hope this solver can also act as a "standardized" method
of rating crust sudoku difficulty.

## A note on rating difficulty

I have assigned difficulty ratings to each technique. Unlike SE scores,
I only have discrete difficulty levels (1,3,5,7,9) that match the values you are
allowed to assign on SudokuCoach. This is roughly how I've assigned them:

* 1 = very simple / easy-to-spot logic
* 3 = the logic is typically straightforward, though a bit trickier to spot
* 5 = sneakier logic, more complicated region building and killer combos
* 7 = much more difficult region building and killer combos
* 9 = trial and error, or region building/killer combo methods so difficult they would essentially require trial and error in practice

Feedback and opinions very much appreciated here. Perceived difficulty will vary a lot from person
to person. What I've found is that the solver tends to assign lower scores than setters
have historically chosen for their puzzles. I think this is because their ratings incorporate
the overall tediousness or length of the puzzle. E.g. my solver might assign
a score of 3 to a puzzle that the author has called a 7 because the puzzle
involves a huge number of killer combination checking, even though each killer combo
individually might be "straightforward".


## Techniques

The techniques currently implemented in this solver broadly can be categorized as follows:

* classic
* spires and killer combinations
* region building (basic)
* region building (path checking)
* miscellaneous (mostly trial and error-type methods)

Each of these is described in more detail on each page in the side navigation.
The current set of techniques
is able to solve all of Raumplaner's and Vica's chaos crust puzzles on SudokuCoach
(only two of these, Raumplaner 22 and Vica 26, requiring trial and error methods to crack).
However, I am certainly still missing a LOT of techniques both classic and crust-specific.
Immense gratitude for anyone willing to compare their personal solve to that of
my solver and offer feedback on simpler solutions / missing techniques.

## Contributors

Thanks to everyone who has helped improve this solver:

* [MoxxiManagarm](https://github.com/MoxxiManagarm): browser version of the solver, website structure, code cleanup
