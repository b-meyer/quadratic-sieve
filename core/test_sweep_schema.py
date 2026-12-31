#!/usr/bin/env python3
"""Unit tests for the lossless compact Full sweep schema v3 (core/sweep_schema.py)."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
sys.path.insert(0, str(CORE))
import registry  # noqa: E402
import sweep  # noqa: E402
import sweep_schema  # noqa: E402
from sweep_schema import compact_sweep, expand_sweep  # noqa: E402

SWEEP = ROOT / "metrics" / "sweep.json"


def dumps(doc) -> str:
    return json.dumps(doc, separators=(",", ":")) + chr(10)


def load_recorded():
    return json.loads(SWEEP.read_text())


class CompactSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stored = load_recorded()
        cls.v2 = expand_sweep(cls.stored)
        cls.v3 = compact_sweep(cls.v2)

    def test_recorded_file_is_v3_and_expands(self):
        self.assertEqual(self.stored["schema_version"], 3)
        self.assertEqual(self.v2["schema_version"], 2)
        for lang in self.v2["languages"].values():
            self.assertIn("vectors", lang)
            self.assertIn("buckets", lang)
            for run in lang["repeats"]:
                self.assertIn("buckets", run)

    def test_round_trip_is_exact_including_serialization(self):
        self.assertEqual(self.v3, self.stored)
        self.assertEqual(dumps(self.v3), SWEEP.read_text())
        again = compact_sweep(expand_sweep(self.stored))
        self.assertEqual(dumps(again), SWEEP.read_text())
        self.assertEqual(dumps(expand_sweep(self.v3)), dumps(self.v2))

    def test_v2_and_other_documents_pass_through(self):
        self.assertIs(expand_sweep(self.v2), self.v2)
        max_doc = json.loads((ROOT / "metrics" / "sweep-max.json").read_text())
        self.assertIs(expand_sweep(max_doc), max_doc)
        self.assertIs(compact_sweep(max_doc), max_doc)
        v1 = {"schema_version": 1, "languages": {}}
        self.assertIs(expand_sweep(v1), v1)

    def test_compact_is_smaller_and_drops_derived_data(self):
        self.assertLess(len(dumps(self.v3)), len(dumps(self.v2)) / 2)
        for lang in self.v3["languages"].values():
            self.assertNotIn("vectors", lang)
            self.assertNotIn("buckets", lang)
            for run in lang["repeats"]:
                self.assertNotIn("buckets", run)
        self.assertIn("counters", self.v3["vectors"][0])

    def test_max_selection_reads_compact_file(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "core") as tmp:
            p2 = Path(tmp) / "v2.json"
            p2.write_text(dumps(self.v2))
            langs = registry.load_languages()
            strip = lambda picks: [{k: v for k, v in p.items() if k != "reason"} for p in picks]
            a = registry.best_per_family(langs, SWEEP)
            b = registry.best_per_family(langs, p2)
            self.assertEqual(strip(a), strip(b))
            self.assertEqual([p["reason"].replace("sweep.json", "F") for p in a], [p["reason"].replace("v2.json", "F") for p in b])
            self.assertEqual(strip(sweep.max_selection(langs, SWEEP)), strip(sweep.max_selection(langs, p2)))


class ResumeFromCompactPartial(unittest.TestCase):
    """--resume continues a checkpoint written in the compact schema v3."""

    def test_resume_from_compact_partial(self):
        stored = load_recorded()
        v2 = expand_sweep(stored)
        names = list(v2["repeat_order"][0])[:2]
        # Checkpoint: first target finished every repeat, second target only repeat 0.
        partial = copy.deepcopy(v2)
        partial["repeat_order"] = [[n for n in o if n in names] for o in v2["repeat_order"]]
        langs = {}
        for n in names:
            entry = copy.deepcopy(v2["languages"][n])
            langs[n] = entry
        langs[names[1]]["repeats"] = [r for r in langs[names[1]]["repeats"] if r["repeat"] == 0]
        partial["languages"] = langs
        compact_partial = compact_sweep(partial)
        self.assertEqual(compact_partial["schema_version"], 3)

        with tempfile.TemporaryDirectory(dir=ROOT / "core") as tmp:
            out = Path(tmp) / "sweep.json"
            (Path(tmp) / "sweep.json.partial").write_text(dumps(compact_partial))
            calls = []

            def fake_run(name, lang, vectors, warmup, tiers, args, *, repeat_idx=0, repeats=1, order_index=0):
                calls.append((name, repeat_idx))
                run = copy.deepcopy(next(r for r in v2["languages"][name]["repeats"] if r["repeat"] == repeat_idx))
                run["order_index"] = order_index
                return run

            argv = ["sweep.py", "--resume", "--record"]
            with mock.patch.object(sweep, "SWEEP_OUT", out), mock.patch.object(sweep, "VECTORS_OUT", Path(tmp) / "vectors.json"),                     mock.patch.object(sweep, "run_language", fake_run), mock.patch.object(sys, "argv", argv),                     contextlib.redirect_stdout(io.StringIO()) as stdout:
                rc = sweep.main()
            self.assertEqual(rc, 0, stdout.getvalue())
            self.assertIn("already complete in checkpoint", stdout.getvalue())
            # Only the missing (target, repeat) runs were executed.
            expected = sorted((names[1], r["repeat"]) for r in v2["languages"][names[1]]["repeats"] if r["repeat"] != 0)
            self.assertEqual(sorted(calls), expected)
            written = json.loads(out.read_text())
            self.assertEqual(written["schema_version"], 3)
            expanded = expand_sweep(written)
            self.assertEqual(expanded["id"], v2["id"])
            self.assertEqual(list(expanded["languages"]), names)
            for n in names:
                self.assertEqual(expanded["languages"][n]["vectors"], v2["languages"][n]["vectors"], n)
                self.assertEqual(expanded["languages"][n]["buckets"], v2["languages"][n]["buckets"], n)
                self.assertEqual([r["vectors"] for r in expanded["languages"][n]["repeats"]],
                                 [r["vectors"] for r in v2["languages"][n]["repeats"]], n)
            self.assertFalse((Path(tmp) / "sweep.json.partial").exists())


if __name__ == "__main__":
    unittest.main()
