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

`vite.config.ts` serves `../metrics/runs.json` at `/data/runs.json` live during
`vp dev` and emits it into `dist/data/runs.json` at build time, so recording a new
run (`python3 core/verify.py --tier all --record`) appears with no manual copying.

## Views

- **Overview** — run selector, summary KPIs, run-over-run history, scaling curve.
- **Timings** — per-vector timing bars across languages, scaling curve (time vs digits).
- **Conformance** — vector × language status matrix and a sortable/filterable table.
- **Pipeline** — SVG of the abstracted 7-stage Quadratic Sieve (`core/spec/algorithm.md`).

Everything scales automatically to N languages and N historical runs. Charts are
hand-rolled SVG (no heavy chart dependency). Dark/light theme toggle included.

## Algorithm page

The top-level **Algorithm** page (`#algorithm`, next to `#metrics`) is a read-only learning/tuning guide:
the spec's seven stages, a formula-only **B(N)/M(N) scaling explorer** (knobs on the scaling functions, no solver),
and a replay of real runs. The browser never factors anything: the replay data is
[`../metrics/traces.json`](../metrics/traces.json), generated from `langs/python` by
`python3 core/trace.py` (served at `/data/traces.json`, emitted into `dist/data/traces.json`).
Hash state (`#algorithm?d=13&t=n-1000036000099&f=asym&qr=1`, `#metrics/timings`) survives a refresh.

## Log page

The top-level **Log** page (`#log`, optional `#log?cat=algorithm&lang=python`) is a read-only timeline of
algorithm (spec/math) and language (`langs/`) milestones from [`../metrics/changelog.json`](../metrics/changelog.json)
(schema_version 1), served at `/data/changelog.json`. Append entries with
`python3 core/log_entry.py --category <algorithm|language|tooling> --kind <spec|tuning|added|updated|fix|tooling> --title … --summary … --highlight …`
(commit hash and timestamp default to HEAD).
