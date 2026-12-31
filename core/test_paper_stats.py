#!/usr/bin/env python3
import contextlib
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paper_stats as p


def fixture():
    counters = {k: 1 for k in p.COUNTERS}
    doc = {
        "schema_version": 3, "repeats": 2, "seeds": [1], "timeout_s": 40,
        "tiers": [{"from": 12, "to": 55, "per_digit": 1, "trim": 0}],
        "vectors": [{"id": f"{d}d-1", "digits": d, "counters": dict(counters)} for d in (12, 13, 55)],
        "languages": {},
    }
    for name, family, factor in ((p.REFERENCE, "c", 1), ("python-pypy3", "python", 2)):
        runs = []
        for r in range(2):
            rows = []
            for v in doc["vectors"]:
                t = v["digits"] * factor * (r + 1)
                rows.append({"id": v["id"], "status": "ok", "elapsed_ms": t, "wall_ms": t + 0.1,
                             "cpu_ms": t, "peak_rss_mb": 5,
                             "stage_ms": {s: t / len(p.STAGES) for s in p.STAGES}})
            runs.append({"repeat": r, "vectors": rows})
        doc["languages"][name] = {"family": family, "repeats": runs}
    return doc


class PaperStats(unittest.TestCase):
    def test_paired_ratios_use_median_repeats(self):
        d = p.analyze(fixture(), {}, iterations=10)
        a = d["performance"]["all"]
        self.assertEqual(a["vectors"], 3)
        self.assertAlmostEqual(a["targets"]["python-pypy3"]["ratio_to_reference"], 2)
        self.assertAlmostEqual(a["targets"][p.REFERENCE]["geomean_ms"], (12 * 13 * 55) ** (1 / 3) * 1.5)
        self.assertEqual(d["parity"]["compared"], 12)
        self.assertEqual(d["parity"]["mismatches"], [])

    def test_timeouts_exclude_unsolved_vectors_for_every_target(self):
        doc = fixture()
        for run in doc["languages"]["python-pypy3"]["repeats"]:
            run["vectors"][1] = {"id": "13d-1", "status": "timeout"}
        d = p.analyze(doc, {}, iterations=0)
        a = d["performance"]["all"]
        self.assertEqual(a["excluded_vectors"], ["13d-1"])
        self.assertEqual(a["vectors"], 2)
        self.assertEqual(len(d["failures"]), 2)
        self.assertEqual(d["parity"]["compared"], 10)
        self.assertIsNone(a["targets"][p.REFERENCE]["input_bootstrap_95"])

    def test_counter_mismatch_and_missing_records_are_reported(self):
        doc = fixture()
        runs = doc["languages"]["python-pypy3"]["repeats"]
        runs[0]["vectors"][0]["counters"] = {k: 2 for k in p.COUNTERS}
        del runs[1]["vectors"][0]
        d = p.analyze(doc, {}, iterations=0)
        self.assertEqual(len(d["parity"]["mismatches"]), 1)
        self.assertEqual(d["parity"]["missing_records"], 1)
        doc["languages"]["python-pypy3"]["reduced_repeats"] = {"12": 1}
        d = p.analyze(doc, {}, iterations=0)
        self.assertEqual(d["parity"]["missing_records"], 0)
        self.assertEqual(d["parity"]["reduced_target_vectors"], 1)
        self.assertEqual(d["coverage"]["python-pypy3"]["single_measurement_vectors"], 1)

    def test_output_is_deterministic_and_staleness_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            full, maximum, out = root / "full.json", root / "max.json", root / "report"
            full.write_text(json.dumps(fixture()))
            maximum.write_text("{}")
            args = ["--full", str(full), "--max", str(maximum), "--bootstrap", "5", "--output", str(out)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(p.main(args), 0)
                self.assertEqual(p.main(args + ["--check"]), 0)
            for file in out.glob("*.svg"):
                ET.parse(file)
            (out / "README.md").write_text("stale")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                p.main(args + ["--check"])
            self.assertEqual(error.exception.code, 1)

    def test_curve_trimming_drops_the_same_vectors_in_every_repeat(self):
        counters = {k: 1 for k in p.COUNTERS}
        ids = [f"12d-{j}" for j in range(1, 6)]
        doc = {
            "schema_version": 3, "repeats": 2, "seeds": [1], "timeout_s": 40,
            "tiers": [{"from": 12, "to": 12, "per_digit": 5, "trim": 1}],
            "vectors": [{"id": i, "digits": 12, "counters": dict(counters)} for i in ids],
            "languages": {},
        }
        # Repeat 0 and repeat 1 disagree about which vector is fastest and slowest.
        times = {0: [1, 5, 6, 7, 20], 1: [9, 5, 6, 7, 8]}
        runs = [{"repeat": r, "vectors": [
            {"id": i, "status": "ok", "elapsed_ms": t, "wall_ms": t + 0.1}
            for i, t in zip(ids, times[r])]} for r in range(2)]
        doc["languages"][p.REFERENCE] = {"family": "c", "repeats": runs}
        curve = p.analyze(doc, {}, iterations=0)["curves"]["12"][p.REFERENCE]
        # Vector medians: 12d-1 5, 12d-2 5, 12d-3 6, 12d-4 7, 12d-5 14 -> trim 12d-1 and 12d-5.
        self.assertEqual(curve["trimmed_vectors"], ["12d-1", "12d-5"])
        self.assertEqual(curve["vectors"], 3)
        self.assertEqual(curve["observations"], 6)
        self.assertEqual(curve["median_ms"], 6)


if __name__ == "__main__":
    unittest.main()
