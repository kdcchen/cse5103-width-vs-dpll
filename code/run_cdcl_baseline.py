"""Third baseline: stock CDCL MiniSat vs the plain-DPLL build.

Instances are generated with the same seeds and the same DPLL pre-filter as
run_experiments.py, so the rows here correspond one-to-one to the rows of
results_ext.csv (the `inst` column is the generation attempt index).

Usage:
  python run_cdcl_baseline.py --ns 24,28,32,36 --out cdcl_baseline.csv
"""
import argparse
import csv
import os
import random
import sys
import time

from cnf import random_ksat
from dpll import dpll
from run_minisat import default_exe, run_instance

MASTER_SEED = 20261031
TARGET = 60
MAX_TRIES = 1000
DPLL_LIMIT = 300

FIELDS = ["n", "ratio", "m", "inst", "py_nodes", "py_decisions",
          "plain_decisions", "plain_seconds",
          "cdcl_decisions", "cdcl_seconds", "cdcl_restarts", "speedup"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ns", default="24,28,32,36")
    ap.add_argument("--ratios", default="4.5,5.0,6.0")
    ap.add_argument("--out", default="cdcl_baseline.csv")
    args = ap.parse_args()

    plain = default_exe(stock=False)
    cdcl = default_exe(stock=True)
    for p in (plain, cdcl):
        if not os.path.exists(p):
            sys.exit("binary not found: %s (run minisat/build.ps1 / -Stock)" % p)

    ns = [int(x) for x in args.ns.split(",")]
    ratios = [float(x) for x in args.ratios.split(",")]

    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for n in ns:
            for ratio in ratios:
                m = round(ratio * n)
                rng = random.Random(MASTER_SEED + n * 1000 + int(ratio * 100))
                got = tries = 0
                t0 = time.perf_counter()
                sp_sum = 0.0
                while got < TARGET and tries < MAX_TRIES:
                    f = random_ksat(n, m, 3, rng)
                    tries += 1
                    try:
                        r = dpll(f, n, time_limit=DPLL_LIMIT)
                    except TimeoutError:
                        continue
                    if r["sat"]:
                        continue
                    got += 1

                    _, psec, pst = run_instance(f, n, plain, timeout=120)
                    _, csec, cst = run_instance(f, n, cdcl, timeout=120)
                    pd = pst.get("decisions") or 0
                    cd = cst.get("decisions") or 0
                    sp = (pd / cd) if cd else float("nan")
                    sp_sum += sp
                    writer.writerow(dict(
                        n=n, ratio=ratio, m=m, inst=tries,
                        py_nodes=r["nodes"], py_decisions=r["decisions"],
                        plain_decisions=pd, plain_seconds="%.4f" % psec,
                        cdcl_decisions=cd, cdcl_seconds="%.4f" % csec,
                        cdcl_restarts=cst.get("restarts", ""),
                        speedup="%.2f" % sp))
                fh.flush()
                print("cell n=%d r=%g: %d UNSAT, mean plain/cdcl decisions "
                      "= %.2fx (%.0fs)"
                      % (n, ratio, got, sp_sum / got if got else float("nan"),
                         time.perf_counter() - t0), flush=True)


if __name__ == "__main__":
    main()
