"""Shared test helpers: load the language-agnostic vectors from core/vectors."""

from __future__ import annotations

import json
import os
from pathlib import Path

VECTORS_DIR = Path(__file__).resolve().parents[3] / "core" / "vectors"

# Fast tier by default; QSP_TIER=all (or standard) also runs the heavier vectors.
TIER = os.environ.get("QSP_TIER", "fast")


def load_vectors() -> list[dict]:
    vectors = json.loads((VECTORS_DIR / "semiprimes.json").read_text())["vectors"]
    return [v for v in vectors if TIER == "all" or v["tier"] == TIER]


def load_isqrt_vectors() -> list[dict]:
    return json.loads((VECTORS_DIR / "isqrt.json").read_text())["vectors"]
