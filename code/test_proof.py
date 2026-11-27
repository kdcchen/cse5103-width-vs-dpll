"""Verify the extracted treelike refutation node by node."""
import random

from cnf import random_ksat, width, resolve
from dpll import dpll


def litbit(lit):
    return 1 << (2 * (abs(lit) - 1) + (0 if lit > 0 else 1))


def verify(formula, proof, ref_size, ref_width):
    S = set(formula)
    maxw = 0
    for idx, (c, kind, info) in enumerate(proof):
        maxw = max(maxw, width(c))
        if kind == "ax":
            assert c in S, f"node {idx}: axiom not in formula"
        else:
            i1, i2, v = info
            c1, c2 = proof[i1][0], proof[i2][0]
            p, m = 1 << (2 * (v - 1)), 1 << (2 * (v - 1) + 1)
            assert ((c1 & p) and (c2 & m)) or ((c1 & m) and (c2 & p)), \
                f"node {idx}: parents lack complementary literals on {v}"
            assert c == (c1 | c2) & ~(p | m), f"node {idx}: bad resolvent"
    assert proof[-1][0] == 0, "last node is not the empty clause"
    assert len(proof) == ref_size, (len(proof), ref_size)
    assert maxw == ref_width, (maxw, ref_width)


rng = random.Random(23)
done = 0
tried = 0
while done < 30 and tried < 300:
    tried += 1
    n = rng.choice([8, 10, 12])
    f = random_ksat(n, round(4.4 * n), 3, rng)
    r = dpll(f, n, proof=True)
    if r["sat"]:
        continue
    verify(f, r["proof"], r["ref_size"], r["ref_width"])
    done += 1
print(f"verified {done} refutations, all OK")
