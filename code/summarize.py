"""Summarise experiment CSVs into per-cell tables (Markdown on stdout).

  python summarize.py results.csv results_ext.csv
  python summarize.py results.csv results_ext.csv --cdcl cdcl_baseline.csv

The first form prints the proof-quality and cost table used in the report and
slides; --cdcl adds the plain-DPLL vs CDCL decision-count comparison.
Numbers are recomputed from the raw rows, so tables never drift from the data.
"""
import argparse
import csv
import math
from collections import defaultdict


def load(paths):
    agg = defaultdict(list)
    for p in paths:
        with open(p) as fh:
            for r in csv.DictReader(fh):
                agg[(int(r["n"]), float(r["ratio"]))].append(r)
    return agg


def col(rows, name, f=float):
    vals = [f(r[name]) for r in rows if r.get(name) not in ("", None)]
    return sum(vals) / len(vals) if vals else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--cdcl", default=None)
    args = ap.parse_args()

    agg = load(args.csv)
    wdist = defaultdict(int)
    for rows in agg.values():
        for r in rows:
            wdist[r.get("w_star", "?")] += 1

    print("| n | ratio | instances | DPLL ref width | log2(ref size) | "
          "DPLL nodes | clauses added (w=3) | w* |")
    print("|---|---|---|---|---|---|---|---|")
    for (n, ratio) in sorted(agg):
        rows = agg[(n, ratio)]
        ws = sorted({r["w_star"] for r in rows})
        print("| %d | %g | %d | %.2f | %.2f | %.1f | %.0f | %s |"
              % (n, ratio, len(rows),
                 col(rows, "ref_width"),
                 col(rows, "ref_size", lambda s: math.log2(float(s))),
                 col(rows, "nodes"),
                 col(rows, "clo_added"),
                 ", ".join(ws)))
    print("\nw* distribution over all %d rows: %s"
          % (sum(wdist.values()), dict(wdist)))

    if args.cdcl:
        cagg = load([args.cdcl])
        print("\n| n | ratio | instances | plain DPLL decisions | "
              "CDCL decisions | plain/CDCL |")
        print("|---|---|---|---|---|---|")
        for (n, ratio) in sorted(cagg):
            rows = cagg[(n, ratio)]
            pd = col(rows, "plain_decisions")
            cd = col(rows, "cdcl_decisions")
            sp = col(rows, "speedup")
            print("| %d | %g | %d | %.1f | %.1f | %.2fx |"
                  % (n, ratio, len(rows), pd, cd, sp))


if __name__ == "__main__":
    main()
