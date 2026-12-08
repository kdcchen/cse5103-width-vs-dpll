"""Width-w resolution closure (HW7 Q1a) and minimum-width search.

Algorithm (HW7 pseudocode):
  S <- all input clauses (of width <= w)
  repeat: add every resolvent of two clauses in S whose width is <= w
  answer YES (refutable at width w) iff the empty clause is ever derived.

Optimizations (preserve the YES/NO answer and the minimum width exactly):
  - Eager subsumption: a resolvent is dropped if some clause already in S is
    a subset of it; whenever a new clause is added, all its supersets in S
    are removed. Replacing a clause by a subset in any derivation only
    shrinks later resolvents, so completeness at every width is preserved.
  - Semi-naive (worklist) evaluation: a pair of clauses is only examined
    when the younger of the two is processed, not in every round.
  - Tautological resolvents are skipped.

Usage as script:
  python width_search.py --n 16 --ratio 4.26 --wmax 5 --instances 3
"""

import argparse
import random
import time

from cnf import random_ksat, resolve, width, is_tautology


def _lit_indices(c):
    """Yield literal indices li = 2*(v-1) (+v) or 2*(v-1)+1 (-v) set in mask c."""
    i = 0
    while c:
        if c & 1:
            yield i
        c >>= 1
        i += 1


def width_w_closure(clauses, n, w, max_added=None):
    """Run the width-w closure. Returns dict:
      refutable : bool   (empty clause derived)
      size      : int    (peak antichain size of the closure)
      added     : int    (total clauses ever added)
      steps     : int    (worklist pops)
      seconds   : float
    """
    t0 = time.perf_counter()
    S = set()
    H = [set() for _ in range(2 * n)]  # H[li] = clauses in S containing literal li

    def add(c):
        S.add(c)
        for li in _lit_indices(c):
            H[li].add(c)

    def kill(c):
        S.discard(c)
        for li in _lit_indices(c):
            H[li].discard(c)

    def smallest_holders(r):
        best = None
        for li in _lit_indices(r):
            h = H[li]
            if best is None or len(h) < len(best):
                best = h
        return best if best is not None else ()

    def is_subsumed(r):
        for c in smallest_holders(r):
            if c & r == c:  # c subset of r
                return True
        return False

    def subsume_existing(r):
        for d in [d for d in smallest_holders(r) if r & d == r]:
            kill(d)

    added = 0
    worklist = []
    for c in clauses:
        if width(c) > w:          # HW7: S <- input clauses of width <= w
            continue
        if is_subsumed(c):
            continue
        subsume_existing(c)
        add(c)
        worklist.append(c)
        added += 1

    if 0 in S:
        return dict(refutable=True, size=len(S), added=added, steps=0,
                    seconds=time.perf_counter() - t0)
    peak = len(S)
    steps = 0
    while worklist:
        c = worklist.pop()
        steps += 1
        for li in _lit_indices(c):
            v = li // 2 + 1
            opp = H[li + 1] if li % 2 == 0 else H[li - 1]
            for d in list(opp):
                r = resolve(c, d, v)
                if is_tautology(r) or width(r) > w:
                    continue
                if r in S or is_subsumed(r):
                    continue
                subsume_existing(r)
                add(r)
                worklist.append(r)
                added += 1
                if len(S) > peak:
                    peak = len(S)
                if r == 0:
                    return dict(refutable=True, size=peak, added=added,
                                steps=steps, seconds=time.perf_counter() - t0)
        if len(S) > peak:
            peak = len(S)
        if max_added and added > max_added:
            return dict(refutable=False, size=peak, added=added, steps=steps,
                        seconds=time.perf_counter() - t0, aborted=True)
    return dict(refutable=False, size=peak, added=added, steps=steps,
                seconds=time.perf_counter() - t0)


def min_width(clauses, n, wmax=6):
    """Smallest w in [3, wmax] at which the closure refutes; None if none."""
    for w in range(3, wmax + 1):
        stats = width_w_closure(clauses, n, w)
        if stats["refutable"]:
            stats["w"] = w
            return stats
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=16)
    ap.add_argument("--ratio", type=float, default=4.26)
    ap.add_argument("--wmax", type=int, default=5)
    ap.add_argument("--instances", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    m = round(args.ratio * args.n)
    for i in range(args.instances):
        f = random_ksat(args.n, m, 3, rng)
        print(f"--- instance {i}: n={args.n} m={m} ---", flush=True)
        for w in range(3, args.wmax + 1):
            s = width_w_closure(f, args.n, w)
            flag = "REFUTED" if s["refutable"] else "saturated"
            print(f"  w={w}: {flag:9s} peak={s['size']:7d} added={s['added']:7d}"
                  f" steps={s['steps']:7d} time={s['seconds']:.2f}s", flush=True)
            if s["refutable"]:
                break


if __name__ == "__main__":
    main()
