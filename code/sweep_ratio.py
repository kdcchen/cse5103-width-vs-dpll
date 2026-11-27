"""Sweep clause density: UNSAT fraction and min-width distribution."""
import random
import sys

from cnf import random_ksat
from dpll import dpll
from width_search import width_w_closure

n = int(sys.argv[1]) if len(sys.argv) > 1 else 16
wmax = 5
for ratio in (4.26, 4.5, 5.0, 5.5, 6.0):
    rng = random.Random(100)
    m = round(ratio * n)
    unsat = 0
    wd = {}
    refw_sum = refs_sum = nodes_sum = 0
    for i in range(30):
        f = random_ksat(n, m, 3, rng)
        r = dpll(f, n)
        if r["sat"]:
            continue
        unsat += 1
        refw_sum += r["ref_width"]
        refs_sum += r["ref_size"]
        nodes_sum += r["nodes"]
        w = 3
        while w <= wmax:
            if width_w_closure(f, n, w)["refutable"]:
                break
            w += 1
        wd[w if w <= wmax else ">5"] = wd.get(w if w <= wmax else ">5", 0) + 1
    if unsat:
        print(f"ratio={ratio}: UNSAT {unsat}/30, w* dist {wd}, "
              f"avg refw={refw_sum/unsat:.1f} avg refs={refs_sum/unsat:.0f} "
              f"avg nodes={nodes_sum/unsat:.0f}", flush=True)
    else:
        print(f"ratio={ratio}: UNSAT 0/30", flush=True)
