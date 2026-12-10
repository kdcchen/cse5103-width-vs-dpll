"""CNF utilities: bitmask clause representation, random 3-SAT generation, DIMACS I/O.

Representation: a clause over n variables is a single int bitmask with 2n bits.
  variable v in 1..n  ->  bit 2*(v-1)   = positive literal +v
                          bit 2*(v-1)+1 = negative literal -v
  empty clause = 0
Masks are Python ints, so any n works; experiments currently go up to n = 36.
"""

import random

def _even_mask(nbits):
    """Bits 0,2,4,... up to n bits; per-call because a fixed 64-bit
    constant misses tautologies above variable 32"""
    k = (nbits + 1) // 2 + 1
    return (4 ** k - 1) // 3

def literal_lit(lit):
    """+v -> 2(v-1)，   -v -> 2(v-1)+1"""
    v = abs(lit)
    sign = 0 if lit > 0 else 1
    return 2 * (v - 1) + sign

def mask_of_clause(lits):
    """lits: iterable of signed ints in DIMACS convention"""
    m = 0
    for lit in lits:
        m |= 1 << literal_lit(lit)
    return m


def clause_of_mask(m):
    """Inverse of mask_of_clause: sorted list of signed ints."""
    out = []
    v = 1
    while m:
        p = m & 0b11
        if p & 0b01:
            out.append(v)
        if p & 0b10:
            out.append(-v)
        m >>= 2
        v += 1
    return out


def width(m):
    return m.bit_count()


def is_tautology(m):
    """True iff some variable appears with both signs."""
    if not m:
        return False
    return bool(m & (m >> 1) & _even_mask(m.bit_length()))


def resolve(c, d, v):
    """Resolvent of c (containing +v) and d (containing -v) on variable v."""
    base = 2 * (v - 1)
    return (c | d) & ~(0b11 << base)


def random_ksat(n, m, k=3, rng=None):
    """Uniform random k-SAT: m distinct clauses, each k distinct variables, random signs.
    random() not choice(): same seed draws differently, would change experiment data."""
    rng = rng or random.Random()
    clauses = set()
    while len(clauses) < m:
        vs = rng.sample(range(1, n + 1), k)
        lits = [v if rng.random() < 0.5 else -v for v in vs]
        clauses.add(mask_of_clause(lits))
    return sorted(clauses)


def to_dimacs(clauses, n):
    lines = [f"p cnf {n} {len(clauses)}"]
    for c in clauses:
        lines.append(" ".join(str(l) for l in clause_of_mask(c)) + " 0")
    return "\n".join(lines) + "\n"


def write_dimacs(clauses, n, path):
    with open(path, "w") as f:
        f.write(to_dimacs(clauses, n))


def read_dimacs(path):
    """Returns (clauses, n). Ignores comment lines starting with 'c'."""
    clauses = []
    n = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("c"):
                continue
            if line.startswith("p"):
                n = int(line.split()[2])
                continue
            lits = [int(x) for x in line.split() if x != "0"]
            if lits:
                clauses.append(mask_of_clause(lits))
    return clauses, n
