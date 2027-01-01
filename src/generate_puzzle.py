import random
from src.crustpuzzle.crustpuzzle import CrustPuzzle, PuzzleContradiction
from src.satsolver import add_borders_until_unique, add_givens_until_unique, check_uniqueness
from src.solver import build_techniques, difficulty_rating, is_solved, solve

def get_neighbors(r, c, size):
    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nr, nc = r + dr, c + dc
        if 0 <= nr < size and 0 <= nc < size:
            yield nr, nc

def is_connected(cells, neighbors):
    """cells: bitmask of cells, neighbors: bitmask of the neighbours of each cell."""
    reached = new = cells & -cells
    while new:
        grown = 0
        while new:
            bit = new & -new
            new ^= bit
            grown |= neighbors[bit.bit_length() - 1]
        new = grown & cells & ~reached
        reached |= new
    return reached == cells

def generate_random_regions(size=9, swaps=None):
    if swaps is None:
        swaps = size * size * 15

    # Seed with compact blocks when possible (much higher solvability rate than strips)
    box_h = next((d for d in range(int(size**0.5), 0, -1) if size % d == 0), 1)
    box_w = size // box_h
    if box_h > 1:
        region_of = [(r // box_h) * box_h + (c // box_w) for r in range(size) for c in range(size)]
    else:
        region_of = [r for r in range(size) for _ in range(size)]

    # cells are numbered row by row, a set of cells is a bitmask (thousands of swaps
    # are tried for every grid)
    n_cells = size * size
    neighbor_lists = [
        [nr * size + nc for nr, nc in get_neighbors(cell // size, cell % size, size)]
        for cell in range(n_cells)
    ]
    neighbors = [sum(1 << nbr for nbr in nbrs) for nbrs in neighbor_lists]
    regions = [0] * size
    for cell, reg in enumerate(region_of):
        regions[reg] |= 1 << cell

    successful_swaps = 0
    attempts = 0
    while successful_swaps < swaps and attempts < swaps * 10:
        attempts += 1
        # cell1 goes from region a to region b, in exchange for a cell3 of region b
        cell1 = random.randrange(n_cells)
        cell2 = random.choice(neighbor_lists[cell1])
        reg_a, reg_b = region_of[cell1], region_of[cell2]
        if reg_a == reg_b:
            continue

        rest_a = regions[reg_a] & ~(1 << cell1)
        candidates_b = [
            cell for cell in range(n_cells)
            if regions[reg_b] >> cell & 1 and cell != cell2 and neighbors[cell] & rest_a
        ]
        if not candidates_b:
            continue

        cell3 = random.choice(candidates_b)
        new_reg_a = rest_a | 1 << cell3
        new_reg_b = regions[reg_b] & ~(1 << cell3) | 1 << cell1

        if is_connected(new_reg_a, neighbors) and is_connected(new_reg_b, neighbors):
            regions[reg_a], regions[reg_b] = new_reg_a, new_reg_b
            region_of[cell1], region_of[cell3] = reg_b, reg_a
            successful_swaps += 1

    return [region_of[r * size:(r + 1) * size] for r in range(size)]

def fill_digits_fast(region_grid, max_steps=1500):
    """Bitmask MRV solver with a step limit to immediately abandon unsolvable layouts."""
    size = len(region_grid)
    full_mask = (1 << size) - 1
    board = [[0] * size for _ in range(size)]
    row_mask = [0] * size
    col_mask = [0] * size
    reg_mask = [0] * size

    empty_cells = [(r, c) for r in range(size) for c in range(size)]
    steps = 0

    def backtrack():
        nonlocal steps
        if not empty_cells:
            return True
        steps += 1
        if steps > max_steps:
            return False

        best_idx = -1
        best_avail = 0
        min_count = size + 1

        for i, (r, c) in enumerate(empty_cells):
            reg = region_grid[r][c]
            avail = full_mask & ~(row_mask[r] | col_mask[c] | reg_mask[reg])
            if avail == 0:
                return False
            count = avail.bit_count()
            if count < min_count:
                min_count = count
                best_avail = avail
                best_idx = i
                if count == 1:
                    break

        r, c = empty_cells.pop(best_idx)
        reg = region_grid[r][c]

        # Extract candidate bits and shuffle them
        candidates = []
        m = best_avail
        while m:
            lsb = m & -m
            candidates.append(lsb)
            m ^= lsb
        random.shuffle(candidates)

        for bit in candidates:
            board[r][c] = bit.bit_length()
            row_mask[r] |= bit
            col_mask[c] |= bit
            reg_mask[reg] |= bit

            if backtrack():
                return True

            row_mask[r] ^= bit
            col_mask[c] ^= bit
            reg_mask[reg] ^= bit

        board[r][c] = 0
        empty_cells.insert(best_idx, (r, c))
        return False

    return board if backtrack() else None

def generate_solved_chaos_grid(size=9):
    while True:
        regions = generate_random_regions(size=size)
        digits = fill_digits_fast(regions, max_steps=1500)
        if digits is not None:
            return digits, regions

def extract_crust_clues(digit_grid,region_grid):
    """
    Computes all 4N crust (border sum) clues for an NxN Chaos Crust Sudoku.

    Returns:
        tuple[list[int], list[int], list[int], list[int]]:
            (top, bottom, left, right) lists of length N.
            - top: left-to-right (col 0 to N-1)
            - bottom: left-to-right (col 0 to N-1)
            - left: top-to-bottom (row 0 to N-1)
            - right: top-to-bottom (row 0 to N-1)
    """
    size = len(region_grid)
    top = []
    bottom = []
    left = []
    right = []

    for i in range(size):
        # 1. Top edge (column i, walking down from row 0)
        start_reg = region_grid[0][i]
        total = 0
        for r in range(size):
            if region_grid[r][i] == start_reg:
                total += digit_grid[r][i]
            else:
                break
        top.append(total)

        # 2. Bottom edge (column i, walking up from row size - 1)
        start_reg = region_grid[size - 1][i]
        total = 0
        for r in range(size - 1, -1, -1):
            if region_grid[r][i] == start_reg:
                total += digit_grid[r][i]
            else:
                break
        bottom.append(total)

        # 3. Left edge (row i, walking right from col 0)
        start_reg = region_grid[i][0]
        total = 0
        for c in range(size):
            if region_grid[i][c] == start_reg:
                total += digit_grid[i][c]
            else:
                break
        left.append(total)

        # 4. Right edge (row i, walking left from col size - 1)
        start_reg = region_grid[i][size - 1]
        total = 0
        for c in range(size - 1, -1, -1):
            if region_grid[i][c] == start_reg:
                total += digit_grid[i][c]
            else:
                break
        right.append(total)

    return top, bottom, left, right


# shown as the author of the generated puzzles, e.g. in the list of recent puzzles
AUTHOR = "Gnicholl's random puzzle generator"


# TARGET DIFFICULTY (issue #173) ################################################
#
# The difficulty of a puzzle is the solver's rating: the hardest technique it needs.
# The solver is run with the techniques up to the target only:
#   - it gets stuck: the puzzle is too hard, so a digit (or a border) is given where
#     it is stuck
#   - it solves the puzzle with easier techniques: the puzzle is too easy, so clues and
#     givens are removed, as long as it doesn't get stuck
# A puzzle counts as solved when all regions are found too. Otherwise the solver goes on
# with harder and harder techniques to find borders that aren't unique, which changes the
# rating. So with a target difficulty the regions are always unique, too.

# the ratings of the techniques (see build_techniques) without 1: the techniques of
# difficulty 1 don't find all regions of most grids, even if every border is given
DIFFICULTIES = (3, 5, 7, 9)

# solved grids that are tried for a target difficulty before the closest puzzle is taken
MAX_GRIDS = 10


class PuzzleDraft:
  # a puzzle that is being made: its solution, and what is given of it
  def __init__(self, digits, regions):
    self.size = len(digits)
    self.digits = digits
    self.regions = regions
    # (side, i) -> clue
    self.clues = {
      (side, i): clue
      for side, clues in zip(("top", "bottom", "left", "right"), extract_crust_clues(digits, regions))
      for i, clue in enumerate(clues)
    }
    self.givens = set()  # cells
    self.borders = set() # pairs of neighbouring cells

  def side(self, side):
    # the clues of a side, 0 = no clue
    return [self.clues.get((side, i), 0) for i in range(self.size)]

  def given_digits(self):
    return [
      [self.digits[r][c] if (r, c) in self.givens else 0 for c in range(self.size)]
      for r in range(self.size)
    ]

  def given_string(self):
    return "".join(str(digit) for row in self.given_digits() for digit in row)

  def puzzle(self):
    return CrustPuzzle(
      top=self.side("top"), bottom=self.side("bottom"), left=self.side("left"), right=self.side("right"),
      givens=self.given_string(), puzzle_size=self.size, given_borders=sorted(self.borders),
    )

  def is_unique(self):
    # whether the digits and the regions are unique (SAT solver)
    clues = [[clue or None for clue in self.side(side)] for side in ("top", "bottom", "left", "right")]
    result = check_uniqueness(self.given_digits(), *clues, disjoint_cells=sorted(self.borders))
    return result["digits_unique"] and result["borders_unique"]

  def text(self):
    lines = ['author = "' + AUTHOR + '"']
    for side in ("top", "bottom", "left", "right"):
      lines.append(side + " = " + str(self.side(side)).replace(" ", ""))
    lines.append('givens = "' + self.given_string() + '"')
    if self.borders:
      lines.append("given_borders = " + str([list(pair) for pair in sorted(self.borders)]).replace(" ", ""))
    return "\n".join(lines)


def is_finished(puzzle):
  return is_solved(puzzle) and puzzle.all_regions_complete()


def rate(draft, target):
  # runs the solver with the techniques up to the target
  # returns (the puzzle where it stops, the techniques it used)
  puzzle = draft.puzzle()
  techniques = [tech for tech in build_techniques(draft.size) if tech.difficulty <= target]
  solve(puzzle, techniques, verbose=False, brute_force=False)
  return puzzle, techniques


def make_solvable(draft, target):
  # Gives digits, and borders once all digits are known, where the solver is stuck, until
  # the techniques up to the target solve the puzzle. Returns the rating.
  puzzle, techniques = rate(draft, target)
  while not is_finished(puzzle):
    while not is_finished(puzzle):
      give_where_stuck(draft, puzzle)
      # (goes on from here, instead of solving everything again)
      solve(puzzle, techniques, verbose=False, brute_force=False)
    # with the new givens from the start the solver can take another way
    puzzle, techniques = rate(draft, target)
  return difficulty_rating(techniques)


def give_where_stuck(draft, puzzle):
  # gives a digit (or a border) that the solver doesn't know, also in the puzzle it works on
  n = draft.size
  unsolved = [(r, c) for r in range(n) for c in range(n) if not puzzle.is_solved(r, c)]
  if unsolved:
    r, c = random.choice(unsolved)
    draft.givens.add((r, c))
    puzzle.solve_digit(r, c, draft.digits[r][c])
    return
  unknown = [
    ((r, c), (nr, nc))
    for r in range(n) for c in range(n) for nr, nc in ((r + 1, c), (r, c + 1))
    if nr < n and nc < n and puzzle.possible_connection(r, c, nr, nc)
    and draft.regions[r][c] != draft.regions[nr][nc]
  ]
  if not unknown:
    raise PuzzleContradiction("all borders are known, but not all regions")
  cell1, cell2 = random.choice(unknown)
  draft.borders.add((cell1, cell2))
  puzzle.disconnect_regions(puzzle.region_grid[cell1], puzzle.region_grid[cell2])


def make_harder(draft, target, rating):
  # Removes clues and givens in random order, until the puzzle needs a technique of the
  # target difficulty. What the solver can't do without stays. Returns the rating.
  parts = [("clues", key) for key in draft.clues]
  parts += [("givens", cell) for cell in sorted(draft.givens)]
  parts += [("borders", pair) for pair in sorted(draft.borders)]
  random.shuffle(parts)
  # several at once at first: most puzzles can do without a few of their clues
  n_parts = 4
  while parts and rating < target:
    group = parts[:n_parts]
    before = draft.clues.copy(), draft.givens.copy(), draft.borders.copy()
    for kind, key in group:
      if kind == "clues":
        del draft.clues[key]
      else:
        getattr(draft, kind).remove(key)
    new_rating = rating_if_solvable(draft, target)
    if new_rating is not None:
      rating = new_rating
      parts = parts[n_parts:]
      continue
    draft.clues, draft.givens, draft.borders = before
    if n_parts == 1:
      parts = parts[1:]
    else:
      n_parts //= 2
  return rating


def rating_if_solvable(draft, target):
  # the rating, or None if the techniques up to the target don't solve the puzzle
  if target == DIFFICULTIES[-1]:
    # the hardest techniques try a lot of assumptions, which takes long, above all if the
    # puzzle isn't unique: they only run if the others get stuck on a unique puzzle
    puzzle, techniques = rate(draft, DIFFICULTIES[-2])
    if is_finished(puzzle):
      return difficulty_rating(techniques)
    if not draft.is_unique():
      return None
  puzzle, techniques = rate(draft, target)
  return difficulty_rating(techniques) if is_finished(puzzle) else None


def draft_with_difficulty(puzzle_size, target):
  # a puzzle with the target difficulty, or the closest one of MAX_GRIDS grids
  # returns (draft, rating)
  best = None
  for k in range(MAX_GRIDS):
    print("Grid " + str(k+1) + ": looking for clues for difficulty " + str(target) + "...", flush=True)
    draft = PuzzleDraft(*generate_solved_chaos_grid(size=puzzle_size))
    try:
      # (the solver gets this far without the hardest techniques, which are slow)
      rating = make_solvable(draft, min(target, DIFFICULTIES[-2]))
      rating = make_harder(draft, target, rating)
    except PuzzleContradiction as e:
      # (would be a mistake of a technique: the puzzle has a solution)
      print("The solver found a contradiction, trying another grid: " + str(e), flush=True)
      continue
    print("Difficulty " + str(rating) + " reached.", flush=True)
    if best is None or rating > best[1]:
      best = (draft, rating)
    if rating == target:
      break
  return best


def generate_puzzle(puzzle_size=9, unique_regions=False, difficulty=None):
  # unique_regions: give borders where needed, so that the regions are unique too
  #   (the digits always are)
  # difficulty: the rating the puzzle should have (one of DIFFICULTIES), None = any
  #   (with a difficulty the regions are always unique, see above)
  if difficulty is not None and difficulty not in DIFFICULTIES:
    raise ValueError("the difficulty must be one of " + str(DIFFICULTIES) + ", not " + str(difficulty))
  print("Generating a " + str(puzzle_size) + "x" + str(puzzle_size) + " puzzle....",flush=True)

  if difficulty is not None:
    found = draft_with_difficulty(puzzle_size, difficulty)
    if found is None:
      raise ValueError("no puzzle found, please try again")
    draft, rating = found
    comment = "# difficulty " + str(rating)
    if rating != difficulty:
      comment += " (no puzzle with difficulty " + str(difficulty) + " found)"
    print("Returning generated puzzle: " + comment[2:] + ".",flush=True)
    return comment + "\n" + draft.text()

  draft = PuzzleDraft(*generate_solved_chaos_grid(size=puzzle_size))
  clues = [draft.side(side) for side in ("top", "bottom", "left", "right")]
  print("Looking for givens that make the digits unique...",flush=True)
  # checked with the SAT solver only: whether the digits are unique doesn't depend on
  # the techniques, and they take many times longer where they get stuck
  given_digits = add_givens_until_unique(draft.digits, *clues)
  draft.givens = {(r, c) for r, row in enumerate(given_digits) for c, digit in enumerate(row) if digit}
  if unique_regions:
    print("Looking for borders that make the regions unique...",flush=True)
    draft.borders = set(add_borders_until_unique(draft.digits, draft.regions, *clues))
  print("Unique solution found. Returning generated puzzle.",flush=True)
  return draft.text()
