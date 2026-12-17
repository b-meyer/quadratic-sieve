#!/usr/bin/env python3
"""Append an entry to metrics/changelog.json (schema_version 1) cleanly.

The changelog logs two kinds of project milestone for the web dashboard's Log tab (tooling is not logged):
algorithm/spec/math changes, and language additions/updates under langs/. Commit hash
and timestamp default to the current HEAD so entries stay tied to real git history.

  python3 core/log_entry.py --category language --kind added --language rust \
      --title "Rust implementation added" \
      --summary "Full port of the seven-stage spec." \
      --highlight "N unit tests" --highlight "44/44 vectors PASS"

Omit --commit/--timestamp to use HEAD. Entries are inserted newest-first.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "metrics" / "changelog.json"
SCHEMA_VERSION = 1
CATEGORIES = ("algorithm", "language")  # tooling/dashboard work is deliberately not logged
KINDS = ("spec", "tuning", "added", "updated", "fix")


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def slugify(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-").replace("--", "-")[:48]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--category", required=True, choices=CATEGORIES)
    ap.add_argument("--kind", required=True, choices=KINDS)
    ap.add_argument("--title", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--id", help="slug (default: derived from title)")
    ap.add_argument("--commit", help="7-char hash (default: current HEAD)")
    ap.add_argument("--timestamp", help="ISO-8601 (default: HEAD commit time)")
    ap.add_argument("--spec-version", type=int)
    ap.add_argument("--language")
    ap.add_argument("--metrics-commit", help="matching run's git_commit, to link #metrics")
    ap.add_argument("--highlight", action="append", default=[], dest="highlights")
    args = ap.parse_args()

    commit = (args.commit or git("rev-parse", "--short", "HEAD"))[:7]
    timestamp = args.timestamp or git("show", "-s", "--format=%cI", commit)
    entry = {
        "id": args.id or slugify(args.title),
        "timestamp": timestamp,
        "category": args.category,
        "kind": args.kind,
        "title": args.title,
        "summary": args.summary,
        "commit": commit,
        "spec_version": args.spec_version,
        "language": args.language,
        "highlights": args.highlights,
        "metrics_commit": args.metrics_commit,
    }

    doc = json.loads(CHANGELOG.read_text()) if CHANGELOG.exists() else {"schema_version": SCHEMA_VERSION, "entries": []}
    doc.setdefault("entries", [])
    doc["entries"] = [e for e in doc["entries"] if e.get("id") != entry["id"]]
    doc["entries"].append(entry)
    doc["entries"].sort(key=lambda e: e["timestamp"], reverse=True)
    CHANGELOG.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote entry {entry['id']} ({entry['category']}/{entry['kind']}) -> {CHANGELOG} ({len(doc['entries'])} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
