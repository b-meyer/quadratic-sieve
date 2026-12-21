# QSP Metrics Dashboard

A [Vite+](https://viteplus.dev) (`vite-plus`) + Vue 3 dashboard for the QSP
cross-language factoring metrics. It reads the shared, versioned metrics file
[`../metrics/runs.json`](../metrics/runs.json) (schema_version 1) produced by
`core/verify.py --record`.

## Stack

Built from the static-site SWA template: Vite+ (`vp`), Vue 3 (`<script setup>`, TS strict), Tailwind v4
(CSS-first), file-based routing (`unplugin-vue-router`), `@unhead/vue` for per-page title and
description, and `@quickwire/qssg` to prerender every route to static HTML. It deploys to an Azure Static
Web App. `@quickwire/qssg` is vendored in `vendor/` and installed from that file. The short
version of the toolchain rules is below.

## Develop / build

`vp` is the only entry point; do not call `pnpm` / `npm` / `yarn` directly.

```bash
corepack enable    # activates the pinned pnpm that vp delegates to
vp install         # first time only
vp dev             # dev server -> http://localhost:51460
vp check           # fmt + lint + .ts type-check (vp check --fix to auto-fix)
vp run build       # .vue type-check (vue-tsc) + prerender (qssg) -> dist/   (NOT `vp build`)
vp preview         # serve the built dist/ locally
```

`vp build` only produces an SPA `dist/index.html`. The real build is the `vp run build` task
(`run.tasks.build` in `vite.config.ts`): it depends on the `check` task (`vue-tsc --noEmit`), then `qssg`
prerenders `/`, `/algorithm` and `/log` into `dist/<route>/index.html` and writes `dist/sitemap.xml`.
`dist/data/qsp-*.json` is emitted by the client build and is left alone by prerendering. There is no `build`
npm script because vp does not allow a task and a script with the same name; CI runs
`pnpm exec vp run build`.

## Routes

Routes are path-based (one `.vue` file per page in `src/pages/`; `src/route-map.d.ts` is generated).

| URL          | Page      | File                      |
| ------------ | --------- | ------------------------- |
| `/`          | Metrics   | `src/pages/index.vue`     |
| `/algorithm` | Algorithm | `src/pages/algorithm.vue` |
| `/log`       | Log       | `src/pages/log.vue`       |

Page state lives in the query string, written with `router.replace` so it does not add history entries
(page switches do push): `/algorithm?t=n-1000036000099&s=1`, `/log?cat=algorithm&lang=python&q=sieve`.
The pages read the query once on load. The Metrics page has no URL state.

The dashboard used to be hash-routed. Old links still work: on the client, `#metrics`,
`#metrics/<sub>`, `#algorithm?...` and `#log?...` are redirected to `/`, `/algorithm?...` and
`/log?...` with the same parameters (`src/lib/legacyHash.ts`). The hosted URL shape changed from
`/#algorithm` to `/algorithm`.

## Static prerender

Every route is rendered at build time, so anything that touches the browser (`fetch`, `window`,
`document`, `localStorage`, `matchMedia`, `ResizeObserver`, `requestAnimationFrame`, canvas sizing) runs
only from `onMounted`, event handlers, or behind a `typeof window` guard. The prerendered HTML is the
loading state of each page; the data loads in the browser from the slim data bundle (see Data wiring).

## Styling

Tailwind v4 is wired in through `@tailwindcss/vite`; there is no `tailwind.config.js`.

- `src/styles/main.css` imports Tailwind's theme and utilities layers (not Preflight, so the dashboard
  keeps its own reset) and the two files below.
- `src/styles/theme.css`: `@theme inline` tokens that point at the runtime palette (`bg-panel`,
  `text-dim`, `border-line-soft`, ...), plus a pixel-literal spacing and text scale.
- `src/styles/palette.css`: the dark/light palette and the OKLCH family-hue ramps
  (`--fam-<family>-l-lo` ...) that `src/runtimes.ts` turns into per-variant shades.
- `src/styles/base.css`: the dashboard's global component styles (cards, tables, controls, charts).
  They are unlayered on purpose, so the cascade is the same as before Tailwind.

Component-local styles stay in scoped `<style>` blocks.

## Data wiring

Three classes of data (issue #39):

1. **Compiled into the site.** `../metrics/traces.json` (Algorithm) and `../metrics/changelog.json` (Log) are
   imported as lazy chunks (`src/lib/trace.ts`, `src/lib/changelog.ts`) and ship as content-hashed
   `/assets/*` files (immutable caching). No runtime fetch.
2. **`qsp-ui-bundle.json`, the only runtime data fetch.** A slim columnar JSON built from
   `runs.json`, `sweep.json` and `sweep-quick.json` (~1.5 MB minified, ~300 KB Brotli, versus ~7 MB).
   It keeps only what the UI reads: sweep `buckets`, the top-level `vectors` catalog, per-vector `seed` and
   unused run settings are dropped, shared test-vector metadata is stored once in a catalog, and each language's
   vectors are parallel arrays. All older runs are kept. The encoder is `src/lib/uiBundleEncode.ts`, the
   decoder (and format description) `src/lib/uiBundle.ts`. `src/useData.ts` holds the decoded data in
   module-level `shallowRef`s, caches the raw text in `localStorage` (`qsp:v1:ui-bundle` =
   `{ etag, savedAt, raw }`), renders from it on the first client frame, then revalidates with one conditional
   GET (`If-None-Match` -> `304`). Failures keep the cached data on screen.
3. **`qsp-dataset-full.json`, a download only.** Every `metrics/*.json` intact in one file, linked from the Home
   footer. It is never fetched while rendering and never stored in `localStorage`.

Where the two blobs come from: with `VITE_DATA_BASE_URL` set at build time the app reads them from that URL
(the public blob container); otherwise from the site's own `/data/`. `vite.config.ts` generates both from the
current `../metrics/*.json` and serves them at `/data/*` in `vp dev` (with `ETag` and `304`, regenerated when a
metrics file changes), and emits them into `dist/data/` at build time as the fallback.

```bash
vp run data:build # write both blobs to web/.data-out/ and print minified/gzip/brotli sizes
vp run data:test # round-trip test: decode the slim bundle and compare to metrics/*.json
vp run data:publish -- --dry-run   # build and show what would be uploaded (no Azure calls)
QSP_DATA_STORAGE_ACCOUNT=<account> vp run data:publish   # upload changed blobs (az login first)
```

`scripts/publish-data.mjs` uses the Azure CLI (`az storage blob upload --auth-mode login`), skips a blob whose
stored SHA-256 (blob metadata) and `Cache-Control` already match, and sets
`Cache-Control: public, max-age=60` and `Content-Type: application/json`. Options: `--account`, `--container`
(default `data`, or `QSP_DATA_CONTAINER`), `--force`, `--dry-run`. Publishing new results needs no site rebuild.

One-time storage setup (not provisioned yet):

- A storage account with a container (e.g. `data`) set to blob-level public read.
- CORS on the Blob service: allowed origin the site, methods `GET, HEAD`, allowed request header
  `If-None-Match`, exposed response header `ETag` (the client revalidates on it).
- Build the site with `VITE_DATA_BASE_URL=https://<account>.blob.core.windows.net/<container>`. The CSP
  `connect-src` in `public/staticwebapp.config.json` already allows `https://*.blob.core.windows.net`.

The source switch `Full sweep | Quick bench | Conformance` picks which sweep drives the KPI strip, heat-map,
sweep charts and vector table.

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

The top-level **Algorithm** page (`/algorithm`) is a read-only learning/tuning guide:
the spec's seven stages, a formula-only **B(N)/M(N) scaling explorer** (knobs on the scaling functions, no solver),
and a replay of real runs. The browser never factors anything: the replay data is
[`../metrics/traces.json`](../metrics/traces.json), generated from `langs/python` by
`python3 core/trace.py` (compiled into the site as a lazy chunk).
Query state (`/algorithm?d=13&t=n-1000036000099&f=asym&qr=1`) survives a refresh.

## Log page

The top-level **Log** page (`/log`, optional `/log?cat=algorithm&lang=python`) is a read-only timeline of
algorithm (spec/math) and language (`langs/`) milestones from [`../metrics/changelog.json`](../metrics/changelog.json)
(schema_version 1), compiled into the site as a lazy chunk. Append entries with
`python3 core/log_entry.py --category <algorithm|language|tooling> --kind <spec|tuning|added|updated|fix|tooling> --title … --summary … --highlight …`
(commit hash and timestamp default to HEAD).

## Deploy

[`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) runs `pnpm exec vp check` and
`pnpm exec vp run build` (in `web/`) on pull requests targeting `main` and on pushes to `main`/`release`.
It deploys the prebuilt `web/dist/` to `stapp-qsp-prod` (in `rg-qsp-prod`) on pushes to `release` or manual
`workflow_dispatch` runs, using the repository secret `AZURE_STATIC_WEB_APPS_API_TOKEN`.
`public/staticwebapp.config.json` sets the SPA fallback, caching, and a self-only CSP with
`'unsafe-inline'` for styles (Vue `:style` bindings and the SVG charts need it).

Resources follow Azure Cloud Adoption Framework (CAF) naming (`rg-qsp-prod` / `stapp-qsp-prod`, region
`centralus`, `Free` SKU). `infra/main.bicep` and `infra/main.bicepparam` provision the Static Web App:

```bash
az group create -n rg-qsp-prod -l centralus
az deployment group create -g rg-qsp-prod -f infra/main.bicep -p infra/main.bicepparam
az staticwebapp secrets list -g rg-qsp-prod -n stapp-qsp-prod --query "properties.apiKey" -o tsv | gh secret set AZURE_STATIC_WEB_APPS_API_TOKEN
```

Before the first deploy, set the real origin in `src/site.ts` (used for the sitemap).

`.vite-hooks/pre-commit` (`vp staged`) is carried over from the template but is not installed
automatically: `web/` is a subfolder of the repo, and `vp config` would point the whole repository's
hooks at it.
