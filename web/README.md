# QSP Dashboard

A [Vite+](https://viteplus.dev) (`vite-plus`) + Vue 3 site for QSP: the cross-language factoring
results, a walkthrough of the algorithm, and the project log. It is built from the shared, versioned
files in [`../metrics/`](../metrics/), which the runners under `../core/` record (see the root README).

## Stack

Built from the shared static-site template: Vite+ (`vp`), Vue 3 (`<script setup>`, TS strict), Tailwind v4
(CSS-first), file-based routing (`unplugin-vue-router`), `@unhead/vue` for per-page title and
description, and `@quickwire/qssg` to prerender every route to static HTML. It is published to GitHub Pages. `@quickwire/qssg` is vendored in `vendor/` and installed from that file. The short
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
prerenders every route into `dist/<route>/index.html` and writes `dist/sitemap.xml`.
`dist/data/qsp-*.json` is emitted by the client build and is left alone by prerendering. There is no `build`
npm script because vp does not allow a task and a script with the same name; CI runs
`pnpm exec vp run build`.

## Routes

Routes are path-based: one `.vue` file per page in `src/pages/` is one route, and the build prerenders all of
them (`src/route-map.d.ts` is generated). What each page renders is described in its own file; the list below
only says what it is for.

| URL            | File                        | Purpose                                                                                  |
| -------------- | --------------------------- | ---------------------------------------------------------------------------------------- |
| `/`            | `src/pages/index.vue`       | Home: headline results, leaderboard and charts; `?detailed=1` adds the test detail       |
| `/variants`    | `src/pages/variants.vue`    | Language and runtime tree with live per-target numbers; its Logs pill embeds `LogsPanel` |
| `/algorithm`   | `src/pages/algorithm.vue`   | Scrolling walkthrough of the spec's stages, replayed from recorded traces                |
| `/white-paper` | `src/pages/white-paper.vue` | Draft white-paper outline (static text)                                                  |
| `/log`         | `src/pages/log.vue`         | Standalone changelog timeline (a thin wrapper around `src/components/LogsPanel.vue`)     |

**Detailed mode** is a header toggle (`src/useDetailedMode.ts`), shared by Home and Algorithm. Off shows the
short view; on adds the filters, toggles and expanded sections. It is not persisted, but `/?detailed=1`
turns it on, and `/diagnostics` and the old `#metrics` hash redirect there (`src/main.ts`).

Page state lives in the query string, written with `router.replace` so it does not add history entries
(page switches do push), for example `/algorithm?t=n-1000036000099&s=1` and
`/log?cat=algorithm&lang=python&q=sieve`. The pages read the query once on load.

The dashboard used to be hash-routed. Old links still work: `#metrics`, `#metrics/<sub>`, `#algorithm?...`
and `#log?...` are redirected to the path routes with the same parameters (`public/legacy-hash.js` before
hydration, `src/lib/legacyHash.ts` in-app).

## Static prerender

Every route is rendered at build time, so anything that touches the browser (`fetch`, `window`,
`document`, `localStorage`, `matchMedia`, `ResizeObserver`, `requestAnimationFrame`, canvas sizing) runs
only from `onMounted`, event handlers, or behind a `typeof window` guard. The prerendered HTML is the
loading state of each data-driven page; the data loads in the browser from the slim data bundle (see Data wiring).

## Styling

Tailwind v4 is wired in through `@tailwindcss/vite`; there is no `tailwind.config.js`.

- `src/styles/main.css` imports Tailwind's theme and utilities layers (not Preflight, so the dashboard
  keeps its own reset) and the two files below.
- `src/styles/theme.css`: `@theme inline` tokens that point at the runtime palette (`bg-panel`,
  `text-dim`, `border-line-soft`, ...), plus a pixel-literal spacing and text scale.
- `src/styles/palette.css`: the dark/light palette. Per-variant colours are fixed hex values
  committed in `src/runtimes.ts` (`VARIANT_COLORS`), derived once from each language's brand colour.
- `src/styles/base.css`: the dashboard's global component styles (cards, tables, controls, charts).
  They are unlayered on purpose, so the cascade is the same as before Tailwind.

Component-local styles stay in scoped `<style>` blocks.

## Data wiring

Three classes of data:

1. **Compiled into the site.** `../metrics/traces.json` (Algorithm) and `../metrics/changelog.json` (Log) are
   imported as lazy chunks (`src/lib/trace.ts`, `src/lib/changelog.ts`) and ship as content-hashed
   `/assets/*` files (immutable caching). No runtime fetch.
2. **`qsp-ui-bundle.json`, the only runtime data fetch.** A slim columnar JSON built from
   `runs.json`, `sweep.json` and `sweep-quick.json` (a small fraction of the raw size).
   It keeps only what the UI reads: sweep `buckets`, the top-level `vectors` catalog, per-vector `seed` and
   unused run settings are dropped, shared test-vector metadata is stored once in a catalog, and each language's
   vectors are parallel arrays. All older runs are kept. The encoder is `src/lib/uiBundleEncode.ts`, the
   decoder (and format description) `src/lib/uiBundle.ts`. `src/useData.ts` holds the decoded data in
   module-level `shallowRef`s, caches the raw text in `localStorage` (`qsp:v1:ui-bundle` =
   `{ etag, savedAt, raw }`), renders from it on the first client frame, then revalidates with one conditional
   GET (`If-None-Match` -> `304`). Failures keep the cached data on screen.
3. **`qsp-dataset-full.json`, a download only.** Every `metrics/*.json` intact in one file, linked from the Home
   footer. It is never fetched while rendering and never stored in `localStorage`.

Both files are built into the site and served from `/data/`. `vite.config.ts` generates them from the current
`../metrics/*.json` and serves them at `/data/*` in `vp dev` (with `ETag` and `304`, regenerated when a metrics
file changes), and emits them into `dist/data/` at build time.

```bash
vp run data:build # write both files to web/.data-out/ and print minified/gzip/brotli sizes
vp run data:test # round-trip test: decode the slim bundle and compare to metrics/*.json
```

## Page data sources

- **Home, Variants:** the slim UI bundle (`useMetrics()` in `src/useData.ts`); Variants also reads the language tree in
  `src/variants.ts`.
- **Algorithm:** `../metrics/traces.json`, generated from `langs/python` by `python3 core/trace.py`. The browser never
  factors anything; it replays recorded runs, plus a formula-only B(N)/M(N) scaling explorer.
- **Log (`/log` and the Variants Logs pill):** `../metrics/changelog.json`, appended with `python3 core/log_entry.py`
  (`--help` lists the categories and kinds).
- **White paper:** static text in the page.

## Deploy

[`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) runs `pnpm exec vp check`,
`pnpm run data:test` and `pnpm exec vp run build` (all in `web/`) on pull requests targeting `main` and on pushes to
`main`. Pull requests only check and build. On pushes to `main`, and on manual `workflow_dispatch` runs on `main`,
it publishes the prebuilt `web/dist/` to GitHub Pages with `actions/configure-pages`,
`actions/upload-pages-artifact` and `actions/deploy-pages`.

The site is a project Pages site, served at <https://b-meyer.github.io/quadratic-sieve/>. The workflow therefore
builds with `QSP_BASE=/quadratic-sieve/`, which `vite.config.ts` uses as Vite's `base`, so asset, route, font,
favicon and `/data/` URLs are written under that subpath. Local `vp dev`, `vp preview` and plain builds leave
`QSP_BASE` unset and stay at `/`. The workflow also adds `dist/.nojekyll` (Pages otherwise drops files whose names
start with `_`, such as `assets/_plugin-vue_export-helper-*.js`) and copies `dist/index.html` to `dist/404.html`,
so unknown paths and the `/diagnostics` redirect still reach the router. Every real route is prerendered and has
its own HTML.

GitHub Pages cannot set response headers, so the caching, HSTS, CSP and other security headers a host config could
add are not set on Pages; browsers use their default caching.

Publishing needs Pages enabled once in the repository settings with **Source: GitHub Actions**. The production
origin used for the sitemap is `SITE.url` in `src/site.ts` (`https://b-meyer.github.io`); the sitemap generator
appends the base path, giving `https://b-meyer.github.io/quadratic-sieve/...`.

`.vite-hooks/pre-commit` (`vp staged`) is carried over from the template but is not installed
automatically: `web/` is a subfolder of the repo, and `vp config` would point the whole repository's
hooks at it.
