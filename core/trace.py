#!/usr/bin/env python3
"""Emit step-by-step traces of the real Python QSP implementation for the web dashboard.

Replays the v1 reference stages of langs/python/qsp (same mathematics as spec_version 2)
on a few representative semiprimes and records every
stage — bound B and relation target M, factor base (with quadratic-residue flag), the smooth
relations as they are discovered, the GF(2) elimination (parity matrix, per-column pivot steps,
RREF, pivot/free columns, null-space basis) and the (X, Y) square pairs with their gcds — to
metrics/traces.json. The dashboard's Algorithm page only *replays* this file; it never solves.

  python3 core/trace.py                      # default semiprimes -> metrics/traces.json
  python3 core/trace.py 15347 90283          # custom list
  python3 core/trace.py --out /tmp/t.json

Every number that can exceed 2^53 is a decimal string. Stage numbers match core/spec/algorithm.md.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import itertools
import json
import math
import subprocess
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
sys.path.insert(0, str(ROOT / "langs" / "python"))

from qsp import SPEC_VERSION, first_primes  # noqa: E402
from qsp import factorizer as qs  # noqa: E402
from qsp import gf2  # noqa: E402
from qsp.intmath import isqrt  # noqa: E402

TRACE_SCHEMA_VERSION = 1
DEFAULT_NS = [119, 99301, 50203957, 10002200057, 62400206200153]
MAX_DEPS = 64  # first dependencies (spec order) recorded in addition to every basis vector
SEARCH_LIMIT = 20000  # dependencies tried when looking for the first splitting one


def legendre(a: int, p: int) -> int:
    """(a/p) for odd prime p; Kronecker rule for p == 2 (N odd)."""
    if p == 2:
        return 1 if a % 8 in (1, 7) else -1
    a %= p
    if a == 0:
        return 0
    return 1 if pow(a, (p - 1) // 2, p) == 1 else -1


def eliminate_with_steps(matrix: list[int], rows: int, cols: int) -> tuple[list[int], list[dict], list[list[int]]]:
    """Stage 5a, logged per column. Same pivot rule as qsp.gf2.rref; returns (all rows, steps)."""
    m = list(matrix)
    steps: list[dict] = []
    frames = [list(m)]  # frames[s] = matrix after s columns have been processed
    r = 0
    for col in range(cols):
        pivot = next((i for i in range(r, rows) if m[i] >> col & 1), None) if r < rows else None
        if pivot is None:
            steps.append({"col": col, "pivot_row": -1, "swap_from": -1, "cleared": []})
            frames.append(list(m))
            continue
        swap_from = -1
        if pivot != r:
            m[r], m[pivot] = m[pivot], m[r]
            swap_from = pivot
        cleared = []
        for i in range(rows):
            if i != r and m[i] >> col & 1:
                m[i] ^= m[r]
                cleared.append(i)
        steps.append({"col": col, "pivot_row": r, "swap_from": swap_from, "cleared": cleared})
        frames.append(list(m))
        r += 1
    return m, steps, frames


def row_str(row: int, cols: int) -> str:
    return "".join("1" if row >> j & 1 else "0" for j in range(cols))


def dependency(reduced: gf2.Rref, i: int) -> int:
    """Spec 5c: dependency number i as a bitset (same arithmetic as gf2.null_space_vectors)."""
    vec = 0
    bits = i
    for col in reversed(reduced.free_columns):
        if bits & 1:
            vec |= 1 << col
        bits >>= 1
    for row, pivot_col in zip(reduced.rows, reduced.pivot_columns):
        if (row & vec).bit_count() & 1:
            vec |= 1 << pivot_col
    return vec


def indices(bitset: int) -> list[int]:
    out, j = [], 0
    while bitset >> j:
        if bitset >> j & 1:
            out.append(j)
        j += 1
    return out


def pair_record(n, fb, relations, reduced, i):
    vec = dependency(reduced, i)
    sel = indices(vec)
    x, y = qs.congruence_of_squares(n, fb, relations, vec)
    g_minus, g_plus = math.gcd(abs(x - y), n), math.gcd(x + y, n)
    factors = None
    if g_minus not in (1, n):
        factors = [g_minus, n // g_minus]
    elif g_plus not in (1, n):
        factors = [n // g_plus, g_plus]
    sums = [sum(relations[j].exponents[c] for j in sel) for c in range(len(fb))]
    return {
        "dep_index": i,
        "basis": [b for b in range(reduced.nullity) if i >> b & 1],
        "relations": sel,
        "summed_exponents": sums,
        "all_even": all(s % 2 == 0 for s in sums),
        "X": str(x),
        "Y": str(y),
        "x2_mod_n": str(x * x % n),
        "y2_mod_n": str(y * y % n),
        "congruent": x * x % n == y * y % n,
        "gcd_minus": str(g_minus),
        "gcd_plus": str(g_plus),
        "trivial": factors is None,
        "factors": None if factors is None else [str(f) for f in factors],
    }


def trace(n: int, vector_id: str | None = None) -> dict:
    # stages 1-2
    b = qs.smoothness_bound(n)
    fb = qs.build_factor_base(b)
    assert fb == first_primes(b)
    m_target = b + 1
    # stage 3
    relations = qs.find_relations(n, fb, m_target)
    base = isqrt(n)
    # stage 4-5
    rows = len(fb)
    cols = len(relations)
    matrix = gf2.transpose_parity([r.exponents for r in relations], rows)
    reduced = gf2.rref(matrix, cols)
    full, steps, frames = eliminate_with_steps(matrix, rows, cols)
    assert tuple(full[: reduced.rank]) == reduced.rows, "step log disagrees with qsp.gf2.rref"
    assert [s["col"] for s in steps if s["pivot_row"] >= 0] == list(reduced.pivot_columns)
    nullity = reduced.nullity
    total_deps = (1 << nullity) - 1

    # cross-check the first few dependencies against the library's own enumeration
    for i, vec in enumerate(itertools.islice(gf2.null_space_vectors(reduced), 32), start=1):
        assert vec == dependency(reduced, i)

    # first dependency (spec order) that splits N, found with the real stage 6-7 functions
    first_split = None
    for i in range(1, min(total_deps, SEARCH_LIMIT) + 1):
        x, y = qs.congruence_of_squares(n, fb, relations, dependency(reduced, i))
        if qs.extract_factor(n, x, y) is not None:
            first_split = i
            break

    wanted = sorted({1 << j for j in range(nullity)} | set(range(1, min(total_deps, MAX_DEPS) + 1)) | ({first_split} if first_split else set()))
    pairs = [pair_record(n, fb, relations, reduced, i) for i in wanted]
    factors = None
    if first_split:
        factors = sorted(next(p["factors"] for p in pairs if p["dep_index"] == first_split), key=int)

    basis = []
    free = list(reduced.free_columns)
    for j in range(nullity):
        i = 1 << j
        vec = dependency(reduced, i)
        sel = indices(vec)
        sums = [sum(relations[r].exponents[c] for r in sel) for c in range(len(fb))]
        basis.append(
            {
                "name": f"v{j + 1}",
                "dep_index": i,
                "free_column": free[len(free) - 1 - j],
                "relations": sel,
                "summed_exponents": sums,
                "all_even": all(s % 2 == 0 for s in sums),
            }
        )

    used = [sum(1 for r in relations if r.exponents[c]) for c in range(len(fb))]
    fb_rows = []
    for c, p in enumerate(fb):
        leg = legendre(n, p)
        fb_rows.append({"p": p, "legendre": leg, "qr": leg == 1, "kept_by_qr_filter": leg != -1 or p == 2, "relations_using": used[c]})

    scanned = relations[-1].k - base + 1
    return {
        "id": vector_id or f"n-{n}",
        "n": str(n),
        "digits": len(str(n)),
        "bits": n.bit_length(),
        "p": str(factors[0]) if factors else None,
        "q": str(factors[1]) if factors else None,
        "sqrt_n": str(base),
        "sqrt_n_ceil": str(base if base * base == n else base + 1),
        "B": b,
        "M": m_target,
        "bound_formula": "trunc(1.25 * (e^sqrt(ln N * ln ln N))^(sqrt(2)/4))",
        "factor_base": fb_rows,
        "target_relations": m_target,
        "sieve": {
            "start": "isqrt(N)",
            "scanned": scanned,
            "relations_found": cols,
            "hit_rate": cols / scanned,
            "unused_columns": sum(1 for u in used if u == 0),
            "non_qr_columns": sum(1 for r in fb_rows if not r["kept_by_qr_filter"]),
            # relations that would survive a (N/p) != -1 factor-base filter (no exponent on a cut prime)
            "qr_compatible_relations": sum(
                1 for r in relations if all(e == 0 for e, row in zip(r.exponents, fb_rows) if not row["kept_by_qr_filter"])
            ),
        },
        "relations": [
            {
                "index": j,
                "x": str(r.k),
                "offset": r.k - base,
                "m": r.k * r.k // n,
                "q": str(r.r),
                "exponents": list(r.exponents),
                "parity": [e & 1 for e in r.exponents],
            }
            for j, r in enumerate(relations)
        ],
        "elimination": {
            "rows": rows,
            "cols": cols,
            "parity_matrix": [row_str(row, cols) for row in matrix],
            "steps": steps,
            # frame s+1 = frame s with these [row, "0/1 string"] replacements (frame 0 is parity_matrix)
            "frame_deltas": [
                [[i, row_str(b, cols)] for i, (a, b) in enumerate(zip(f0, f1)) if a != b]
                for f0, f1 in itertools.pairwise(frames)
            ],
            "rref": [row_str(row, cols) for row in full],
            "rank": reduced.rank,
            "nullity": nullity,
            "pivot_columns": list(reduced.pivot_columns),
            "free_columns": free,
            "null_space": basis,
        },
        "dependencies_total": total_deps,
        "first_split_dep": first_split,
        "square_pairs": pairs,
        "outcome": "factored" if first_split else "failed",
    }


def git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("n", nargs="*", type=int, help="odd non-square composites (default: a curated set)")
    ap.add_argument("--out", default=str(ROOT / "metrics" / "traces.json"))
    args = ap.parse_args()
    ns = args.n or DEFAULT_NS
    traces = [trace(n) for n in ns]
    doc = {
        "schema_version": TRACE_SCHEMA_VERSION,
        "spec_version": SPEC_VERSION,
        "generator": "core/trace.py (langs/python)",
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "traces": traces,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    for t in traces:
        e = t["elimination"]
        print(f"N={t['n']:>15}  B={t['B']:<3} M={t['M']:<3} scanned={t['sieve']['scanned']:<7} rank={e['rank']} nullity={e['nullity']} -> {t['p']} x {t['q']}")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0 if all(t["outcome"] == "factored" for t in traces) else 1


if __name__ == "__main__":
    sys.exit(main())
