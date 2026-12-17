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
