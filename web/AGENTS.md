# AGENTS.md

Machine-readable agent instructions. Humans read [README.md](./README.md).

## Project

A marketing-site template: a single static site built with Vite+ (`vp`) + Vue 3 (`<script setup>`, TS strict) + Tailwind v4 (CSS-first) + `@quickwire/qssg` (static prerender) + file-based routing (`unplugin-vue-router`). Built output deploys to one Azure Static Web App via `azure-pipelines.yml`. No backend, database, auth, or tests.

The `pnpm-workspace.yaml` exists only for the dependency `catalog:` / overrides — this is **not** a monorepo; there are no workspace packages.

## Structure

- **Site facts** — `src/site.ts` (`SITE`: name, canonical `url`). `vite.config.ts` imports it for the sitemap hostname.
- **Routes** — `src/pages/*.vue`. File name = URL. Add a page → add `src/pages/<name>.vue`; the route and its types regenerate into `src/route-map.d.ts` automatically (don't hand-edit that file).
- **Layout** — none yet. `App.vue` is just `<RouterView />`; add a layout component when the site has one.
- **Styles** — only two stylesheets: `src/styles/main.css` (Tailwind import, `@font-face` blocks, the `@layer base` element defaults, the `detail:` / `short` custom variants, and the custom `@utility` definitions: `btn`, `btn-active`, `seg`, `nav-backdrop`, and `border-{l,t,r,b}-dashed`) and `src/styles/theme.css` (`@theme static` tokens: light/dark colours, pixel-literal spacing and text scale, fonts, radii, shadow; plus the plain CSS variable `--nav-h`). See the styling rule under Conventions.
- **Entry** — `src/main.ts` (`createSSGApp`). **Static assets** — `public/` (served as-is, incl. `staticwebapp.config.json`).
- **Vendored package** — `vendor/quickwire-qssg-0.2.0.tgz`, referenced as `file:` in `package.json`, so installs need only the public npm registry. To upgrade qssg, replace the tarball and update the `file:` path.
- **Alias** — `@/` → `src/`.

## Toolchain — `vp` is the entry point

Never run `pnpm` / `npm` / `yarn` directly — use `vp`.

| Need                 | Command                                                       |
| -------------------- | ------------------------------------------------------------- |
| Install deps         | `vp install`                                                  |
| Add / remove a dep   | `vp add <pkg>` / `vp remove <pkg>`                            |
| Dev server (:51460)  | `vp dev`                                                      |
| Fmt + lint + types   | `vp check` (`vp check --fix` to auto-fix)                     |
| Static build         | `vp run build` (task: `vue-tsc` → `qssg` prerender → `dist/`) |
| Preview built output | `vp preview`                                                  |

⚠️ **`vp build` does a plain SPA Vite build (only `dist/index.html`).** The real build is the **`vp run build` task** (`run.tasks.build` in `vite.config.ts`) — it `dependsOn` the `check` task (`vue-tsc --noEmit`), so a `.vue` type error fails the build before `qssg` prerenders. There is intentionally **no `build` npm script** (vp forbids a run-task and a package.json script of the same name); CI invokes it as `pnpm exec vp run build` (the CI image has no `vp` on PATH — `pnpm exec` resolves it from `node_modules/.bin`). Import configs from `vite-plus`; never `vite` directly.

## Conventions

- `function foo()` declarations, not `const foo = () =>`.
- JSDoc all exports (oxfmt enforces formatting — just write the description).
- Import order: external packages → `@/` → `./`, alphabetical within groups, no blank lines between groups.
- Vue `<script setup>` section order: Imports → Type → Setup → Data → Composed → Computed → Watchers → Methods → Lifecycle.
- **Tailwind v4, CSS-first** — no `tailwind.config.js`. Tokens live in `@theme static { ... }` in `src/styles/theme.css`, which emits them as CSS variables (`--color-*`, `--text-*`, `--font-*`, `--radius-*`, `--shadow-*`); utilities and the remaining plain CSS both read those variables, and `:root.dark` overrides the colour and shadow variables there. Do not use `@theme inline`, which would bake literal values into utilities and break the light theme. The only plain CSS variable is `--nav-h`. `--spacing` is pixel-literal (`p-20` = 20px); `text-N` is a pixel size.
- **Styling rule** — this app has no `<style>` tags; all styling lives in CSS files. 99% or more of the styling must be Tailwind utilities, and custom `@utility` definitions must be kept to a core few (`btn`, `btn-active`, `seg`, `nav-backdrop`, and `border-{l,t,r,b}-dashed`). In `src/styles/main.css`, every element default in `@layer base` and every `@utility` definition is written with `@apply` (using an arbitrary utility only where no built-in one exists); the only raw CSS there is the `@font-face` blocks, which `@apply` cannot express. The majority of classes are written inline in the HTML. Shared patterns from the current site (`.card`, `.badge`, `.chip`, `.tooltip`, …) are written as inline Tailwind utilities when pages are ported, not recreated as named classes; their original CSS is recoverable from commit `8da6071` (`_web/src/styles/base.css`).
- Per-page SEO via `useHead` from `@unhead/vue` (title + description) — see any `src/pages/*.vue`.

## Hard rules

- Bash under Windows: forward slashes, `/dev/null` (not `NUL`).
- **`vp` is the entry point — never run `pnpm` directly except in the CI pipeline** (the CI image has no `vp`, so it uses `pnpm install` / `pnpm exec vp …`). `vp install` / `vp add` / `vp remove` also preserve the `catalog:` overrides that ad-hoc `pnpm` calls corrupt.
- `vp check` type-checks `.ts` (+ fmt/lint) but **not** `.vue` SFCs — those are type-checked by `vue-tsc` via the `check` run-task, which gates `vp run build`. The pre-commit hook (`staged: 'vp check --fix'`, installed by `prepare: vp config`) therefore catches `.ts`/lint/fmt; `.vue` types gate at build.
- Don't hand-edit generated files: `src/route-map.d.ts` (vue-router) and `src/env.d.ts`.
- oxc auto-formats on save and via `vp check --fix` — write the code, let it format.

## Verification

- After a batch of edits: `vp check --fix` (uncached; fmt + lint + types).
- UI changes need browser verification — `vp dev` on http://localhost:51460. Mechanical edits (comments, strings, a single class swap) don't.
