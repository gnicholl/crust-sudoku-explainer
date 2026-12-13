# Helpers shared by several technique modules.
from collections import deque

from src.crustpuzzle.crustpuzzle import one_step_from


def get_cells_n_steps_away(puzzle,reg_id,n,blockcells=()):
  # cells exactly n steps away from region reg_id, walking through cells
  # that could still join the region (and not through blockcells)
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


def get_cells_within_n_steps(puzzle,reg_id,n,blockcells=(),limit=None):
  # cells 1 to n steps away from region reg_id: the same cells as the union of
  # get_cells_n_steps_away(puzzle,reg_id,k,blockcells) for k = 1..n,
  # but with one search instead of n.
  # With limit, stops as soon as that many cells are found (for callers that
  # only need to know whether there are at least limit cells).
  Q = deque()
  visited = set()
  for cell in puzzle.get_region_coords(reg_id):
    Q.append((cell,0))
    visited.add(cell)

  disconnected = {}
  res = set()
  while Q:
    (r,c),dist = Q.popleft()
    if dist==n:
      continue
    all_neighbours = puzzle.get_avail_neighs(r,c)
    all_neighbours = all_neighbours.union(puzzle.get_connected_neighs(r,c))
    for nb in all_neighbours:
      if nb not in visited and nb not in blockcells:
        if nb not in disconnected:
          disconnected[nb] = puzzle.is_disconnected_from_reg(nb,reg_id)
        if not disconnected[nb]:
          visited.add(nb)
          res.add(nb)
          if limit is not None and len(res)>=limit:
            return res
          Q.append((nb,dist+1))
  return res


def get_disconnected_groups(coords):
  # splits a set of cells into orthogonally connected groups
  visited = set()
  subgroups = []
  remaining_cells = set(coords)
  while remaining_cells:
    start_cell = remaining_cells.pop()
    if start_cell in visited:
      continue

    current_subgroup = set()
    Q = deque([start_cell])
    while Q:
      cur_cell = Q.popleft()
      current_subgroup.add(cur_cell)
      for next_cell in one_step_from(*cur_cell):
        if next_cell not in visited:
          if next_cell in remaining_cells:
            visited.add(next_cell)
            Q.append(next_cell)
    subgroups.append(current_subgroup)

  return subgroups


def spire_lengths_in_region(puzzle,hyp_reg):
  # (side,i) -> height of every spire whose first cell is in the complete
  # region hyp_reg (real or hypothetical): the spire runs until the line leaves the region
  lengths = {}
  for side,i in puzzle.spires.keys():
    side_coords = puzzle.get_side_coords(side,i)
    if side_coords[0] in hyp_reg:
      L = 0
      while L < 9 and side_coords[L] in hyp_reg:
        L += 1
      lengths[(side,i)] = L
  return lengths
