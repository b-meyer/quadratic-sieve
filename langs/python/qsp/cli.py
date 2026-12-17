"""Command line entrypoint: `python3 -m qsp <n>` (see core/spec/cli.md)."""

from __future__ import annotations

import json
import re
import sys
import time

from .errors import FactorizationFailedError, InvalidInputError
from .factorizer import QuadraticSieveFactorizer

EXIT_OK, EXIT_FAILED, EXIT_INVALID = 0, 1, 2
_INTEGER = re.compile(r"-?[0-9]+")


def parse_n(text: str) -> int:
    text = text.strip()
    if not (text.isascii() and _INTEGER.fullmatch(text)):
        raise InvalidInputError(f"not a decimal integer: {text!r}")
    return int(text)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("usage: python3 -m qsp [N]   (reads N from stdin when omitted)", file=sys.stderr)
        return EXIT_INVALID
    raw = args[0] if args else sys.stdin.read()
    sys.set_int_max_str_digits(0)
    start = time.perf_counter()
    try:
        n = parse_n(raw)
        result = QuadraticSieveFactorizer().factor(n)
    except InvalidInputError as exc:
        _emit({"n": raw.strip(), "status": "invalid", "error": str(exc)})
        return EXIT_INVALID
    except FactorizationFailedError as exc:
        _emit({"n": str(n), "status": "failed", "error": str(exc)})
        return EXIT_FAILED
    elapsed_ms = (time.perf_counter() - start) * 1000
    _emit(
        {
            "n": str(result.n),
            "status": "prime" if result.is_trivial else "factored",
            "p": str(result.p),
            "q": str(result.q),
            "elapsed_ms": round(elapsed_ms, 3),
        }
    )
    return EXIT_OK


def _emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload))
