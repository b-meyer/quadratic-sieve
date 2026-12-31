#!/usr/bin/env python3
"""Unit tests for core/registry.py and the --list / --skip-missing handling in verify.py / sweep.py.

  python3 -m unittest discover -s core -p 'test_*.py'
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import registry  # noqa: E402


def write_registry(tmp: Path, doc: dict) -> Path:
    p = tmp / "langs.json"
    p.write_text(json.dumps(doc))
    return p


class FamilyDefaults(unittest.TestCase):
    def test_family_defaults_merge_and_target_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            p = write_registry(Path(d), {
                "families": {"python": {"cwd": "langs/python", "env": {"A": "1", "B": "1"}, "notes": "fam"}},
                "languages": {
                    "a": {"family": "python", "cmd": ["python3"], "env": {"B": "2"}},
                    "b": {"family": "python", "cmd": ["python3"], "cwd": "langs/other", "notes": "own"},
                    "c": {"family": "other", "cmd": ["python3"]},
                },
            })
            langs = registry.load_languages(p, discover=False)
        self.assertEqual(langs["a"]["cwd"], "langs/python")
        self.assertEqual(langs["a"]["env"], {"A": "1", "B": "2"})
        self.assertEqual(langs["a"]["notes"], "fam")
        self.assertEqual(langs["b"]["cwd"], "langs/other")
        self.assertEqual(langs["b"]["notes"], "own")
        self.assertNotIn("cwd", langs["c"])

    def test_checked_in_registry_is_complete(self):
        langs = registry.load_languages(discover=False)
        for name in ("python-3.12", "python-3.13", "python-3.14", "python-3.15", "python-pypy3", "python-numpy", "csharp-net8",
                     "csharp-net9", "csharp-net10", "csharp-net11", "csharp-net8-aot", "csharp-net9-aot", "csharp-net10-aot", "csharp-net11-aot", "rust-1.85", "rust-1.85-native", "rust-1.100", "rust-1.100-native", "c-gcc14", "c-gcc14-native", "c-clang", "go-1.22", "go-1.23", "go-1.24", "go-1.25", "go-1.26", "go-1.27", "go-1.27-pgo", "js-node24"):
            self.assertIn(name, langs)
            for key in ("family", "label", "runtime", "headline", "cwd", "cmd"):
                self.assertIn(key, langs[name], f"{name} missing {key}")
        self.assertEqual(langs["csharp-net8"]["build"], "./build.sh all")
        self.assertEqual(langs["python-3.12"]["env"], {"PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(langs["python-numpy"]["cwd"], "langs/python-numpy")
        self.assertEqual(len(langs), 33)
        for name in ("c-musl", "rust-musl", "python-3.13t", "python-3.14t"):
            self.assertNotIn(name, langs)


class Paths(unittest.TestCase):
    def test_expand_home(self):
        home = os.path.expanduser("~")
        self.assertEqual(registry.expand_path("~/x"), home + "/x")
        self.assertEqual(registry.expand_path("$HOME/x"), home + "/x")
        self.assertEqual(registry.expand_path("${HOME}/x"), home + "/x")
        self.assertEqual(registry.expand_path("/usr/bin/python3"), "/usr/bin/python3")

    def test_uv_resolution(self):
        for req in ("cpython-3.12", "cpython-3.13", "cpython-3.14", "cpython-3.15", "pypy-3.11"):
            found = registry.resolve_uv(req)
            if found is None:
                self.skipTest(f"{req} not installed")
            self.assertTrue(Path(found).exists(), found)

    def test_uv_missing_returns_none(self):
        self.assertIsNone(registry.resolve_uv("cpython-0.0"))


class HeadlineAndAvailability(unittest.TestCase):
    def test_headline_from_flag(self):
        doc = {"languages": {"x": {"cmd": ["a"], "headline": True}, "y": {"cmd": ["a"], "headline": False},
                             "z": {"cmd": None, "headline": True}, "w": {"cmd": ["a"], "headline": True}}}
        self.assertEqual(registry.headline_targets(doc), ["x", "w"])
        langs = registry.load_languages(discover=False)
        self.assertEqual(registry.headline_targets(langs), [n for n, s in langs.items() if s.get("headline") is True])

    def test_availability(self):
        ok, _ = registry.is_target_available({"cwd": ".", "cmd": ["python3"]})
        self.assertTrue(ok)
        ok, why = registry.is_target_available({"cwd": ".", "cmd": ["/definitely/not/here"]})
        self.assertFalse(ok)
        self.assertIn("not found", why)
        ok, why = registry.is_target_available({"cwd": ".", "cmd": None})
        self.assertFalse(ok)
        if shutil.which("node"):
            ok, why = registry.is_target_available({"cwd": "langs/js", "cmd": ["node", "nope.mjs"]})
            self.assertFalse(ok)
            self.assertIn("entrypoint not found", why)


class JsRuntimes(unittest.TestCase):
    JS = ("js-node24", "js-node20", "js-node22", "js-bun", "js-deno")

    def test_js_family_defaults_and_targets(self):
        langs = registry.load_languages(discover=False)
        for name in self.JS:
            self.assertIn(name, langs)
            self.assertEqual(langs[name]["family"], "js")
            self.assertEqual(langs[name]["cwd"], "langs/js")
            self.assertEqual(langs[name]["cmd"][-1], "qsp.mjs")
        self.assertEqual([n for n in self.JS if langs[n]["headline"]], ["js-node24"])
        self.assertEqual(langs["js-node24"]["cmd"][0], "node")
        self.assertEqual(langs["js-deno"]["cmd"][1:3], ["run", "--quiet"])
        for name in self.JS[1:]:
            self.assertTrue(langs[name]["cmd"][0].startswith(os.path.expanduser("~") + "/"), name)

    def test_entrypoint_arg_skips_launcher_subcommand_and_flags(self):
        self.assertEqual(registry._entrypoint_arg(["node", "qsp.mjs"]), "qsp.mjs")
        self.assertEqual(registry._entrypoint_arg(["bun", "qsp.mjs"]), "qsp.mjs")
        self.assertEqual(registry._entrypoint_arg(["deno", "run", "--quiet", "qsp.mjs"]), "qsp.mjs")
        self.assertEqual(registry._entrypoint_arg(["dotnet", "QSP.Cli/bin/Release/net8.0/QSP.Cli.dll"]),
                         "QSP.Cli/bin/Release/net8.0/QSP.Cli.dll")
        self.assertIsNone(registry._entrypoint_arg(["python3", "-m", "qsp"]))
        self.assertIsNone(registry._entrypoint_arg(["./bin/qsp-cli"]))

    def test_deno_missing_entrypoint_is_reported(self):
        ok, why = registry.is_target_available({"cwd": "langs/js", "cmd": [sys.executable, "run", "--quiet", "nope.mjs"]})
        self.assertFalse(ok)
        self.assertIn("entrypoint not found", why)
        ok, why = registry.is_target_available({"cwd": "langs/js", "cmd": ["/definitely/not/here/deno", "run", "--quiet", "qsp.mjs"],
                                                "install": "./scripts/setup-runtimes.sh"})
        self.assertFalse(ok)
        self.assertIn("install with: ./scripts/setup-runtimes.sh", why)


class Cli(unittest.TestCase):
    def run_cli(self, script, *args, path=None):
        env = dict(os.environ)
        if path is not None:
            env["PATH"] = path
        return subprocess.run([sys.executable, str(CORE / script), *args], capture_output=True, text=True, env=env, timeout=300)

    def test_list(self):
        for script in ("verify.py", "sweep.py"):
            p = self.run_cli(script, "--list")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("python-3.14", p.stdout)

    def test_unknown_lang_fails(self):
        p = self.run_cli("verify.py", "--lang", "does-not-exist", "--skip-missing")
        self.assertEqual(p.returncode, 2)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_skip_missing(self):
        p = self.run_cli("verify.py", "--skip-missing", "--quiet", path="/nonexistent")
        self.assertIn("SKIP js-node24: executable not found: node", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        p2 = self.run_cli("verify.py", "--quiet", path="/nonexistent")
        self.assertEqual(p2.returncode, 2)
        self.assertIn(": unavailable", p2.stderr)
        p3 = self.run_cli("verify.py", "--lang", "js-node24", "--skip-missing", path="/nonexistent")
        self.assertEqual(p3.returncode, 2)
        self.assertIn("js-node24: unavailable", p3.stderr)
        p4 = self.run_cli("sweep.py", "--max-digits", "4", "--repeats", "1", "--skip-missing", path="/nonexistent")
        self.assertIn("SKIP js-node24", p4.stderr)
        self.assertNotIn("Traceback", p4.stderr)


if __name__ == "__main__":
    unittest.main()
