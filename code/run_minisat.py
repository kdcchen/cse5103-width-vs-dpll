"""Run the vendored MiniSat binary on random 3-SAT instances.

The binary is either the plain-DPLL build (clause learning, VSIDS, restarts
and phase saving switched off) or the stock CDCL build; pass --stock for the
latter. Instances are written to a temporary DIMACS file, the solver is run
with -verb=1, and its search statistics are parsed out of stdout.

Output CSV columns match results.csv where they overlap (n, ratio, m, inst),
so the C and Python measurements can be joined per instance.

Usage:
  python run_minisat.py --n 24 --ratio 4.5 --instances 60 --out mini24.csv
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile
import time

from cnf import random_ksat, write_dimacs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FIELDS = ["n", "ratio", "m", "inst", "verdict", "seconds",
          "decisions", "conflicts", "propagations", "restarts"]


def default_exe(stock):
    name = "minisat-stock.exe" if stock else "minisat-plain.exe"
    return os.path.join(ROOT, "minisat", "bin", name)


def parse_stats(text):
    out = {}
    for key, pat in (("decisions", r"^decisions\s+:\s+(\d+)"),
                     ("conflicts", r"^conflicts\s+:\s+(\d+)"),
                     ("propagations", r"^propagations\s+:\s+(\d+)"),
                     ("restarts", r"^restarts\s+:\s+(\d+)")):
        m = re.search(pat, text, re.M)
        out[key] = int(m.group(1)) if m else ""
    return out


def run_instance(clauses, n, exe, timeout=300):
    """Returns (verdict, seconds, stats). verdict in SAT/UNSAT/ERROR/TIMEOUT."""
    fd, path = tempfile.mkstemp(suffix=".cnf")
    os.close(fd)
    try:
        write_dimacs(clauses, n, path)
        t0 = time.perf_counter()
        try:
            p = subprocess.run([exe, "-verb=1", path], capture_output=True,
                               text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "TIMEOUT", time.perf_counter() - t0, {}
        dt = time.perf_counter() - t0
        verdict = {10: "SAT", 20: "UNSAT"}.get(p.returncode, "ERROR")
        return verdict, dt, parse_stats(p.stdout)
    finally:
        os.remove(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--ratio", type=float, required=True)
    ap.add_argument("--instances", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--exe", default=None)
    ap.add_argument("--stock", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--unsat-only", action="store_true",
                    help="keep generating until --instances UNSAT instances")
    ap.add_argument("--max-tries", type=int, default=2000,
                    help="generation cap when --unsat-only is used, so a "
                         "low ratio (nearly all SAT) cannot loop forever")
    args = ap.parse_args()

    exe = args.exe or default_exe(args.stock)
    if not os.path.exists(exe):
        sys.exit("binary not found: %s (run minisat/build.ps1 first)" % exe)

    import random
    rng = random.Random(args.seed + args.n * 1000 + int(args.ratio * 100))
    m = round(args.ratio * args.n)

    out = open(args.out, "w", newline="") if args.out else None
    writer = csv.DictWriter(out or sys.stdout, fieldnames=FIELDS)
    writer.writeheader()

    kept = tried = 0
    if args.unsat_only:
        while kept < args.instances and tried < args.max_tries:
            f = random_ksat(args.n, m, 3, rng)
            tried += 1
            verdict, secs, stats = run_instance(f, args.n, exe)
            if verdict != "UNSAT":
                continue
            _emit(writer, out, args.n, args.ratio, m, tried, verdict, secs, stats)
            kept += 1
        if kept < args.instances:
            print("WARNING: only %d/%d UNSAT after %d tries at n=%d r=%.2f"
                  % (kept, args.instances, tried, args.n, args.ratio),
                  file=sys.stderr)
    else:
        while tried < args.instances:
            f = random_ksat(args.n, m, 3, rng)
            tried += 1
            verdict, secs, stats = run_instance(f, args.n, exe)
            _emit(writer, out, args.n, args.ratio, m, tried, verdict, secs, stats)
            kept += 1
    if out:
        out.close()


def _emit(writer, fh, n, ratio, m, inst, verdict, secs, stats):
    row = dict(n=n, ratio=ratio, m=m, inst=inst,
               verdict=verdict, seconds="%.4f" % secs)
    row.update(stats)
    writer.writerow(row)
    if fh is not None:
        fh.flush()
    print("n=%d r=%.2f #%d %s decisions=%s %.3fs"
          % (n, ratio, inst, verdict, stats.get("decisions"), secs),
          file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
