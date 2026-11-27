"""Prototype experiment: min-width distribution of UNSAT random 3-SAT.
For each instance: DPLL classifies SAT/UNSAT (and gives refutation stats);
UNSAT instances get min-width search w=3..wmax."""
import argparse
import random

from cnf import random_ksat
from dpll import dpll
from width_search import width_w_closure


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--ratio", type=float, default=4.26)
    ap.add_argument("--instances", type=int, default=8)
    ap.add_argument("--wmax", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    m = round(args.ratio * args.n)
    n_unsat = 0
    for i in range(args.instances):
        f = random_ksat(args.n, m, 3, rng)
        r = dpll(f, args.n)
        if r["sat"]:
            print(f"[{i}] SAT (nodes={r['nodes']})", flush=True)
            continue
        n_unsat += 1
        wstar = None
        wstats = None
        for w in range(3, args.wmax + 1):
            s = width_w_closure(f, args.n, w)
            wstats = s
            if s["refutable"]:
                wstar = w
                break
        print(f"[{i}] UNSAT nodes={r['nodes']} refs={r['ref_size']} "
              f"refw={r['ref_width']} w*={wstar} "
              f"(closure {wstats['seconds']:.1f}s, dpll {r['seconds']:.2f}s)",
              flush=True)
    print(f"n={args.n}: {n_unsat}/{args.instances} UNSAT", flush=True)


if __name__ == "__main__":
    main()
