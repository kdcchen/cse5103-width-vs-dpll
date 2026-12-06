# MiniSat: plain DPLL build

Vendored copy of MiniSat (`niklasso/minisat`, the 2.2 code base) plus the
patches that turn it into the plain DPLL solver described in the project
proposal: unit propagation, a fixed variable order and chronological
backtracking, with clause learning, VSIDS, restarts and phase saving
switched off.

## Layout

```
minisat/
  upstream/               pristine upstream sources, never modified
  patches/
    0001-windows-build.patch   memUsedPeak() signature fix for non-Linux hosts
    0002-plain-dpll.patch      the feature switches (core/Solver.{cc,h})
  build.ps1               copy upstream -> build/src, patch, compile
  build/                  generated (git-ignored)
  bin/                    generated executables (git-ignored)
```

## Build (Windows)

Requires a mingw-w64 `g++` with zlib (MSYS2: `pacman -S
mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-zlib`). The compiler is
auto-detected in `C:\msys64\ucrt64\bin`; otherwise pass `-Gxx <path>`.

```
powershell -File minisat/build.ps1           # bin/minisat-plain.exe
powershell -File minisat/build.ps1 -Stock    # bin/minisat-stock.exe (CDCL baseline)
```

The executables are linked statically, so they run without MSYS2 on PATH.
On Linux/macOS the same four sources compile with
`g++ -O2 -std=c++98 -fpermissive -D__STDC_LIMIT_MACROS -D__STDC_CONSTANT_MACROS
-I. minisat/core/Main.cc minisat/core/Solver.cc minisat/utils/Options.cc
minisat/utils/System.cc -lz` after applying the patches.

## What patch 0002 changes

A single compile-time switch `plain_dpll` in `core/Solver.cc` (set it to
`false` to recover stock CDCL behaviour). When true:

1. **VSIDS off** — `pickBranchLit` returns the smallest-index unassigned
   variable; the activity heap, random decisions and user polarity are unused.
2. **Clause learning off** — on conflict the solver no longer calls
   `analyze`/`addClause_`. It backtracks chronologically instead.
3. **Restarts off** — `solve_` calls `search(-1)`, i.e. no conflict budget.
4. **Phase saving off** — `cancelUntil` no longer stores the old polarity.

Chronological backtracking needs one extra piece of state, `dpll_branch`
(new member in `Solver.h`): for each decision level it records whether the
first or the second branch is being explored. A conflict in the first branch
flips the decision variable's polarity and retries the same level; a conflict
in the second branch means the subtree is unsatisfiable, so the level is
abandoned and the parent branch is treated as failed as well. Without this
bookkeeping the solver would retry the same branch forever.

## Validation

`code/verify_verdicts.py` compares the plain build against our Python DPLL on
90 random 3-SAT instances (n = 12..32, ratio 4.5/5.0/6.0):

* **90/90 verdicts agree** (SAT/UNSAT), no timeouts.
* On UNSAT instances MiniSat reports **exactly 2x** the Python decision count,
  because Python counts one decision per search-tree node and then recurses
  into both children, while MiniSat counts each entry into a decision level.
  The two implementations therefore explore identical search trees.
* SAT instances differ in decision counts because the two solvers try
  opposite polarities first, so they find a model along different paths.

## Use in experiments

```
cd code
python run_minisat.py --n 24 --ratio 4.5 --instances 60 --unsat-only --out mini24.csv
python run_minisat.py --n 32 --ratio 5.0 --instances 20 --stock   # CDCL baseline
python verify_verdicts.py --instances 10
```

`run_minisat.py` writes DIMACS to a temporary file, invokes the solver with
`-verb=1` and parses decisions / conflicts / propagations / restarts out of
stdout. SAT is exit code 10, UNSAT is 20. The CSV columns match `results.csv`
where they overlap, so C and Python measurements join per instance.
