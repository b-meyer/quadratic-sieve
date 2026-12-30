#!/usr/bin/env python3
"""Unit tests for core/registry.best_per_family and core/sweep.py (target selection, repeats, CI, rusage, Max).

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


def full_doc(per_lang: dict[str, list[dict]]) -> dict:
    return {"mode": "full", "languages": {n: {"vectors": v} for n, v in per_lang.items()}}


def gm(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


class BestPerFamily(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, doc) -> Path:
        p = self.dir / "sweep.json"
        p.write_text(json.dumps(doc))
        return p

    def picks(self, path, **kw):
        return {p["family"]: p for p in registry.best_per_family(LANGS, path, **kw)}

    def test_picks_fastest_ge12_geomean(self):
        doc = full_doc({
            "py-a": vectors({6: [0.001], 12: [2.0, 2.0], 24: [8.0]}),
            "py-b": vectors({6: [0.0001], 12: [1.5, 1.5], 24: [6.0]}),
            "py-c": vectors({6: [0.01], 12: [1.0, 1.0], 24: [4.0]}),
            "cs-1": vectors({12: [0.5], 24: [2.0]}),
            "cs-2": vectors({12: [0.4], 24: [1.0]}),
            "rs": vectors({12: [0.1], 24: [0.3]}),
        })
        picks = self.picks(self.write(doc))
        self.assertEqual(list(picks), ["py", "cs", "rs", "zz"])
        self.assertEqual(picks["py"]["target"], "py-c")
        self.assertEqual(picks["py"]["reason"], "sweep.json")
        self.assertAlmostEqual(picks["py"]["score_ms"], gm([1.0, 1.0, 4.0]))
        self.assertEqual(picks["cs"]["target"], "cs-2")
        self.assertEqual(picks["rs"]["target"], "rs")

    def test_only_solved_vectors_count_and_common_set(self):
        doc = full_doc({
            "py-a": vectors({12: [1.0, 1.0], 24: [100.0]}),
            "py-b": vectors({12: [1.2, 1.2], 24: [3.0]}, skip_ids={"24-0"}),
        })
        picks = self.picks(self.write(doc))
        self.assertEqual(picks["py"]["target"], "py-a")
        self.assertAlmostEqual(picks["py"]["score_ms"], 1.0)

    def test_family_absent_from_full_falls_back_to_headline_then_first(self):
        doc = full_doc({"py-a": vectors({12: [1.0]}), "py-b": vectors({12: [0.5]})})
        picks = self.picks(self.write(doc))
        self.assertEqual(picks["py"]["target"], "py-b")
        self.assertEqual((picks["cs"]["target"], picks["cs"]["reason"]), ("cs-2", "headline fallback"))
        self.assertEqual((picks["zz"]["target"], picks["zz"]["reason"]), ("zz-1", "first target fallback"))
        self.assertEqual((picks["rs"]["target"], picks["rs"]["reason"]), ("rs", "first target fallback"))

    def test_missing_or_unreadable_full_file_falls_back(self):
        for path in (self.dir / "does-not-exist.json", None):
            picks = self.picks(path)
            self.assertEqual([p["target"] for p in picks.values()], ["py-a", "cs-2", "rs", "zz-1"])
            self.assertEqual([p["reason"] for p in picks.values()], ["headline fallback", "headline fallback", "first target fallback", "first target fallback"])
        bad = self.dir / "bad.json"
        bad.write_text("{not json")
        self.assertEqual(self.picks(bad)["py"]["target"], "py-a")

    def test_available_restricts_to_installed_targets(self):
        doc = full_doc({
            "py-a": vectors({12: [2.0]}), "py-b": vectors({12: [1.5]}), "py-c": vectors({12: [1.0]}),
            "cs-1": vectors({12: [0.5]}), "cs-2": vectors({12: [0.4]}),
        })
        path = self.write(doc)
        picks = self.picks(path, available={"py-a", "py-b", "cs-2", "zz-2"})
        self.assertEqual(picks["py"]["target"], "py-b")
        self.assertEqual(picks["py"]["skipped"], ["py-c"])
        self.assertEqual(picks["cs"]["target"], "cs-2")
        self.assertIsNone(picks["rs"]["target"])
        self.assertEqual(picks["zz"]["target"], "zz-2")
        self.assertEqual(self.picks(path)["py"]["target"], "py-c")


class SweepSelection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.full = Path(self.tmp.name) / "sweep.json"
        self.full.write_text(json.dumps(full_doc({
            "py-a": vectors({12: [2.0]}), "py-b": vectors({12: [1.0]}), "py-c": vectors({12: [3.0]}),
            "cs-1": vectors({12: [0.5]}), "cs-2": vectors({12: [0.4]}), "rs": vectors({12: [0.1]}),
        })))
        self.every = [n for n, s in LANGS.items() if s.get("cmd")]

    def tearDown(self):
        self.tmp.cleanup()

    def sel(self, mode, **kw):
        return sweep.select_targets(LANGS, mode, full_path=self.full, **kw)

    def test_full_default_is_every_target(self):
        self.assertEqual(self.sel("full"), (self.every, None))

    def test_max_default_is_best_per_family(self):
        names, summary = self.sel("max")
        self.assertEqual(names, ["py-b", "cs-2", "rs", "zz-1"])
        self.assertIn("py: py-b (sweep.json", summary)
        self.assertIn("zz: zz-1 (first target fallback)", summary)

    def test_all_headline_and_lang(self):
        self.assertEqual(self.sel("full", all_=True), (self.every, None))
        self.assertEqual(self.sel("full", headline=True)[0], list(sweep.HEADLINE_LANGS))
        self.assertEqual(self.sel("full", lang=["py-c", "zz-2"]), (["py-c", "zz-2"], None))

    def test_merge_without_lang_keeps_missing_targets(self):
        existing = {"languages": {"py-a": {}, "rs": {}}}
        names, summary = self.sel("full", merge=True, existing=existing)
        self.assertEqual(names, [n for n in self.every if n not in ("py-a", "rs")])
        self.assertIsNone(summary)

    def test_max_default_skip_missing_uses_installed(self):
        names, summary = sweep.select_targets(
            {**LANGS, "py-b": {"family": "py", "cmd": ["/definitely/not/here"]},
             "rs": {"family": "rs", "cmd": ["/definitely/not/here"]}},
            "max", skip_missing=True, full_path=self.full)
        self.assertNotIn("py-b", names)
        self.assertEqual(names[0], "py-a")
        self.assertNotIn("rs", names)
        self.assertIn("rs: skipped (no installed target)", summary)


class StatsAndRepeats(unittest.TestCase):
    def test_interleaved_order_rotates(self):
        names = ["a", "b", "c", "d", "e", "f"]
        orders = sweep.interleaved_order(names, 3)
        self.assertEqual(orders, [
            ["a", "b", "c", "d", "e", "f"],
            ["c", "d", "e", "f", "a", "b"],
            ["e", "f", "a", "b", "c", "d"],
        ])
        self.assertEqual(sweep.interleaved_order(names, 1), [names])

    def test_spread_includes_stdev_and_ci95(self):
        sp = sweep._spread([10.0, 12.0, 14.0])
        self.assertEqual(sp["n"], 3)
        self.assertAlmostEqual(sp["mean"], 12.0)
        self.assertAlmostEqual(sp["median"], 12.0)
        self.assertAlmostEqual(sp["stdev"], 2.0)
        expected_half = sweep._T_CRIT_95[2] * 2.0 / math.sqrt(3)
        self.assertAlmostEqual(sp["ci95_half"], expected_half, places=4)
        self.assertAlmostEqual(sp["ci95_low"], 12.0 - expected_half, places=4)
        self.assertAlmostEqual(sp["ci95_high"], 12.0 + expected_half, places=4)

        sp1 = sweep._spread([5.0])
        self.assertEqual(sp1["n"], 1)
        self.assertEqual(sp1["median"], 5.0)
        self.assertNotIn("stdev", sp1)
        self.assertNotIn("ci95_low", sp1)
        self.assertNotIn("ci95_high", sp1)
        self.assertNotIn("ci95_half", sp1)

        sp_no_ci = sweep._spread([10.0, 12.0, 14.0], include_ci=False)
        self.assertAlmostEqual(sp_no_ci["stdev"], 2.0)
        self.assertNotIn("ci95_low", sp_no_ci)
        self.assertNotIn("ci95_high", sp_no_ci)
        self.assertNotIn("ci95_half", sp_no_ci)

    def test_combine_repeats_preserves_raw_and_aggregates(self):
        tiers = [{"from": 12, "to": 12, "per_digit": 2, "trim": 0}]
        vecs = [{"id": "12d-1", "digits": 12, "seed": 1, "n": "100000000003"}, {"id": "12d-2", "digits": 12, "seed": 1, "n": "100000000019"}]
        runs = [
            {
                "repeat": 0, "order_index": 0, "sweep_wall_s": 1.0,
                "rusage": {"user_cpu_ms": 10.0, "sys_cpu_ms": 2.0, "cpu_ms": 12.0, "cpu_util": 0.9, "peak_rss_mb": 20.0, "wall_ms": 13.3, "minflt": 100, "majflt": 0, "nvcsw": 5, "nivcsw": 1},
                "vectors": [
                    {"id": "12d-1", "digits": 12, "status": "ok", "elapsed_ms": 1.0, "wall_ms": 1.2, "cpu_ms": 1.1, "user_cpu_ms": 1.0, "sys_cpu_ms": 0.1, "cpu_util": 0.92, "rss_mb": 18.0, "peak_rss_mb": 20.0},
                    {"id": "12d-2", "digits": 12, "status": "ok", "elapsed_ms": 2.0, "wall_ms": 2.2, "cpu_ms": 2.1, "user_cpu_ms": 2.0, "sys_cpu_ms": 0.1, "cpu_util": 0.95, "rss_mb": 19.0, "peak_rss_mb": 20.0},
                ],
                "buckets": [], "max_digits_solved": 12, "cutoff_digits": None, "first_timeout_digits": None,
            },
            {
                "repeat": 1, "order_index": 1, "sweep_wall_s": 1.1,
                "rusage": {"user_cpu_ms": 11.0, "sys_cpu_ms": 2.0, "cpu_ms": 13.0, "cpu_util": 0.95, "peak_rss_mb": 21.0, "wall_ms": 13.7, "minflt": 102, "majflt": 0, "nvcsw": 6, "nivcsw": 1},
                "vectors": [
                    {"id": "12d-1", "digits": 12, "status": "ok", "elapsed_ms": 1.4, "wall_ms": 1.6, "cpu_ms": 1.5, "user_cpu_ms": 1.4, "sys_cpu_ms": 0.1, "cpu_util": 0.94, "rss_mb": 18.5, "peak_rss_mb": 21.0},
                    {"id": "12d-2", "digits": 12, "status": "ok", "elapsed_ms": 2.4, "wall_ms": 2.6, "cpu_ms": 2.5, "user_cpu_ms": 2.4, "sys_cpu_ms": 0.1, "cpu_util": 0.96, "rss_mb": 19.5, "peak_rss_mb": 21.0},
                ],
                "buckets": [], "max_digits_solved": 12, "cutoff_digits": None, "first_timeout_digits": None,
            },
        ]
        comb = sweep.combine_repeats("py-a", LANGS["py-a"], "Python 3.14", runs, vecs, tiers)
        self.assertEqual(len(comb["repeats"]), 2)
        self.assertEqual(comb["vectors"][0]["repeats_elapsed_ms"], [1.0, 1.4])
        self.assertAlmostEqual(comb["vectors"][0]["elapsed_ms"], 1.2)
        self.assertEqual(comb["buckets"][0]["elapsed_ms"]["n"], 4)
        self.assertIn("ci95_low", comb["buckets"][0]["elapsed_ms"])
        self.assertIn("cpu_ms", comb["buckets"][0])
        self.assertIn("peak_rss_mb", comb["buckets"][0])
        self.assertEqual(comb["rusage"]["repeats"], 2)

    def test_default_tiers_extend_to_55d_with_top_timeout_and_slow_repeats(self):
        tiers = sweep.make_tiers(3, 55, 20, 10, 35, 5, 5, 1)
        self.assertEqual(len(tiers), 4)
        self.assertEqual(tiers[0], {"from": 3, "to": 20, "per_digit": 10, "trim": 1})
        self.assertEqual(tiers[1], {"from": 21, "to": 35, "per_digit": 5, "trim": 0})
        self.assertEqual(tiers[2], {"from": 36, "to": 48, "per_digit": 5, "trim": 0})
        self.assertEqual(tiers[3], {"from": 49, "to": 55, "per_digit": 3, "trim": 0, "timeout_s": 120.0, "slow_repeats": 1})
        self.assertEqual(sweep.tier_timeout(tiers, 48, 40.0), 40.0)
        self.assertEqual(sweep.tier_timeout(tiers, 49, 40.0), 120.0)
        self.assertEqual(sweep.tier_timeout(tiers, 55, 40.0), 120.0)
        # Capping at 48d omits the top tier cleanly.
        tiers48 = sweep.make_tiers(3, 48, 20, 10, 35, 5, 5, 1)
        self.assertEqual(len(tiers48), 3)
        self.assertEqual(tiers48[-1]["to"], 48)

    def test_repeats_for_tier_and_registry_slow_flags(self):
        tiers = sweep.DEFAULT_TIERS
        low, top = tiers[0], tiers[-1]
        slow_lang = {"family": "python", "slow": True}
        fast_lang = {"family": "c"}
        self.assertEqual(sweep.repeats_for_tier(low, slow_lang, 3), 3)
        self.assertEqual(sweep.repeats_for_tier(top, slow_lang, 3), 1)
        self.assertEqual(sweep.repeats_for_tier(top, fast_lang, 3), 3)
        self.assertEqual(sweep.repeats_for_tier(top, slow_lang, 1), 1)
        # Checked-in registry flags only the 4 CPython builds as slow.
        reg = registry.load_languages(discover=False)
        slow_names = sorted(k for k, v in reg.items() if v.get("slow"))
        self.assertEqual(slow_names, ["python-3.12", "python-3.13", "python-3.14", "python-3.15"])

    def test_combine_repeats_reduced_top_tier_and_n1_bucket(self):
        tiers = [
            {"from": 48, "to": 48, "per_digit": 2, "trim": 0},
            {"from": 49, "to": 50, "per_digit": 3, "trim": 0, "timeout_s": 120.0, "slow_repeats": 1},
        ]
        vecs = [
            {"id": "48d-1", "digits": 48, "seed": 1, "n": "1"},
            {"id": "48d-2", "digits": 48, "seed": 1, "n": "2"},
            {"id": "49d-1", "digits": 49, "seed": 1, "n": "3"},
            {"id": "49d-2", "digits": 49, "seed": 1, "n": "4"},
            {"id": "49d-3", "digits": 49, "seed": 1, "n": "5"},
            {"id": "50d-1", "digits": 50, "seed": 1, "n": "6"},
        ]
        def mk_row(vid, d, ms):
            return {"id": vid, "digits": d, "status": "ok", "elapsed_ms": ms, "wall_ms": ms + 0.1,
                    "stage_ms": {s: ms / 5.0 for s in sweep.STAGES}}
        runs = [
            {"repeat": 0, "order_index": 0, "sweep_wall_s": 2.0, "rusage": None,
             "vectors": [mk_row("48d-1", 48, 10.0), mk_row("48d-2", 48, 12.0),
                         mk_row("49d-1", 49, 20.0), mk_row("49d-2", 49, 22.0), mk_row("49d-3", 49, 24.0),
                         mk_row("50d-1", 50, 30.0)],
             "buckets": [], "max_digits_solved": 50, "cutoff_digits": None, "first_timeout_digits": None},
            {"repeat": 1, "order_index": 0, "sweep_wall_s": 1.0, "rusage": None,
             "vectors": [mk_row("48d-1", 48, 11.0), mk_row("48d-2", 48, 13.0)],
             "buckets": [], "max_digits_solved": 48, "cutoff_digits": None, "first_timeout_digits": None},
            {"repeat": 2, "order_index": 0, "sweep_wall_s": 1.0, "rusage": None,
             "vectors": [mk_row("48d-1", 48, 10.5), mk_row("48d-2", 48, 12.5)],
             "buckets": [], "max_digits_solved": 48, "cutoff_digits": None, "first_timeout_digits": None},
        ]
        comb = sweep.combine_repeats("py-a", {**LANGS["py-a"], "slow": True}, "Python 3.14", runs, vecs, tiers, planned_repeats=3)
        by_d = {b["digits"]: b for b in comb["buckets"]}
        # 48d ran all 3 repeats -> full CI, not reduced
        self.assertEqual(by_d[48]["repeats"], 3)
        self.assertNotIn("reduced_repeats", by_d[48])
        self.assertIn("ci95_low", by_d[48]["elapsed_ms"])
        # 49d ran 1 repeat (3 vectors) -> reduced_repeats=True, stdev present, no CI, stage_ms_sum not divided by 3
        self.assertEqual(by_d[49]["repeats"], 1)
        self.assertTrue(by_d[49]["reduced_repeats"])
        self.assertIn("stdev", by_d[49]["elapsed_ms"])
        self.assertNotIn("ci95_low", by_d[49]["elapsed_ms"])
        self.assertAlmostEqual(by_d[49]["stage_ms_sum"]["sieve"], (20.0 + 22.0 + 24.0) / 5.0, places=4)
        # 50d ran 1 repeat (1 vector) -> n=1, no stdev and no CI
        self.assertEqual(by_d[50]["repeats"], 1)
        self.assertTrue(by_d[50]["reduced_repeats"])
        self.assertNotIn("stdev", by_d[50]["elapsed_ms"])
        self.assertNotIn("ci95_low", by_d[50]["elapsed_ms"])
        # Language entry records reduced_repeats map
        self.assertEqual(comb["reduced_repeats"], {"49": 1, "50": 1})



class SweepCli(unittest.TestCase):
    def run_cli(self, *args):
        import subprocess
        return subprocess.run([sys.executable, str(CORE / "sweep.py"), *args], capture_output=True, text=True, timeout=120)

    def test_select_modes(self):
        n = len(registry.load_languages())
        full = self.run_cli("--select")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn(f"full selection ({n})", full.stdout)
        self.assertIn(f"full --all selection ({n})", self.run_cli("--all", "--select").stdout)
        mx = self.run_cli("--mode", "max", "--select")
        self.assertEqual(mx.returncode, 0, mx.stderr)
        self.assertIn("max selection (6)", mx.stdout)

    def test_quick_flag_removed(self):
        self.assertEqual(self.run_cli("--quick").returncode, 2)
        self.assertEqual(self.run_cli("--mode", "quick").returncode, 2)

    def test_exclusive_flags_and_record(self):
        self.assertEqual(self.run_cli("--all", "--headline", "--select").returncode, 2)
        self.assertEqual(self.run_cli("--all", "--lang", "c-gcc14", "--select").returncode, 2)
        p = self.run_cli("--headline", "--record", "--select")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--merge", p.stderr)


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


# --- restart / warm-up failure / checkpoint tests -------------------------------------------------
import contextlib
import io
import os
import time

FAKE_CLI = """
import json, os, sys, time
counter = os.environ["FAKE_COUNTER"]
try:
    k = int(open(counter).read())
except Exception:
    k = 0
k += 1
open(counter, "w").write(str(k))
hang = os.environ.get("HANG_N", "")
slow_from = int(os.environ.get("SLOW_FROM", "0") or 0)
slow_until = int(os.environ.get("SLOW_UNTIL", "0") or 0)
warm_sleep = float(os.environ.get("WARM_SLEEP", "0") or 0)
for line in sys.stdin:
    n = line.strip()
    if not n:
        continue
    if n == hang:
        time.sleep(600)
    slow = slow_from and k >= slow_from and (not slow_until or k <= slow_until)
    if slow and len(n) <= 4:
        time.sleep(warm_sleep)
    x = int(n)
    p = next((d for d in range(2, int(x ** 0.5) + 1) if x % d == 0), None)
    print(json.dumps({"status": "factored", "p": str(p), "q": str(x // p), "elapsed_ms": 1.0, "stats": {"counters": {}}}), flush=True)
"""


class _Args:
    timeout = 1.0
    warmup_passes = 1


class RestartAfterTimeout(unittest.TestCase):
    """A fake batch CLI that hangs on one vector and whose restarted processes are slow to warm up."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sweep-test-", dir="/workspace/Temp/sweep-data-scratch"))
        self.cli = self.tmp / "fake_cli.py"
        self.cli.write_text(FAKE_CLI)
        self.counter = self.tmp / "launches"
        # warm-up inputs have <= 4 digits, timed vectors > 4 digits
        self.warm = [{"id": f"warm-{i}", "digits": 4, "n": str(n)} for i, n in enumerate([1001, 1003, 1007])]
        self.tiers = [{"from": 3, "to": 48, "per_digit": 5, "trim": 0}]

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lang(self, **env):
        return {"family": "fake", "cmd": [sys.executable, str(self.cli)], "cwd": ".",
                "env": {"FAKE_COUNTER": str(self.counter), **{k: str(v) for k, v in env.items()}}}

    def vecs(self):
        a = [10001, 10003, 10005, 10011, 10013]  # 10003 = 7 * 1429 hangs
        b = [20001, 20003, 20005, 20011, 20013]
        out = [{"id": f"5d-{i+1}", "digits": 5, "seed": 1, "n": str(n)} for i, n in enumerate(a)]
        out += [{"id": f"6d-{i+1}", "digits": 6, "seed": 1, "n": str(n)} for i, n in enumerate(b)]
        return out

    def run_lang(self, lang):
        buf = io.StringIO()
        t = time.monotonic()
        with contextlib.redirect_stdout(buf):
            res = sweep.run_language("fake", lang, self.vecs(), self.warm, self.tiers, _Args())
        return res, buf.getvalue(), time.monotonic() - t

    def children(self):
        found = []
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    if str(self.cli) in Path(f"/proc/{pid}/cmdline").read_text(errors="ignore"):
                        found.append(pid)
                except OSError:
                    pass
        return found

    def test_timeout_then_warmup_timeouts_are_bounded_and_logged(self):
        lang = self.lang(HANG_N=10003, SLOW_FROM=2, WARM_SLEEP=30)
        res, log, dt = self.run_lang(lang)
        self.assertLess(dt, 40, log)
        self.assertIn("TIMEOUT (> 1s) - continuing bucket", log)
        self.assertIn("restart after timeout on 5d-2", log)
        self.assertIn("warm-up TIMEOUT", log)
        self.assertIn("restart limit", log)
        rows = {r["id"]: r for r in res["vectors"]}
        self.assertEqual(len(res["vectors"]), 10, log)
        self.assertEqual(rows["5d-1"]["status"], "ok")
        self.assertEqual(rows["5d-2"]["status"], "timeout")
        for vid in ("5d-3", "5d-4", "5d-5"):
            self.assertEqual(rows[vid]["status"], "failed", log)
        self.assertEqual(self.children(), [])

    def test_timeout_then_one_slow_warmup_failure_recovers(self):
        # launch 2 (first restart) stalls in warm-up past the timeout; launch 3 warms up normally
        lang = self.lang(HANG_N=10003, SLOW_FROM=2, SLOW_UNTIL=2, WARM_SLEEP=30)
        res, log, dt = self.run_lang(lang)
        self.assertLess(dt, 40, log)
        self.assertIn("warm-up TIMEOUT", log)
        self.assertIn("restart ready", log)
        rows = {r["id"]: r for r in res["vectors"]}
        self.assertEqual(rows["5d-2"]["status"], "timeout", log)
        for vid in ("5d-3", "5d-4", "5d-5", "6d-1", "6d-5"):
            self.assertEqual(rows[vid]["status"], "ok", log)
        self.assertEqual(self.children(), [])

    def test_dead_process_reports_crash_instead_of_raising(self):
        proc = sweep.BatchProcess(self.lang())
        proc.close(graceful=False)
        self.assertFalse(proc.alive())
        _out, _wall, failure = proc.ask("15", 1.0)
        self.assertEqual(failure, "crash")

    def test_ask_timeout_kills_child(self):
        proc = sweep.BatchProcess(self.lang(HANG_N=10001))
        pid = proc.proc.pid
        t = time.monotonic()
        _out, _wall, failure = proc.ask("10001", 0.5)
        self.assertEqual(failure, "timeout")
        self.assertLess(time.monotonic() - t, 5)
        self.assertFalse(Path(f"/proc/{pid}").exists())


class ResumeCheckpoint(unittest.TestCase):
    def test_resume_requires_record(self):
        import subprocess
        p = subprocess.run([sys.executable, str(CORE / "sweep.py"), "--resume"], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertIn("--record", p.stderr)


if __name__ == "__main__":
    unittest.main()
