"""Unit tests for the vectorized NumPy Spec v3 Quadratic Sieve target."""

from __future__ import annotations

import io
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
VECTORS_PATH = REPO_ROOT / "core" / "vectors" / "semiprimes.json"
STDLIB_PYTHON_DIR = REPO_ROOT / "langs" / "python"

from qsp_numpy import (
    Factorization,
    InvalidInputError,
    Profile,
    QuadraticSieveFactorizer,
    factor,
)
from qsp_numpy.cli import EXIT_INVALID, EXIT_OK, main, run_batch, solve
from qsp_numpy.intmath import is_probable_prime, primes_upto
from qsp_numpy.sieve import (
    LOG_SCALE,
    LOG_SCALE_FALLBACK_BITS,
    gray_code_step_numpy,
    log_scale_for,
    scaled_logs,
    sieve_poly_numpy,
)


def _load_vectors() -> list[dict]:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]


class TestVectorizedPrimitives(unittest.TestCase):
    def test_primes_upto_matches_reference(self) -> None:
        self.assertEqual(primes_upto(0), [])
        self.assertEqual(primes_upto(1), [])
        self.assertEqual(primes_upto(2), [2])
        self.assertEqual(primes_upto(30), [2, 3, 5, 7, 11, 13, 17, 19, 23, 29])
        ps = primes_upto(2000)
        self.assertEqual(len(ps), 303)
        self.assertTrue(all(is_probable_prime(p) for p in ps))

    def test_gray_code_step_numpy_matches_scalar_mod(self) -> None:
        primes = [31, 37, 41, 101, 257, 1009, 4099]
        p_act = np.array(primes, dtype=np.int64)
        s1_init = [0, 36, 20, 50, 256, 0, 4098]
        s2_init = [30, 0, 40, 100, 1, 1008, 0]
        delta_list = [15, 36, 21, 51, 255, 1008, 2050]

        s1 = np.array(s1_init, dtype=np.int64)
        s2 = np.array(s2_init, dtype=np.int64)
        delta = np.array(delta_list, dtype=np.int64)

        # Forward (+) step
        gray_code_step_numpy(s1, s2, p_act, delta, add=True)
        exp1 = [(r + d) % p for r, d, p in zip(s1_init, delta_list, primes)]
        exp2 = [(r + d) % p for r, d, p in zip(s2_init, delta_list, primes)]
        self.assertEqual(s1.tolist(), exp1)
        self.assertEqual(s2.tolist(), exp2)

        # Backward (-) step restores exact initial state
        gray_code_step_numpy(s1, s2, p_act, delta, add=False)
        self.assertEqual(s1.tolist(), s1_init)
        self.assertEqual(s2.tolist(), s2_init)

        # Extra backward (-) step tests wrap-around below 0
        gray_code_step_numpy(s1, s2, p_act, delta, add=False)
        exp1_b = [(r - d) % p for r, d, p in zip(s1_init, delta_list, primes)]
        exp2_b = [(r - d) % p for r, d, p in zip(s2_init, delta_list, primes)]
        self.assertEqual(s1.tolist(), exp1_b)
        self.assertEqual(s2.tolist(), exp2_b)

    def test_sieve_poly_numpy_matches_scalar_across_all_bands(self) -> None:
        # Exercise p == 2, p < p_cut, p_cut <= p < length, and p >= length in one call
        length = 4097
        p_list = [3, 7, 13, 31, 101, 509, 2053, 3001, 4099, 5003]
        lp_list = scaled_logs(p_list, LOG_SCALE)
        p_act = np.array(p_list, dtype=np.int64)
        logs_f64 = np.array(lp_list, dtype=np.float64)
        s1_list = [1, 5, 0, 17, 99, 400, 1200, 2999, 100, 4500]
        s2_list = [2, 2, 12, 14, 2, 109, 853, 2, 3999, 503]
        s1 = np.array(s1_list, dtype=np.int64)
        s2 = np.array(s2_list, dtype=np.int64)
        r2_pos, lp2 = 1, scaled_logs([2], LOG_SCALE)[0]

        # Reference scalar bytearray sieve
        ref = bytearray(length)
        for pos in range(r2_pos, length, 2):
            ref[pos] += lp2
        for p, lp, r1, r2 in zip(p_list, lp_list, s1_list, s2_list):
            for pos in range(r1, length, p):
                ref[pos] += lp
            for pos in range(r2, length, p):
                ref[pos] += lp

        acc = np.empty(length, dtype=np.uint8)
        threshold = 20
        # Split at index 6 (p_list[6] == 2053) so both strided and bincount bands execute
        hits = sieve_poly_numpy(acc, p_list, lp_list, p_act, logs_f64, s1, s2, threshold, r2_pos, lp2, hi_idx=6)
        self.assertEqual(acc.tolist(), list(ref))
        self.assertEqual(hits, [i for i, v in enumerate(ref) if v >= threshold])

    def test_uint8_overflow_safety(self) -> None:
        self.assertEqual(log_scale_for(LOG_SCALE_FALLBACK_BITS - 1), LOG_SCALE)
        self.assertEqual(log_scale_for(LOG_SCALE_FALLBACK_BITS), 1)
        self.assertEqual(log_scale_for(200), 1)
        # At log2_q_ref = 114 with scale=2, max possible sum of log2(p)*2 <= 228 < 255
        self.assertLess(114 * log_scale_for(114), 255)
        # At log2_q_ref = 200 with scale=1, max possible sum <= 200 < 255
        self.assertLess(200 * log_scale_for(200), 255)
        # Verify scaled_logs fits comfortably in uint8
        logs = scaled_logs([2, 3, 29, 10007, 100003], scale=LOG_SCALE)
        arr = np.array(logs, dtype=np.uint8)
        self.assertEqual(arr.tolist(), logs)


class TestGuardsAndInvalid(unittest.TestCase):
    def test_invalid_inputs(self) -> None:
        qs = QuadraticSieveFactorizer()
        for bad in (-10, 0, 1, True, False, "15", 3.5):
            with self.assertRaises(InvalidInputError):
                qs.factor(bad)  # type: ignore[arg-type]

    def test_guards_prime_even_small_square(self) -> None:
        self.assertEqual(factor(2), Factorization(2, 1, 2))
        self.assertEqual(factor(104729), Factorization(104729, 1, 104729))
        self.assertEqual(factor(100), Factorization(100, 2, 50))
        self.assertEqual(factor(97 * 10007), Factorization(97 * 10007, 97, 10007))
        self.assertEqual(factor(1009 * 1009), Factorization(1009 * 1009, 1009, 1009))


class TestConformanceAndParity(unittest.TestCase):
    def test_all_shared_vectors_and_7_counter_parity_vs_stdlib(self) -> None:
        if str(STDLIB_PYTHON_DIR) not in sys.path:
            sys.path.insert(0, str(STDLIB_PYTHON_DIR))
        from qsp.factorizer import QuadraticSieveFactorizer as StdQS
        from qsp.profile import Profile as StdProf

        std_qs = StdQS()
        np_qs = QuadraticSieveFactorizer()

        for vec in _load_vectors():
            raw = vec["n"]
            expected = vec["expect"]
            if expected == "invalid":
                payload, code = solve(raw)
                self.assertEqual(code, EXIT_INVALID, f"vector {vec['id']}")
                self.assertEqual(payload["status"], "invalid", f"vector {vec['id']}")
                continue

            n = int(raw)
            p_std = StdProf()
            r_std = std_qs.factor(n, p_std)
            p_np = Profile()
            r_np = np_qs.factor(n, p_np)

            self.assertEqual(r_np.p * r_np.q, n, f"vector {vec['id']}")
            if expected == "prime":
                self.assertTrue(r_np.is_trivial, f"vector {vec['id']}")
            else:
                self.assertFalse(r_np.is_trivial, f"vector {vec['id']}")
                self.assertGreater(r_np.p, 1)
                self.assertGreater(r_np.q, 1)

            self.assertEqual(
                p_np.counters(),
                p_std.counters(),
                f"7-counter parity mismatch on {vec['id']} (N={raw})",
            )


class TestCliContract(unittest.TestCase):
    def test_single_and_batch_cli(self) -> None:
        payload, code = solve("7944981600001")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(payload["status"], "factored")
        self.assertEqual(int(str(payload["p"])) * int(str(payload["q"])), 7944981600001)
        self.assertIn("stats", payload)

        src = io.StringIO("15\n104729\n7944981600001\n")
        sink = io.StringIO()
        self.assertEqual(run_batch(src, sink), EXIT_OK)
        lines = [json.loads(line) for line in sink.getvalue().strip().splitlines()]
        self.assertEqual([l["status"] for l in lines], ["factored", "prime", "factored"])

    def test_cli_invalid_returns_exit_2(self) -> None:
        buf = io.StringIO()
        old = sys.stdout
        try:
            sys.stdout = buf
            code = main(["not-an-int"])
        finally:
            sys.stdout = old
        self.assertEqual(code, EXIT_INVALID)
        self.assertEqual(json.loads(buf.getvalue())["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
