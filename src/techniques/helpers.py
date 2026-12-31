# Helpers shared by several technique modules.
import itertools
import numpy as np
import functools
from collections import deque
from src.crustpuzzle.crustpuzzle import CELL_BIT, cells_to_mask


def disconnected_from_reg(puzzle,reg_id):
  # bitmask of the cells disconnected from region reg_id: the cells c for
  # which puzzle.is_disconnected_from_reg(c,reg_id) is true, looked up for
  # all cells at once.
  # Performance: the searches below ask this for every cell they reach, and
  # is_disconnected_from_reg() goes through all cells of the region each
  # time. The region and its connections don't change during a search.
  masks = puzzle.disconnected_masks()
  n = puzzle.puzzle_size
  mask = 0
  for i,j in puzzle.get_region_coords(reg_id):
    mask |= masks[n*i + j]
  return mask


def reach_neighbour_masks(puzzle):
  # bitmask of the neighbours each cell (by bit index) could still be
  # connected to, as in get_avail_neighs() + get_connected_neighs().
  # Kept with the puzzle's neighbour cache, which is cleared whenever a
  # connection changes.
  return _reach_tables(puzzle)[0]


def reach_shift_masks(puzzle):
  # (right, left, down, up, n): the cells whose neighbour to the right
  # (left, below, above) is in their reach_neighbour_masks, as bitmasks.
  # Performance: the neighbours of all cells of a mask together are then
  #   ((mask & right) << 1) | ((mask & left) >> 1)
  #   | ((mask & down) << n) | ((mask & up) >> n)
  # (see spread_mask), the same cells as the union of reach_neighbour_masks
  # of each cell, with a few operations on the whole mask instead of one
  # lookup per cell. Kept with the neighbour cache like those.
  return _reach_tables(puzzle)[1]


def _reach_tables(puzzle):
  # (reach_neighbour_masks, reach_shift_masks), built together.
  # Performance: the neighbour cache is cleared thousands of times while
  # solving, so they are read off cell_connections with numpy in one go
  # instead of from the neighbour sets of each cell. A neighbour is
  # available (connection 0) or connected (1) unless it is disconnected
  # (-1, the only other value).
  cache = puzzle._neigh_cache_for()
  tables = cache.get("reach_tables")
  if tables is None:
    n = puzzle.puzzle_size
    conn = puzzle.cell_connections
    I,J = np.indices((n,n))
    # open_to[direction][i][j]: the neighbour of (i,j) in that direction can be reached
    right = np.zeros((n,n),dtype=bool)
    left = np.zeros((n,n),dtype=bool)
    down = np.zeros((n,n),dtype=bool)
    up = np.zeros((n,n),dtype=bool)
    right[:,:-1] = conn[I[:,:-1],J[:,:-1],I[:,:-1],J[:,:-1]+1] != -1
    left[:,1:] = conn[I[:,1:],J[:,1:],I[:,1:],J[:,1:]-1] != -1
    down[:-1,:] = conn[I[:-1,:],J[:-1,:],I[:-1,:]+1,J[:-1,:]] != -1
    up[1:,:] = conn[I[1:,:],J[1:,:],I[1:,:]-1,J[1:,:]] != -1
    masks = []
    shift_masks = [0,0,0,0]
    for k,(r,l,d,u) in enumerate(zip(right.ravel().tolist(),left.ravel().tolist(),down.ravel().tolist(),up.ravel().tolist())):
      mask = 0
      bit = 1 << k
      if r:
        mask |= bit << 1
        shift_masks[0] |= bit
      if l:
        mask |= bit >> 1
        shift_masks[1] |= bit
      if d:
        mask |= bit << n
        shift_masks[2] |= bit
      if u:
        mask |= bit >> n
        shift_masks[3] |= bit
      masks.append(mask)
    tables = cache["reach_tables"] = (masks,tuple(shift_masks) + (n,))
  return tables


def spread_mask(mask,shifts):
  # the cells next to the cells of mask that they could still be connected
  # to (see reach_shift_masks)
  right,left,down,up,n = shifts
  return ((mask & right) << 1) | ((mask & left) >> 1) | ((mask & down) << n) | ((mask & up) >> n)

def reach_layer_masks(puzzle,reg_id,n):
  # The cells 1, 2, ..., n steps away from region reg_id, as bitmasks (one
  # per distance): the same cells as get_cells_n_steps_away(puzzle,reg_id,k)
  # for k = 1..n, with one search over bitmasks instead of n searches over
  # cells. (Bitmasks have no order: for callers that only look at which
  # cells there are, not at the order a set of them lists them in.)
  shifts = reach_shift_masks(puzzle)
  disconnected = disconnected_from_reg(puzzle,reg_id)
  layer = cells_to_mask(puzzle.get_region_coords(reg_id))
  excluded = layer | disconnected
  layers = []
  for _ in range(n):
    layer = spread_mask(layer,shifts) & ~excluded
    excluded |= layer
    layers.append(layer)
  return layers


def cells_within_n_steps_mask(puzzle,reg_id,n):
  # get_cells_within_n_steps() as a bitmask, also kept until the regions or
  # connections change
  cache = puzzle.__dict__.get("_reach_mask_cache")
  if cache is None or cache[0] != puzzle.n_region_changes:
    cache = puzzle._reach_mask_cache = (puzzle.n_region_changes,{})
  mask = cache[1].get((reg_id,n))
  if mask is None:
    mask = 0
    for layer in reach_layer_masks(puzzle,reg_id,n):
      mask |= layer
    cache[1][(reg_id,n)] = mask
  return mask


def digit_masks(puzzle):
  # (places, solved): for each digit d the unsolved cells where it is a
  # candidate and the cells solved as d, as bitmasks (index d, 0 is unused).
  # Read with numpy in one go and kept until a candidate or digit changes.
  cache = puzzle.__dict__.get("_digit_masks_cache")
  if cache is None or cache[0] != puzzle.n_candidate_changes:
    n = puzzle.puzzle_size
    solution = puzzle.solution.reshape(-1)
    is_place = (puzzle.candidates.reshape(n*n,n) == 1) & (solution <= 0)[:,None]
    is_solved = solution[:,None] == np.arange(1,n+1)
    masks = []
    for table in (is_place,is_solved):
      rows = np.packbits(table.T,axis=1,bitorder="little")
      masks.append([0] + [int.from_bytes(row.tobytes(),"little") for row in rows])
    cache = puzzle._digit_masks_cache = (puzzle.n_candidate_changes,masks)
  return cache[1]


def candidate_tables(puzzle):
  # What the candidates array says, as bitmasks (solved cells count with their
  # digit), read with numpy in one go and kept until a candidate changes:
  #   places[d]: the cells that can be d (index 0 is unused)
  #   digits[k]: the digits of cell k (bit d for digit d), k = n*i + j
  #   smallest[k], largest[k]: its smallest and largest digit (0 without any)
  cache = puzzle.__dict__.get("_candidate_tables_cache")
  if cache is None or cache[0] != puzzle.n_candidate_changes:
    n = puzzle.puzzle_size
    is_cand = puzzle.candidates.reshape(n*n,n) == 1
    rows = np.packbits(is_cand.T,axis=1,bitorder="little")
    places = [0] + [int.from_bytes(row.tobytes(),"little") for row in rows]
    digits = (is_cand @ (2 << np.arange(n))).tolist()
    smallest = [(mask & -mask).bit_length() - 1 if mask else 0 for mask in digits]
    largest = [mask.bit_length() - 1 if mask else 0 for mask in digits]
    cache = puzzle._candidate_tables_cache = (puzzle.n_candidate_changes,(places,digits,smallest,largest))
  return cache[1]


def get_cells_n_steps_away(puzzle,reg_id,n,blockcells=()):
  # cells exactly n steps away from region reg_id, walking through cells
  # that could still join the region (and not through blockcells)
  Q = deque()
  visited = {}

  for r,c in puzzle.get_region_coords(reg_id):
    Q.append((r,c,0))
    visited[(r,c)] = 0

  res = set()
  # the cells disconnected from the region
  disconnected = disconnected_from_reg(puzzle,reg_id)

  while Q:
    r,c,dist = Q.popleft()

    if dist==n:
      res.add((r,c))
      continue

    # (the same set as get_avail_neighs(r,c).union(get_connected_neighs(r,c)),
    # cached instead of built again for every cell)
    for nr,nc in puzzle.get_reach_neighs(r,c):
      if (nr,nc) not in visited:
        if (nr,nc) not in blockcells:
          nb = (nr,nc)
          if not disconnected & CELL_BIT[nb]:
            visited[(nr,nc)] = dist+1
            Q.append((nr,nc,dist+1))

  return res


def get_cells_within_n_steps(puzzle,reg_id,n,blockcells=(),limit=None):
  # cells 1 to n steps away from region reg_id: the same cells as the union of
  # get_cells_n_steps_away(puzzle,reg_id,k,blockcells) for k = 1..n,
  # but with one search instead of n.
  # With limit, stops as soon as that many cells are found (for callers that
  # only need to know whether there are at least limit cells).
  # Performance: the same search is asked for again and again (e.g. for each
  # digit in region_is_complete_for_digit), so the results are kept until the
  # regions or connections change (n_region_changes counts every change).
  cache = puzzle.__dict__.get("_reach_cache")
  if cache is None or cache[0] != puzzle.n_region_changes:
    cache = puzzle._reach_cache = (puzzle.n_region_changes,{})
  key = (reg_id,n,frozenset(blockcells),limit)
  res = cache[1].get(key)
  if res is None:
    res = cache[1][key] = _cells_within_n_steps(puzzle,reg_id,n,blockcells,limit)
  return set(res)


def _cells_within_n_steps(puzzle,reg_id,n,blockcells,limit):
  Q = deque()
  visited = set()
  for cell in puzzle.get_region_coords(reg_id):
    Q.append((cell,0))
    visited.add(cell)

  # the cells disconnected from the region
  disconnected = disconnected_from_reg(puzzle,reg_id)
  res = set()
  while Q:
    (r,c),dist = Q.popleft()
    if dist==n:
      continue
    # (the same set as get_avail_neighs(r,c).union(get_connected_neighs(r,c)))
    for nb in puzzle.get_reach_neighs(r,c):
      if nb not in visited and nb not in blockcells:
        if not disconnected & CELL_BIT[nb]:
          visited.add(nb)
          res.add(nb)
          if limit is not None and len(res)>=limit:
            return res
          Q.append((nb,dist+1))
  return res


def one_step_from(i,j,puzzle_size=9):
  res = []
  if (i-1>=0):
    res.append((i-1,j))
  if (i+1<puzzle_size):
    res.append((i+1,j))
  if (j-1>=0):
    res.append((i,j-1))
  if (j+1<puzzle_size):
    res.append((i,j+1))
  return res

def get_disconnected_groups(coords,puzzle_size=9):
  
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
      for next_cell in one_step_from(*cur_cell,puzzle_size):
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
      while L < puzzle.puzzle_size and side_coords[L] in hyp_reg:
        L += 1
      lengths[(side,i)] = L
  return lengths


# region sum cages ##############################################################
#
# In a complete region (real or hypothetical) every spire starting in it has a
# known height. Adding up the clues of some of these spires counts every cell of
# the region once per spire it is in, and the region's digits sum to 45, so
#   sum over the region of (times counted - 1) * digit = clues - 45.
# Cells counted once drop out. Such a weighted sum is a "region sum cage":
#   - all spires of one side: the cells outside them sum to 45 - clues
#     (the blind spots, see BlindSpotSums)
#   - spires from different sides: cells where a row spire crosses a column
#     spire count twice (see SpireOverlapSums)

# (puzzle size and clues, region cells, spire heights) -> region_sum_cages.
# The cages only depend on these (not on candidates), and the same complete
# region is looked at again and again (e.g. once per row/column in line_cages).
# Shared by all puzzles, so the key says which puzzle it is.
_region_sum_cages_cache = {}

def puzzle_clue_key(puzzle):
  # the puzzle's size and clues, e.g. as part of a cache key
  # (kept on the puzzle: the clues never change)
  key = puzzle.__dict__.get("_clue_key")
  if key is None:
    key = puzzle._clue_key = (puzzle.puzzle_size,) + tuple(
      tuple(int(puzzle.get_clue(side,i)) for i in range(puzzle.puzzle_size))
      for side in ("top","bottom","left","right")
    )
  return key

def region_sum_cages(puzzle,hyp_reg,lengths=None):
  # the cages of the complete region hyp_reg as (spires, weights, target),
  # weights maps each cell that doesn't drop out to its weight (never 0)
  # (cached: callers must not change the result)
  key = (
    puzzle_clue_key(puzzle),
    tuple(sorted(hyp_reg)),
    None if lengths is None else tuple(sorted(lengths.items())),
  )
  cages = _region_sum_cages_cache.get(key)
  if cages is None:
    if len(_region_sum_cages_cache) > 5000:
      _region_sum_cages_cache.clear()
    cages = _region_sum_cages_cache[key] = _region_sum_cages(puzzle,hyp_reg,lengths)
  return cages

def _region_sum_cages(puzzle,hyp_reg,lengths):
  if lengths is None:
    lengths = spire_lengths_in_region(puzzle,set(hyp_reg))
  spire_ids = sorted(lengths.keys())
  subsets = []
  for side in ["top","bottom","left","right"]:
    side_spires = tuple(spire for spire in spire_ids if spire[0] == side)
    if side_spires:
      subsets.append(side_spires)
  for n in range(2,len(spire_ids)+1):
    for subset in itertools.combinations(spire_ids,n):
      if len({side for side,i in subset}) >= 2:
        subsets.append(subset)
  
  cages = []
  for subset in subsets:
    weights = {cell: -1 for cell in hyp_reg}
    for side,i in subset:
      for cell in puzzle.get_side_coords(side,i)[:lengths[(side,i)]]:
        weights[cell] += 1
    weights = {cell: w for cell,w in weights.items() if w != 0}
    if not weights:
      continue
    if len({side for side,i in subset}) >= 2 and not any(w > 0 for w in weights.values()):
      # spires of different sides that don't cross: weaker than the blind spots
      continue
    target = sum(puzzle.get_clue(side,i) for side,i in subset) - puzzle.house_sum
    cages.append((subset,weights,target))
  return cages


def region_min_sum_cages(puzzle,reg_id):
  # The region sum cages of spires from different sides of a region that isn't
  # complete yet, as (spires, weights, minimum, reach).
  # The rule of 45 still holds for the region's final cells, but cells that are
  # in none of the spires are not known yet. They count -1 and sum to at least
  # 0, so the crossing cells (weight = times counted - 1) sum to at least
  # clues - 45: exactly that, if the region gets no cells outside the spires.
  # A cage is only used if every cell that can be in two of the spires
  # (within their maximum heights) is in all spires it can be in (within their
  # minimum heights): then the crossing cells and their weights are known.
  # reach: the cells the spires can reach, the only cells the region can have
  # if the cells in none of the spires must sum to 0.
  spire_ids = []
  for side in ["top","bottom","left","right"]:
    spire_ids += puzzle.get_region_spire_ids(reg_id,side)
  cages = []
  for n in range(2,len(spire_ids)+1):
    for subset in itertools.combinations(spire_ids,n):
      if len({side for side,i in subset}) < 2:
        continue
      certain = {}
      possible = {}
      for side,i in subset:
        min_len,max_len = puzzle.get_minmax(side,i)
        for k,cell in enumerate(puzzle.get_side_coords(side,i)[:max_len]):
          possible[cell] = possible.get(cell,0) + 1
          if k < min_len:
            certain[cell] = certain.get(cell,0) + 1
      if any(count >= 2 and certain.get(cell,0) != count for cell,count in possible.items()):
        continue
      weights = {cell: count-1 for cell,count in possible.items() if count >= 2}
      if not weights:
        continue
      target = sum(puzzle.get_clue(side,i) for side,i in subset) - puzzle.house_sum
      cages.append((subset,weights,target,set(possible)))
  return cages


def min_sum_assignments(cells,weights,cands,min_sum):
  # every way to give the cells (all in one region or one line) distinct digits
  # from their candidates with sum(weight*digit) >= min_sum, as tuples in the
  # order of cells
  results = []
  chosen = []
  def search(k,used,total):
    if k == len(cells):
      if total >= min_sum:
        results.append(tuple(chosen))
      return
    for d in cands[cells[k]]:
      if d in used:
        continue
      chosen.append(d)
      search(k+1,used | {d},total + weights[cells[k]]*d)
      chosen.pop()
  search(0,set(),0)
  return results


def combo_fits_cage(combo,cells,cands,weights,target_sum):
  # can the digits of a killer combo go into the cells of a spire (one each,
  # from their candidates) so that the cage cells among them (weights) sum to
  # exactly target_sum?
  def search(k,left,total):
    if k == len(cells):
      return total == target_sum
    w = weights.get(cells[k],0)
    for d in left & cands[cells[k]]:
      if search(k+1,left - {d},total + w*d):
        return True
    return False
  return search(0,frozenset(combo),0)


def weighted_digit_combos(groups,target_sum,allowed_digits):
  # groups: [(weight, number of cells)]. Every way to give the cells distinct
  # digits from allowed_digits with sum(weight*digit) == target_sum, as one
  # frozenset of digits per group (the order within a group doesn't matter).
  combos = []
  def search(k,used,rest,picked):
    if k == len(groups):
      if rest == 0:
        combos.append(tuple(picked))
      return
    weight,n = groups[k]
    for digits in itertools.combinations(sorted(allowed_digits - used),n):
      search(k+1,used | set(digits),rest - weight*sum(digits),picked + [frozenset(digits)])
  search(0,set(),target_sum,[])
  return combos


@functools.lru_cache(maxsize=1 << 14)
def _n_weighted_digit_combos(groups,target_sum,allowed_digits):
  return len(weighted_digit_combos(groups,target_sum,allowed_digits))

def n_weighted_digit_combos(groups,target_sum,allowed_digits):
  # len(weighted_digit_combos()), kept for the same groups, sum and digits
  # (SpireOverlapSums asks for the same few again and again)
  return _n_weighted_digit_combos(tuple(groups),target_sum,frozenset(allowed_digits))


# (cells, weights, candidates, sum, limit) -> cage_assignments(), shared by all
# puzzles: the key holds everything the answer depends on
_cage_assignments_cache = {}

def cage_assignments(cells,weights,cands,target_sum,limit=None):
  # every way to give the cells (all in one region) distinct digits from their
  # candidates with sum(weight*digit) == target_sum, as tuples in the order
  # of cells. None if there are more than limit.
  # Performance: the path techniques ask for the same cages again and again (e.g.
  # the blind spots of the hypothetical regions of one region, most of them
  # with the same cells and candidates), so the answers are kept. Callers
  # must not change the list they get.
  key = (tuple(cells),tuple(weights[cell] for cell in cells),tuple(tuple(sorted(cands[cell])) for cell in cells),target_sum,limit)
  res = _cage_assignments_cache.get(key)
  if res is None and key not in _cage_assignments_cache:
    if len(_cage_assignments_cache) > 20000:
      _cage_assignments_cache.clear()
    res = _cage_assignments_cache[key] = _cage_assignments(cells,weights,cands,target_sum,limit)
  return res


def _cage_assignments(cells,weights,cands,target_sum,limit):
  # The rest of the sum the remaining cells can still reach bounds the search.
  n = len(cells)
  if n == 0:
    return [()] if target_sum == 0 else []
  bounds = [(0,0)]*(n+1)
  for k in range(n-1,-1,-1):
    w = weights[cells[k]]
    lo,hi = bounds[k+1]
    values = [w*d for d in cands[cells[k]]] or [0]
    bounds[k] = (lo + min(values),hi + max(values))
  # Performance: this runs millions of times in the path techniques, so the used
  # digits are a bitmask, and the last cell is checked directly (at most one
  # of its digits makes the sum) instead of going one level deeper.
  cell_cands = [list(cands[cell]) for cell in cells]
  cell_weights = [weights[cell] for cell in cells]
  last = n - 1
  last_w = cell_weights[last]
  last_cands = cell_cands[last]
  results = []
  chosen = []
  def search(k,used,rest):
    if limit is not None and len(results) > limit:
      return
    lo,hi = bounds[k]
    if not lo <= rest <= hi:
      return
    if k == last:
      for d in last_cands:
        if last_w*d == rest and not used & (1 << d):
          results.append((*chosen,d))
      return
    w = cell_weights[k]
    for d in cell_cands[k]:
      if used & (1 << d):
        continue
      chosen.append(d)
      search(k+1,used | (1 << d),rest - w*d)
      chosen.pop()
  search(0,0,target_sum)
  if limit is not None and len(results) > limit:
    return None
  return results
