"""Unit tests for the Python QSP implementation.

Test data comes from core/vectors/*.json (no copies). Run:

    python3 -m unittest discover -s langs/python/tests -v
    QSP_TIER=all python3 -m unittest discover -s langs/python/tests   # + standard vectors
"""

from __future__ import annotations

import contextlib
import io
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import qsp  # noqa: E402
from helpers import load_isqrt_vectors, load_vectors  # noqa: E402
from qsp import cli, factorizer, gf2  # noqa: E402
from qsp.errors import FactorizationFailedError, InvalidInputError  # noqa: E402
from qsp import sieve  # noqa: E402
from qsp.intmath import (  # noqa: E402
    enumerate_to,
    is_perfect_square,
    is_probable_prime,
    isqrt,
    primes_upto,
    smallest_small_factor,
    sqrt_mod_prime,
)
from qsp.primes import (  # noqa: E402
    InMemoryPrimeSource,
    PrimeSource,
    SieveOfEratosthenesPrimeSource,
    first_primes,
)
from qsp.profile import Profile  # noqa: E402
from qsp.types import Factorization, GodelRelation  # noqa: E402

PRIMES_BELOW_100 = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]


def naive_is_prime(n: int) -> bool:
    return n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))


class IntMathTests(unittest.TestCase):
    def test_isqrt_vectors(self):
        for v in load_isqrt_vectors():
            with self.subTest(value=v["value"]):
                if "error" in v:
                    with self.assertRaises(ValueError):
                        isqrt(int(v["value"]))
                else:
                    self.assertEqual(isqrt(int(v["value"])), int(v["isqrt"]))

    def test_isqrt_is_floor_for_large_values(self):
        rnd = random.Random(1)
        for _ in range(200):
            x = rnd.getrandbits(rnd.randint(1, 200))
            r = isqrt(x)
            self.assertLessEqual(r * r, x)
            self.assertLess(x, (r + 1) ** 2)

    def test_is_perfect_square(self):
        squares = {i * i for i in range(200)}
        for n in range(-3, 40000):
            self.assertEqual(is_perfect_square(n), n in squares, n)

    def test_enumerate_to_is_inclusive(self):  # C# ExtensionsTests
        self.assertEqual(list(enumerate_to(0, 4)), [0, 1, 2, 3, 4])
        self.assertEqual(list(enumerate_to(5, 5)), [5])
        self.assertEqual(list(enumerate_to(3, 1)), [])

    def test_is_probable_prime_matches_trial_division(self):
        for n in range(-5, 5000):
            self.assertEqual(is_probable_prime(n), naive_is_prime(n), n)

    def test_is_probable_prime_large(self):
        self.assertTrue(is_probable_prime(2**61 - 1))
        self.assertTrue(is_probable_prime(2**89 - 1))
        self.assertFalse(is_probable_prime((2**31 - 1) * (2**61 - 1)))
        self.assertFalse(is_probable_prime(3215031751))  # strong pseudoprime to bases 2,3,5,7


class PrimeSourceTests(unittest.TestCase):
    def test_first_primes(self):
        self.assertEqual(first_primes(0), [])
        self.assertEqual(first_primes(6), [2, 3, 5, 7, 11, 13])
        self.assertEqual(first_primes(25), PRIMES_BELOW_100)

    def test_in_memory_filters_by_digit_count(self):
        src = InMemoryPrimeSource([2, 3, 11, 13, 101, 7919, 103])
        self.assertEqual(list(src.get_primes(1)), [2, 3])
        self.assertEqual(list(src.get_primes(2)), [11, 13])
        self.assertEqual(list(src.get_primes(3)), [101, 103])
        self.assertEqual(list(src.get_primes(5)), [])

    def test_sieve_source_digit_counts(self):
        src = SieveOfEratosthenesPrimeSource(upper_bound=100_000)
        self.assertEqual(list(src.get_primes(1)), [2, 3, 5, 7])
        self.assertEqual(list(src.get_primes(2)), [p for p in PRIMES_BELOW_100 if p >= 10])
        self.assertEqual(len(list(src.get_primes(3))), 143)
        self.assertEqual(len(list(src.get_primes(4))), 1061)
        self.assertEqual(len(list(src.get_primes(5))), 8363)

    def test_sieve_source_respects_upper_bound(self):
        src = SieveOfEratosthenesPrimeSource(upper_bound=150)
        self.assertEqual(max(src.get_primes(3)), 149)
        self.assertEqual(list(src.get_primes(4)), [])

    def test_sources_satisfy_protocol(self):
        self.assertIsInstance(InMemoryPrimeSource([]), PrimeSource)
        self.assertIsInstance(SieveOfEratosthenesPrimeSource(), PrimeSource)

    def test_semiprimes_from_prime_source_factor(self):  # mirrors the C# console sample
        primes = list(SieveOfEratosthenesPrimeSource(100_000).get_primes(3))[:8]
        for p, q in zip(primes[::2], primes[1::2]):
            with self.subTest(p=p, q=q):
                self.assertEqual(set(qsp.factor(p * q).factors), {p, q})


class TypesTests(unittest.TestCase):
    def test_godel_relation_properties(self):  # C# GodelRelationTests
        rel = GodelRelation(42, 7, (1, 2, 3))
        self.assertEqual((rel.k, rel.r, rel.exponents), (42, 7, (1, 2, 3)))

    def test_godel_relation_value_equality(self):
        self.assertEqual(GodelRelation(1, 2, (3,)), GodelRelation(1, 2, (3,)))

    def test_parity_mask(self):
        self.assertEqual(GodelRelation(0, 0, (1, 2, 3, 0, 5)).parity_mask(), 0b10101)

    def test_factorization_trivial_flag(self):
        self.assertTrue(Factorization(7, 1, 7).is_trivial)
        self.assertFalse(Factorization(15, 3, 5).is_trivial)


class GF2Tests(unittest.TestCase):
    @staticmethod
    def dense(rows: list[int], columns: int) -> list[list[int]]:
        return [[r >> c & 1 for c in range(columns)] for r in rows]

    def test_transpose_parity(self):
        # relation 0: exponents (1,2,3) ; relation 1: (0,1,1)
        self.assertEqual(gf2.transpose_parity([(1, 2, 3), (0, 1, 1)], 3), [0b01, 0b10, 0b11])

    def test_rref_example(self):
        # [1 1 0]    [1 0 1]
        # [0 1 1] -> [0 1 1]
        reduced = gf2.rref([0b011, 0b110], 3)
        self.assertEqual(reduced.pivot_columns, (0, 1))
        self.assertEqual(reduced.rows, (0b101, 0b110))
        self.assertEqual(reduced.free_columns, (2,))
        self.assertEqual(reduced.nullity, 1)
        self.assertEqual(list(gf2.null_space_vectors(reduced)), [0b111])

    def test_rref_handles_zero_rows_and_swaps(self):
        reduced = gf2.rref([0b000, 0b010, 0b001], 3)
        self.assertEqual(reduced.pivot_columns, (0, 1))
        self.assertEqual(reduced.rows, (0b001, 0b010))
        self.assertEqual(reduced.nullity, 1)

    def test_null_space_is_correct_and_complete_on_random_matrices(self):
        rnd = random.Random(7)
        for trial in range(60):
            rows, cols = rnd.randint(1, 8), rnd.randint(2, 10)
            matrix = [rnd.getrandbits(cols) for _ in range(rows)]
            reduced = gf2.rref(matrix, cols)
            vectors = list(gf2.null_space_vectors(reduced))
            self.assertEqual(len(vectors), 2**reduced.nullity - 1)
            self.assertEqual(len(set(vectors)), len(vectors))
            for vec in vectors:
                self.assertNotEqual(vec, 0)
                for row in matrix:
                    self.assertEqual((row & vec).bit_count() % 2, 0, (trial, matrix, vec))

    def test_null_space_enumeration_order_matches_reference(self):
        # no constraints: free columns are 0,1,2; counter bit 0 drives the LAST free column
        reduced = gf2.rref([], 3)
        self.assertEqual(list(gf2.null_space_vectors(reduced)),
                         [0b100, 0b010, 0b110, 0b001, 0b101, 0b011, 0b111])

    def test_wide_nullity_is_not_truncated(self):
        # the C# reference computes 1 << nullity in 32 bits; here nullity 40 is just a big counter
        reduced = gf2.rref([], 40)
        self.assertEqual(reduced.nullity, 40)
        first = next(gf2.null_space_vectors(reduced))
        self.assertEqual(first, 1 << 39)


class StageTests(unittest.TestCase):
    def test_stage1_smoothness_bound(self):
        self.assertEqual(factorizer.smoothness_bound(10403), 6)
        self.assertEqual(factorizer.smoothness_bound(15), 2)
        self.assertEqual(factorizer.smoothness_bound(7944981602881637), 72)
        bounds = [factorizer.smoothness_bound(10**d + 7) for d in range(3, 40, 4)]
        self.assertEqual(bounds, sorted(bounds))

    def test_stage1_bound_survives_astronomical_n(self):
        self.assertGreater(factorizer.smoothness_bound(10**400), 10**6)

    def test_stage2_factor_base(self):
        self.assertEqual(factorizer.build_factor_base(6), [2, 3, 5, 7, 11, 13])

    def test_stage3_relations_are_smooth_and_consistent(self):
        n = 10403
        fb = factorizer.build_factor_base(factorizer.smoothness_bound(n))
        relations = factorizer.find_relations(n, fb, len(fb) + 1)
        self.assertEqual(len(relations), len(fb) + 1)
        ks = [rel.k for rel in relations]
        self.assertEqual(ks, sorted(set(ks)))
        self.assertGreaterEqual(ks[0], isqrt(n))
        for rel in relations:
            self.assertEqual(rel.k * rel.k % n, rel.r)
            product = 1
            for prime, e in zip(fb, rel.exponents):
                product *= prime**e
            self.assertEqual(product, rel.r)

    def test_stage3_known_first_relations(self):
        # N=10403, k=isqrt(N)=101: 101^2 mod 10403 = 10201 = 101^2 -> not 13-smooth; k=102: 1 -> smooth.
        fb = [2, 3, 5, 7, 11, 13]
        first = factorizer.find_relations(10403, fb, 1)[0]
        self.assertEqual((first.k, first.r, first.exponents), (102, 1, (0,) * 6))

    def test_stage3_skips_zero_residues(self):
        # 12 | 6^2, so k=6 gives r=0; the scan must skip it instead of looping forever.
        relations = factorizer.find_relations(12, [2, 3], 1)
        self.assertTrue(all(rel.r != 0 for rel in relations))

    def test_stage3_exhaustion_raises(self):
        with self.assertRaises(FactorizationFailedError):
            factorizer.find_relations(15, [2, 3], 1000)

    def test_stages_4_to_7_produce_congruence_of_squares(self):
        n = 1000036000099  # 1000003 * 1000033; quick enough for the default suite
        bound = factorizer.smoothness_bound(n)
        fb = factorizer.build_factor_base(bound)
        relations = factorizer.find_relations(n, fb, bound + 1)
        checked = 0
        for dep in factorizer.dependencies(relations, bound):
            x, y = factorizer.congruence_of_squares(n, fb, relations, dep)
            self.assertEqual(x * x % n, y * y % n)
            checked += 1
            if checked >= 25:
                break
        self.assertGreater(checked, 0)

    def test_stage6_rejects_non_dependency(self):
        fb = [2, 3]
        rel = GodelRelation(5, 2, (1, 0))
        with self.assertRaises(AssertionError):
            factorizer.congruence_of_squares(15, fb, [rel], 0b1)

    def test_stage7_extract_factor(self):
        self.assertEqual(factorizer.extract_factor(15, 4, 1), 3)  # gcd(3, 15)
        self.assertEqual(factorizer.extract_factor(15, 2, 3), 5)  # gcd(1,15)=1, gcd(5,15)=5
        self.assertIsNone(factorizer.extract_factor(15, 4, 4))  # gcd(0,15)=15, gcd(8,15)=1
        self.assertIsNone(factorizer.extract_factor(15, 4, 11))  # gcd(7,15)=1, gcd(15,15)=15


class FactorizerVectorTests(unittest.TestCase):
    """Every shared vector from core/vectors/semiprimes.json (tier via QSP_TIER)."""

    def test_vectors(self):
        sieve = qsp.QuadraticSieveFactorizer()
        vectors = load_vectors()
        self.assertGreater(len(vectors), 20)
        for vec in vectors:
            with self.subTest(id=vec["id"]):
                if vec["expect"] == "invalid":
                    with self.assertRaises(InvalidInputError):
                        sieve.factor(cli.parse_n(vec["n"]))
                    continue
                n = int(vec["n"])
                self.assertNotIn("known_failures", vec)  # spec v2: every vector is a real PASS
                result = sieve.factor(n)
                self.assertEqual(result.n, n)
                self.assertEqual(result.p * result.q, n)
                if vec["expect"] == "prime":
                    self.assertEqual({result.p, result.q}, {1, n})
                    self.assertTrue(result.is_trivial)
                else:
                    self.assertTrue(1 < result.p < n and 1 < result.q < n, result)
                    if "p" in vec:
                        self.assertEqual({result.p, result.q}, {int(vec["p"]), int(vec["q"])})



class EdgeCaseTests(unittest.TestCase):
    def setUp(self):
        self.sieve = qsp.QuadraticSieveFactorizer()

    def test_invalid_types(self):
        for bad in (None, 15.0, "15", True, False, 1, 0, -15):
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                self.sieve.factor(bad)  # type: ignore[arg-type]

    def test_invalid_input_error_is_a_value_error(self):
        self.assertTrue(issubclass(InvalidInputError, ValueError))
        self.assertTrue(issubclass(FactorizationFailedError, ArithmeticError))

    def test_all_small_n_are_handled(self):
        """Spec v2: primes are trivial and every composite splits non-trivially (no failures)."""
        for n in range(2, 3000):
            with self.subTest(n=n):
                result = self.sieve.factor(n)
                self.assertEqual(result.p * result.q, n)
                self.assertEqual(result.is_trivial, naive_is_prime(n))
                if not result.is_trivial:
                    self.assertTrue(1 < result.p < n and 1 < result.q < n)

    def test_every_small_odd_semiprime_splits(self):
        """v1 could not split 69, 785, 1671, 2743; v2 splits every odd semiprime < 3000."""
        primes = [p for p in range(3, 1000) if naive_is_prime(p)]
        for i, p in enumerate(primes):
            for q in primes[i + 1 :]:
                n = p * q
                if n >= 3000:
                    break
                with self.subTest(n=n):
                    self.assertEqual(set(self.sieve.factor(n).factors), {p, q})

    def test_trial_division_guard(self):
        self.assertEqual(self.sieve.factor(69).factors, (3, 23))
        self.assertEqual(self.sieve.factor(2743).factors, (13, 211))
        self.assertEqual(self.sieve.factor(3 * 1000003).factors, (3, 1000003))

    def test_n_equals_two_is_prime(self):
        self.assertEqual(self.sieve.factor(2).factors, (1, 2))

    def test_odd_composite_with_three_large_primes(self):
        n = 101 * 103 * 107
        result = self.sieve.factor(n)
        self.assertTrue(1 < result.p < n and result.p * result.q == n)

    def test_even_composite_uses_two(self):
        self.assertEqual(self.sieve.factor(6).factors, (2, 3))
        self.assertEqual(self.sieve.factor(100).p, 2)

    def test_perfect_square_returns_root_twice(self):
        self.assertEqual(self.sieve.factor(10201).factors, (101, 101))

    def test_deterministic(self):
        self.assertEqual(self.sieve.factor(1000036000099), self.sieve.factor(1000036000099))

    def test_module_level_factor(self):
        self.assertEqual(set(qsp.factor(10403).factors), {101, 103})

    def test_spec_version_exported(self):
        self.assertEqual(qsp.SPEC_VERSION, 5)


class SpecV2Tests(unittest.TestCase):
    def test_primes_upto(self):
        self.assertEqual(primes_upto(1), [])
        self.assertEqual(primes_upto(100), PRIMES_BELOW_100)
        self.assertEqual(len(primes_upto(10000)), 1229)

    def test_smallest_small_factor(self):
        self.assertEqual(smallest_small_factor(69), 3)
        self.assertEqual(smallest_small_factor(2743), 13)
        self.assertIsNone(smallest_small_factor(101 * 103))
        self.assertIsNone(smallest_small_factor(7))  # p < n only

    def test_sqrt_mod_prime_all_residues(self):
        for p in [3, 5, 7, 11, 13, 17, 41, 97, 193, 257, 7681, 65537, 2**31 - 1]:
            sample = range(p) if p < 300 else range(0, p, max(1, p // 300))
            for a in sample:
                r = sqrt_mod_prime(a, p)
                if r is None:
                    self.assertEqual(pow(a, (p - 1) // 2, p), p - 1, (a, p))  # non-residue
                else:
                    self.assertEqual(r * r % p, a % p, (a, p))

    def test_prime_bound_grows(self):
        self.assertEqual(sieve.prime_bound(101), 30)
        self.assertEqual(sieve.prime_bound(10403), 30)  # < 50d uses Spec v3 formula
        self.assertGreater(sieve.prime_bound(10**21), sieve.prime_bound(10**12))
        self.assertGreater(sieve.prime_bound(10**65), sieve.prime_bound(10**50))
        # Spec v5 crossover at 50 decimal digits
        p49 = sieve.sieve_params(10**48)  # 49 digits
        p50 = sieve.sieve_params(10**49)  # 50 digits
        self.assertEqual(p49.max_sieve_extensions, 1)
        self.assertEqual(p49.lp_multiplier, sieve.LP_MULTIPLIER)
        self.assertEqual(p50.bound, 28000)
        self.assertEqual(p50.max_sieve_extensions, sieve.MAX_SIEVE_EXTENSIONS)

    def test_factor_base_is_legendre_filtered_with_roots(self):
        n = 10403
        primes, roots = sieve.build_factor_base(n, 100)
        self.assertEqual(primes[0], 2)
        for p, r in zip(primes, roots):
            self.assertEqual((r * r - n) % p, 0)
            if p > 2:
                self.assertEqual(pow(n % p, (p - 1) // 2, p), 1)
        for p in primes_upto(100):
            if p > 2 and p not in primes:
                self.assertEqual(pow(n % p, (p - 1) // 2, p), p - 1)

    def test_factor_base_reports_prime_dividing_n(self):
        with self.assertRaises(sieve.FactorFound) as ctx:
            sieve.build_factor_base(1009 * 1013, 1100)
        self.assertEqual(ctx.exception.divisor, 1009)

    def test_log_sieve_finds_every_smooth_value(self):
        import math

        n = 7944981602881637
        primes, roots = sieve.build_factor_base(n, 500)
        logs = sieve.scaled_logs(primes)
        primorial = math.prod(primes)
        m = 2048
        length = 2 * m + 1
        a_target = isqrt(2 * n) // m
        s, lo, hi = sieve.choose_s(primes, a_target)
        a_idx = next(sieve.iter_a_tuples(primes, a_target, s, lo, hi))
        a, b, _, soln1, soln2, _ = sieve._init_a_polynomial(n, m, primes, roots, a_idx)
        c = (b * b - n) // a
        q_ref = max(1, isqrt(n >> 1) * m)
        slack = 4 + 1.1 * math.log2(500)
        threshold = math.ceil(((q_ref.bit_length() - 1) - slack) * sieve.LOG_SCALE)
        hits = sieve._sieve_poly(length, primes, logs, soln1, soln2, threshold)
        truth = [
            i for i in range(length)
            if (qv := abs((a * (i - m) + 2 * b) * (i - m) + c)) > 0
            and sieve._factor_with_cofactor(qv, primes, primorial, 0) is not None
        ]
        self.assertTrue(set(truth) <= set(hits))
        self.assertLess(len(hits), length // 4)  # only a small fraction is trial-factored

    def test_incremental_basis_reports_null_space(self):
        rnd = random.Random(5)
        rows = [rnd.getrandbits(12) for _ in range(40)]
        basis = gf2.IncrementalBasis()
        deps = [d for r in rows if (d := basis.add(r)) is not None]
        self.assertEqual(len(deps) + basis.rank, 40)
        self.assertLessEqual(basis.rank, 12)
        for dep in deps:
            acc = 0
            for j in range(40):
                if dep >> j & 1:
                    acc ^= rows[j]
            self.assertEqual(acc, 0)
        self.assertEqual(len(set(deps)), len(deps))

    def test_incremental_basis_handles_nullity_beyond_31(self):
        basis = gf2.IncrementalBasis()
        deps = [basis.add(0) for _ in range(70)]  # 70 zero vectors: nullity 70, no shift needed
        self.assertTrue(all(d is not None for d in deps))
        self.assertEqual(deps[69], 1 << 69)

    def test_high_nullity_vectors_split(self):
        for n in (3000001570000187, 140739635773439):
            result = qsp.factor(n)
            self.assertEqual(result.p * result.q, n)
            self.assertTrue(1 < result.p < n)

    def test_widening_the_bound_recovers_from_a_tiny_one(self):
        for n in (10403, 14351, 1022117, 100160063, 7944981602881637):
            with self.subTest(n=n):
                d = sieve.sieve_factor(n, bound=3)
                self.assertTrue(1 < d < n and n % d == 0)

    def test_sieve_factor_fails_cleanly_when_budget_exhausted(self):
        old = sieve.MAX_BOUND_DOUBLINGS
        sieve.MAX_BOUND_DOUBLINGS = 1
        try:
            with self.assertRaises(FactorizationFailedError):
                sieve.sieve_factor(7944981602881637, bound=3)
        finally:
            sieve.MAX_BOUND_DOUBLINGS = old

    def test_random_semiprimes_roundtrip(self):
        rnd = random.Random(2026)
        primes = [p for p in primes_upto(60000) if p > 100]
        for _ in range(60):
            p, q = rnd.choice(primes), rnd.choice(primes)
            n = p * q
            with self.subTest(n=n):
                result = qsp.factor(n)
                self.assertEqual(result.p * result.q, n)
                if p != q:
                    self.assertEqual(set(result.factors), {p, q})


class CliTests(unittest.TestCase):
    @staticmethod
    def run_cli(argv: list[str], stdin: str | None = None) -> tuple[int, dict]:
        import json

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            if stdin is None:
                code = cli.main(argv)
            else:
                old, sys.stdin = sys.stdin, io.StringIO(stdin)
                try:
                    code = cli.main(argv)
                finally:
                    sys.stdin = old
        return code, json.loads(out.getvalue())

    def test_factored(self):
        code, out = self.run_cli(["10403"])
        self.assertEqual(code, 0)
        self.assertEqual((out["status"], out["n"]), ("factored", "10403"))
        self.assertEqual({out["p"], out["q"]}, {"101", "103"})
        self.assertIsInstance(out["elapsed_ms"], (int, float))

    def test_stdin(self):
        code, out = self.run_cli([], stdin=" 14351\n")
        self.assertEqual((code, {out["p"], out["q"]}), (0, {"113", "127"}))

    def test_prime(self):
        code, out = self.run_cli(["97"])
        self.assertEqual((code, out["status"], out["p"], out["q"]), (0, "prime", "1", "97"))

    def test_invalid(self):
        for raw in ("abc", "1", "-3", "", "1.5", "1e3", "１２３"):
            with self.subTest(raw=raw):
                code, out = self.run_cli([raw])
                self.assertEqual((code, out["status"]), (2, "invalid"))

    def test_too_many_arguments(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["1", "2"]), 2)

    def test_stats_stage_ms_and_counters(self):
        _, out = self.run_cli(["7944981602881637"])
        stats = out["stats"]
        self.assertEqual(list(stats["stage_ms"]), ["guards", "factor_base", "sieve", "gf2", "extract"])
        self.assertTrue(all(v >= 0 for v in stats["stage_ms"].values()))
        self.assertLessEqual(sum(stats["stage_ms"].values()), out["elapsed_ms"] + 0.5)
        c = stats["counters"]
        self.assertGreater(c["B"], 0)
        self.assertGreater(c["fb_size"], 0)
        self.assertGreaterEqual(c["relations"], c["fb_size"] // 2)
        self.assertGreaterEqual(c["deps_tried"], 1)

    def test_stats_are_zero_when_a_guard_answers(self):
        _, out = self.run_cli(["15"])
        self.assertEqual(
            out["stats"]["counters"],
            {"B": 0, "fb_size": 0, "relations": 0, "deps_tried": 0, "partial_relations": 0, "combined_relations": 0, "polys": 0},
        )
        self.assertEqual([k for k, v in out["stats"]["stage_ms"].items() if v == 0], ["factor_base", "sieve", "gf2", "extract"])

    def test_batch_mode_one_json_line_per_line(self):
        import json

        sink = io.StringIO()
        code = cli.run_batch(io.StringIO("10403\n\nabc\n 97 \n"), sink)
        lines = [json.loads(line) for line in sink.getvalue().splitlines()]
        self.assertEqual(code, 0)
        self.assertEqual([r["status"] for r in lines], ["factored", "invalid", "prime"])
        self.assertEqual({lines[0]["p"], lines[0]["q"]}, {"101", "103"})

    def test_batch_flag_through_main(self):
        import json

        old, sys.stdin = sys.stdin, io.StringIO("14351\n")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = cli.main(["--batch"])
        finally:
            sys.stdin = old
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["status"], "factored")

    def test_parse_n(self):
        self.assertEqual(cli.parse_n("  42\n"), 42)
        self.assertEqual(cli.parse_n("-5"), -5)




def _next_prime(n: int) -> int:
    while not is_probable_prime(n):
        n += 1
    return n


class OneLargePrimeTests(unittest.TestCase):
    N = 1000003 * 1000033  # B = 360 -> LP_bound = 10800 (LP_MULTIPLIER 30)

    def setUp(self):
        import math

        self.math = math
        self.bound = sieve.prime_bound(self.N)
        self.primes, self.roots = sieve.build_factor_base(self.N, self.bound)
        self.primorial = math.prod(self.primes)
        self.limit = sieve.lp_bound(self.bound)

    def scan(self, count: int):
        """Yield (x, Q, exps, c) for every full or partial relation among the first `count` sieve points."""
        x0 = isqrt(self.N) + 1
        for x in range(x0, x0 + count):
            q = x * x - self.N
            found = sieve._factor_with_cofactor(q, self.primes, self.primorial, self.limit)
            if found is not None:
                yield x, q, found[0], found[1]

    def test_lp_bound_never_exceeds_b_squared(self):
        for b in (30, 31, 100, 101, 360, 934, 5000, 60000):
            self.assertEqual(sieve.lp_bound(b), min(b * b, sieve.LP_MULTIPLIER * b))
            self.assertLessEqual(sieve.lp_bound(b), b * b)

    def test_cofactor_is_prime_and_above_bound(self):
        partials = [(x, c) for x, _, _, c in self.scan(20000) if c > 1]
        self.assertTrue(partials)
        for _, c in partials:
            self.assertTrue(is_probable_prime(c))
            self.assertGreater(c, self.bound)
            self.assertLessEqual(c, self.limit)

    def test_slack_units_are_integers_and_scale_with_constants(self):
        from unittest import mock

        units = sieve.lp_slack_units(self.bound)
        self.assertIsInstance(units, int)
        self.assertEqual(units, sieve.LP_SLACK_FACTOR * (self.limit // self.bound).bit_length() * sieve.LOG_SCALE // 100)
        # B = 360, multiplier 100: bit_length(100) = 7 bits -> 7 * LOG_SCALE at 100 %, 75*7*LOG_SCALE//100 at 75 %, 0 at 0 %
        with mock.patch.object(sieve, "LP_MULTIPLIER", 100):
            for factor, expected in ((100, 7 * sieve.LOG_SCALE), (75, 75 * 7 * sieve.LOG_SCALE // 100), (0, 0)):
                with mock.patch.object(sieve, "LP_SLACK_FACTOR", factor):
                    self.assertEqual(sieve.lp_slack_units(360), expected)

    def test_disabled_path_matches_v2(self):
        self.assertEqual(sieve.lp_bound(self.bound, 0), 0)
        self.assertEqual(sieve.lp_slack_units(self.bound, lp_multiplier=0), 0)
        prof = Profile()
        d = sieve.sieve_factor(self.N, profile=prof, lp_multiplier=0)
        self.assertTrue(1 < d < self.N and self.N % d == 0)
        self.assertEqual(prof.partial_relations, 0)
        self.assertEqual(prof.combined_relations, 0)
        for q in range(2, 3000):  # limit 0 accepts only FB-smooth values
            res = sieve._factor_with_cofactor(q, self.primes, self.primorial, 0)
            if res is not None:
                pairs, cof = res
                self.assertEqual(cof, 1)
                prod = self.math.prod(self.primes[i - 1] ** e for i, e in pairs)
                self.assertEqual(prod, q)

    def test_extra_units_lower_the_threshold_only(self):
        primes, roots = sieve.build_factor_base(self.N, self.bound)
        logs = sieve.scaled_logs(primes)
        m = 2048
        length = 2 * m + 1
        b = isqrt(self.N)
        soln1 = [(roots[k] - b + m) % p if p > 2 else ((1 - b + m) & 1) for k, p in enumerate(primes)]
        soln2 = [(-roots[k] - b + m) % p if p > 2 else soln1[k] for k, p in enumerate(primes)]
        q_ref = max(1, isqrt(self.N >> 1) * m)
        slack = 4 + 1.1 * self.math.log2(self.bound)
        t_base = self.math.ceil(((q_ref.bit_length() - 1) - slack) * sieve.LOG_SCALE)
        base = sieve._sieve_poly(length, primes, logs, soln1, soln2, t_base)
        wide = sieve._sieve_poly(length, primes, logs, soln1, soln2, t_base - 7 * sieve.LOG_SCALE)
        self.assertTrue(set(base) <= set(wide))
        t_shifted = self.math.ceil(((q_ref.bit_length() - 1) - (slack + 7)) * sieve.LOG_SCALE)
        shifted = sieve._sieve_poly(length, primes, logs, soln1, soln2, t_shifted)
        self.assertEqual(wide, shifted)

    def test_hub_pairing_k_partials_give_k_minus_1_combined(self):
        hubs: dict[int, sieve.SparseRelation] = {}
        c = 1009
        results = [sieve._pair_partial(self.N, hubs, x, ((1, 1),), c) for x in (10, 11, 12, 13, 14)]
        self.assertIsNone(results[0])
        self.assertEqual(sum(r is not None for r in results), 4)
        self.assertEqual(hubs[c].k, 10)  # the first partial stays the hub
        for r, x in zip(results[1:], (11, 12, 13, 14)):
            self.assertEqual(r.k, 10 * x % self.N)
            self.assertEqual(r.exponents, ((1, 2),))
            self.assertEqual(r.cofactor, c)
        fresh: dict[int, sieve.SparseRelation] = {}
        again = [sieve._pair_partial(self.N, fresh, x, ((1, 1),), c) for x in (10, 11, 12, 13, 14)]
        self.assertEqual(results, again)  # deterministic

    def test_combined_relations_satisfy_congruence(self):
        math = self.math
        hubs: dict[int, sieve.SparseRelation] = {}
        combined: list[sieve.SparseRelation] = []
        for x, _q, pairs, c in self.scan(40000):
            if c > 1:
                rel = sieve._pair_partial(self.N, hubs, x, tuple(pairs), c)
                if rel is not None:
                    combined.append(rel)
        self.assertGreater(len(combined), 10)
        for rel in combined:
            smooth = math.prod(self.primes[i - 1] ** e for i, e in rel.exponents)
            rhs = (rel.cofactor * rel.cofactor * smooth) % self.N
            self.assertEqual(pow(rel.k, 2, self.N), rhs)

    def test_square_pair_with_combined_relations(self):
        hubs: dict[int, sieve.SparseRelation] = {}
        relations: list[sieve.SparseRelation] = []
        basis = gf2.IncrementalBasis()
        tested = 0
        for x, _q, pairs, c in self.scan(60000):
            sp = tuple(pairs)
            rel = sieve.SparseRelation(x, sp) if c == 1 else sieve._pair_partial(self.N, hubs, x, sp, c)
            if rel is None:
                continue
            relations.append(rel)
            dep = basis.add(sieve._parity(rel.exponents))
            if dep is not None:
                tested += 1
                a, b = sieve._square_pair(self.N, self.primes, relations, dep)
                self.assertEqual(a * a % self.N, b * b % self.N)
        self.assertGreater(tested, 0)
        self.assertTrue(any(r.cofactor > 1 for r in relations))

    def test_spec_v4_param_table_and_sparse_merge(self):
        p3 = sieve.sieve_params_for_digits(3)
        p50 = sieve.sieve_params_for_digits(50)
        p52 = sieve.sieve_params_for_digits(52)
        p70 = sieve.sieve_params_for_digits(70)
        p72 = sieve.sieve_params_for_digits(72)
        self.assertEqual(p3.bound, 30)
        self.assertEqual(p50.bound, 28000)
        self.assertEqual(p52.bound, 28000 + ((48000 - 28000) * 2) // 5)
        self.assertEqual(p70.bound, 280000)
        self.assertEqual(p72.bound, ((280000 * 115) // 100 * 115) // 100)
        merged = sieve._merge_sparse(((0, 1), (2, 3), (5, 1)), ((2, 1), (4, 2), (5, 2)))
        self.assertEqual(merged, ((0, 1), (2, 4), (4, 2), (5, 3)))

    def test_profile_counters(self):
        prof = Profile()
        result = factorizer.QuadraticSieveFactorizer().factor(self.N, prof)
        self.assertEqual(result.p * result.q, self.N)
        counters = prof.counters()
        for key in ("B", "fb_size", "relations", "deps_tried", "partial_relations", "combined_relations"):
            self.assertIn(key, counters)
        self.assertLessEqual(counters["combined_relations"], counters["relations"])
        self.assertLessEqual(counters["combined_relations"], counters["partial_relations"])

    def test_factors_semiprimes_of_20_to_25_digits(self):
        for p, q in ((10**10, 3 * 10**10 + 7), (10**11, 7 * 10**11 + 3), (123456789012, 987654321098)):
            p, q = _next_prime(p), _next_prime(q)
            n = p * q
            with self.subTest(digits=len(str(n))):
                result = qsp.factor(n)
                self.assertEqual(result.p * result.q, n)
                self.assertEqual(sorted(result.factors), [p, q])



class SiqsTests(unittest.TestCase):
    """Spec v3 SIQS unit tests: A-tuple selection, Contini Gray-code B updates, -1 sign row, and 1LP+SIQS."""

    N = 1000000000039 * 1000000000061  # 25-digit balanced semiprime

    def test_choose_s_and_a_tuples_are_deterministic_and_distinct(self):
        bound = sieve.prime_bound(self.N)
        primes, _ = sieve.build_factor_base(self.N, bound)
        m = sieve.sieve_half_width(self.N)
        a_target = isqrt(2 * self.N) // m
        s, lo, hi = sieve.choose_s(primes, a_target)
        self.assertGreaterEqual(s, 2)
        tuples1 = [t for _, t in zip(range(20), sieve.iter_a_tuples(primes, a_target, s, lo, hi))]
        tuples2 = [t for _, t in zip(range(20), sieve.iter_a_tuples(primes, a_target, s, lo, hi))]
        self.assertEqual(tuples1, tuples2)
        self.assertEqual(len(set(tuples1)), len(tuples1))
        for t in tuples1:
            self.assertEqual(len(t), s)
            self.assertEqual(list(t), sorted(set(t)))
            self.assertTrue(all(lo <= idx <= hi for idx in t))

    def test_polynomial_identity_and_gray_code_root_updates(self):
        bound = sieve.prime_bound(self.N)
        primes, roots = sieve.build_factor_base(self.N, bound)
        m = sieve.sieve_half_width(self.N)
        a_target = isqrt(2 * self.N) // m
        s, lo, hi = sieve.choose_s(primes, a_target)
        a_idx = next(sieve.iter_a_tuples(primes, a_target, s, lo, hi))
        a, b, b_list, soln1, soln2, b_ainv = sieve._init_a_polynomial(self.N, m, primes, roots, a_idx)
        a_set = set(a_idx)
        seen_b = set()
        num_b = 1 << (s - 1)
        for poly_idx in range(num_b):
            if poly_idx > 0:
                nu = (poly_idx & -poly_idx).bit_length()
                delta_row = b_ainv[nu]
                if ((poly_idx >> nu) & 1) == 0:
                    b -= 2 * b_list[nu]
                    for k in range(1, len(primes)):
                        if soln1[k] < 0:
                            continue
                        p = primes[k]
                        d = delta_row[k]
                        soln1[k] = (soln1[k] + d) % p
                        soln2[k] = (soln2[k] + d) % p
                else:
                    b += 2 * b_list[nu]
                    for k in range(1, len(primes)):
                        if soln1[k] < 0:
                            continue
                        p = primes[k]
                        d = delta_row[k]
                        soln1[k] = (soln1[k] - d) % p
                        soln2[k] = (soln2[k] - d) % p
            seen_b.add(b)
            self.assertEqual((b * b - self.N) % a, 0)
            c = (b * b - self.N) // a
            for x in (-m, -17, 0, 17, m):
                q_val = (a * x + 2 * b) * x + c
                self.assertEqual((a * x + b) ** 2 - self.N, a * q_val)
            # Verify incremental soln1/soln2 match exact modular roots for every prime not dividing A
            for k, p in enumerate(primes):
                if k in a_set:
                    self.assertEqual(soln1[k], -1)
                    continue
                if p == 2:
                    self.assertEqual(soln1[k], (1 - b + m) & 1)
                    continue
                a_inv = pow(a % p, -1, p)
                exp1 = (a_inv * (roots[k] - b) + m) % p
                exp2 = (a_inv * (-roots[k] - b) + m) % p
                self.assertEqual(soln1[k], exp1)
                self.assertEqual(soln2[k], exp2)
        self.assertEqual(len(seen_b), num_b)

    def test_negative_q_sign_row_and_a_factors_in_congruence(self):
        bound = sieve.prime_bound(self.N)
        primes, roots = sieve.build_factor_base(self.N, bound)
        m = sieve.sieve_half_width(self.N)
        a_target = isqrt(2 * self.N) // m
        s, lo, hi = sieve.choose_s(primes, a_target)
        a_idx = next(sieve.iter_a_tuples(primes, a_target, s, lo, hi))
        a, b, _, _, _, _ = sieve._init_a_polynomial(self.N, m, primes, roots, a_idx)
        c = (b * b - self.N) // a
        # At x = 0, Q_poly(0) = C = (B^2 - N) / A < 0 since |B| < A << sqrt(N)
        self.assertLess(c, 0)
        # Verify signed congruence with -1 row and A factors
        self.assertEqual((b * b) % self.N, (a * c) % self.N)

    def test_siqs_factors_30_digit_semiprime_and_records_polys(self):
        p = _next_prime(10**14 + 31337)
        q = _next_prime(3 * 10**14 + 73313)
        n = p * q
        prof = Profile()
        res = factorizer.QuadraticSieveFactorizer().factor(n, prof)
        self.assertEqual(sorted(res.factors), [p, q])
        self.assertGreater(prof.polys, 0)
        self.assertEqual(prof.fb_size, len(sieve.build_factor_base(n, prof.B)[0]) + 1)



    def test_phase3_log_scale_step_down_prevents_uint8_overflow(self):
        self.assertEqual(sieve.LOG_SCALE, 2)
        self.assertEqual(sieve.log_scale_for(0), 2)
        self.assertEqual(sieve.log_scale_for(sieve.LOG_SCALE_FALLBACK_BITS - 1), 2)
        self.assertEqual(sieve.log_scale_for(sieve.LOG_SCALE_FALLBACK_BITS), 1)
        self.assertEqual(sieve.log_scale_for(200), 1)
        # Even a worst-case 114-bit product of distinct primes stays strictly below 256 at scale=2
        bound = sieve.prime_bound(self.N)
        primes, _ = sieve.build_factor_base(self.N, bound)
        logs = sieve.scaled_logs(primes, sieve.log_scale_for(114))
        self.assertTrue(all(0 < v <= 255 for v in logs))
        # Product of smallest distinct primes up to 2^114
        prod = 1
        acc = 0
        for p, lp in zip(primes, logs):
            if prod * p >= (1 << 114):
                break
            prod *= p
            acc += lp
        self.assertLessEqual(acc, 255)

    def test_phase3_sieve_start_index_gates_small_prime_skipping(self):
        primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41]
        # Small-N fallback (s == 0) or bound < SIEVE_SKIP_MIN_BOUND never skips
        self.assertEqual(sieve.sieve_start_index(primes, 1000, 0), 0)
        self.assertEqual(sieve.sieve_start_index(primes, sieve.SIEVE_SKIP_MIN_BOUND - 1, 3), 0)
        # Once s > 0 and bound >= SIEVE_SKIP_MIN_BOUND, skips all p <= SIEVE_SKIP_MAX (29)
        idx = sieve.sieve_start_index(primes, sieve.SIEVE_SKIP_MIN_BOUND, 3)
        self.assertEqual(primes[idx], 31)
        self.assertTrue(all(p <= sieve.SIEVE_SKIP_MAX for p in primes[:idx]))

    def test_phase3_byte_sieve_matches_reference_int_sieve(self):
        bound = sieve.prime_bound(self.N)
        primes, roots = sieve.build_factor_base(self.N, bound)
        m = sieve.sieve_half_width(self.N)
        length = 2 * m + 1
        a_target = isqrt(2 * self.N) // m
        s, lo, hi = sieve.choose_s(primes, a_target)
        a_idx = next(sieve.iter_a_tuples(primes, a_target, s, lo, hi))
        _, _, _, soln1, soln2, _ = sieve._init_a_polynomial(self.N, m, primes, roots, a_idx)
        logs = sieve.scaled_logs(primes, sieve.LOG_SCALE)
        start_k = sieve.sieve_start_index(primes, bound, s)
        threshold = 60
        byte_hits = sieve._sieve_poly(length, primes, logs, soln1, soln2, threshold, start_k)
        # Reference int accumulation
        ref = [0] * length
        for k in range(start_k, len(primes)):
            r1 = soln1[k]
            if r1 < 0:
                continue
            p = primes[k]
            lp = logs[k]
            if p == 2:
                for pos in range(r1, length, 2):
                    ref[pos] += lp
                continue
            for pos in range(r1, length, p):
                ref[pos] += lp
            for pos in range(soln2[k], length, p):
                ref[pos] += lp
        self.assertLessEqual(max(ref), 255)
        self.assertEqual(byte_hits, [i for i, v in enumerate(ref) if v >= threshold])


if __name__ == "__main__":
    unittest.main()
