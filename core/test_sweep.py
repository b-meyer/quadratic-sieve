#!/usr/bin/env python3
"""Unit tests for best-per-family target selection (core/registry.best_per_family, core/sweep.select_targets).

  python3 -m unittest discover -s core -p 'test_*.py'
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import registry  # noqa: E402
import sweep  # noqa: E402

LANGS = {
    "py-a": {"family": "py", "cmd": ["python3"], "headline": True},
    "py-b": {"family": "py", "cmd": ["python3"]},
    "py-c": {"family": "py", "cmd": ["python3"]},
    "cs-1": {"family": "cs", "cmd": ["dotnet"]},
    "cs-2": {"family": "cs", "cmd": ["dotnet"], "headline": True},
    "rs": {"family": "rs", "cmd": ["./rs"]},
    "zz-1": {"family": "zz", "cmd": ["zz"]},
    "zz-2": {"family": "zz", "cmd": ["zz"]},
    "nocli": {"family": "none", "cmd": None},
}


def vectors(times: dict[int, list[float]], skip_ids: set[str] = frozenset()) -> list[dict]:
    out = []
    for d, ts in times.items():
        for i, t in enumerate(ts):
            vid = f"{d}-{i}"
            ok = vid not in skip_ids
            out.append({"id": vid, "digits": d, "status": "ok" if ok else "timeout",
                        "elapsed_ms": t if ok else None, "wall_ms": t * 1.1 if ok else None})
    return out


def quick_doc(per_lang: dict[str, list[dict]]) -> dict:
    return {"mode": "quick", "languages": {n: {"vectors": v} for n, v in per_lang.items()}}


def gm(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


class BestPerFamily(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, doc) -> Path:
        p = self.dir / "sweep-quick.json"
        p.write_text(json.dumps(doc))
        return p

    def picks(self, path, **kw):
        return {p["family"]: p for p in registry.best_per_family(LANGS, path, **kw)}

    def test_picks_fastest_ge12_geomean(self):
        # py-a is headline but slow at >= 12d; py-c is fastest. Sub-12d buckets are ignored (py-b fastest there).
        doc = quick_doc({
            "py-a": vectors({6: [0.001], 12: [2.0, 2.0], 24: [8.0]}),
            "py-b": vectors({6: [0.0001], 12: [1.5, 1.5], 24: [6.0]}),
            "py-c": vectors({6: [0.01], 12: [1.0, 1.0], 24: [4.0]}),
            "cs-1": vectors({12: [0.5], 24: [2.0]}),
            "cs-2": vectors({12: [0.4], 24: [1.0]}),
            "rs": vectors({12: [0.1], 24: [0.3]}),
        })
        picks = self.picks(self.write(doc))
        self.assertEqual(list(picks), ["py", "cs", "rs", "zz"])  # family order, CLI-less family excluded
        self.assertEqual(picks["py"]["target"], "py-c")
        self.assertEqual(picks["py"]["reason"], "sweep-quick.json")
        self.assertAlmostEqual(picks["py"]["score_ms"], gm([1.0, 1.0, 4.0]))
        self.assertEqual(picks["cs"]["target"], "cs-2")
        self.assertEqual(picks["rs"]["target"], "rs")

    def test_only_solved_vectors_count_and_common_set(self):
        # py-b timed out on 24-0; the common >=12d set is {12-0, 12-1}, so py-a's slow 24d vector is not counted.
        doc = quick_doc({
            "py-a": vectors({12: [1.0, 1.0], 24: [100.0]}),
            "py-b": vectors({12: [1.2, 1.2], 24: [3.0]}, skip_ids={"24-0"}),
        })
        picks = self.picks(self.write(doc))
        self.assertEqual(picks["py"]["target"], "py-a")
        self.assertAlmostEqual(picks["py"]["score_ms"], 1.0)

    def test_family_absent_from_quick_falls_back_to_headline_then_first(self):
        doc = quick_doc({"py-a": vectors({12: [1.0]}), "py-b": vectors({12: [0.5]})})
        picks = self.picks(self.write(doc))
        self.assertEqual(picks["py"]["target"], "py-b")
        self.assertEqual((picks["cs"]["target"], picks["cs"]["reason"]), ("cs-2", "headline fallback"))
        self.assertEqual((picks["zz"]["target"], picks["zz"]["reason"]), ("zz-1", "first target fallback"))
        self.assertEqual((picks["rs"]["target"], picks["rs"]["reason"]), ("rs", "first target fallback"))  # no headline flag

    def test_missing_or_unreadable_quick_file_falls_back(self):
        for path in (self.dir / "does-not-exist.json", None):
            picks = self.picks(path)
            self.assertEqual([p["target"] for p in picks.values()], ["py-a", "cs-2", "rs", "zz-1"])
            self.assertEqual([p["reason"] for p in picks.values()], ["headline fallback", "headline fallback", "first target fallback", "first target fallback"])
        bad = self.dir / "bad.json"
        bad.write_text("{not json")
        self.assertEqual(self.picks(bad)["py"]["target"], "py-a")

    def test_available_restricts_to_installed_targets(self):
        doc = quick_doc({
            "py-a": vectors({12: [2.0]}), "py-b": vectors({12: [1.5]}), "py-c": vectors({12: [1.0]}),
            "cs-1": vectors({12: [0.5]}), "cs-2": vectors({12: [0.4]}),
        })
        path = self.write(doc)
        picks = self.picks(path, available={"py-a", "py-b", "cs-2", "zz-2"})
        self.assertEqual(picks["py"]["target"], "py-b")  # winner py-c not installed -> next fastest installed
        self.assertEqual(picks["py"]["skipped"], ["py-c"])
        self.assertEqual(picks["cs"]["target"], "cs-2")
        self.assertIsNone(picks["rs"]["target"])  # nothing installed in the family
        self.assertEqual(picks["zz"]["target"], "zz-2")  # fallback among installed only
        # without the restriction the uninstalled winner is kept (the availability check reports it)
        self.assertEqual(self.picks(path)["py"]["target"], "py-c")


class SweepSelection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.quick = Path(self.tmp.name) / "sweep-quick.json"
        self.quick.write_text(json.dumps(quick_doc({
            "py-a": vectors({12: [2.0]}), "py-b": vectors({12: [1.0]}), "py-c": vectors({12: [3.0]}),
            "cs-1": vectors({12: [0.5]}), "cs-2": vectors({12: [0.4]}), "rs": vectors({12: [0.1]}),
        })))
        self.every = [n for n, s in LANGS.items() if s.get("cmd")]

    def tearDown(self):
        self.tmp.cleanup()

    def sel(self, mode, **kw):
        return sweep.select_targets(LANGS, mode, quick_path=self.quick, **kw)

    def test_full_default_is_best_per_family(self):
        names, summary = self.sel("full")
        self.assertEqual(names, ["py-b", "cs-2", "rs", "zz-1"])
        self.assertIn("py: py-b (sweep-quick.json", summary)
        self.assertIn("zz: zz-1 (first target fallback)", summary)

    def test_quick_default_is_every_target(self):
        self.assertEqual(self.sel("quick"), (self.every, None))

    def test_all_headline_and_lang(self):
        self.assertEqual(self.sel("full", all_=True), (self.every, None))
        self.assertEqual(self.sel("quick", all_=True), (self.every, None))
        self.assertEqual(self.sel("full", headline=True)[0], list(sweep.HEADLINE_LANGS))
        self.assertEqual(self.sel("quick", headline=True)[0], list(sweep.HEADLINE_LANGS))
        self.assertEqual(self.sel("full", lang=["py-c", "zz-2"]), (["py-c", "zz-2"], None))

    def test_merge_without_lang_keeps_missing_targets(self):
        existing = {"languages": {"py-a": {}, "rs": {}}}
        names, summary = self.sel("full", merge=True, existing=existing)
        self.assertEqual(names, [n for n in self.every if n not in ("py-a", "rs")])
        self.assertIsNone(summary)

    def test_full_default_skip_missing_uses_installed(self):
        names, summary = sweep.select_targets(
            {**LANGS, "py-b": {"family": "py", "cmd": ["/definitely/not/here"]},
             "rs": {"family": "rs", "cmd": ["/definitely/not/here"]}},
            "full", skip_missing=True, quick_path=self.quick)
        self.assertNotIn("py-b", names)
        self.assertEqual(names[0], "py-a")  # next fastest installed python
        self.assertNotIn("rs", names)
        self.assertIn("rs: skipped (no installed target)", summary)


class SweepCli(unittest.TestCase):
    def run_cli(self, *args):
        import subprocess
        return subprocess.run([sys.executable, str(CORE / "sweep.py"), *args], capture_output=True, text=True, timeout=120)

    def test_select_modes(self):
        full = self.run_cli("--select")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn("best target per language family", full.stdout)
        quick = self.run_cli("--quick", "--select")
        n = len(registry.load_languages())
        self.assertIn(f"quick selection ({n})", quick.stdout)
        self.assertIn(f"all selection ({n})", self.run_cli("--all", "--select").stdout)

    def test_exclusive_flags_and_record(self):
        self.assertEqual(self.run_cli("--all", "--headline", "--select").returncode, 2)
        self.assertEqual(self.run_cli("--all", "--lang", "c-gcc14", "--select").returncode, 2)
        p = self.run_cli("--headline", "--record", "--select")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--merge", p.stderr)
        # Full default + --record must not be rejected for selecting a subset.
        import inspect
        src = inspect.getsource(sweep.main)
        self.assertNotIn("best", "".join(l for l in src.splitlines() if "ap.error" in l and "record" in l))


class MaxRuntimeSettings(unittest.TestCase):
    def test_v8_heap_follows_memory_cap(self):
        deno = {"cmd": ["/opt/deno", "run", "--quiet", "qsp.mjs"]}
        changed, settings = sweep.max_runtime_lang(deno, 12000)
        flag = "--v8-flags=--max-old-space-size=10976"
        self.assertEqual(changed["cmd"], ["/opt/deno", "run", flag, "--quiet", "qsp.mjs"])
        self.assertEqual(deno["cmd"], ["/opt/deno", "run", "--quiet", "qsp.mjs"])
        self.assertEqual(settings, {"args": [flag], "v8_max_old_space_size_mb": 10976})
        node, _ = sweep.max_runtime_lang({"cmd": ["node", "qsp.mjs"]}, 8192)
        self.assertEqual(node["cmd"], ["node", "--max-old-space-size=7168", "qsp.mjs"])
        for cmd in (["pypy3", "-m", "qsp"], ["./bin/qsp-cli"], ["dotnet", "QSP.Cli.dll"], ["bun", "qsp.mjs"]):
            lang = {"cmd": cmd}
            self.assertEqual(sweep.max_runtime_lang(lang, 12000), (lang, {}))


if __name__ == "__main__":
    unittest.main()
