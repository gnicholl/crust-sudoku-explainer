# Helpers shared by several technique modules.
import itertools
from collections import deque
from src.crustpuzzle.crustpuzzle import CELL_BIT
from ortools.sat.python import cp_model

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

def region_sum_cages(puzzle,hyp_reg,lengths=None):
  # the cages of the complete region hyp_reg as (spires, weights, target),
  # weights maps each cell that doesn't drop out to its weight (never 0)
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


def cage_assignments(cells,weights,cands,target_sum,limit=None):
  # every way to give the cells (all in one region) distinct digits from their
  # candidates with sum(weight*digit) == target_sum, as tuples in the order
  # of cells. None if there are more than limit.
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
  # Performance: this runs millions of times in path checking, so the used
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

def solve_chaos_border_sum(
    N: int,
    givens: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    known_regions: list[list[int | None]] | None = None,
    known_clusters: list[list[tuple[int, int]]] | None = None,
    disjoint_cells: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
    candidate_digits: list[list[set[int] | list[int] | None]] | None = None,
) -> tuple[list[list[int]], list[list[int]]] | None:
    """
    Solves a NxN Chaos Construction Sudoku with outside border-sum clues.

    Args:
        N: means it's a NxN puzzle
        givens: NxN grid of digits (0 for empty, 1..N for given).
        top_clues, bottom_clues, left_clues, right_clues: length-9 clue lists.
        known_regions: NxN grid of mutually distinct region IDs (0..N-1) or None.
        known_clusters: List of cell lists [[(r1, c1), (r2, c2)], ...] where cells
                        in each list share a region, but may merge with known_regions
                        or other clusters.
        disjoint_cells: List of cell pairs [((r1, c1), (r2, c2)), ...] (adjacent or
                        non-adjacent) known to be in DIFFERENT regions.
        candidate_digits: Optional NxN grid where each entry is an iterable of
                          allowed digits (e.g., {1, 4, 7}) or None for full 1..N.
    """
    if not known_clusters:
      known_clusters = None
    disjoint_clusters = None
    if not disjoint_cells:
      disjoint_cells = None
    if not candidate_digits:
      candidate_digits = None
    
    model = cp_model.CpModel()
    ALL_CELLS = [(r, c) for r in range(N) for c in range(N)]

    def neighbors(r: int, c: int) -> list[tuple[int, int]]:
        res = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < N and 0 <= nc < N:
                res.append((nr, nc))
        return res

    # 1. Core Variables (with restricted initial domains from givens & pencilmarks)
    val = [[None] * N for _ in range(N)]
    cell_domains: dict[tuple[int, int], set[int]] = {}

    for r, c in ALL_CELLS:
        allowed = set(range(1, N+1))
        if candidate_digits is not None and candidate_digits[r][c] is not None:
            allowed &= set(candidate_digits[r][c])
        if givens[r][c] != 0:
            allowed &= {givens[r][c]}

        if not allowed:
            return None

        cell_domains[(r, c)] = allowed
        val[r][c] = model.NewIntVarFromDomain(
            cp_model.Domain.FromValues(sorted(allowed)), f"v_{r}_{c}"
        )

    reg = [[model.NewIntVar(0, N-1, f"r_{r}_{c}") for c in range(N)] for r in range(N)]
    in_reg = [
        [[model.NewBoolVar(f"ir_{r}_{c}_{k}") for k in range(N)] for c in range(N)]
        for r in range(N)
    ]

    for r, c in ALL_CELLS:
        model.AddExactlyOne(in_reg[r][c])
        for k in range(N):
            model.Add(reg[r][c] == k).OnlyEnforceIf(in_reg[r][c][k])

    # 2. Known Distinct Regions, Unknown-ID Clusters, & Disjoint Constraints
    used_preset_ids: list[int] = []
    normalized_presets: dict[tuple[int, int], int] = {}

    if known_regions is not None:
        id_remap: dict[int, int] = {}
        for r, c in ALL_CELLS:
            raw_id = known_regions[r][c]
            if raw_id is not None and raw_id >= 0:
                if raw_id not in id_remap:
                    if len(id_remap) >= N:
                        raise ValueError("More than N distinct region IDs in known_regions.")
                    id_remap[raw_id] = len(id_remap)
                mapped_id = id_remap[raw_id]
                normalized_presets[(r, c)] = mapped_id
                model.Add(reg[r][c] == mapped_id)
        used_preset_ids = list(id_remap.values())

    def bind_cluster(cluster: list[tuple[int, int]]) -> None:
        if len(cluster) > 1:
            r0, c0 = cluster[0]
            for r, c in cluster[1:]:
                model.Add(reg[r][c] == reg[r0][c0])

    if known_clusters:
        for cluster in known_clusters:
            bind_cluster(cluster)

    # Any two cells (adjacent or distant) known to belong to different regions
    if disjoint_cells:
        for (r1, c1), (r2, c2) in disjoint_cells:
            model.Add(reg[r1][c1] != reg[r2][c2])

    # Any two clusters known to belong to different regions (bind internally + 1 inequality)
    if disjoint_clusters:
        for cluster_a, cluster_b in disjoint_clusters:
            if not cluster_a or not cluster_b:
                continue
            bind_cluster(cluster_a)
            bind_cluster(cluster_b)
            ra, ca = cluster_a[0]
            rb, cb = cluster_b[0]
            model.Add(reg[ra][ca] != reg[rb][cb])

    # Safe canonical ordering for remaining unassigned region IDs
    flat_regs = [reg[r][c] for r, c in ALL_CELLS]
    max_preset = max(used_preset_ids) if used_preset_ids else -1

    if not normalized_presets:
        model.Add(reg[0][0] == 0)

    for idx in range(1, (N*N)):
        r, c = ALL_CELLS[idx]
        if (r, c) in normalized_presets:
            continue
        prev_max = model.NewIntVar(0, N-1, f"pmax_{idx}")
        if max_preset >= 0:
            preset_const = model.NewConstant(max_preset)
            model.AddMaxEquality(prev_max, flat_regs[:idx] + [preset_const])
        else:
            model.AddMaxEquality(prev_max, flat_regs[:idx])
        model.Add(flat_regs[idx] <= prev_max + 1)

    # 3. Standard Row & Column AllDifferent
    for i in range(N):
        model.AddAllDifferent([val[i][c] for c in range(N)])
        model.AddAllDifferent([val[r][i] for r in range(N)])

    # 4. Region Size = N & No Repeated Digits Inside Any Region
    for k in range(N):
        model.Add(sum(in_reg[r][c][k] for r, c in ALL_CELLS) == N)

        for d in range(1, N+1):
            in_k_with_d = []
            for r, c in ALL_CELLS:
                if d not in cell_domains[(r, c)]:
                    continue
                if cell_domains[(r, c)] == {d}:
                    in_k_with_d.append(in_reg[r][c][k])
                    continue

                is_d = model.NewBoolVar(f"isd_{r}_{c}_{d}")
                model.Add(val[r][c] == d).OnlyEnforceIf(is_d)
                model.Add(val[r][c] != d).OnlyEnforceIf(is_d.Not())

                both = model.NewBoolVar(f"kd_{r}_{c}_{k}_{d}")
                model.AddBoolAnd([in_reg[r][c][k], is_d]).OnlyEnforceIf(both)
                model.AddBoolOr([in_reg[r][c][k].Not(), is_d.Not()]).OnlyEnforceIf(both.Not())
                in_k_with_d.append(both)
            model.Add(sum(in_k_with_d) <= 1)

    # 5. Region Contiguity via Rooted Spanning Forests
    depth = [[model.NewIntVar(0, N-1, f"dep_{r}_{c}") for c in range(N)] for r in range(N)]
    is_root = [[model.NewBoolVar(f"root_{r}_{c}") for c in range(N)] for r in range(N)]

    for r, c in ALL_CELLS:
        parent_choices = [is_root[r][c]]
        model.Add(depth[r][c] == 0).OnlyEnforceIf(is_root[r][c])

        for nr, nc in neighbors(r, c):
            p_edge = model.NewBoolVar(f"par_{r}_{c}_to_{nr}_{nc}")
            parent_choices.append(p_edge)
            model.Add(reg[r][c] == reg[nr][nc]).OnlyEnforceIf(p_edge)
            model.Add(depth[r][c] == depth[nr][nc] + 1).OnlyEnforceIf(p_edge)

        model.AddExactlyOne(parent_choices)

    for k in range(N):
        roots_in_k = []
        for r, c in ALL_CELLS:
            rk = model.NewBoolVar(f"rootk_{r}_{c}_{k}")
            model.AddBoolAnd([is_root[r][c], in_reg[r][c][k]]).OnlyEnforceIf(rk)
            model.AddBoolOr([is_root[r][c].Not(), in_reg[r][c][k].Not()]).OnlyEnforceIf(rk.Not())
            roots_in_k.append(rk)
        model.Add(sum(roots_in_k) == 1)

    # 6. Border-Sum Clues
    def add_border_sum_clue(line_coords: list[tuple[int, int]], target_sum: int | None, tag: str):
        if target_sum is None:
            return

        run_choices = []
        r0, c0 = line_coords[0]

        for k in range(1, N+1):
            min_possible = k * (k + 1) // 2
            max_possible = k * (2 * N + 1 - k) // 2
            if not (min_possible <= target_sum <= max_possible):
                continue

            rk_bool = model.NewBoolVar(f"{tag}_len_{k}")
            run_choices.append(rk_bool)

            for i in range(1, k):
                ri, ci = line_coords[i]
                model.Add(reg[ri][ci] == reg[r0][c0]).OnlyEnforceIf(rk_bool)

            if k < N:
                rk_cell_r, rk_cell_c = line_coords[k]
                model.Add(reg[rk_cell_r][rk_cell_c] != reg[r0][c0]).OnlyEnforceIf(rk_bool)

            prefix_vals = [val[line_coords[i][0]][line_coords[i][1]] for i in range(k)]
            model.Add(sum(prefix_vals) == target_sum).OnlyEnforceIf(rk_bool)

        model.AddExactlyOne(run_choices)

    for c in range(N):
        add_border_sum_clue([(r, c) for r in range(N)], top_clues[c], f"top_{c}")
        add_border_sum_clue([(r, c) for r in range(N - 1, -1, -1)], bottom_clues[c], f"bot_{c}")

    for r in range(N):
        add_border_sum_clue([(r, c) for c in range(N)], left_clues[r], f"left_{r}")
        add_border_sum_clue([(r, c) for c in range(N - 1, -1, -1)], right_clues[r], f"right_{r}")

    # 7. Solve
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        digits = [[solver.Value(val[r][c]) for c in range(N)] for r in range(N)]
        regions = [[solver.Value(reg[r][c]) for c in range(N)] for r in range(N)]
        return digits, regions

    return None
