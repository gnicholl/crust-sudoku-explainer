---
icon: lucide/rocket
---

# Introduction

Crust Sudoku Explainer (CSE) is python software for solving Chaos Crust variant sudoku puzzles.
Much like its namesake Sudoku Explainer, it solves puzzles in a "simulated human"
way. That is, on each iteration it starts from the simplest techniques and works its
way up systematically until it finds a deduction. It also rates the difficulty of a puzzle based on the difficulty
of the hardest technique it needed to use in its solve. Finally, it allows you to generate
random crust puzzles that are guaranteed to have a unique solution
(see [Random puzzles](#random-puzzles)).

The easiest way to use the solver is [in your browser!](../index.html).

If you want to experiment with the solver in python, download `crust_solver.py` and
everything in the `src` folder into the same place on your computer.
You can also download the `examples` folder for example puzzles.
`crust_solver.py` is the main python script which will walk you through
how to load a puzzle from a txt file and then run the solver.
You need Python 3.10 or newer. Required packages are
`numpy`, `matplotlib`, and `python-sat`.

This is a work in progress. Advice and feedback very much appreciated!


## Puzzle format

A puzzle is defined with lines of text following a specific format.
Below is an example, and many more examples are available in the browser app
or in the `examples` folder.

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

The only required parameters are:

- `top`, `bottom`, `left`, `right`: the crust clues outside the grid.
    - The size of the puzzle (4x4 to 9x9 grid) is defined by the number of clues per side.
      e.g. `top=[4,5,6,7]` implies a 4x4 puzzle.
    - Missing clues are specified with `0`s; e.g. `top=[4,5,0,7]`.
    - For the top and bottom sides, clues are specified from left to right.
    - For the left and right sides clues are specified from top to bottom.

Additional puzzle features which can be specified:

- `top`, `bottom`, `left`, `right`: the clues outside the grid, from left to right
  (top/bottom) or from top to bottom (left/right), 0 = no clue. The number of clues
  per side is the size of the puzzle (4 to 9).
- `givens` (optional): the given digits, one per cell, row by row, 0 = empty,
  e.g. `givens="000900000..."` with 81 digits for a 9×9 puzzle. Or a list with only
  the given cells, each written as `[cell, digit]` with the cell as (row, column) like
  in `given_borders`: `givens=[[(0,3),9], [(4,4),1]]` is a 9 in the 4th cell of the
  1st row and a 1 in the middle of the grid.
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
    - `'o'`: a white Kropki dot, the digits differ by 1. With a digit they differ by that much,
      e.g. `'o3'` for a difference of 3
    - `'*'`: a black kropki dot, the digits have a ratio of 2. With a digit it's that ratio,
      e.g. `'*3'` for a ratio of 3 (1 and 3, 2 and 6, 3 and 9)
    - roman numeral between `'III'` and `'XVII'`: cells sum up to the given value

  E.g. `two_cell=[['>',(1,1),(0,1)], ['o',(4,4),(4,5)]]`: the 2nd cell of the 2nd row
  is greater than the cell above it, the 5th and 6th cell of the 5th row differ by 1.
- `title`, `author`, `id` (optional): only shown, they have no influence on solving.
  `id` is the puzzle's code on SudokuCoach.

Everything after a `#` is ignored, e.g. to comment out a line.


## Random puzzles

The tab "Random" [in the browser](../index.html) makes puzzles of the sizes 4×4 to 9×9.
The digits are always unique. There are two options:

- **Unique regions**: random borders are given (`given_borders`) until the regions are
  unique as well. Without it, some borders can stay open even though all digits are known.
- **Difficulty**: the rating the puzzle should have, i.e. the difficulty of the hardest
  technique the solver needs. The generator starts with all clues. Where the solver gets
  stuck without harder techniques, it gives a digit (or a border), and while the puzzle is
  too easy, it removes clues and givens. The regions are always unique then.
  Sometimes no puzzle with the difficulty is found, mostly in the small sizes. You then get the hardest
  one that was found. The first line of the puzzle tells its difficulty. For 9×9 with
  difficulty 7 or 9 this can take several minutes in the browser.

In python: `generate_puzzle(puzzle_size=9, unique_regions=True, difficulty=5)` in
`src/generate_puzzle.py` returns the text of the puzzle.


## A note on rating difficulty

I have assigned difficulty ratings to each technique. Unlike SE scores,
I only have discrete difficulty levels (1,3,5,7,9) that match the values you are
allowed to assign on SudokuCoach. This is roughly how I've assigned them:

* 1 = very simple / easy-to-spot logic
* 3 = the logic is typically straightforward, though a bit trickier to spot
* 5 = sneakier logic, more complicated region building and killer combos
* 7 = much more difficult region building and killer combos
* 9 = trial and error, or region building/killer combo methods so difficult they would essentially require trial and error in practice
* 11 = all other techniques exhausted, and used brute force to solve

Feedback and opinions very much appreciated here, as perceived difficulty will
vary a lot from person to person. Additionally, you may find a puzzle easier
than what the difficulty states because you used a logical deduction
unknown to the solver. In that case, letting us know can help us improve
the solver :)


## Techniques

The techniques currently implemented in this solver broadly can be categorized as follows:

* classic
* spires and killer combinations
* region building (basic)
* region building (growth paths)
* miscellaneous (mostly trial and error-type methods)
* brute force: uses constraint programming SAT (CP-SAT) solver written with the `python-sat` package as a fallback

Each of these is described in more detail on each page in the side navigation.

## Contributors

Thanks to everyone who has helped improve this solver:

* [MoxxiManagarm](https://github.com/MoxxiManagarm): browser version of the solver, website structure, additional techniques, improved speed performance
