#!/usr/bin/env python3
"""Generate reproducible white paper statistics from recorded Full and Max sweeps.

    python3 core/paper_stats.py --output docs/white-paper-stats
    python3 core/paper_stats.py --output docs/white-paper-stats --check
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "c-gcc14-native"
COUNTERS = ("B", "fb_size", "relations", "deps_tried", "partial_relations", "combined_relations", "polys")
STAGES = ("guards", "factor_base", "sieve", "gf2", "extract")
MIN_DIGITS = 12
BOOTSTRAP_SEED = 20261229
COLORS = ("#0072b2", "#d55e00", "#009e73", "#cc79a7", "#e69f00", "#56b4e9")


def geomean(values):
    values = list(values)
    if not values:
        return None
    if any(v is None or not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("Geometric means require positive finite timings")
    return math.exp(math.fsum(math.log(v) for v in values) / len(values))


def percentile_interval(values):
    values = sorted(values)
    if not values:
        return None

    def at(q):
        p = (len(values) - 1) * q
        lo = int(math.floor(p))
        hi = int(math.ceil(p))
        return values[lo] + (values[hi] - values[lo]) * (p - lo)

    return [at(0.025), at(0.975)]


def rank_summary(logs, families):
    means = {n: math.exp(math.fsum(v) / len(v)) for n, v in logs.items()}
    targets = sorted(means, key=means.get)
    best = {}
    for n in means:
        f = families[n]
        if f not in best or means[n] < means[best[f]]:
            best[f] = n
    family_targets = sorted(best.values(), key=means.get)
    return means, targets, {f: best[f] for f in sorted(best, key=lambda f: means[best[f]])}, family_targets


def performance(ids, vectors, times, families, reference, iterations):
    ids = [i for i in ids if all(i in times[n] for n in times)]
    if not ids:
        return None
    logs = {n: [math.log(times[n][i]) for i in ids] for n in times}
    means, targets, best, family_targets = rank_summary(logs, families)
    strata = defaultdict(list)
    for j, i in enumerate(ids):
        strata[vectors[i]["digits"]].append(j)
    rng = random.Random(BOOTSTRAP_SEED)
    samples = {n: [] for n in means}
    family_spreads, target_spreads = [], []
    if iterations:
        for _ in range(iterations):
            picked = [rng.choice(group) for group in strata.values() for _ in group]
            bs = {n: math.fsum(logs[n][j] for j in picked) / len(picked) for n in logs}
            for n in logs:
                samples[n].append(math.exp(bs[n] - bs[reference]))
            fb = {}
            for n in logs:
                f = families[n]
                fb[f] = min(fb.get(f, math.inf), bs[n])
            family_spreads.append(math.exp(max(fb.values()) - min(fb.values())))
            target_spreads.append(math.exp(max(bs.values()) - min(bs.values())))
    result = {
        "vectors": len(ids),
        "min_digits": min(vectors[i]["digits"] for i in ids),
        "max_digits": max(vectors[i]["digits"] for i in ids),
        "reference": reference,
        "targets": {
            n: {
                "family": families[n],
                "geomean_ms": means[n],
                "ratio_to_reference": means[n] / means[reference],
                "input_bootstrap_95": percentile_interval(samples[n]) if iterations else None,
            }
            for n in targets
        },
        "best_per_family": best,
        "family_spread": {
            "fastest": family_targets[0],
            "slowest": family_targets[-1],
            "ratio": means[family_targets[-1]] / means[family_targets[0]],
            "input_bootstrap_95": percentile_interval(family_spreads),
        },
        "target_spread": {
            "fastest": targets[0],
            "slowest": targets[-1],
            "ratio": means[targets[-1]] / means[targets[0]],
            "input_bootstrap_95": percentile_interval(target_spreads),
        },
    }
    return result


def analyze(full, maximum, reference=REFERENCE, iterations=1000):
    if full.get("schema_version") not in (2, 3):
        raise ValueError("Expected repeated Full sweep data in schema v2 or v3")
    vectors = {v["id"]: v for v in full["vectors"]}
    languages = full["languages"]
    if reference not in languages:
        raise ValueError(f"Reference target {reference!r} is not in the Full sweep")
    if not vectors or not languages:
        raise ValueError("Full sweep has no vectors or targets")
    families = {n: e["family"] for n, e in languages.items()}
    planned = full.get("repeats")
    if not isinstance(planned, int):
        raise ValueError("Full sweep does not record a repeat count")

    records = {}
    for n, e in languages.items():
        if not e.get("repeats"):
            raise ValueError(f"{n} has no raw repeated measurements")
        records[n] = {}
        for run in e["repeats"]:
            r = run["repeat"]
            if r in records[n]:
                raise ValueError(f"Duplicate repeat {r} for {n}")
            records[n][r] = {}
            for row in run["vectors"]:
                i = row["id"]
                if i not in vectors:
                    raise ValueError(f"Unknown vector {i} for {n}")
                if i in records[n][r]:
                    raise ValueError(f"Duplicate vector {i} in repeat {r} for {n}")
                records[n][r][i] = row

    def counters(n, r, i):
        row = records[n].get(r, {}).get(i)
        if row is None or row.get("status") != "ok":
            return None
        return row.get("counters", vectors[i].get("counters") if full["schema_version"] == 3 else None)

    status = Counter()
    failures, mismatches, uncompared = [], [], []
    coverage = {}
    times = {n: {} for n in languages}
    successful = {n: defaultdict(dict) for n in languages}
    parity_checked = 0
    differences = []
    reduced = 0

    for n in languages:
        local = Counter()
        missing = 0
        for i, v in vectors.items():
            actual = []
            for r in range(planned):
                row = records[n].get(r, {}).get(i)
                if row is None:
                    declared = str(v["digits"]) in languages[n].get("reduced_repeats", full.get("reduced_repeats", {}).get(n, {}))
                    if not declared:
                        missing += 1
                    continue
                actual.append(r)
                s = row.get("status", "unknown")
                local[s] += 1
                status[s] += 1
                if s != "ok":
                    failures.append({"target": n, "repeat": r, "vector": i, "digits": v["digits"], "status": s})
                    continue
                t = row.get("elapsed_ms")
                if t is None or not math.isfinite(t) or t <= 0:
                    raise ValueError(f"Invalid elapsed_ms for {n}, repeat {r}, vector {i}")
                successful[n][i][r] = row
                if row.get("wall_ms") is not None:
                    differences.append(row["wall_ms"] - t)
                c, ref = counters(n, r, i), counters(reference, r, i)
                key = {"target": n, "repeat": r, "vector": i}
                if c is None or any(k not in c for k in COUNTERS):
                    uncompared.append({**key, "reason": "missing counters"})
                elif ref is None or any(k not in ref for k in COUNTERS):
                    uncompared.append({**key, "reason": "reference counters unavailable in this repeat"})
                else:
                    parity_checked += 1
                    diff = {k: {"reference": ref[k], "actual": c[k]} for k in COUNTERS if ref[k] != c[k]}
                    if diff:
                        mismatches.append({**key, "counters": diff})
            if len(actual) and len(actual) < planned:
                reduced += 1
            if successful[n][i]:
                times[n][i] = statistics.median(row["elapsed_ms"] for row in successful[n][i].values())
        extra = sorted(set(records[n]) - set(range(planned)))
        if extra:
            raise ValueError(f"{n} has unexpected repeat indices {extra}")
        coverage[n] = {
            "family": families[n],
            "version": languages[n].get("version"),
            "statuses": dict(sorted(local.items())),
            "missing_records": missing,
            "single_measurement_vectors": sum(len(rows) < 2 for rows in successful[n].values()),
        }

    ids = [i for i, v in vectors.items() if v["digits"] >= MIN_DIGITS]
    common = [i for i in ids if all(i in times[n] for n in languages)]
    ranges = {
        "all": (MIN_DIGITS, max(v["digits"] for v in vectors.values())),
        "through_48": (MIN_DIGITS, 48),
        "49_and_above": (max(MIN_DIGITS, 49), max(v["digits"] for v in vectors.values())),
    }
    perf = {}
    for name, (lo, hi) in ranges.items():
        selected = [i for i in common if lo <= vectors[i]["digits"] <= hi]
        excluded = [i for i in ids if lo <= vectors[i]["digits"] <= hi and i not in set(selected)]
        p = performance(selected, vectors, times, families, reference, iterations)
        if p is not None:
            p["excluded_vectors"] = excluded
        perf[name] = p
    main = perf["all"]
    if main is None:
        raise ValueError("No common solved vectors at 12 digits or above")

    complete = [
        i for i in common
        if all(len(successful[n][i]) == planned for n in languages)
    ]
    repeated = {"vectors": len(complete), "targets": {}}
    for n in languages:
        values = [geomean(successful[n][i][r]["elapsed_ms"] for i in complete) for r in range(planned)]
        ratios = [
            geomean(successful[n][i][r]["elapsed_ms"] / successful[reference][i][r]["elapsed_ms"] for i in complete)
            for r in range(planned)
        ]
        residual = []
        repeated_inputs = []
        for i in complete:
            ls = [math.log(successful[n][i][r]["elapsed_ms"]) for r in range(planned)]
            if len(ls) > 1:
                residual.append(statistics.variance(ls))
                repeated_inputs.append(ls)
        input_var = residual_var = None
        if residual:
            means = [statistics.fmean(ls) for ls in repeated_inputs]
            residual_var = statistics.fmean(residual)
            if len(means) > 1:
                input_var = max(0.0, statistics.variance(means) - residual_var / planned)
        repeated["targets"][n] = {
            "per_repeat_geomean_ms": values,
            "per_repeat_ratio_to_reference": ratios,
            "ratio_min": min((x for x in ratios if x is not None), default=None),
            "ratio_max": max((x for x in ratios if x is not None), default=None),
            "repeat_log_variance": residual_var,
            "input_log_variance_estimate": input_var,
        }

    by_digit = defaultdict(list)
    for i, v in vectors.items():
        by_digit[v["digits"]].append(i)
    curves = {}
    for d, group in sorted(by_digit.items()):
        tier = next(t for t in full["tiers"] if t["from"] <= d <= t["to"])
        trim = tier.get("trim", 0)
        curves[str(d)] = {}
        for n in languages:
            # Rank vectors by their median across successful repeats, so the same
            # vectors are trimmed in every repeat (trimming within the same vector).
            per_vector = {
                i: [successful[n][i][r]["elapsed_ms"] for r in range(planned) if r in successful[n][i]]
                for i in group
            }
            per_vector = {i: ts for i, ts in per_vector.items() if ts}
            order = sorted(per_vector, key=lambda i: (statistics.median(per_vector[i]), i))
            trimmed = set(order[:trim] + order[len(order) - trim:]) if trim > 0 and len(order) > 2 * trim else set()
            kept_vectors = [i for i in order if i not in trimmed]
            kept = [t for i in kept_vectors for t in per_vector[i]]
            curves[str(d)][n] = {
                "median_ms": statistics.median(kept) if kept else None,
                "min_ms": min(kept) if kept else None,
                "max_ms": max(kept) if kept else None,
                "observations": len(kept),
                "vectors": len(kept_vectors),
                "trimmed_vectors": sorted(trimmed),
                "repeats": len({r for i in kept_vectors for r in range(planned) if r in successful[n][i]}),
            }

    stage_profiles = {}
    selected_digits = sorted({d for d in (20, 35, 48, 55) if d in by_digit} or {max(by_digit)})
    for d in selected_digits:
        group = [i for i in by_digit[d] if all(i in times[n] for n in languages)]
        stage_profiles[str(d)] = {}
        for f, n in main["best_per_family"].items():
            sums = {s: 0.0 for s in STAGES}
            used = 0
            for i in group:
                rows = list(successful[n][i].values())
                if all(all(s in row.get("stage_ms", {}) for s in STAGES) for row in rows):
                    used += 1
                    for s in STAGES:
                        sums[s] += statistics.median(row["stage_ms"][s] for row in rows)
            total = sum(sums.values())
            stage_profiles[str(d)][f] = {
                "target": n,
                "vectors": used,
                "sum_ms": sums,
                "shares": {s: sums[s] / total if total else None for s in STAGES},
            }

    resources = {n: {} for n in languages}
    for n in languages:
        peaks = [row["peak_rss_mb"] for i in common for row in successful[n][i].values() if row.get("peak_rss_mb") is not None]
        cpus = [
            statistics.median(row["cpu_ms"] for row in successful[n][i].values())
            for i in common
            if all(row.get("cpu_ms") is not None for row in successful[n][i].values())
        ]
        resources[n] = {
            "max_peak_rss_mb": max(peaks, default=None),
            "median_cpu_ms": statistics.median(cpus) if cpus else None,
        }

    env = full.get("environment", {})
    max_rows = []
    for n, e in maximum.get("languages", {}).items():
        passed = [s for s in e.get("sizes", []) if s.get("passed") and s["digits"] == e.get("max_digits")]
        rows = [v for s in passed for v in s.get("vectors", []) if v.get("status") == "ok"]
        peaks = [v["peak_rss_mb"] for v in rows if v.get("peak_rss_mb") is not None]
        max_rows.append({
            "target": n,
            "family": e["family"],
            "max_digits": e.get("max_digits"),
            "first_fail_digits": e.get("first_fail_digits"),
            "first_fail_reasons": e.get("first_fail_reasons", []),
            "median_ms": statistics.median(v["elapsed_ms"] for v in rows) if rows else None,
            "max_peak_rss_mb": max(peaks, default=None),
            "best_full_target": main["best_per_family"].get(e["family"]),
        })

    def run_info(doc):
        return {k: doc.get(k) for k in ("id", "spec_version", "git_commit", "recorded_at", "schema_version")}

    return {
        "full": run_info(full),
        "max": run_info(maximum),
        "protocol": {
            "targets": len(languages),
            "vectors": len(vectors),
            "min_digits": min(v["digits"] for v in vectors.values()),
            "max_digits": max(v["digits"] for v in vectors.values()),
            "seeds": full.get("seeds"),
            "planned_repeats": planned,
            "tiers": full.get("tiers"),
            "timeout_s": full.get("timeout_s"),
            "total_wall_s": full.get("total_wall_s"),
            "bootstrap_iterations": iterations,
            "bootstrap_seed": BOOTSTRAP_SEED,
        },
        "environment": {
            k: env[k] for k in ("cpu_model", "cpu_cores", "ram_mb", "kernel", "os", "arch", "timing_method", "load_avg_start", "load_avg_end")
            if k in env
        },
        "parity": {
            "reference": reference,
            "counters": list(COUNTERS),
            "recorded": sum(status.values()),
            "statuses": dict(sorted(status.items())),
            "compared": parity_checked,
            "mismatches": mismatches,
            "uncompared": uncompared,
            "missing_records": sum(c["missing_records"] for c in coverage.values()),
            "reduced_target_vectors": reduced,
        },
        "failures": failures,
        "coverage": coverage,
        "performance": perf,
        "repeat_variation": repeated,
        "curves": curves,
        "stages": stage_profiles,
        "resources": resources,
        "max_results": max_rows,
        "wall_check": {
            "observations": len(differences),
            "min_wall_minus_inner_ms": min(differences, default=None),
            "max_wall_minus_inner_ms": max(differences, default=None),
        },
    }


def fmt(v, digits=3):
    return "n/a" if v is None else f"{v:.{digits}f}"


def interval(v):
    return "n/a" if v is None else f"{v[0]:.3f} to {v[1]:.3f}"


def table(headers, rows):
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", " ").replace("<", "&lt;").replace(">", "&gt;")
    return "\n".join([
        "| " + " | ".join(map(cell, headers)) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *["| " + " | ".join(cell(v) for v in row) + " |" for row in rows],
    ])


def svg_start(title, width=900, height=540):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title, quote=True)}">',
        f"<title>{html.escape(title)}</title>",
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        '<g font-family="sans-serif" font-size="12" fill="#222222">',
        f'<text x="24" y="30" font-size="19" font-weight="bold">{html.escape(title)}</text>',
    ]


def runtime_svg(data):
    p = data["performance"]["all"]
    out = svg_start("Runtime of the fastest overall target in each family")
    digits = [int(d) for d in data["curves"]]
    best = list(p["best_per_family"].items())
    values = [c[n]["median_ms"] for c in data["curves"].values() for _, n in best if c[n]["median_ms"] is not None]
    lo = math.floor(math.log10(min(values)))
    hi = math.ceil(math.log10(max(values)))
    if hi == lo:
        hi += 1
    left, right, top, bottom = 85, 870, 55, 410

    def x(d):
        return left + (d - min(digits)) / max(1, max(digits) - min(digits)) * (right - left)

    def y(v):
        return bottom - (math.log10(v) - lo) / (hi - lo) * (bottom - top)

    for k in range(lo, hi + 1):
        yy = y(10 ** k)
        out.append(f'<line x1="{left}" x2="{right}" y1="{yy:.2f}" y2="{yy:.2f}" stroke="#dddddd"/>')
        out.append(f'<text x="{left-8}" y="{yy+4:.2f}" text-anchor="end">{10.0**k:g}</text>')
    for d in sorted(set(digits[::5] + [digits[-1]])):
        out.append(f'<text x="{x(d):.2f}" y="{bottom+20}" text-anchor="middle">{d}</text>')
    out.append('<text x="475" y="452" text-anchor="middle">Decimal digits</text>')
    out.append('<text transform="translate(20 235) rotate(-90)" text-anchor="middle">Median inner time (ms)</text>')
    for j, (f, n) in enumerate(best):
        color = COLORS[j % len(COLORS)]
        points = " ".join(
            f'{x(d):.2f},{y(data["curves"][str(d)][n]["median_ms"]):.2f}'
            for d in digits if data["curves"][str(d)][n]["median_ms"] is not None
        )
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        lx, ly = 85 + (j % 3) * 260, 485 + (j // 3) * 23
        out.append(f'<line x1="{lx}" x2="{lx+22}" y1="{ly-4}" y2="{ly-4}" stroke="{color}" stroke-width="3"/>')
        out.append(f'<text x="{lx+29}" y="{ly}">{html.escape(n)}</text>')
    return "\n".join(out + ["</g>", "</svg>", ""])


def ratios_svg(data):
    p = data["performance"]["all"]
    entries = list(p["targets"].items())
    height = 100 + len(entries) * 23
    title = f'Relative runtime against {p["reference"]}'
    out = svg_start(title, height=height)
    all_values = [1.0]
    for _, e in entries:
        all_values += [e["ratio_to_reference"], *(e["input_bootstrap_95"] or [])]
    lo = min(0, math.floor(math.log10(min(all_values))))
    hi = max(1, math.ceil(math.log10(max(all_values))))

    def x(v):
        return 190 + (math.log10(v) - lo) / (hi - lo) * 620

    for k in range(lo, hi + 1):
        out.append(f'<line x1="{x(10**k):.2f}" x2="{x(10**k):.2f}" y1="48" y2="{height-45}" stroke="#dddddd"/>')
        out.append(f'<text x="{x(10**k):.2f}" y="{height-25}" text-anchor="middle">{10.0**k:g}x</text>')
    for j, (n, e) in enumerate(entries):
        yy = 62 + j * 23
        color = COLORS[list(p["best_per_family"]).index(e["family"]) % len(COLORS)]
        out.append(f'<text x="178" y="{yy+4}" text-anchor="end">{html.escape(n)}</text>')
        if e["input_bootstrap_95"]:
            a, b = e["input_bootstrap_95"]
            out.append(f'<line x1="{x(a):.2f}" x2="{x(b):.2f}" y1="{yy}" y2="{yy}" stroke="{color}" stroke-width="2"/>')
        out.append(f'<circle cx="{x(e["ratio_to_reference"]):.2f}" cy="{yy}" r="4" fill="{color}"/>')
    return "\n".join(out + ["</g>", "</svg>", ""])


def stages_svg(data):
    entries = [(d, e) for d, fs in data["stages"].items() for e in fs.values()]
    height = 145 + len(entries) * 21
    out = svg_start("Share of recorded stage time", height=height)
    for j, (d, e) in enumerate(entries):
        yy = 50 + j * 21
        out.append(f'<text x="210" y="{yy+12}" text-anchor="end">{html.escape(d + "d  " + e["target"])}</text>')
        xx = 222.0
        for k, s in enumerate(STAGES):
            w = 640 * (e["shares"][s] or 0)
            out.append(f'<rect x="{xx:.2f}" y="{yy}" width="{w:.2f}" height="16" fill="{COLORS[k]}"/>')
            xx += w
    for k, s in enumerate(STAGES):
        lx = 35 + k * 170
        out.append(f'<rect x="{lx}" y="{height-55}" width="12" height="12" fill="{COLORS[k]}"/>')
        out.append(f'<text x="{lx+18}" y="{height-44}">{html.escape(s)}</text>')
    return "\n".join(out + ["</g>", "</svg>", ""])


def markdown(data):
    p = data["performance"]["all"]
    protocol, parity = data["protocol"], data["parity"]
    out = [
        "# QSP white paper statistics",
        "",
        "Generated by `python3 core/paper_stats.py --output docs/white-paper-stats`. "
        "These are recorded benchmark results; conformance and human steering (RQ5) are separate sources.",
        "",
        "## Recorded runs",
        "",
        table(["Run", "ID", "Spec", "Measured commit"], [
            [label, data[key]["id"], data[key]["spec_version"], data[key]["git_commit"]]
            for label, key in (("Full", "full"), ("Max", "max"))
        ]),
        "",
        f'Full contains {protocol["targets"]} targets and {protocol["vectors"]} vectors '
        f'from {protocol["min_digits"]} to {protocol["max_digits"]} digits, with {protocol["planned_repeats"]} planned repeats. '
        f'Seeds: {", ".join(map(str, protocol["seeds"] or []))}.',
        "",
        table(["Digits", "Vectors per digit", "Trim at each end per repeat", "Timeout (s)"], [
            [f'{t["from"]} to {t["to"]}', t["per_digit"], t.get("trim", 0), t.get("timeout_s", protocol["timeout_s"])]
            for t in protocol["tiers"]
        ]),
        "",
        "## Environment",
        "",
        table(["Field", "Recorded value"], [
            [k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v]
            for k, v in data["environment"].items()
        ]),
        "",
        "## Counter parity and completion",
        "",
        f'Recorded {parity["recorded"]} vector repeats: '
        + ", ".join(f"{v} {k}" for k, v in parity["statuses"].items()) + ". "
        f'{parity["compared"]} solved results were compared with `{parity["reference"]}` in the same repeat '
        f'(including the reference itself): {len(parity["mismatches"])} mismatches, '
        f'{len(parity["uncompared"])} solved results not compared, and {parity["missing_records"]} unexpected missing records.',
        "",
        f'{parity["reduced_target_vectors"]} target and vector pairs have fewer than the planned number of recorded repeats.',
        "",
    ]
    if data["failures"]:
        out += [
            table(["Target", "Repeat (starting at 0)", "Vector", "Status"], [
                [f["target"], f["repeat"], f["vector"], f["status"]] for f in data["failures"]
            ]), "",
        ]
    out += [
        "## Performance",
        "",
        "Each vector contributes the median of its successful inner timings. The geometric mean gives every included vector equal weight and does not trim vectors. "
        "All targets use the same set of vectors, those solved at least once by every target. "
        "This common set differs from the dashboard's family-specific scoring, so family selections can differ.",
        "",
        f'Intervals resample input vectors {protocol["bootstrap_iterations"]} times within each digit '
        f'(seed {protocol["bootstrap_seed"]}), using the same inputs for every target. '
        "They describe variation across inputs conditional on the recorded timings, with the reference target fixed. "
        "They are not intervals for run-to-run variation.",
        "",
    ]
    for name, a in data["performance"].items():
        if a is None:
            continue
        fs, ts = a["family_spread"], a["target_spread"]
        out += [
            f'### {a["min_digits"]} to {a["max_digits"]} digits',
            "",
            f'{a["vectors"]} common vectors. Excluded because at least one target solved them in no repeat: '
            + (", ".join(a["excluded_vectors"]) or "none") + ".",
            "",
            f'Best-of-family spread: {fs["ratio"]:.2f}x (`{fs["slowest"]}` / `{fs["fastest"]}`), '
            f'input bootstrap interval {interval(fs["input_bootstrap_95"])}. '
            f'All-target spread: {ts["ratio"]:.2f}x (`{ts["slowest"]}` / `{ts["fastest"]}`), '
            f'input bootstrap interval {interval(ts["input_bootstrap_95"])}.',
            "",
        ]
        rows = a["targets"].items() if name == "all" else [(n, a["targets"][n]) for n in a["best_per_family"].values()]
        out += [
            table(["Target", "Family", "Geometric mean (ms)", f'Ratio to `{a["reference"]}`', "Input bootstrap 95%"], [
                [n, e["family"], fmt(e["geomean_ms"]), fmt(e["ratio_to_reference"]), interval(e["input_bootstrap_95"])]
                for n, e in rows
            ]), "",
        ]
    rep = data["repeat_variation"]
    out += [
        "## Variation between repeats",
        "",
        f'This comparison uses {rep["vectors"]} vectors at 12 digits and above that every target solved in every planned repeat. '
        "The range below is the observed minimum and maximum across repeats, not a confidence interval. "
        "Within-vector variance is the average variance of log inner time across repeats. "
        "Estimated input variance subtracts that variance divided by the number of repeats from the variance of the per-vector mean log times, "
        "and includes differences between digit sizes.",
        "",
        table(
            ["Target", *[f"Repeat {r} ratio" for r in range(protocol["planned_repeats"])], "Within-vector log variance", "Estimated input log variance", "All-data vectors with fewer than 2 successes"],
            [
                [n, *[fmt(v) for v in e["per_repeat_ratio_to_reference"]], fmt(e["repeat_log_variance"], 5),
                 fmt(e["input_log_variance_estimate"], 5), data["coverage"][n]["single_measurement_vectors"]]
                for n, e in rep["targets"].items()
            ],
        ), "",
        "## CPU and memory",
        "",
        "CPU is the median across common vectors of each vector's median successful CPU time. "
        "Per-vector CPU time is sampled in clock ticks and can read as zero for short vectors. Memory is the highest recorded per-vector process peak on those vectors.",
        "",
        table(["Target", "Runtime", "Median CPU (ms)", "Highest peak RSS (MB)"], [
            [n, data["coverage"][n]["version"], fmt(e["median_cpu_ms"]), fmt(e["max_peak_rss_mb"], 1)]
            for n, e in data["resources"].items()
        ]), "",
        "## Stages",
        "",
        "Shares use the sum across common vectors of the median successful time for each stage. "
        "Family representatives are those selected over all common vectors at 12 digits and above.",
        "",
        table(["Digits", "Target", "Vectors", *STAGES], [
            [d, e["target"], e["vectors"], *[
                "n/a" if e["shares"][s] is None else f'{100*e["shares"][s]:.1f}%' for s in STAGES
            ]]
            for d, fs in data["stages"].items() for e in fs.values()
        ]), "",
        "## Max",
        "",
        "Max is reported with its own recorded specification version and run ID.",
        "",
        table(["Target", "Family", "Highest passed digits", "First failed digits", "Median at highest passed size (ms)", "Peak RSS (MB)", "Best Full target here"], [
            [e["target"], e["family"], e["max_digits"], e["first_fail_digits"], fmt(e["median_ms"]), fmt(e["max_peak_rss_mb"], 1), e["best_full_target"]]
            for e in data["max_results"]
        ]), "",
        "## Timing sanity check",
        "",
        f'Across {data["wall_check"]["observations"]} solved results, wall time minus inner time ranges from '
        f'{fmt(data["wall_check"]["min_wall_minus_inner_ms"])} ms to {fmt(data["wall_check"]["max_wall_minus_inner_ms"])} ms.',
        "",
        "## Figures",
        "",
        "The runtime figure plots median inner time by digit. Where the recorded tiers trim, the fastest and slowest vectors of each digit are chosen once per target by each vector's median across its successful repeats, and every repeat of those vectors is dropped, so the same vectors are trimmed in every repeat.",
        "",
        "![Runtime by digit count](runtime.svg)",
        "",
        "![Relative runtime by target](ratios.svg)",
        "",
        "![Stage time shares](stages.svg)",
        "",
    ]
    return "\n".join(out)


def generate(root=ROOT, full_path=None, max_path=None, reference=REFERENCE, iterations=1000):
    full_path = Path(full_path or root / "metrics/sweep.json")
    max_path = Path(max_path or root / "metrics/sweep-max.json")
    inputs, docs = {}, {}
    for key, path in (("full", full_path), ("max", max_path)):
        raw = path.read_bytes()
        docs[key] = json.loads(raw)
        try:
            name = str(path.resolve().relative_to(root.resolve()))
        except ValueError:
            name = path.name
        inputs[key] = {"path": name, "sha256": hashlib.sha256(raw).hexdigest()}
    data = {"inputs": inputs, **analyze(docs["full"], docs["max"], reference, iterations)}
    return {
        "stats.json": json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        "README.md": markdown(data),
        "runtime.svg": runtime_svg(data),
        "ratios.svg": ratios_svg(data),
        "stages.svg": stages_svg(data),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--full", type=Path, default=ROOT / "metrics/sweep.json")
    parser.add_argument("--max", type=Path, default=ROOT / "metrics/sweep-max.json")
    parser.add_argument("--reference", default=REFERENCE)
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Fail if the output directory differs from regenerated files")
    args = parser.parse_args(argv)
    if args.bootstrap < 0:
        parser.error("--bootstrap must be non-negative")
    try:
        files = generate(ROOT, args.full, args.max, args.reference, args.bootstrap)
    except ValueError as e:
        parser.exit(1, f"error: {e}\n")
    if args.check:
        stale = [n for n, content in files.items() if not (args.output / n).is_file() or (args.output / n).read_bytes() != content.encode()]
        if stale:
            parser.exit(1, "Out-of-date white paper statistics: " + ", ".join(stale) + "\n")
        print("White paper statistics are up to date.")
        return 0
    args.output.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (args.output / name).write_text(content, encoding="utf-8", newline="\n")
    print(f"Wrote {len(files)} files to {args.output}")
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
