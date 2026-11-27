"""Plain recursive DPLL: unit propagation (UP), fixed variable order,
chronological backtracking -- i.e., MiniSat with clause learning, VSIDS
and phase saving switched off.

Treelike refutation extraction (cf. HW6: a DPLL recursion tree yields a
treelike refutation):
  - A leaf returns an input clause falsified by the current assignment.
    Because UP may have assigned some variables, the leaf clause is first
    "purified": any literal -l where l was unit-propagated is resolved away
    using the input clause that forced l (its reason). This terminates in a
    clause over negations of DECISION literals only, falsified by the
    decisions on the path. Purification steps are counted in the refutation
    size and their intermediate widths in the refutation width.
  - An internal node branching on v receives clauses C1 (v=true branch) and
    C2 (v=false branch). If -v not in C1, C1 is already falsified by the
    decisions above v, so it is passed up (the other subtree is not part of
    the extracted proof, though the search still paid for it). Symmetric
    for C2. Otherwise the node derives resolve(C1, C2, v).
  - The root returns the empty clause.

Reported:
  nodes     : search-tree nodes (DPLL cost)
  ref_size  : clauses in the extracted treelike refutation, with multiplicity
  ref_width : maximum clause width occurring in the extracted refutation
"""

import time

from cnf import width


class _Sat(Exception):
    pass


def _li(lit):
    """literal index: +v -> 2*(v-1), -v -> 2*(v-1)+1"""
    v = abs(lit)
    return 2 * (v - 1) + (0 if lit > 0 else 1)


def _lits_of(c):
    out = []
    i = 0
    while c:
        if c & 1:
            out.append(i // 2 + 1 if i % 2 == 0 else -(i // 2 + 1))
        c >>= 1
        i += 1
    return out


def _var_bits(v):
    return (1 << (2 * (v - 1))) | (1 << (2 * (v - 1) + 1))


def dpll(clauses, n, time_limit=None, proof=False):
    """clauses: list of bitmask ints over variables 1..n. Returns stats dict.
    If proof=True and UNSAT, also returns 'proof': list of nodes
    (clause_mask, 'ax', None) or (clause_mask, 'res', (id1, id2, var)),
    whose last node is the empty clause -- a checkable treelike refutation."""
    t0 = time.perf_counter()
    cls_lits = [_lits_of(c) for c in clauses]
    occ = [[] for _ in range(2 * n)]
    for ci, lits in enumerate(cls_lits):
        for lit in lits:
            occ[_li(lit)].append(ci)

    ass = [0] * (n + 1)           # 0 unset, 1 true, -1 false
    reason = [None] * (n + 1)     # clause mask that unit-forced v (None=decision)
    trail = []
    stats = dict(nodes=0, decisions=0, conflicts=0, props=0, max_depth=0)

    def check_clause(ci):
        un = None
        for l in cls_lits[ci]:
            a = ass[abs(l)]
            if a == 0:
                if un is not None:
                    return ("open",)
                un = l
            elif (a == 1) == (l > 0):
                return ("sat",)
        return ("conflict",) if un is None else ("unit", un)

    def set_lit(l, rsn):
        v = abs(l)
        ass[v] = 1 if l > 0 else -1
        reason[v] = rsn
        trail.append(v)
        stats["props"] += 1

    def propagate(queue, full_scan=False):
        """Returns falsified clause mask on conflict, else None."""
        if full_scan:
            for ci in range(len(cls_lits)):
                st = check_clause(ci)
                if st[0] == "conflict":
                    stats["conflicts"] += 1
                    return clauses[ci]
                if st[0] == "unit" and ass[abs(st[1])] == 0:
                    set_lit(st[1], clauses[ci])
                    queue.append(st[1])
        while queue:
            lit = queue.pop()
            for ci in occ[_li(-lit)]:
                st = check_clause(ci)
                if st[0] == "conflict":
                    stats["conflicts"] += 1
                    return clauses[ci]
                if st[0] == "unit":
                    l = st[1]
                    if ass[abs(l)] == 0:
                        set_lit(l, clauses[ci])
                        queue.append(l)
        return None

    nodes = []

    def emit_ax(c):
        if proof:
            nodes.append((c, "ax", None))
            return len(nodes) - 1
        return None

    def emit_res(c, i1, i2, v):
        if proof:
            nodes.append((c, "res", (i1, i2, v)))
            return len(nodes) - 1
        return None

    def purify(C):
        """Resolve away negations of propagated literals using their reasons.
        Returns (clause over decision negations, #resolution steps, max width,
        proof node id)."""
        steps = 0
        wmax = width(C)
        cid = emit_ax(C)
        while True:
            target = None
            for l in _lits_of(C):
                if reason[abs(l)] is not None:
                    target = l
                    break
            if target is None:
                return C, steps, wmax, cid
            v = abs(target)
            D = reason[v]                     # contains the opposite sign of v
            C = (C | D) & ~_var_bits(v)
            did = emit_ax(D)
            cid = emit_res(C, cid, did, v)
            steps += 1
            wmax = max(wmax, width(C), width(D))

    def undo(mark):
        while len(trail) > mark:
            v = trail.pop()
            ass[v] = 0
            reason[v] = None

    def solve(depth, queue, full_scan=False):
        stats["nodes"] += 1
        if depth > stats["max_depth"]:
            stats["max_depth"] = depth
        if time_limit and time.perf_counter() - t0 > time_limit:
            raise TimeoutError
        conflict = propagate(queue, full_scan)
        if conflict is not None:
            C, k, wmax, cid = purify(conflict)
            return C, 2 * k + 1, wmax, cid     # k reasons + leaf + k steps
        v = 0
        for x in range(1, n + 1):
            if ass[x] == 0:
                v = x
                break
        if v == 0:
            raise _Sat
        stats["decisions"] += 1
        mark = len(trail)
        children = []
        for val in (1, -1):
            ass[v] = val
            trail.append(v)                   # decision: reason[v] stays None
            r = solve(depth + 1, [v if val == 1 else -v])
            undo(mark)
            children.append(r)
        (C1, s1, w1, i1), (C2, s2, w2, i2) = children
        # C1 falsified under v=true: mentions v only as -v; C2 only as +v
        if not (C1 >> (2 * (v - 1) + 1)) & 1:
            return C1, s1, w1, i1
        if not (C2 >> (2 * (v - 1))) & 1:
            return C2, s2, w2, i2
        R = (C1 | C2) & ~_var_bits(v)
        rid = emit_res(R, i1, i2, v)
        return R, s1 + s2 + 1, max(w1, w2, width(R)), rid

    try:
        C, s, wd, rid = solve(0, [], full_scan=True)
    except _Sat:
        return dict(sat=True, seconds=time.perf_counter() - t0, **stats)
    out = dict(sat=False, ref_size=s, ref_width=wd,
               seconds=time.perf_counter() - t0, **stats)
    if proof:
        # keep only nodes reachable from the root (passthrough branches leave
        # dead subtrees in the list); renumber children-before-parent
        remap = {}
        compact = []
        stack = [(rid, False)]
        while stack:
            i, done = stack.pop()
            c, kind, info = nodes[i]
            if kind != "res":
                remap[i] = len(compact)
                compact.append((c, kind, info))
                continue
            if not done:
                stack.append((i, True))
                stack.append((info[1], False))
                stack.append((info[0], False))
            else:
                remap[i] = len(compact)
                compact.append((c, kind, (remap[info[0]], remap[info[1]],
                                          info[2])))
        out["proof"] = compact
        assert len(compact) == s
    return out
