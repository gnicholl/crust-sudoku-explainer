import random
from src.satsolver import add_givens_until_unique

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


def generate_puzzle(puzzle_size=9):
  print("Generating a " + str(puzzle_size) + "x" + str(puzzle_size) + " puzzle....",flush=True)
  digits, regions = generate_solved_chaos_grid(size=puzzle_size)
  top, bottom, left, right = extract_crust_clues(digits,regions)
  print("Looking for givens that make the digits unique...",flush=True)
  # checked with the SAT solver only: whether the digits are unique doesn't depend on
  # the techniques, and they take many times longer where they get stuck
  given_digits = add_givens_until_unique(digits, top, bottom, left, right)
  given_str = "".join(str(cell) for row in given_digits for cell in row)
  print("Unique solution found. Returning generated puzzle.",flush=True)
  return_string = 'author = "' + AUTHOR + '"\n'
  return_string += "top = " + str(top).replace(" ","") + "\n"
  return_string += "bottom = " + str(bottom).replace(" ","") + "\n"
  return_string += "left = " + str(left).replace(" ","") + "\n"
  return_string += "right = " + str(right).replace(" ","") + "\n"
  return_string += "givens = " + '"' + given_str + '"'
  
  return return_string
