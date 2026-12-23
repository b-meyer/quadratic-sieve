# Static site template

A starting point for a small marketing site: Vue 3 pages prerendered to static HTML and hosted on an Azure Static Web App. It carries the build, lint, prerender and deploy setup shared by two existing client sites, with one bare page and no layout.

## Stack

| Layer      | Choice                                                                  |
| ---------- | ----------------------------------------------------------------------- |
| Build      | [Vite+](https://viteplus.dev) (`vp`) — Vite with the oxc fmt/lint stack |
| Framework  | Vue 3 (`<script setup>` + TS strict)                                    |
| Routing    | `unplugin-vue-router` — file-based routes from `src/pages/`             |
| Prerender  | `@quickwire/qssg` — every page built to static HTML at deploy time      |
| Styling    | Tailwind v4 (CSS-first; no `tailwind.config.js`)                        |
| Head / SEO | `@unhead/vue` — `useHead` per page                                      |
| Hosting    | Azure Static Web App                                                    |

`@quickwire/qssg` is vendored as `vendor/quickwire-qssg-0.2.0.tgz` and installed from that file, so no private feed or `.npmrc` is needed. Everything else comes from the public npm registry.

## Starting a new site

1. Copy this folder, rename it, and `git init`.
2. Fill in `src/site.ts`: site name and production URL.
3. Rename `"name"` in `package.json` and the `<title>` in `index.html`.
4. Replace every `CHANGEME` in `azure-pipelines.yml` and `infra/main.bicepparam`.
5. Set the design tokens in `src/styles/theme.css`, then build the layout and pages.

## Quickstart

`vp` is the only entry point — never call `pnpm` / `npm` / `yarn` directly.

```bash
corepack enable   # activates the pinned pnpm that vp delegates to
vp install        # install dependencies
vp dev            # dev server → http://localhost:51460
vp check          # fmt + lint + .ts type-check (vp check --fix to auto-fix)
vp run build      # .vue type-check (vue-tsc) + prerender (qssg) → dist/   (NOT `vp build`)
vp preview        # serve the built dist/ locally
```

> `vp build` produces only an SPA `dist/index.html`. The real build is the **`vp run build` task** (`run.tasks.build` in `vite.config.ts`): it `dependsOn` the `check` task (`vue-tsc --noEmit`), so a `.vue` type error fails the build, then `qssg` prerenders every route and writes `dist/sitemap.xml`. There is no `build` npm script — CI invokes it as `pnpm exec vp run build` (see [azure-pipelines.yml](./azure-pipelines.yml)).

## Project structure

```
src/
  site.ts       Site name and canonical URL; also read by vite.config.ts
  pages/        Route components — file name = URL
  styles/       main.css (Tailwind import) + theme.css (@theme tokens)
  App.vue       Root — <RouterView />
  main.ts       createSSGApp entry (routes + scroll behavior)
public/         Static assets + staticwebapp.config.json (served as-is)
vendor/         Vendored @quickwire/qssg tarball
infra/          Bicep for the Static Web App
index.html      App shell
vite.config.ts  Plugins (vue, vue-router, tailwind, qssg), @/ alias, port 51460, fmt/lint config
```

Add a page by dropping a `.vue` file in `src/pages/`; the route and its types are generated into `src/route-map.d.ts`.

## Styling

Tokens are declared in `src/styles/theme.css` via `@theme inline`. Spacing is pixel-literal (`p-20` = 20px) and `text-N` is a pixel size (`text-32` = 32px).

## Deploy

CI/CD runs from [azure-pipelines.yml](./azure-pipelines.yml): a push to `release` (or a manual run) runs `vp check`, builds with `qssg`, and deploys `dist/` to the Static Web App.

`public/staticwebapp.config.json` controls the edge:

- **SPA fallback** — unmatched routes rewrite to `/index.html`.
- **Caching** — HTML is served `no-cache`; the hashed `/assets/*` bundle gets `max-age=31536000, immutable`.
- **Security headers** — a self-only `Content-Security-Policy` plus HSTS, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options: SAMEORIGIN` and `X-Content-Type-Options: nosniff`. Adding an external embed, script or font means widening the matching CSP directive (for a Google Maps embed, add `frame-src https://www.google.com`).

### Infrastructure (one-time setup)

Set the resource name and tags in `infra/main.bicepparam`, then provision into the target resource group:

```bash
az deployment group create -g <resource-group> -f infra/main.bicep -p infra/main.bicepparam
az staticwebapp secrets list -n <swa-name> --query "properties.apiKey" -o tsv
```

Create an ADO Library variable group with the name used in `azure-pipelines.yml`, holding a secret `AZURE_STATIC_WEB_APPS_API_TOKEN` set to that token, then create a pipeline from `azure-pipelines.yml`.
