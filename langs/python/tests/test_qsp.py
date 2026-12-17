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
from qsp.intmath import enumerate_to, is_perfect_square, is_probable_prime, isqrt  # noqa: E402
from qsp.primes import (  # noqa: E402
    InMemoryPrimeSource,
    PrimeSource,
    SieveOfEratosthenesPrimeSource,
    first_primes,
)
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
                if "python" in vec.get("known_failures", {}):  # documented algorithmic limit
                    with self.assertRaises(FactorizationFailedError):
                        sieve.factor(n)
                    continue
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
        """Primes are trivial; composites split (non-trivially) or raise FactorizationFailedError."""
        for n in range(2, 600):
            with self.subTest(n=n):
                try:
                    result = self.sieve.factor(n)
                except FactorizationFailedError:
                    self.assertFalse(naive_is_prime(n))
                    continue
                self.assertEqual(result.p * result.q, n)
                self.assertEqual(result.is_trivial, naive_is_prime(n))
                if not result.is_trivial:
                    self.assertTrue(1 < result.p < n and 1 < result.q < n)

    def test_small_odd_semiprime_limits_match_the_reference(self):
        """Pins the reference's behaviour: only these odd semiprimes < 3000 do not split
        (the C# reference returns (N, 1) for each of them)."""
        primes = [p for p in range(3, 1000) if naive_is_prime(p)]
        failures = set()
        for i, p in enumerate(primes):
            for q in primes[i + 1 :]:
                n = p * q
                if n >= 3000:
                    break
                try:
                    self.assertEqual(set(self.sieve.factor(n).factors), {p, q})
                except FactorizationFailedError:
                    failures.add(n)
        self.assertEqual(failures, {69, 785, 1671, 2743})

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
        self.assertEqual(qsp.SPEC_VERSION, 1)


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

    def test_parse_n(self):
        self.assertEqual(cli.parse_n("  42\n"), 42)
        self.assertEqual(cli.parse_n("-5"), -5)


if __name__ == "__main__":
    unittest.main()
