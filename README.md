# Width-bounded resolution search vs DPLL

Empirical comparison, on random 3-SAT, of the exact minimum resolution
refutation width w* (HW7 width-w closure) against the width/size of the
treelike refutation extracted from a plain DPLL search (HW6), plus the search
cost of each method and a CDCL baseline.

## Layout

```
code/                     Python sources, result CSVs
  cnf.py                  bitmask clauses, random 3-SAT, DIMACS I/O
  dpll.py                 plain DPLL + treelike refutation extraction
  width_search.py         width-w closure (HW7 Q1a), minimum-width search
  run_experiments.py      main experiment driver -> results CSV
  run_minisat.py          run the MiniSat binary, parse its search stats
  run_cdcl_baseline.py    plain DPLL vs stock CDCL on identical instances
  verify_verdicts.py      correctness gate: MiniSat vs Python verdicts
  make_figures.py         fig1_quality.png, fig2_cost.png
  summarize.py            per-cell Markdown tables from the CSVs
  test_correctness.py     brute-force and invariant checks
  test_proof.py           node-by-node refutation verification
  sweep_ratio.py, run_proto.py, proto_scale.py
                          early exploratory scripts, superseded by
                          run_experiments.py; kept for reference only
minisat/                  vendored MiniSat 2.2, patches, build script
                          (see minisat/README.md)
results.csv               n = 12, 16, 20, 24   (60 UNSAT per cell)
results_ext.csv           n = 28, 32, 36       (60 UNSAT per cell)
cdcl_baseline.csv         n = 24, 28, 32, 36, plain vs CDCL decisions
fig1_quality.png          refutation width and size vs the optimum
fig2_cost.png             DPLL nodes and closure size vs n
```

## Reproduce

Python 3.11+ with matplotlib for the figures. From `code/`:

```powershell
# 1. result tables (about 40 s and 270 s respectively)
python run_experiments.py --out results.csv
python run_experiments.py --ns 28,32,36 --out results_ext.csv

# 2. MiniSat cross-check and CDCL baseline (needs the binaries, see below)
python verify_verdicts.py --instances 5
python run_cdcl_baseline.py --ns 24,28,32,36 --out cdcl_baseline.csv

# 3. figures and summary tables
python make_figures.py results.csv results_ext.csv --out .. --cdcl cdcl_baseline.csv
python summarize.py results.csv results_ext.csv --cdcl cdcl_baseline.csv

# 4. correctness tests
python test_correctness.py
python test_proof.py
```

MiniSat binaries (only needed for steps 2 and the cross-check):

```powershell
powershell -File minisat/build.ps1           # plain DPLL build
powershell -File minisat/build.ps1 -Stock    # CDCL baseline
```

Instance generation is seeded (`MASTER_SEED = 20261031`, seed per cell =
`MASTER_SEED + n*1000 + int(ratio*100)`), and every cell keeps generating until
it has 60 UNSAT instances, so re-running a command reproduces the same rows.

## Method notes

* Every generated clause has exactly three distinct variables, so w(phi) = 3
  and any refutation has width >= 3; starting the minimum-width search at
  w = 3 therefore gives the exact optimum, not a lower bound.
* Cost is reported as search nodes / generated clauses, not wall-clock:
  invoking the C solver costs about 45 ms of process startup per instance,
  which would dominate any timing comparison with the in-process Python DPLL.
* Clause masks are arbitrary-precision Python ints. Tautology detection must
  not use a fixed 64-bit even-bit constant; see `test_correctness.py` step 4.
