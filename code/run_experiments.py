"""Formal experiment grid: plain DPLL vs width-bounded resolution search.

For each random 3-SAT instance we run plain DPLL first (fast SAT filter).
On UNSAT instances we record DPLL search stats plus the extracted treelike
refutation's size/width, then the width-w closure (HW7 Q1a) at increasing w
to determine the exact minimum refutation width w* and the closure's cost.

Results are appended row-by-row to the output CSV (flushed per row).

Examples:
  python run_experiments.py                          # n=12..24 -> results.csv
  python run_experiments.py --ns 28,32,36 --out results_ext.csv
  python run_experiments.py --ns 24,32 --minisat --out results_ms.csv
"""
import argparse
import csv
import random
import sys
import time

from cnf import random_ksat
from dpll import dpll
from width_search import width_w_closure

TARGET = 60          # UNSAT instances per cell
MAX_TRIES = 1000     # generation attempts per cell
DPLL_LIMIT = 300     # seconds per instance
MASTER_SEED = 20261031
W_CAP = 300000       # abort w>=4 closures after this many added clauses

BASE_FIELDS = ["n", "ratio", "m", "inst",
               "nodes", "decisions", "conflicts", "props", "max_depth",
               "dpll_seconds", "ref_size", "ref_width",
               "w_star", "clo_size", "clo_added", "clo_steps", "clo_seconds"]
MS_FIELDS = ["ms_verdict", "ms_decisions", "ms_seconds"]


def find_min_width(f, n, wmax, cap):
    """Smallest w in [3, wmax] whose closure refutes; None if none.

    w=3 is always run uncapped (it is cheap). Wider closures are capped: once
    one aborts, every larger w only gets worse, so the instance is reported as
    unresolved rather than burning minutes.
    """
    for w in range(3, wmax + 1):
        s = width_w_closure(f, n, w, max_added=None if w == 3 else cap)
        if s["refutable"]:
            s["w"] = w
            return s
        if s.get("aborted"):
            return None
    return None


def run_cell(n, ratio, writer, args, ms_exe):
    m = round(ratio * n)
    rng = random.Random(MASTER_SEED + n * 1000 + int(ratio * 100))
    got = tries = timeouts = 0
    agg = dict(refw=0.0, refs=0, nodes=0, dt=0.0, ct=0.0)
    t0 = time.perf_counter()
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

        wres = find_min_width(f, n, args.wmax, args.w_cap)
        w = wres["w"] if wres else -1     # -1 => not resolved at width <= wmax
        row = dict(n=n, ratio=ratio, m=m, inst=tries,
                   nodes=r["nodes"], decisions=r["decisions"],
                   conflicts=r["conflicts"], props=r["props"],
                   max_depth=r["max_depth"],
                   dpll_seconds="%.4f" % r["seconds"],
                   ref_size=r["ref_size"], ref_width=r["ref_width"],
                   w_star=w,
                   clo_size=wres["size"] if wres else "",
                   clo_added=wres["added"] if wres else "",
                   clo_steps=wres["steps"] if wres else "",
                   clo_seconds="%.4f" % wres["seconds"] if wres else "")

        if ms_exe:
            from run_minisat import run_instance
            verdict, secs, stats = run_instance(f, n, ms_exe, timeout=120)
            row["ms_verdict"] = verdict
            row["ms_decisions"] = stats.get("decisions", "")
            row["ms_seconds"] = "%.4f" % secs

        writer.writerow(row)
        agg["refw"] += r["ref_width"]
        agg["refs"] += r["ref_size"]
        agg["nodes"] += r["nodes"]
        agg["dt"] += r["seconds"]
        agg["ct"] += wres["seconds"] if wres else 0.0
        if got % 20 == 0:
            print("  %d/%d UNSAT (tries=%d, %.0fs)"
                  % (got, TARGET, tries, time.perf_counter() - t0), flush=True)
    if got:
        print("cell n=%d r=%g: %d UNSAT / %d tries, %d timeouts, "
              "avg refw=%.2f avg refs=%.0f avg nodes=%.0f "
              "avg dpll_s=%.4f avg clo_s=%.4f (%.0fs)"
              % (n, ratio, got, tries, timeouts,
                 agg["refw"] / got, agg["refs"] / got, agg["nodes"] / got,
                 agg["dt"] / got, agg["ct"] / got,
                 time.perf_counter() - t0), flush=True)
    else:
        print("cell n=%d r=%g: 0 UNSAT / %d tries" % (n, ratio, tries),
              flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ns", default="12,16,20,24")
    ap.add_argument("--ratios", default="4.5,5.0,6.0")
    ap.add_argument("--wmax", type=int, default=6)
    ap.add_argument("--w-cap", type=int, default=W_CAP)
    ap.add_argument("--minisat", action="store_true",
                    help="also record plain-DPLL MiniSat cost per instance")
    ap.add_argument("--out", default="results.csv")
    args = ap.parse_args()

    ns = [int(x) for x in args.ns.split(",")]
    ratios = [float(x) for x in args.ratios.split(",")]

    ms_exe = None
    if args.minisat:
        from run_minisat import default_exe
        import os
        ms_exe = default_exe(stock=False)
        if not os.path.exists(ms_exe):
            sys.exit("binary not found: %s (run minisat/build.ps1)" % ms_exe)

    fields = BASE_FIELDS + (MS_FIELDS if args.minisat else [])
    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for n in ns:
            for ratio in ratios:
                run_cell(n, ratio, writer, args, ms_exe)
                fh.flush()


if __name__ == "__main__":
    main()
