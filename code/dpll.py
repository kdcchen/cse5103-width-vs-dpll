"""Plain recursive DPLL: unit propagation (UP), fixed variable order,
chronological backtracking (MiniSat with learning/VSIDS/phase saving off).

Treelike refutation extraction (HW6):
  - Leaf: an input clause falsified by the current assignment, with
    propagated literals resolved away against their reason clauses until only
    decision negations remain. These resolution steps count in ref_size/width.
  - Internal node on v: resolve(C1, C2, v); a child clause not mentioning v
    is passed up unchanged (its sibling subtree is not part of the proof,
    though the search still paid for it).
  - Root: the empty clause.

Reported: nodes (search cost), ref_size, ref_width.
"""

import time

from cnf import width, clause_of_mask, literal_lit, resolve


class _Sat(Exception):
    pass


def _has_lit(C, li):
    """True iff literal index li is set in clause mask C."""
    return (C >> li) & 1


def dpll(clauses, n, time_limit=None, proof=False):
    """clauses: list of bitmask ints over variables 1..n. Returns stats dict.
    If proof=True and UNSAT, also returns 'proof': list of nodes
    (clause_mask, 'ax', None) or (clause_mask, 'res', (id1, id2, var)),
    whose last node is the empty clause -- a checkable treelike refutation."""
    t0 = time.perf_counter()
    cls_lits = [clause_of_mask(c) for c in clauses]
    clauses_by_lit = [[] for _ in range(2 * n)]
    for ci, lits in enumerate(cls_lits):
        for lit in lits:
            clauses_by_lit[literal_lit(lit)].append(ci)

    ass = [0] * (n + 1)           # 0 unset, 1 true, -1 false
    reason = [None] * (n + 1)     # clause mask that unit-forced v (None=decision)
    trail = []
    stats = dict(nodes=0, decisions=0, conflicts=0, props=0, max_depth=0)

    def check_clause(ci):
        unit_lit = None
        for l in cls_lits[ci]:
            a = ass[abs(l)]
            if a == 0:
                if unit_lit is not None:
                    return ("open",)
                unit_lit = l
            elif (a == 1) == (l > 0):
                return ("sat",)
        return ("conflict",) if unit_lit is None else ("unit", unit_lit)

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
                status = check_clause(ci)
                if status[0] == "conflict":
                    stats["conflicts"] += 1
                    return clauses[ci]
                if status[0] == "unit" and ass[abs(status[1])] == 0:
                    set_lit(status[1], clauses[ci])
                    queue.append(status[1])
        while queue:
            lit = queue.pop()
            for ci in clauses_by_lit[literal_lit(-lit)]:
                status = check_clause(ci)
                if status[0] == "conflict":
                    stats["conflicts"] += 1
                    return clauses[ci]
                if status[0] == "unit":
                    l = status[1]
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

    def remove_propagated(C):
        """Resolve away negations of propagated literals using their reasons.
        Returns (clause over decision negations, #resolution steps, max width,
        proof node id)."""
        steps = 0
        wmax = width(C)
        cid = emit_ax(C)
        while True:
            target = None
            for l in clause_of_mask(C):
                if reason[abs(l)] is not None:
                    target = l
                    break
            if target is None:
                return C, steps, wmax, cid
            v = abs(target)
            D = reason[v]                     # contains the opposite sign of v
            C = resolve(C, D, v)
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
            C, k, wmax, cid = remove_propagated(conflict)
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
        if not _has_lit(C1, literal_lit(-v)):
            return C1, s1, w1, i1
        if not _has_lit(C2, literal_lit(v)):
            return C2, s2, w2, i2
        R = resolve(C1, C2, v)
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
