# QSP Metrics Dashboard

A [Vite+](https://viteplus.dev) (`vite-plus`) + Vue 3 dashboard for the QSP
cross-language factoring metrics. It reads the shared, versioned metrics file
[`../metrics/runs.json`](../metrics/runs.json) (schema_version 1) produced by
`core/verify.py --record`.

## Develop / build

```bash
npm install        # first time only
npm run dev        # or: npx vp dev    -> http://localhost:5173
npm run build      # or: npx vp build  -> dist/ (self-contained, includes data/runs.json)
npm run preview    # or: npx vp preview
```

## Data wiring

`vite.config.ts` serves `../metrics/runs.json` (cold conformance runs, `core/verify.py --record`) at
`/data/runs.json` and `../metrics/sweep.json` (warm N-digit sweep, `core/sweep.py --record`) at
`/data/sweep.json` live during `vp dev`, and emits both into `dist/data/` at build time, so recording
a new run or sweep appears with no manual copying. `../metrics/sweep-quick.json` (Quick bench,
`core/sweep.py --quick --record`) is served the same way at `/data/sweep-quick.json`; the source switch
`Full sweep | Quick bench | Conformance` picks which one drives the KPI strip, heat-map, sweep charts and vector table.

## Metrics page

One scannable dashboard (no tabs): run selector, **KPI strip** (conformance per language, warm-sweep
geometric-mean speedup + largest N solved under the cutoff, algorithmic parity), the **per-language pipeline
heat-map** (share of runtime in each of the five Spec v2 stages on one shared heat scale, with a compact scope pill bar
(`Sweep ≥ 12d`, `Max`, `Validation`) and inline `B / |FB| / M / deps` parity
counters), the **N-digit sweep** charts (log scaling curves with min-max bands and an optional
L<sub>N</sub>[½,1] shape; relative speed vs a selectable baseline language; stage share by digit count),
then run history, the conformance matrix and a filterable vector table with speedup + parity columns.
Warm/cold and inner/wall toggles apply to all three sweep charts.

Everything scales automatically to N languages and N historical runs. Charts are
hand-rolled SVG (no heavy chart dependency). Dark/light theme toggle included.

## Algorithm page

The top-level **Algorithm** page (`#algorithm`, next to `#metrics`) is a read-only learning/tuning guide:
the spec's seven stages, a formula-only **B(N)/M(N) scaling explorer** (knobs on the scaling functions, no solver),
and a replay of real runs. The browser never factors anything: the replay data is
[`../metrics/traces.json`](../metrics/traces.json), generated from `langs/python` by
`python3 core/trace.py` (served at `/data/traces.json`, emitted into `dist/data/traces.json`).
Hash state (`#algorithm?d=13&t=n-1000036000099&f=asym&qr=1`, `#algorithm?...`) survives a refresh.

## Log page

The top-level **Log** page (`#log`, optional `#log?cat=algorithm&lang=python`) is a read-only timeline of
algorithm (spec/math) and language (`langs/`) milestones from [`../metrics/changelog.json`](../metrics/changelog.json)
(schema_version 1), served at `/data/changelog.json`. Append entries with
`python3 core/log_entry.py --category <algorithm|language|tooling> --kind <spec|tuning|added|updated|fix|tooling> --title … --summary … --highlight …`
(commit hash and timestamp default to HEAD).
