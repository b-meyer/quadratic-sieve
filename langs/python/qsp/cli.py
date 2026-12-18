"""Command line entrypoint: `python3 -m qsp <n>` or `python3 -m qsp --batch` (see core/spec/cli.md)."""

from __future__ import annotations

import json
import platform
import re
import sys
import sysconfig
import time

from .errors import FactorizationFailedError, InvalidInputError
from .factorizer import QuadraticSieveFactorizer
from .profile import Profile

EXIT_OK, EXIT_FAILED, EXIT_INVALID = 0, 1, 2
_INTEGER = re.compile(r"-?[0-9]+")


def parse_n(text: str) -> int:
    text = text.strip()
    if not (text.isascii() and _INTEGER.fullmatch(text)):
        raise InvalidInputError(f"not a decimal integer: {text!r}")
    return int(text)


def version_string() -> str:
    """Runtime running this CLI, e.g. "CPython 3.14.10", "CPython 3.14.10 (free-threaded)", "PyPy 3.11.17 (PyPy 7.3.x)"."""
    impl = sys.implementation
    text = f"{platform.python_implementation()} {'.'.join(map(str, sys.version_info[:3]))}"
    if impl.name == "pypy":
        text += f" (PyPy {impl.version.major}.{impl.version.minor}.{impl.version.micro})"
    if sysconfig.get_config_var("Py_GIL_DISABLED"):
        text += " (free-threaded)"
    return text


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    sys.set_int_max_str_digits(0)
    if args in (["--version"], ["-V"]):
        print(version_string())
        return EXIT_OK
    if args == ["--batch"]:
        return run_batch(sys.stdin, sys.stdout)
    if len(args) > 1:
        print("usage: python3 -m qsp [N | --batch | --version]   (reads N from stdin when omitted)", file=sys.stderr)
        return EXIT_INVALID
    raw = args[0] if args else sys.stdin.read()
    payload, code = solve(raw)
    _emit(payload)
    return code


def run_batch(source, sink) -> int:
    """Warm batch mode: one N per input line, one JSON line per N (flushed), one process for all of them."""
    for line in source:
        if not line.strip():
            continue
        payload, _ = solve(line)
        sink.write(json.dumps(payload) + "\n")
        sink.flush()
    return EXIT_OK


def solve(raw: str) -> tuple[dict[str, object], int]:
    """Factor one raw input; returns (JSON payload, exit code) per the single-N contract."""
    profile = Profile()
    start = time.perf_counter()
    try:
        n = parse_n(raw)
        result = QuadraticSieveFactorizer().factor(n, profile)
    except InvalidInputError as exc:
        return {"n": raw.strip(), "status": "invalid", "error": str(exc)}, EXIT_INVALID
    except FactorizationFailedError as exc:
        return {"n": str(n), "status": "failed", "error": str(exc)}, EXIT_FAILED
    elapsed_ms = (time.perf_counter() - start) * 1000
    return {
        "n": str(result.n),
        "status": "prime" if result.is_trivial else "factored",
        "p": str(result.p),
        "q": str(result.q),
        "elapsed_ms": round(elapsed_ms, 6),
        "stats": profile.to_stats(),
    }, EXIT_OK


def _emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload))
