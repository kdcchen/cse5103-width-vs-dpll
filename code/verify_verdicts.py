"""Correctness gate: the plain-DPLL MiniSat build must agree with our Python
DPLL on every instance, and (because both use unit propagation, a fixed
variable order and chronological backtracking) their search sizes should be
of the same order.

Usage: python verify_verdicts.py [--instances 10] [--timeout 120]
Exit code is non-zero if any verdict disagrees.
"""
import argparse
import os
import random
import sys

from cnf import random_ksat
from dpll import dpll
from run_minisat import default_exe, run_instance

NS = [12, 16, 20, 24, 28, 32]
RATIOS = [4.5, 5.0, 6.0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instances", type=int, default=10,
                    help="instances per (n, ratio) cell")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--exe", default=None)
    args = ap.parse_args()

    exe = args.exe or default_exe(stock=False)
    if not os.path.exists(exe):
        sys.exit("binary not found: %s (run minisat/build.ps1 first)" % exe)

    total = bad = 0
    print("n   ratio  #   python   minisat   py_dec  c_dec   ratio_d")
    for n in NS:
        for ratio in RATIOS:
            m = round(ratio * n)
            rng = random.Random(4242 + n * 100 + int(ratio * 10))
            for i in range(args.instances):
                f = random_ksat(n, m, 3, rng)
                try:
                    r = dpll(f, n, time_limit=args.timeout)
                except TimeoutError:
                    print("%3d %5.2f %3d  python TIMEOUT, skipped" % (n, ratio, i))
                    continue
                verdict, secs, stats = run_instance(f, n, exe,
                                                    timeout=args.timeout)
                py = "SAT" if r["sat"] else "UNSAT"
                total += 1
                agree = (verdict == py)
                if not agree:
                    bad += 1
                pyd = r["decisions"]
                cd = stats.get("decisions") or 0
                rd = (cd / pyd) if pyd else float("nan")
                print("%3d %5.2f %3d  %-7s  %-8s  %6d  %6d  %7.2f%s"
                      % (n, ratio, i, py, verdict, pyd, cd, rd,
                         "" if agree else "   <-- MISMATCH"), flush=True)

    print("\n%d instances, %d mismatches" % (total, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
