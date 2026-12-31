"""Lossless compact storage for Full sweep documents (metrics/sweep.json, schema_version 3).

Schema v3 keeps only what cannot be derived:
  * top-level "vectors" gain the vector's "counters" (identical for every target and repeat);
  * each language entry drops its aggregated "vectors" / "buckets" and each repeat drops its "buckets"
    (all recomputed with core/sweep.py's own aggregation);
  * raw per-repeat vector records drop "counters" when they equal the vector's stored counters, drop
    "digits" / "seed" when they equal the top-level vector's, and drop "error": null on solved records.
expand_sweep() rebuilds the schema v2 document exactly (same keys, key order and values); documents that are
not schema v3 (v1 / v2) are returned unchanged.
"""
from __future__ import annotations

import copy

COMPACT_SCHEMA_VERSION = 3
EXPANDED_SCHEMA_VERSION = 2

# Raw record fields that repeat the top-level vector entry.
_VECTOR_FIELDS = ("digits", "seed")


def is_compact(doc) -> bool:
    return isinstance(doc, dict) and doc.get("schema_version") == COMPACT_SCHEMA_VERSION and doc.get("mode", "full") == "full"


def _vector_counters(doc: dict) -> dict[str, dict]:
    """Counters per vector id, taken from the first raw record that has them (document order)."""
    found: dict[str, dict] = {}
    for entry in (doc.get("languages") or {}).values():
        for run in entry.get("repeats") or []:
            for row in run.get("vectors") or []:
                c = row.get("counters")
                if c is not None and row["id"] not in found:
                    found[row["id"]] = c
    return found


def compact_sweep(doc: dict) -> dict:
    """Schema v2 Full sweep document -> schema v3 (lossless). Other documents are returned unchanged."""
    if not isinstance(doc, dict) or doc.get("schema_version") != EXPANDED_SCHEMA_VERSION or doc.get("mode", "full") != "full":
        return doc
    if not any((e.get("repeats") for e in (doc.get("languages") or {}).values())):
        return doc  # no raw repeats to rebuild aggregates from: keep v2
    counters = _vector_counters(doc)
    out = {k: copy.deepcopy(v) for k, v in doc.items()}
    out["schema_version"] = COMPACT_SCHEMA_VERSION
    vectors = []
    for v in doc.get("vectors") or []:
        nv = dict(v)
        if v["id"] in counters and "counters" not in nv:
            nv["counters"] = copy.deepcopy(counters[v["id"]])
        vectors.append(nv)
    out["vectors"] = vectors
    top = {v["id"]: v for v in doc.get("vectors") or []}
    languages = {}
    for name, entry in (doc.get("languages") or {}).items():
        ne: dict = {}
        for k, val in entry.items():
            if k in ("vectors", "buckets"):
                continue
            if k == "repeats":
                runs = []
                for run in val:
                    nr = {rk: copy.deepcopy(rv) for rk, rv in run.items() if rk != "buckets"}
                    nr["vectors"] = [_compact_row(row, top, counters) for row in run.get("vectors") or []]
                    runs.append(nr)
                ne["repeats"] = runs
                order = _counters_order(val, counters)
                if order is not None:
                    ne["counters_key_order"] = order
            else:
                ne[k] = copy.deepcopy(val)
        languages[name] = ne
    out["languages"] = languages
    return out


def _counters_order(runs: list, counters: dict) -> list[str] | None:
    """Key order of this target's raw counters when it differs from the stored top-level counters, else None.

    Go's encoding/json writes map keys sorted, so Go records list counters alphabetically while every other
    target uses the canonical order. The order is part of the serialized v2 document, so it is recorded.
    """
    for run in runs:
        for row in run.get("vectors") or []:
            c = row.get("counters")
            if isinstance(c, dict) and row["id"] in counters:
                if list(c.keys()) != list(counters[row["id"]].keys()):
                    return list(c.keys())
                return None
    return None


def _compact_row(row: dict, top: dict, counters: dict) -> dict:
    tv = top.get(row["id"], {})
    drop = set()
    if "counters" in row and row["id"] in counters and row["counters"] == counters[row["id"]]:
        drop.add("counters")
    for f in _VECTOR_FIELDS:
        if f in row and f in tv and row[f] == tv[f]:
            drop.add(f)
    if row.get("status") == "ok" and "error" in row and row["error"] is None:
        drop.add("error")
    return {k: copy.deepcopy(v) for k, v in row.items() if k not in drop}


def _expand_row(row: dict, top: dict, counters: dict, order: list[str] | None = None) -> dict:
    tv = top.get(row["id"])
    out: dict = {}
    for k, v in row.items():
        out[k] = copy.deepcopy(v)
        if k == "status" and v == "ok" and "error" not in row:
            out["error"] = None
        if k == "id" and tv is not None:
            for f in _VECTOR_FIELDS:
                if f not in row and f in tv:
                    out[f] = copy.deepcopy(tv[f])
    if "counters" not in row and row.get("status") == "ok" and row["id"] in counters:
        c = counters[row["id"]]
        if order:
            c = {**{k: c[k] for k in order if k in c}, **{k: v for k, v in c.items() if k not in order}}
        out["counters"] = copy.deepcopy(c)
    return out


def expand_sweep(doc):
    """Schema v3 Full sweep document -> schema v2. v1 / v2 documents (and anything else) are returned unchanged."""
    if not is_compact(doc):
        return doc
    import sweep  # local import: sweep.py imports this module

    out: dict = {}
    for k, v in doc.items():
        out[k] = copy.deepcopy(v)
    out["schema_version"] = EXPANDED_SCHEMA_VERSION
    top_compact = doc.get("vectors") or []
    counters = {v["id"]: v["counters"] for v in top_compact if v.get("counters") is not None}
    top = [{k: copy.deepcopy(v) for k, v in tv.items() if k != "counters"} for tv in top_compact]
    out["vectors"] = top
    top_by_id = {v["id"]: v for v in top}
    tiers = doc.get("tiers") or []
    planned = doc.get("repeats")
    languages = {}
    for name, entry in (doc.get("languages") or {}).items():
        runs = []
        order = entry.get("counters_key_order")
        for run in entry.get("repeats") or []:
            rows = [_expand_row(r, top_by_id, counters, order) for r in run.get("vectors") or []]
            nr: dict = {}
            for k, v in run.items():
                nr[k] = rows if k == "vectors" else copy.deepcopy(v)
                if k == "vectors":
                    nr["buckets"] = sweep.aggregate(rows, tiers)
            runs.append(nr)
        ne: dict = {}
        if runs:
            combined = sweep.combine_repeats(name, {}, entry.get("version"), runs, top, tiers, planned_repeats=planned)
        inserted = False
        for k, v in entry.items():
            if k == "repeats":
                ne["vectors"] = combined["vectors"]
                ne["buckets"] = combined["buckets"]
                ne["repeats"] = runs
                inserted = True
            elif k != "counters_key_order":
                ne[k] = copy.deepcopy(v)
        if not inserted and runs:
            ne["vectors"] = combined["vectors"]
            ne["buckets"] = combined["buckets"]
        languages[name] = ne
    out["languages"] = languages
    return out


def load_sweep(path):
    """Read a sweep document from path, expanded to schema v2."""
    import json
    from pathlib import Path

    return expand_sweep(json.loads(Path(path).read_text()))
