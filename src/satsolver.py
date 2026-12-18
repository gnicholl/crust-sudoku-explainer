import itertools
from pysat.card import CardEnc, EncType
from pysat.formula import IDPool
from pysat.solvers import Solver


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
) -> tuple[list[list[int]], list[list[int]]] | None:
    """
    Solves an NxN Chaos Construction Sudoku with outside border-sum clues
    using PySAT (CaDiCaL). Works identically in Pyodide and desktop CPython.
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

    # Variable ID helpers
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

    # 1. Cell Domains (Givens + Pencilmarks) & Exactly One Digit / Region per Cell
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

    # 2. Known Regions, Clusters, Disjointness & Canonical Symmetry Breaking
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

    # Canonical ordering for remaining unassigned region IDs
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

    # 6. Border-Sum Clues via Valid-Tuple Enumeration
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
            prefix_doms = [sorted(cell_domains[cell]) for cell in prefix_cells]

            valid_tuples = [
                tup
                for tup in itertools.product(*prefix_doms)
                if len(set(tup)) == k and sum(tup) == target_sum
            ]
            if not valid_tuples:
                continue

            rk = vpool.id(("run", tag, k))
            for i in range(1, k):
                clauses.append([-rk, link_same_region(c0, line_coords[i])])
            if k < N:
                clauses.append([-rk, -link_same_region(c0, line_coords[k])])

            for t_idx, tup in enumerate(valid_tuples):
                opt = vpool.id(("opt", tag, k, t_idx))
                option_lits.append(opt)
                clauses.append([-opt, rk])
                for cell, digit in zip(prefix_cells, tup):
                    clauses.append([-opt, v_dig(cell[0], cell[1], digit)])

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

    # 7. Solve with CaDiCaL
    with Solver(name="cadical153", bootstrap_with=clauses) as solver:
        if not solver.solve():
            return None
        model = set(solver.get_model())

    digits = [[0] * N for _ in range(N)]
    regions = [[0] * N for _ in range(N)]
    for r, c in ALL_CELLS:
        for d in cell_domains[(r, c)]:
            if v_dig(r, c, d) in model:
                digits[r][c] = d
                break
        for k in range(N):
            if v_reg(r, c, k) in model:
                regions[r][c] = k
                break

    return digits, regions
