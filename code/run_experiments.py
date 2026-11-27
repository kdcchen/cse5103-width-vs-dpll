"""Formal experiment grid: plain DPLL vs width-bounded resolution search.

For each random 3-SAT instance we run plain DPLL first (fast SAT filter).
On UNSAT instances we record DPLL search stats plus the extracted treelike
refutation's size/width, then the width-w closure (HW7 Q1a) at increasing w
to determine the exact minimum refutation width w* and the closure's cost.

Results are appended row-by-row to results.csv (flush per row).
"""
import csv
import random
import sys
import time

from cnf import random_ksat
from dpll import dpll
from width_search import min_width

GRID_N = [12, 16, 20, 24]
RATIOS = [4.5, 5.0, 6.0]
TARGET = 60          # UNSAT instances per cell
MAX_TRIES = 1000     # generation attempts per cell
DPLL_LIMIT = 300     # seconds per instance
MASTER_SEED = 20261031

FIELDS = ["n", "ratio", "m", "inst",
          "nodes", "decisions", "conflicts", "props", "max_depth",
          "dpll_seconds", "ref_size", "ref_width",
          "w_star", "clo_size", "clo_added", "clo_steps", "clo_seconds"]


def run_cell(n, ratio, writer):
    m = round(ratio * n)
    rng = random.Random(MASTER_SEED + n * 1000 + int(ratio * 100))
    got = tries = timeouts = 0
    agg = dict(refw=0.0, refs=0, nodes=0, dt=0.0, ct=0.0)
    while got < TARGET and tries < MAX_TRIES:
        f = random_ksat(n, m, 3, rng)
        tries += 1
        try:
            r = dpll(f, n, time_limit=DPLL_LIMIT)
        except TimeoutError:
            timeouts += 1
            continue
        if r["sat"]:
            continue
        got += 1
        wres = min_width(f, n, wmax=6)
        w = wres["w"] if wres else -1  # -1 => not refuted within w<=6
        row = dict(n=n, ratio=ratio, m=m, inst=tries,
                   nodes=r["nodes"], decisions=r["decisions"],
                   conflicts=r["conflicts"], props=r["props"],
                   max_depth=r["max_depth"],
                   dpll_seconds=f"{r['seconds']:.4f}",
                   ref_size=r["ref_size"], ref_width=r["ref_width"],
                   w_star=w,
                   clo_size=wres["size"] if wres else "",
                   clo_added=wres["added"] if wres else "",
                   clo_steps=wres["steps"] if wres else "",
                   clo_seconds=f"{wres['seconds']:.4f}" if wres else "")
        writer.writerow(row)
        sys.stdout.flush()
        agg["refw"] += r["ref_width"]; agg["refs"] += r["ref_size"]
        agg["nodes"] += r["nodes"]; agg["dt"] += r["seconds"]
        agg["ct"] += wres["seconds"] if wres else 0.0
    if got:
        print(f"cell n={n} r={ratio}: {got} UNSAT / {tries} tries, "
              f"{timeouts} timeouts, avg refw={agg['refw']/got:.2f} "
              f"avg refs={agg['refs']/got:.0f} avg nodes={agg['nodes']/got:.0f} "
              f"avg dpll_s={agg['dt']/got:.3f} avg clo_s={agg['ct']/got:.3f}",
              flush=True)
    else:
        print(f"cell n={n} r={ratio}: 0 UNSAT / {tries} tries", flush=True)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "results.csv"
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for n in GRID_N:
            for ratio in RATIOS:
                t0 = time.perf_counter()
                run_cell(n, ratio, writer)
                fh.flush()
                print(f"  (cell took {time.perf_counter()-t0:.1f}s)",
                      flush=True)


if __name__ == "__main__":
    main()
