"""Prototype scaling test: width-closure cost across n and clause density."""
import random
import sys

from cnf import random_ksat
from width_search import width_w_closure

for n in (16, 20, 24):
    rng = random.Random(42)
    for inst in range(3):
        m = round(4.26 * n)
        f = random_ksat(n, m, 3, rng)
        res = []
        for w in (4, 5, 6, 7):
            s = width_w_closure(f, n, w)
            tag = "R" if s["refutable"] else "."
            res.append("w%d:%s(%ds,pk%d)" % (w, tag, s["seconds"], s["size"]))
            if s["refutable"]:
                break
        print(n, inst, " ".join(res), flush=True)
