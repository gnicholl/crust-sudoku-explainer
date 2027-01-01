import itertools
import random
from pysat.card import CardEnc, EncType
from pysat.formula import IDPool
from pysat.solvers import Solver


def _build_cnf_model(
    givens: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    known_regions: list[list[int | None]] | None = None,
    known_clusters: list[list[tuple[int, int]]] | None = None,
    disjoint_cells: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
    disjoint_clusters: list[tuple[list[tuple[int, int]], list[tuple[int, int]]]] | None = None,
    candidate_digits: list[list[set[int] | list[int] | None]] | None = None,
    greater_than: list[list[tuple[int, int]]] | None = None,
    kropki_white: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    kropki_black: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    two_cell_sums: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
):
    """
    Shared helper that builds the CNF clauses and variable lookup helpers
    for an NxN Chaos Construction Border-Sum puzzle.

    Two-cell constraints: greater_than has chains of cells with falling digits, the others
    have (cell1, cell2, value) with the difference (kropki_white), the ratio (kropki_black)
    or the sum (two_cell_sums) of the two digits.
    """
    N = len(givens)
    if N == 0 or any(len(row) != N for row in givens):
        raise ValueError("givens must be a non-empty NxN square grid.")
    if any(len(clues) != N for clues in (top_clues, bottom_clues, left_clues, right_clues)):
        raise ValueError(f"All border clue lists must have length {N}.")

    ALL_CELLS = [(r, c) for r in range(N) for c in range(N)]
    vpool = IDPool()
    clauses: list[list[int]] = []

    def neighbors(r: int, c: int) -> list[tuple[int, int]]:
        res = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < N and 0 <= nc < N:
                res.append((nr, nc))
        return res

    def v_dig(r: int, c: int, d: int) -> int:
        return vpool.id(("d", r, c, d))

    def v_reg(r: int, c: int, k: int) -> int:
        return vpool.id(("r", r, c, k))

    def v_same(c1: tuple[int, int], c2: tuple[int, int]) -> int:
        a, b = sorted((c1, c2))
        return vpool.id(("same", a, b))

    def v_root(r: int, c: int) -> int:
        return vpool.id(("root", r, c))

    def v_par(r: int, c: int, nr: int, nc: int) -> int:
        return vpool.id(("par", r, c, nr, nc))

    def v_dep(r: int, c: int, step: int) -> int:
        return vpool.id(("dep", r, c, step))

    # 1. Initial Cell Domains (Givens + Pencilmarks)
    cell_domains: dict[tuple[int, int], set[int]] = {}
    for r, c in ALL_CELLS:
        allowed = set(range(1, N + 1))
        if candidate_digits is not None and candidate_digits[r][c] is not None:
            allowed &= {int(x) for x in candidate_digits[r][c]}
        if int(givens[r][c]) != 0:
            allowed &= {int(givens[r][c])}
        if not allowed:
            return None
        cell_domains[(r, c)] = allowed

    # Two-cell constraints as (cell1, cell2, which pairs of digits are allowed)
    pair_rules = [
        (chain[i], chain[i + 1], lambda d1, d2: d1 > d2)
        for chain in (greater_than or [])
        for i in range(len(chain) - 1)
    ]
    for c1, c2, diff in (kropki_white or []):
        pair_rules.append((c1, c2, lambda d1, d2, diff=diff: abs(d1 - d2) == diff))
    for c1, c2, ratio in (kropki_black or []):
        pair_rules.append((c1, c2, lambda d1, d2, ratio=ratio: d1 == ratio * d2 or d2 == ratio * d1))
    for c1, c2, total in (two_cell_sums or []):
        pair_rules.append((c1, c2, lambda d1, d2, total=total: d1 + d2 == total))
    pair_rules = [
        ((int(c1[0]), int(c1[1])), (int(c2[0]), int(c2[1])), allowed_pair)
        for c1, c2, allowed_pair in pair_rules
    ]

    # Pre-prune domains from two-cell constraints (arc-consistency pass)
    changed = True
    while changed:
        changed = False
        for c1, c2, allowed_pair in pair_rules:
            new_d1 = {d1 for d1 in cell_domains[c1] if any(allowed_pair(d1, d2) for d2 in cell_domains[c2])}
            new_d2 = {d2 for d2 in cell_domains[c2] if any(allowed_pair(d1, d2) for d1 in new_d1)}
            if not new_d1 or not new_d2:
                return None
            if len(new_d1) < len(cell_domains[c1]):
                cell_domains[c1] = new_d1
                changed = True
            if len(new_d2) < len(cell_domains[c2]):
                cell_domains[c2] = new_d2
                changed = True

    for r, c in ALL_CELLS:
        allowed = cell_domains[(r, c)]
        for d in range(1, N + 1):
            if d not in allowed:
                clauses.append([-v_dig(r, c, d)])

        clauses.extend(
            CardEnc.equals(
                [v_dig(r, c, d) for d in sorted(allowed)],
                bound=1,
                vpool=vpool,
                encoding=EncType.seqcounter,
            ).clauses
        )
        clauses.extend(
            CardEnc.equals(
                [v_reg(r, c, k) for k in range(N)],
                bound=1,
                vpool=vpool,
                encoding=EncType.seqcounter,
            ).clauses
        )

    for (r1, c1), (r2, c2), allowed_pair in pair_rules:
        for d1 in cell_domains[(r1, c1)]:
            for d2 in cell_domains[(r2, c2)]:
                if not allowed_pair(d1, d2):
                    clauses.append([-v_dig(r1, c1, d1), -v_dig(r2, c2, d2)])

    # 2. Known Regions, Clusters, Pre-Specified Borders & Canonical Symmetry Breaking
    used_preset_ids: list[int] = []
    normalized_presets: dict[tuple[int, int], int] = {}

    if known_regions is not None:
        id_remap: dict[int, int] = {}
        for r, c in ALL_CELLS:
            raw_id = known_regions[r][c]
            if raw_id is not None and int(raw_id) >= 0:
                raw_id = int(raw_id)
                if raw_id not in id_remap:
                    if len(id_remap) >= N:
                        raise ValueError(f"More than {N} distinct region IDs in known_regions.")
                    id_remap[raw_id] = len(id_remap)
                mapped_id = id_remap[raw_id]
                normalized_presets[(r, c)] = mapped_id
                clauses.append([v_reg(r, c, mapped_id)])
        used_preset_ids = list(id_remap.values())

    linked_pairs: set[tuple[tuple[int, int], tuple[int, int]]] = set()

    def link_same_region(c1: tuple[int, int], c2: tuple[int, int]) -> int:
        a, b = sorted((c1, c2))
        s = v_same(a, b)
        if (a, b) not in linked_pairs:
            linked_pairs.add((a, b))
            r1, col1 = a
            r2, col2 = b
            for k in range(N):
                clauses.append([-s, -v_reg(r1, col1, k), v_reg(r2, col2, k)])
                clauses.append([-s, v_reg(r1, col1, k), -v_reg(r2, col2, k)])
                clauses.append([-v_reg(r1, col1, k), -v_reg(r2, col2, k), s])
        return s

    def bind_cluster(cluster: list[tuple[int, int]]) -> None:
        if len(cluster) > 1:
            c0 = (int(cluster[0][0]), int(cluster[0][1]))
            for cell in cluster[1:]:
                ci = (int(cell[0]), int(cell[1]))
                clauses.append([link_same_region(c0, ci)])

    if known_clusters:
        for cluster in known_clusters:
            bind_cluster(cluster)

    if disjoint_cells:
        for cell1, cell2 in disjoint_cells:
            c1 = (int(cell1[0]), int(cell1[1]))
            c2 = (int(cell2[0]), int(cell2[1]))
            clauses.append([-link_same_region(c1, c2)])

    if disjoint_clusters:
        for cluster_a, cluster_b in disjoint_clusters:
            if not cluster_a or not cluster_b:
                continue
            bind_cluster(cluster_a)
            bind_cluster(cluster_b)
            ca = (int(cluster_a[0][0]), int(cluster_a[0][1]))
            cb = (int(cluster_b[0][0]), int(cluster_b[0][1]))
            clauses.append([-link_same_region(ca, cb)])

    max_preset = max(used_preset_ids) if used_preset_ids else -1
    if not normalized_presets:
        clauses.append([v_reg(0, 0, 0)])

    for idx in range(1, N * N):
        r, c = ALL_CELLS[idx]
        if (r, c) in normalized_presets:
            continue
        for k in range(max_preset + 2, N):
            earlier = [v_reg(ALL_CELLS[j][0], ALL_CELLS[j][1], k - 1) for j in range(idx)]
            clauses.append([-v_reg(r, c, k)] + earlier)

    # 3. Row & Column AllDifferent
    for i in range(N):
        for d in range(1, N + 1):
            row_lits = [v_dig(i, c, d) for c in range(N) if d in cell_domains[(i, c)]]
            col_lits = [v_dig(r, i, d) for r in range(N) if d in cell_domains[(r, i)]]
            if not row_lits or not col_lits:
                return None
            clauses.extend(
                CardEnc.equals(row_lits, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
            )
            clauses.extend(
                CardEnc.equals(col_lits, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
            )

    # 4. Region Size = N & Every Digit 1..N Appears Once in Every Region
    for k in range(N):
        clauses.extend(
            CardEnc.equals(
                [v_reg(r, c, k) for r, c in ALL_CELLS],
                bound=N,
                vpool=vpool,
                encoding=EncType.seqcounter,
            ).clauses
        )
        for d in range(1, N + 1):
            kd_lits = []
            for r, c in ALL_CELLS:
                if d not in cell_domains[(r, c)]:
                    continue
                if cell_domains[(r, c)] == {d}:
                    kd_lits.append(v_reg(r, c, k))
                else:
                    both = vpool.id(("kd", r, c, k, d))
                    clauses.append([-both, v_reg(r, c, k)])
                    clauses.append([-both, v_dig(r, c, d)])
                    clauses.append([-v_reg(r, c, k), -v_dig(r, c, d), both])
                    kd_lits.append(both)
            if not kd_lits:
                return None
            clauses.extend(
                CardEnc.equals(kd_lits, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
            )

    # 5. Region Contiguity via Rooted Spanning Forests
    for r, c in ALL_CELLS:
        nbrs = neighbors(r, c)
        choices = [v_root(r, c)] + [v_par(r, c, nr, nc) for nr, nc in nbrs]
        clauses.extend(
            CardEnc.equals(choices, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
        )
        clauses.extend(
            CardEnc.equals(
                [v_dep(r, c, s) for s in range(N)],
                bound=1,
                vpool=vpool,
                encoding=EncType.seqcounter,
            ).clauses
        )
        clauses.append([-v_root(r, c), v_dep(r, c, 0)])

        for nr, nc in nbrs:
            p = v_par(r, c, nr, nc)
            s = link_same_region((r, c), (nr, nc))
            clauses.append([-p, s])
            clauses.append([-p, -v_dep(r, c, 0)])
            for step in range(1, N):
                clauses.append([-p, -v_dep(r, c, step), v_dep(nr, nc, step - 1)])

    for k in range(N):
        rk_lits = []
        for r, c in ALL_CELLS:
            rk = vpool.id(("rk", r, c, k))
            clauses.append([-rk, v_root(r, c)])
            clauses.append([-rk, v_reg(r, c, k)])
            clauses.append([-v_root(r, c), -v_reg(r, c, k), rk])
            rk_lits.append(rk)
        clauses.extend(
            CardEnc.equals(rk_lits, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
        )

    # The root of a region is its first cell (row by row). Without this every region has
    # N equivalent roots, and the solver has to rule out each of them on its own.
    for k in range(N):
        for idx, (r, c) in enumerate(ALL_CELLS):
            # some cell up to this one is in region k
            seen = vpool.id(("seen", idx, k))
            clauses.append([-v_reg(r, c, k), seen])
            if idx > 0:
                seen_before = vpool.id(("seen", idx - 1, k))
                clauses.append([-seen_before, seen])
                clauses.append([-v_root(r, c), -v_reg(r, c, k), -seen_before])

    # Follows from the above, but the solver is faster when told:
    # every cell has a neighbour in its region
    if N > 1:
        for r, c in ALL_CELLS:
            clauses.append([link_same_region((r, c), nbr) for nbr in neighbors(r, c)])

    # 6. Border-Sum Clues
    def add_border_sum_clue(line_coords: list[tuple[int, int]], target_sum: int | None, tag: str) -> None:
        if target_sum is None:
            return
        target_sum = int(target_sum)
        option_lits = []
        c0 = line_coords[0]

        for k in range(1, N + 1):
            min_possible = k * (k + 1) // 2
            max_possible = k * (2 * N + 1 - k) // 2
            if not (min_possible <= target_sum <= max_possible):
                continue

            prefix_cells = line_coords[:k]
            prefix_doms = [cell_domains[cell] for cell in prefix_cells]

            # the sets of digits the run can have. Their order needs no clauses of its own:
            # the cells are in one row or column, so their digits differ anyway
            # (all orders of a run of 9 would be 9! options instead of one)
            digit_sets = [
                digits
                for digits in itertools.combinations(range(1, N + 1), k)
                if sum(digits) == target_sum
                and all(not dom.isdisjoint(digits) for dom in prefix_doms)
            ]
            if not digit_sets:
                continue

            rk = vpool.id(("run", tag, k))
            for i in range(1, k):
                clauses.append([-rk, link_same_region(c0, line_coords[i])])
            if k < N:
                clauses.append([-rk, -link_same_region(c0, line_coords[k])])

            for s_idx, digits in enumerate(digit_sets):
                opt = vpool.id(("opt", tag, k, s_idx))
                option_lits.append(opt)
                clauses.append([-opt, rk])
                for cell, dom in zip(prefix_cells, prefix_doms):
                    clauses.append([-opt] + [v_dig(cell[0], cell[1], d) for d in digits if d in dom])

        if not option_lits:
            clauses.append([])
        else:
            clauses.extend(
                CardEnc.equals(option_lits, bound=1, vpool=vpool, encoding=EncType.seqcounter).clauses
            )

    for c in range(N):
        add_border_sum_clue([(r, c) for r in range(N)], top_clues[c], f"top_{c}")
        add_border_sum_clue([(r, c) for r in range(N - 1, -1, -1)], bottom_clues[c], f"bot_{c}")

    for r in range(N):
        add_border_sum_clue([(r, c) for c in range(N)], left_clues[r], f"left_{r}")
        add_border_sum_clue([(r, c) for c in range(N - 1, -1, -1)], right_clues[r], f"right_{r}")

    def extract_solution(model_set: set[int]) -> tuple[list[list[int]], list[list[int]]]:
        digits = [[0] * N for _ in range(N)]
        regions = [[0] * N for _ in range(N)]
        for r, c in ALL_CELLS:
            for d in cell_domains[(r, c)]:
                if v_dig(r, c, d) in model_set:
                    digits[r][c] = d
                    break
            for k in range(N):
                if v_reg(r, c, k) in model_set:
                    regions[r][c] = k
                    break
        return digits, regions

    def build_digit_blocking_clause(digits: list[list[int]]) -> list[int]:
        """Forbids reproducing the exact same digit grid."""
        return [-v_dig(r, c, int(digits[r][c])) for r, c in ALL_CELLS]

    def build_border_blocking_clause(regions: list[list[int]]) -> list[int]:
        """Forbids reproducing the exact same orthogonal region borders."""
        nogood: list[int] = []
        for r in range(N):
            for c in range(N):
                for nr, nc in ((r + 1, c), (r, c + 1)):
                    if nr < N and nc < N:
                        edge_var = link_same_region((r, c), (nr, nc))
                        if regions[r][c] == regions[nr][nc]:
                            nogood.append(-edge_var)
                        else:
                            nogood.append(edge_var)
        return nogood

    return (
        clauses,
        vpool,
        extract_solution,
        build_digit_blocking_clause,
        build_border_blocking_clause,
    )



def solve_chaos_border_sum(
    givens: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    known_regions: list[list[int | None]] | None = None,
    known_clusters: list[list[tuple[int, int]]] | None = None,
    disjoint_cells: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
    disjoint_clusters: list[tuple[list[tuple[int, int]], list[tuple[int, int]]]] | None = None,
    candidate_digits: list[list[set[int] | list[int] | None]] | None = None,
    greater_than: list[list[tuple[int, int]]] | None = None,
    kropki_white: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    kropki_black: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    two_cell_sums: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    max_region_solutions: int = 100,
) -> tuple[
    list[list[int]],
    list[tuple[tuple[int, int], tuple[int, int]]],
    list[tuple[tuple[int, int], tuple[int, int]]],
] | None:
    """
    Solves an NxN Chaos Construction Border-Sum puzzle.

    Returns:
        None if 0 solutions exist OR if the digits are not unique.
        Otherwise returns (digits, same_region_edges, border_edges), where:
          - digits: NxN solved digit grid.
          - same_region_edges: orthogonal pairs [((r1, c1), (r2, c2)), ...] that belong
            to the SAME region across ALL valid solutions.
          - border_edges: orthogonal pairs [((r1, c1), (r2, c2)), ...] that belong
            to DIFFERENT regions across ALL valid solutions.
          - flag that's True if unique region soln; False otherwise
    """
    N = len(givens)

    built = _build_cnf_model(
        givens, top_clues, bottom_clues, left_clues, right_clues,
        known_regions, known_clusters, disjoint_cells, disjoint_clusters,
        candidate_digits, greater_than, kropki_white, kropki_black, two_cell_sums,
    )
    if built is None:
        return None
    clauses, vpool, extract_solution, build_digit_blocking, build_border_blocking = built

    with Solver(name="cadical153", bootstrap_with=clauses) as solver:
        if not solver.solve():
            return None
        digits1, regions1 = extract_solution(set(solver.get_model()))

        # 1. Require digits to be strictly unique
        sel_dig = vpool.id(("sel_diff_digits_solve",))
        solver.add_clause([-sel_dig] + build_digit_blocking(digits1))
        if solver.solve(assumptions=[sel_dig]):
            return None  # Digits are NOT unique

        # 2. Enumerate all valid region layouts for these unique digits
        all_region_layouts = [regions1]
        solver.add_clause(build_border_blocking(regions1))

        while len(all_region_layouts) < max_region_solutions and solver.solve():
            _, next_regions = extract_solution(set(solver.get_model()))
            all_region_layouts.append(next_regions)
            solver.add_clause(build_border_blocking(next_regions))

        # 3. Extract orthogonal edges that agree across ALL valid region layouts
        same_region_edges: list[tuple[tuple[int, int], tuple[int, int]]] = []
        border_edges: list[tuple[tuple[int, int], tuple[int, int]]] = []

        # only extract edges if we've looked at ALL region assignments
        if len(all_region_layouts) < max_region_solutions:
          for r in range(N):
              for c in range(N):
                  for nr, nc in ((r + 1, c), (r, c + 1)):
                      if nr < N and nc < N:
                          states = {
                              layout[r][c] == layout[nr][nc]
                              for layout in all_region_layouts
                          }
                          if states == {True}:
                              same_region_edges.append(((r, c), (nr, nc)))
                          elif states == {False}:
                              border_edges.append(((r, c), (nr, nc)))

        return digits1, same_region_edges, border_edges, (len(all_region_layouts) == 1)


def add_givens_until_unique(
    solution: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    choose=random.choice,
) -> list[list[int]]:
    """
    Finds given digits that make the digits of a puzzle with this solution unique.

    As long as there is another digit grid, one of the cells where it differs from
    the solution becomes a given (picked with choose), which rules that grid out.
    One solver is kept for all of it, so it doesn't start over after every given.
    Only the digits have to be unique, not the region borders (as in BruteForce).

    Returns the NxN grid of the givens (0 = not given).
    """
    N = len(solution)
    givens = [[0] * N for _ in range(N)]
    built = _build_cnf_model(givens, top_clues, bottom_clues, left_clues, right_clues)
    if built is None:
        raise ValueError("the clues don't allow any solution")
    clauses, _, extract_solution, build_digit_blocking, _ = built

    # "not the solution": one literal per cell, row by row, that says the cell has another digit
    differs = build_digit_blocking(solution)
    with Solver(name="cadical153", bootstrap_with=clauses + [differs]) as solver:
        while solver.solve():
            other, _ = extract_solution(set(solver.get_model()))
            r, c = choose([
                (r, c) for r in range(N) for c in range(N) if other[r][c] != solution[r][c]
            ])
            givens[r][c] = solution[r][c]
            solver.add_clause([-differs[r * N + c]])
    return givens


def add_borders_until_unique(
    solution: list[list[int]],
    regions: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    choose=random.choice,
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """
    Finds given borders that make the regions of a puzzle with this solution unique
    (issue #173). The digits have to be unique already (see add_givens_until_unique).

    As long as the digits allow other regions, one of the borders of the solution that
    the other regions don't have becomes a given (picked with choose). There always is
    one: regions with all of these borders, and as large, are the same regions.

    Returns the given borders as pairs of neighbouring cells.
    """
    N = len(solution)
    built = _build_cnf_model(solution, top_clues, bottom_clues, left_clues, right_clues)
    if built is None:
        raise ValueError("the clues don't allow any solution")
    clauses, _, extract_solution, _, build_border_blocking = built

    edges = [
        ((r, c), (nr, nc))
        for r in range(N) for c in range(N) for nr, nc in ((r + 1, c), (r, c + 1))
        if nr < N and nc < N
    ]
    # "not these regions": one literal per edge (in this order), that says the edge is
    # a border where the solution has none, or the other way round
    differs = build_border_blocking(regions)
    borders = []
    with Solver(name="cadical153", bootstrap_with=clauses + [differs]) as solver:
        while solver.solve():
            _, other = extract_solution(set(solver.get_model()))
            k = choose([
                k for k, ((r, c), (nr, nc)) in enumerate(edges)
                if regions[r][c] != regions[nr][nc] and other[r][c] == other[nr][nc]
            ])
            borders.append(edges[k])
            solver.add_clause([-differs[k]])
    return borders


def check_uniqueness(
    givens: list[list[int]],
    top_clues: list[int | None],
    bottom_clues: list[int | None],
    left_clues: list[int | None],
    right_clues: list[int | None],
    existing_solution: tuple[list[list[int]], list[list[int]]] | None = None,
    known_regions: list[list[int | None]] | None = None,
    known_clusters: list[list[tuple[int, int]]] | None = None,
    disjoint_cells: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
    disjoint_clusters: list[tuple[list[tuple[int, int]], list[tuple[int, int]]]] | None = None,
    greater_than: list[list[tuple[int, int]]] | None = None,
    kropki_white: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    kropki_black: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
    two_cell_sums: list[tuple[tuple[int, int], tuple[int, int], int]] | None = None,
) -> dict:
    """
    Separately checks whether the digits are unique and whether the region
    borders are unique.
    """
    built = _build_cnf_model(
        givens, top_clues, bottom_clues, left_clues, right_clues,
        known_regions=known_regions,
        known_clusters=known_clusters,
        disjoint_cells=disjoint_cells,
        disjoint_clusters=disjoint_clusters,
        greater_than=greater_than,
        kropki_white=kropki_white,
        kropki_black=kropki_black,
        two_cell_sums=two_cell_sums,
    )
    if built is None:
        return {
            "solvable": False,
            "digits_unique": False,
            "borders_unique": False,
            "solution": None,
            "alt_digits_solution": None,
            "alt_borders_solution": None,
        }

    clauses, vpool, extract_solution, build_digit_blocking, build_border_blocking = built

    with Solver(name="cadical153", bootstrap_with=clauses) as solver:
        if existing_solution is not None:
            sol1 = existing_solution
        else:
            if not solver.solve():
                return {
                    "solvable": False,
                    "digits_unique": False,
                    "borders_unique": False,
                    "solution": None,
                    "alt_digits_solution": None,
                    "alt_borders_solution": None,
                }
            sol1 = extract_solution(set(solver.get_model()))

        # 1. Check Digit Uniqueness
        sel_dig = vpool.id(("sel_diff_digits",))
        solver.add_clause([-sel_dig] + build_digit_blocking(sol1[0]))
        has_alt_digits = solver.solve(assumptions=[sel_dig])
        alt_digits_sol = extract_solution(set(solver.get_model())) if has_alt_digits else None

        # 2. Check Region-Border Uniqueness
        sel_reg = vpool.id(("sel_diff_borders",))
        solver.add_clause([-sel_reg] + build_border_blocking(sol1[1]))
        has_alt_borders = solver.solve(assumptions=[sel_reg])
        alt_borders_sol = extract_solution(set(solver.get_model())) if has_alt_borders else None

        return {
            "solvable": True,
            "digits_unique": not has_alt_digits,
            "borders_unique": not has_alt_borders,
            "solution": sol1,
            "alt_digits_solution": alt_digits_sol,
            "alt_borders_solution": alt_borders_sol,
        }
