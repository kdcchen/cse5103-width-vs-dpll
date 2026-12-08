"""Correctness checks: DPLL vs brute force vs width closure."""
import itertools
import random

from cnf import random_ksat, mask_of_clause, width
from dpll import dpll
from width_search import width_w_closure


def brute_sat(clauses, n):
    lits = []
    for c in clauses:
        cl = []
        i, m = 0, c
        while m:
            if m & 1:
                cl.append((i // 2, i % 2 == 0))
            m >>= 1
            i += 1
        lits.append(cl)
    for vals in itertools.product([False, True], repeat=n):
        ok = True
        for cl in lits:
            if not any(vals[v] == pos for v, pos in cl):
                ok = False
                break
        if ok:
            return True
    return False


# 1. trivial UNSAT
r = dpll([mask_of_clause([1]), mask_of_clause([-1])], 1)
print("t1", r)
assert not r["sat"] and r["ref_size"] == 3 and r["ref_width"] == 1

# 2. brute-force cross-check on many small random instances
rng = random.Random(7)
mism = 0
for _ in range(60):
    n = rng.choice([4, 5, 6, 7])
    f = random_ksat(n, round(4.3 * n), 3, rng)
    a = dpll(f, n)["sat"]
    b = brute_sat(f, n)
    if a != b:
        mism += 1
        print("MISMATCH", n, a, b, f)
print("brute-force cross-check mismatches:", mism)

# 3. root clause is empty + refutation sanity on UNSAT instances
rng = random.Random(11)
checked = 0
while checked < 10:
    n = 10
    f = random_ksat(n, 43, 3, rng)
    r = dpll(f, n)
    if r["sat"]:
        continue
    checked += 1
    ws = width_w_closure(f, n, 6)
    print("n=10 unsat: nodes=%d ref_size=%d ref_width=%d | closure w6 refuted=%s"
          % (r["nodes"], r["ref_size"], r["ref_width"], ws["refutable"]))
    assert r["ref_width"] >= 0 and r["ref_size"] >= 1
print("OK")

# 4. tautology detection must work above variable 32: masks are arbitrary
#    precision ints, and the experiments run at n = 36. A fixed 64-bit
#    even-bit constant silently stopped detecting tautologies there.
from cnf import is_tautology
for v in (1, 31, 32, 33, 34, 36, 40, 100):
    assert is_tautology(mask_of_clause([v, -v])), v
    assert not is_tautology(mask_of_clause([v])), v
    assert not is_tautology(mask_of_clause([v, v + 1])), v
    assert not is_tautology(mask_of_clause([-v, -(v + 1)])), v
print("tautology checks above variable 32 OK")
