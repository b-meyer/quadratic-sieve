# Plan: convert `web/` from Tailwind CSS v4 to UnoCSS

Status: plan only. Nothing here has been implemented, installed or built.

Goal: replace Tailwind with UnoCSS and collapse the site's 3,560 lines of CSS into utility classes, with the same content, look, routes and behaviour.

## 1. Recommendations

1. Use `unocss` 66.15.0 with `presetWind4`, `reset: false`, and `outputToCssLayers: true`.
2. Keep `--color-*` as the only colour variables. Switch themes with `:root.dark`, as today. Do not write `dark:` pairs.
3. Add `detail:` as a small custom variant for `:root.detail`.
4. Write styles inline in the markup. Use shortcuts only for patterns repeated across files and for elements rendered hundreds or thousands of times.
5. End with one CSS file, `fonts.css`. Move the tokens and about 60 lines of element defaults into `uno.config.ts` preflights.
6. Swap the engine first with the legacy CSS still in place, prove parity, then convert one area at a time.
7. Resolve the final cascaded value before translating a rule. Several current values are accidents of specificity or order (section 6), and a line-by-line translation would change the look.

### What can and cannot become a utility

| Group | Result |
| --- | --- |
| Layout, type, colour, borders, SVG paint, pseudo-elements, media queries, state classes | Utilities |
| `btn`, table cells, matrix cells, badges, chips, chart text and similar | Shortcuts, which are themselves composed of utilities |
| `nav-backdrop`, `shadow-pop`, `text-<n>`, token colours | Custom rules in the config |
| `<Transition name="pf">` | Utilities, through Vue's `enter-active-class` props |
| `@font-face` | Not possible. A class cannot declare a font. Stays in `fonts.css` |
| Token values, `:root.dark` overrides, `--nav-h` | Not possible. They are data on `:root`. Preflight |
| `*`, `html`, `body`, bare `a`, `code`, form controls, `:focus-visible`, scrollbars | Preflight. The scrollbar and focus rules must cover every element, and some `code`/`b`/`i` comes from `v-html` |
| Per-frame geometry and data-driven colours in `:style` | Stays inline. The values only exist at runtime |

## 2. Current styling inventory

### 2.1 Setup

| File | Role |
| --- | --- |
| `web/package.json` | `tailwindcss` and `@tailwindcss/vite` `^4.3.2`. Vite is `@voidzero-dev/vite-plus-core@0.3.0`, which bundles Vite 8.2.2 |
| `web/vite.config.ts` | `tailwindcss()` sits after `vue()`; `fmt.sortTailwindcss` is on; `base` is `QSP_BASE` or `/`; `import/no-unassigned-import` allows `**/*.css` |
| `web/src/main.ts` | Imports `./styles/main.css`, runs `initModes()`, reads `--nav-h` from `<html>` for scroll offsets |
| `web/index.html` | Preloads the Inter font through `%BASE_URL%` |
| `web/.vscode/*` | Tailwind file association, formatter, lint setting and extension |
| `web/AGENTS.md`, `web/README.md` | Describe Tailwind v4 and the styling rule |

There are no `<style>` blocks, no `tailwind.config.js` and no `@apply`.

`web/AGENTS.md` already requires at least 99% utilities, written mostly inline, with only a few named utilities. This plan keeps that rule and changes the engine.

### 2.2 Stylesheets

| File in `web/src/styles/` | Lines | Loaded by | What it does |
| --- | ---: | --- | --- |
| `main.css` | 65 | `main.ts` | Tailwind theme and utilities (no Preflight), the `detail` variant, and `@utility` `btn`, `btn-active`, `nav-backdrop` |
| `theme.css` | 131 | `main.css` | `@theme static` tokens, `:root.dark` overrides, `--nav-h` (56px, or 96px at `max-width: 600px`) |
| `base.css` | 101 | `main.css` | Element defaults, nav link colours, focus ring, form controls, scrollbars, tables |
| `fonts.css` | 24 | `main.css` | Inter, Newsreader and the metric-matched `Inter Fallback` |
| `home-page.css` | 942 | `pages/index.vue` | Home and all its chart, matrix and table components, scoped under `.home` |
| `algo-page.css` | 479 | `AlgorithmWalkthrough.vue` | Algorithm shell: top bar, rail, beats, callouts, stage box, plus old global defaults under `:where(.algo)` |
| `algo-n.css` | 718 | `AssemblyN.vue` | Symbolic N stage: mostly SVG fill, stroke and text |
| `algo-stage.css` | 1100 | `AssemblyStage.vue` | Traced-number stage: tiles, cells, elimination, side panel, dense mode, a `max-height: 860px` block |

**Everything except Tailwind's own output is unlayered.** Unlayered CSS beats layered CSS regardless of specificity, so `base.css`, `home-page.css` and the `algo-*` files currently override any conflicting utility. Changing that is the largest source of risk.

### 2.3 Tokens

- Colours, with light and dark values: `bg`, `elev`, `elev-2`, `panel`, `line`, `line-soft`, `fg`, `dim`, `faint`, `accent`, `accent-soft`, `on-accent`, `grid`, `pass`, `fail`, `xfail`, `timeout` and their `-bg` forms, and `c1` to `c8`. `brand` aliases `accent`.
- `--shadow-pop`, also themed.
- `--spacing: 1px`, so `p-20` is 20px.
- Text sizes 12, 13, 14, 16, 18, 22, 28 and 36, in pixels.
- Fonts `sans`, `serif`, `mono`. Radii `panel` 4px, `control` 6px, `pill` 999px.
- Bridge aliases (`--bg`, `--text`, `--border`, `--accent`, `--c3`, `--fs-13` and others) in `home-page.css:4-40` and `algo-page.css:4-21`.

The aliases are also read from scripts and SVG attributes, so deleting them needs edits in:

`pages/index.vue:170`, `runtimes.ts:227`, `StageBreakdownCard.vue:23-27`, `RunSelector.vue:48,66`, `HistoryChart.vue:317`, `ScalingChart.vue:519-626`, `SpeedupRatioChart.vue:330-487`, `AssemblyN.vue:106-107`, `AssemblyStage.vue:272-273,929-993,1079,1126,1714-1748`.

`variantsData.ts:211,223,701` already uses `var(--color-accent)`.

### 2.4 Class usage by area

| Area | Files | State today |
| --- | --- | --- |
| Shell | `App.vue`, `SiteFooter.vue` | Utilities, plus `btn`, `btn-active`, `nav-backdrop`, and nav colours from `base.css` |
| White Paper | `pages/white-paper.vue` | All utilities, many with `!` to beat `base.css`; long repeated heading and list strings |
| Variants | `pages/variants.vue`, `variants/{index,langs,logs}.vue`, `VariantItem.vue`, `LogEntryItem.vue` | All utilities, using `*:`, `data-[chip]`, `before:`/`after:` tree lines and `(--hue)` |
| Home | `pages/index.vue`, `LeaderboardChart`, `StageBreakdownCard`, `ConformanceMatrix`, `RunSelector`, `VectorTable`, `charts/*` | Named classes from `home-page.css`, static `style=""`, and a few `detail:` utilities |
| Algorithm | `AlgorithmWalkthrough`, `AssemblyN`, `AssemblyStage`, six pages in `pages/algorithm/` | Named classes from three files, plus heavy dynamic `:style` |

### 2.5 Dark and Detailed modes

- `useModes.ts` toggles `dark` and `detail` on `<html>`. Dark is saved as `qsp-theme` and falls back to the system preference. Detailed is not saved.
- Dark works only by overriding variables. No `dark:` utility exists in the markup.
- On Home and Variants, Detailed content is in the DOM and is shown by `detail:` utilities. JavaScript also reads `detailed.active` for state such as the selected source, `hideControls` and ARIA attributes.
- **On Algorithm, Detailed text is not in the DOM.** `AlgorithmWalkthrough.vue:517-530` uses `v-if`. That does not meet the "stays in the DOM, driven by a class" constraint. Section 7.6 fixes it.

## 3. UnoCSS findings

Version 66.15.0 was published on 2026-12-23. That is older than the repo's 1,440-minute `minimumReleaseAge`.

Findings marked **(source)** come from the published 66.15.0 package source, or from the `main` branch, rather than the docs. I read those files through a summarising fetch tool and did not run them. The Phase 1 spike must confirm them.

| Finding | Effect here | Reference |
| --- | --- | --- |
| The Vite plugin is `UnoCSS()` from `unocss/vite`, with `uno.config.ts` and `import 'virtual:uno.css'`. The default `global` mode emits one stylesheet | Replaces `tailwindcss()`. Route-level CSS chunks go away | [Vite](https://unocss.dev/integrations/vite) |
| `@unocss/vite` accepts Vite `^8.0.0-0` | Compatible on paper with Vite 8.2.2 | npm metadata |
| `presetWind4` targets Tailwind v4 and has renamed theme keys: `font`, `text`, `radius`, `shadow`, `breakpoint`. It includes its own reset and rem-to-px processing | Closest match for existing classes | [Wind4](https://unocss.dev/presets/wind4) |
| Numbers resolve to `calc(var(--spacing) * N)` **(source)** | `spacing.DEFAULT: '1px'` keeps the pixel scale | [utilities.ts](https://github.com/unocss/unocss/blob/main/packages-presets/preset-wind4/src/utils/utilities.ts) |
| The docs say to set `reset: true` to enable the reset, while the source comment says it defaults to `true` | Set `reset: false` explicitly | [Wind4](https://unocss.dev/presets/wind4) |
| `border` emits only `border-width` **(source)**. Tailwind v4 also sets the style | Without a base `border: 0 solid`, every border disappears | [border.ts](https://github.com/unocss/unocss/blob/v66.15.0/packages-presets/preset-wind4/src/rules/border.ts) |
| Theme colours compile to `color-mix(in srgb, X var(--un-bg-opacity), transparent)` **(source)** | Computed values and transition interpolation could differ. Custom token rules emit plain `var()` | same `utilities.ts` |
| A theme `text` key also emits `line-height: var(--un-leading, …)` **(source)** | Unwanted, because current `text-N` sets size only. A custom rule replaces it | [typography.ts](https://github.com/unocss/unocss/blob/v66.15.0/packages-presets/preset-wind4/src/rules/typography.ts) |
| `max-[600px]:` emits `(max-width: 600px)` **(source)**. Tailwind documents `max-md` as `(width < 48rem)` | Inclusive, so `721px` and `421px` need adjusting | `@unocss/rule-utils`, [Tailwind](https://tailwindcss.com/docs/responsive-design) |
| `hover:` has no `@media (hover: hover)` wrapper **(source)**. `@hover` adds hover and fine-pointer queries | Matches the site's plain `:hover` rules | [Wind3](https://unocss.dev/presets/wind3) |
| Quoted values such as `before:content-['']` are not supported | Use `before:content-empty` | [Wind3](https://unocss.dev/presets/wind3) |
| `h-(--nav-h)` works, but `bg-(--hue)` appears not to resolve as a colour **(source)** | Register `hue` and `ck` as colour names | `utilities.ts`, `size.ts` |
| Both `!x` and `x!` work. `*:` and `**:` exist. Variants stack left to right **(source, docs)** | Existing forms carry over | [Wind4](https://unocss.dev/presets/wind4) |
| Default layers are `imports` -200, `preflights` -100, `shortcuts` -10, `default` 0. Wind4 adds `properties`, `theme` and `base` | Utilities beat shortcuts, which beat base | [Layers](https://unocss.dev/config/layers) |
| `outputToCssLayers` emits native `@layer` | Stops selectors like `input[type='search']` beating a utility | [Layers](https://unocss.dev/config/layers) |
| Order within a layer follows rule order, then the selector. Class order in the HTML does not matter | Never put two conflicting utilities on one element | [Rules](https://unocss.dev/config/rules) |
| `.vue` is scanned by default; `.ts` is not. Runtime-built names like `` `bg-${x}` `` are not found | Keep complete class strings in `.vue` files | [Extracting](https://unocss.dev/guide/extracting) |
| `safelist` always generates the listed classes | Should stay empty. Prefer static lookup objects | [Safelist](https://unocss.dev/config/safelist) |
| Shortcuts combine utilities and accept variants | Replaces `@utility btn` | [Shortcuts](https://unocss.dev/config/shortcuts) |
| Variants return a `matcher` and a `selector` | Enough for `detail:` | [Variants](https://unocss.dev/config/variants) |
| Preflights inject raw CSS | Tokens and element defaults | [Preflights](https://unocss.dev/config/preflights) |
| `transformerDirectives` provides `@apply`, `theme()` and `@screen` | Not needed; no CSS file will use them | [Directives](https://unocss.dev/transformers/directives) |
| `transformerVariantGroup` allows `hover:(a b)` | Optional. Leave it out at first so classes stay searchable | [Variant group](https://unocss.dev/transformers/variant-group) |

### 3.1 Options rejected

- **`presetWind3`**: it follows Tailwind v3 theme keys and rem spacing, so the pixel scale would need extra processing. Keep it only as a fallback if the spike finds a blocking Wind4 bug.
- **`presetAttributify`**: the SVG markup already uses real `fill`, `stroke`, `opacity`, `width` and `x` attributes, and the preset reads attributes as utilities. Its docs also describe extra Vue typing.
- **`vue-scoped`, `per-module`, `dist-chunk` modes**: scoping is unnecessary, and the docs label the last two experimental.
- **`@unocss/reset`**: Tailwind Preflight is deliberately absent today (`main.css:1-5`).

## 4. Target setup

### 4.1 Packages and Vite

From `web/`, using `vp` only:

```bash
vp add -D unocss@66.15.0
vp remove tailwindcss @tailwindcss/vite
```

Check the lockfile diff for unrelated changes to the `catalog:` and override entries. `unocss` lists `@unocss/astro`, `@unocss/postcss` and `@unocss/webpack` as peers; if installation complains, depend on `@unocss/vite`, `@unocss/core` and `@unocss/preset-wind4` directly.

In `vite.config.ts`:

- Replace the import with `import UnoCSS from 'unocss/vite'` and `tailwindcss()` with `UnoCSS()`, in the same position.
- Remove `fmt.sortTailwindcss`. Its default stylesheet is the installed Tailwind `theme.css`, which will be gone ([Oxfmt](https://oxc.rs/docs/guide/usage/formatter/config-file-reference.html)).
- Do not change `base`, `ssgPlugin`, the run tasks or `qspMetrics()`.

There is no direct replacement for class sorting. The UnoCSS docs say its Oxlint support does not yet lint Vue templates ([ESLint](https://unocss.dev/integrations/eslint)).

In `main.ts`:

```ts
import 'virtual:uno.css';
import './styles/fonts.css';
```

During migration, keep importing the legacy CSS too. If `import/no-unassigned-import` rejects the virtual module, add `virtual:uno.css` to its allow list.

### 4.2 `web/uno.config.ts`

This is a sketch. Phase 1 validates it.

```ts
import { defineConfig, presetWind4 } from 'unocss';

const light = { bg: '#fafaf9', elev: '#ffffff' /* …all colours from theme.css:15-46 */ };
const dark = { bg: '#141414', elev: '#1b1b1b' /* …all colours from theme.css:97-128 */ };

// Utility name -> CSS value. `hue` and `ck*` are set per element by inline styles.
const colors: Record<string, string> = {
  ...Object.fromEntries(Object.keys(light).map((k) => [k, `var(--color-${k})`])),
  hue: 'var(--hue)',
  ck: 'var(--ck)',
  'ck-bg': 'var(--ck-bg)',
  'ck-fg': 'var(--ck-fg)',
};
const names = Object.keys(colors).toSorted((a, b) => b.length - a.length).join('|');

function vars(set: Record<string, string>) {
  return Object.entries(set).map(([k, v]) => `--color-${k}:${v};`).join('');
}

function colorRule(prefix: string, property: string) {
  return [
    new RegExp(`^${prefix}-(${names})$`),
    ([, name]: string[]) => ({ [property]: colors[name] }),
  ] as const;
}

export default defineConfig({
  presets: [presetWind4({ preflights: { reset: false } })],
  outputToCssLayers: true,
  theme: {
    colors, // enables bg-accent/12
    spacing: { DEFAULT: '1px' },
    radius: { panel: '4px', control: '6px', pill: '999px' },
    font: { sans: '…', serif: '…', mono: '…' },
  },
  variants: [
    (matcher) =>
      matcher.startsWith('detail:')
        ? { matcher: matcher.slice(7), selector: (s) => `:root.detail ${s}` }
        : matcher,
    (matcher) =>
      matcher.startsWith('short:')
        ? { matcher: matcher.slice(6), parent: '@media (max-height: 860px)' }
        : matcher,
  ],
  rules: [
    [/^text-(\d+(?:\.\d+)?)$/, ([, n]) => ({ 'font-size': `${n}px` })],
    colorRule('text', 'color'),
    colorRule('bg', 'background-color'),
    colorRule('fill', 'fill'),
    colorRule('stroke', 'stroke'),
    colorRule('outline', 'outline-color'),
    // All sides first, then single sides, so border-l-accent beats border-line.
    colorRule('border', 'border-color'),
    colorRule('border-t', 'border-top-color'),
    colorRule('border-r', 'border-right-color'),
    colorRule('border-b', 'border-bottom-color'),
    colorRule('border-l', 'border-left-color'),
    ['shadow-pop', { 'box-shadow': 'var(--shadow-pop)' }],
    ['nav-backdrop', {
      'box-shadow': '0 0 0 100vmax var(--color-bg), 0 1px 0 100vmax var(--color-line-soft)',
      'clip-path': 'inset(0 -100vmax -1px -100vmax)',
    }],
  ],
  shortcuts: { /* section 5.2 */ },
  preflights: [{ layer: 'base', getCSS: () => `/* section 4.3 */` }],
});
```

Notes:

- Custom token rules emit `background-color: var(--color-panel)`, the same as Tailwind does now. This keeps computed-style comparison exact.
- `text-12.5` replaces `text-[12.5px]`. Either form is acceptable.
- Emit every `--color-*` variable unconditionally. Inline styles and SVG attributes read them, and UnoCSS's on-demand theme cannot see that use.
- `brand` is unused in templates and stylesheets apart from its definition. Drop it after a final search.

### 4.3 Base preflight

Emit these in the `base` layer, in this order:

1. `:root{…light, --shadow-pop, --nav-h:56px}`, then `@media (max-width:600px){:root{--nav-h:96px}}`, then `:root.dark{…dark, --shadow-pop}`.
2. `*{box-sizing:border-box}` and `*,::before,::after{border:0 solid}`. The border rule is new and required.
3. The `html, body`, `body`, `#app`, `h1-h3`, `a`, `:focus-visible`, `code`, `button`, form control, range, scrollbar and `table` rules from `base.css`, unchanged.

Do not copy `header nav a` (`base.css:44-50`). Its colours become utilities in `App.vue`.

Two details about item 2:

- `base.css` applies `box-sizing` to `*` only, so pseudo-elements are `content-box` today. Do not extend `box-sizing` to them.
- Native borders on bare buttons would be removed. Every current button sets its own border, but check this in the spike.

### 4.4 Why `fonts.css` stays

The font URLs are `/fonts/…`, and the Pages build must rewrite them to `/quadratic-sieve/fonts/…`. A normal CSS import already does this. I could not confirm that `url()` inside a UnoCSS preflight is rewritten the same way, and moving the file gains nothing.

### 4.5 Utility or shortcut

1. Default to inline utilities.
2. Use a shortcut when the same pattern appears in three or more places with the same meaning, or when an element is rendered in bulk.
3. Shortcuts contain no layout margins. The caller adds those.
4. Express states as mutually exclusive class strings chosen in script. Do not stack a state on top of a conflicting base.

Bulk elements matter because every route is prerendered. The largest trace has 50 primes and 51 relations, so `AssemblyStage` renders 2,550 cells in each of two layers. At about 300 characters of classes per cell, inline utilities would add roughly 1.5 MB of uncompressed HTML to that one route.

## 5. Mapping

### 5.1 Tailwind utilities that change

| Current | UnoCSS | Where |
| --- | --- | --- |
| `before:content-['']`, `after:content-['']` | `before:content-empty`, `after:content-empty` | `VariantItem`, `LogEntryItem` |
| `bg-(--hue)`, `border-(--hue)`, `border-l-(--hue)`, `marker:text-(--hue)` | `bg-hue`, `border-hue`, `border-l-hue`, `marker:text-hue` | `VariantItem` |
| `[border-top-style:dashed]` and siblings | `border-t-dashed`, `border-r-dashed`, `border-b-dashed` | `VariantItem` |
| `max-[721px]:`, `max-[421px]:` | `max-[720px]:`, `max-[420px]:` | White Paper |
| Other `max-[N]:` | Same class. Differs only at exactly N px, where the rule now applies | Shell, White Paper, Variants |
| `text-fg!`, `text-accent!` on links with `btn` | Exclusive colours without `!` | `variants.vue`, `LogEntryItem` |
| `!mt-14`, `!font-bold`, `!tracking-[…]`, `!text-dim` | Same without `!`, once base is layered | White Paper |
| `h-(--nav-h)`, `size-8`, `*:`, `**:`, `data-[chip]:`, `print:`, `wrap-anywhere`, `[scrollbar-width:none]` | Unchanged; confirm in the spike | Various |

The inclusive `max-[600px]:` also makes the header layout agree with the `--nav-h` media query at exactly 600px. Today the two disagree at that width.

### 5.2 Shortcuts

| Shortcut | Expansion | Replaces |
| --- | --- | --- |
| `btn-shape` | `cursor-pointer border rounded-control px-12 py-6 text-13 [font-family:inherit] [transition:background_.12s,border-color_.12s,color_.12s] disabled:opacity-45 disabled:cursor-not-allowed` | Shared part of `btn` and the `.home`/`.algo` button rules |
| `btn` | `btn-shape bg-elev border-line text-fg hover:border-faint disabled:hover:border-line` | `@utility btn` |
| `btn-on` | `btn-shape bg-accent-soft border-accent text-accent hover:border-faint` | `btn` + `btn-active`; used instead of `btn` |
| `seg` | `inline-flex overflow-hidden border border-line rounded-control` | `.control-group` |
| `seg-btn` | `cursor-pointer bg-elev px-12 py-6 text-13 [font-family:inherit] [&+&]:border-l [&+&]:border-l-line` plus the button transition and disabled styles | `.control-group button` |
| `card` | `bg-panel border border-line rounded-panel p-20` | `.card` |
| `label` | `text-12 uppercase tracking-[0.06em] text-faint font-semibold` | `.label` and the repeated Variants/footer labels |
| `chip` | `inline-flex items-center gap-4 border rounded-pill px-8 py-1 font-mono text-12` | Repeated chip strings |
| `badge` | `inline-flex items-center justify-center min-w-52 px-8 py-2 rounded-pill text-12 font-bold tracking-[0.03em] font-mono` | `.badge` |
| `pill` | `inline-flex items-center gap-6 px-11 py-3 rounded-pill text-12 border` | `.pill` |
| `dot` | `inline-block size-9 rounded-[50%]` | `.dot` |
| `tip`, `tip-title`, `tip-row` | The `.tooltip` declarations | Three charts |
| `axis-text`, `axis-title`, `axis-line`, `grid-line` | `fill-*`, `stroke-*`, `text-10.5` and so on | Chart SVG |
| `legend`, `legend-item` | The `.legend` declarations | Four components |
| `th-cell`, `td-cell`, `td-num`, `m-cell` | The table and matrix cell declarations | `VectorTable`, `ConformanceMatrix` |
| `wp-h2`, `wp-h3`, `wp-list`, `wp-toc` | The repeated White Paper strings | `white-paper.vue` |
| `asm-panel`, `asm-title`, `asm-text`, `asm-stat` | Side panel, `.pt`, `.pp`, `.pc` where both stages match | Both stages |
| `asm-cell`, `asm-ecell` and state forms | `.sc`, `.ec`, `.pb` | `AssemblyStage` |

`[&+&]` must be checked in the spike. If it does not generate `.seg-btn + .seg-btn`, put `border-l border-l-line` on every button except the first.

### 5.3 Home

| Current rule | Replacement |
| --- | --- |
| `.home` | `flex flex-col gap-22` |
| `.hero`, `.hero h1`, `.lede` | `px-4 pt-28 pb-6`; `mb-12 text-[clamp(28px,4.2vw,42px)] leading-[1.1] tracking-[-0.025em]`; `m-0 text-17 leading-[1.55] text-dim` |
| `.kpis` | `grid grid-cols-[repeat(4,minmax(0,1fr))] gap-14 max-[900px]:grid-cols-[repeat(2,minmax(0,1fr))] max-[640px]:grid-cols-1` |
| `.kpi`, `.kpi.linked` | `card flex flex-col gap-6 min-h-128`; add `cursor-pointer hover:border-accent` when linked |
| `.kpi-label`, `.kpi-value`, `.kpi-note` | Inline type and flex utilities; `min-h-[calc(2*1.45em)]` on the note |
| `.row`, `.controls`, `.spacer`, `.stack` | `flex flex-wrap items-center gap-12`; same with `gap-8`; `flex-auto`; `flex flex-col gap-16` |
| `.title-row`, `.inline-controls` | `min-h-32 flex-nowrap max-[900px]:flex-wrap`; `hidden detail:inline-flex items-center gap-8 whitespace-nowrap` |
| `.controls-hidden` | `invisible pointer-events-none max-[900px]:hidden` |
| `.lb-line`, `.sc-line`, `.sr-line` | `truncate max-[900px]:whitespace-normal` |
| `.lb-row` and children | Inline grid utilities, with `max-[720px]:` placement changes |
| `.st-row`, `.st-bar`, `.st-in` | Inline grid utilities reading `var(--st-gap,10px)`, `var(--st-bar-h,24px)`, `var(--st-font,12.5px)`, `var(--st-in-font,10.5px)` |
| `.st-seg + .st-seg` | `[&+&]:` form, or a class when `index > 0` |
| `.m-colhead`, `.m-rowhead`, `.m-corner` | `[writing-mode:vertical-rl] rotate-180 …`; `sticky left-0 bg-panel z-1 …`; `sticky left-0 bg-panel z-2` |
| `.m-cell.PASS`, `.dot.bg-PASS`, `.badge.PASS` | Three status-to-class objects in the `.vue` files |
| `.table-wrap`, `thead th`, `tbody td`, `tr:hover` | Inline wrapper; `th-cell`; `td-cell`; `hover:bg-elev` on body rows |
| `.detail-section` | `hidden detail:block scroll-mt-[calc(var(--nav-h)+80px)]` |
| `.embedded > .card` reset | Remove `card` from the child roots. All six children are only used inside `.embedded` |
| Static `style=""` | Utilities, such as `m-0`, `mb-10`, `min-w-320`, `max-w-160 truncate`, `cursor-default` |

### 5.4 Algorithm shell

| Current rule | Replacement |
| --- | --- |
| `.algo.wide` | `flex flex-col mx-[calc(50%-min(900px,50vw-28px))] -mb-72` |
| `.topbar` | `sticky top-[var(--nav-h)] z-30 flex flex-col gap-7 px-2 pt-8 pb-6 border-b border-line-soft bg-bg/88 [backdrop-filter:blur(8px)]` |
| `.pills a` and states | Three exclusive strings: idle, active, and active N |
| `.tick::after`, `.station::before` | `after:` and `before:` utilities with `content-empty`; states chosen in script |
| `.scrolly.numbered` | `relative grid grid-cols-[minmax(270px,30%)_minmax(0,1fr)] gap-22 pt-10 [--stage-top:calc(var(--nav-h)+var(--bar-h)+10px)]` |
| `.beat.numbered` | `block px-4 pt-[calc((100vh-var(--stage-top)-12px)/2)] [overflow-anchor:none] max-[820px]:min-h-[70vh]! max-[820px]:pt-[4vh]` |
| `.beat-pin` | `sticky h-0 top-[calc(var(--stage-top)+(100vh-var(--stage-top)-12px)/2)] max-[820px]:static max-[820px]:h-auto` |
| `.beat-in` | Shared classes plus exclusive active and inactive transforms, each with its `max-[820px]:` form |
| `.callout.*`, `.ctag` | Static lookup by callout kind |
| `.right`, `.stagebox` | `sticky top-[var(--stage-top)] h-[calc(100vh-var(--stage-top)-12px)] max-[820px]:hidden`; inline card classes |

The `calc()` values above omit spaces for readability. In code, write `_` around `+` and `-`, for example `calc(50%_-_min(900px,50vw_-_28px))`, because CSS ignores the whole declaration without those spaces.

For transforms, use the arbitrary property `[transform:translateY(calc(-50%+8px))_scale(var(--fit,1))]`. Separate `translate-*` and `scale-*` utilities can use different CSS properties, and the current transition covers `transform`.

### 5.5 Algorithm stages

| Current rule | Replacement |
| --- | --- |
| `.t` and its modifiers | A `T` object in `AssemblyN.vue` mapping each text role to one complete string |
| `.card`, `.seg`, `.tl`, `.nv`, `.gc`, `.fl`, `.fpill` | `fill-*`, `stroke-*`, `stroke-[1.2px]`, `stroke-dash-[4_4]`, with states from lookup objects |
| `color-mix(in srgb, var(--accent) 12%, transparent)` | `bg-accent/12`, `fill-accent/12` |
| `color-mix` of two tokens | `bg-[color-mix(in_srgb,var(--color-accent)_55%,var(--color-elev-2))]` |
| `.dense` descendants | Computed class strings that read `dense.value` |
| `--ck`, `--ck-bg`, `--ck-fg` | Still set inline from `matched`; read with `text-ck`, `bg-ck-bg` and `text-ck-fg` |
| `.ec.fl` | `[box-shadow:0_0_0_calc(var(--pulse)*3px)_var(--color-c3)] [transform:scale(calc(1+var(--pulse)*.16))] z-2` |
| `@media (max-height: 860px)` | `short:` utilities |
| `.pf-*` transition | `enter-active-class` and `leave-active-class` set to `[transition:opacity_.16s_ease] motion-reduce:transition-none`; `enter-from-class` and `leave-to-class` set to `opacity-0` |
| Tags from `v-html` | Parent utilities such as `[&_b]:text-fg` |
| `b`, `i`, `em`, `small`, `span` in templates | Classes directly on the element |

## 6. Cascade traps to preserve

Each value below is what the browser applies now, worked out from selector specificity and source order. Confirm it in the baseline before converting.

| Place | Current effective result |
| --- | --- |
| `SiteFooter.vue:42,55` | The links have `underline`, but unlayered `a { text-decoration: none }` wins. They are **not underlined**. Delete `underline underline-offset-2` when base becomes layered |
| Active `.control-group` button | `.control-group button` follows `button.active` with equal specificity. The active button has accent text but **no soft background and no accent border** |
| Leaderboard first row, `.lb-mult.lead` | The VectorTable rule `.home .lead` leaks in. The text is 11px with a 4px right margin, in bold pass colour |
| Algorithm `.body.brief` | `.beat.numbered .body` wins on size, so it is 14.5px, not 16px. Line height is 1.55 |
| Algorithm at 820px and below | `.scrolly.numbered` beats the one-column media rule. The grid keeps two columns while `.right` is hidden |
| `algo-stage.css` `max-height` block | The rules for `.mwork`, `.ml1`, `.ml1 span` and `.verdict` are overridden by later rules. **Do not convert them.** The rest of the block applies |
| `.side.narrow` in short viewports | Keeps its 10px top padding |
| `AssemblyN` relation kind, `.pc b.k1LP` | `.pc b` wins, so the text is `fg`, not amber |
| `AssemblyN` `.t.cb.xc` and `.t.cb.swc` | Font size is 12.5px. The fill comes from `.xc` and `.swc` |
| `AssemblyN` `.cmp .bar.d` | Inherits a 3px right margin from `.d` |
| `AssemblyStage` `.badge` and `.badge .dot` | Inherit 52px minimum width, padding, weight 700, 0.03em tracking and 9px dots from the `:where(.algo)` defaults |
| Stage `.pill`, `.tick`, `.station` buttons | Inherit the button font size and transition from `:where(.algo) button` |
| `AssemblyStage` cell states | `.lit` beats `.tgt` beats `.has`. Dense adds its own order. Write one function with explicit precedence |
| `VariantItem.vue:94-96` | `bg-panel` and `bg-elev` can both be present. Record which one wins, then emit only that one |
| `variants.vue:112,125-126` | `text-fg!` overrides the `btn-active` colour on family chips. On view links `text-fg!` and `text-accent!` conflict. Record both |
| Active `btn` on hover | Its border turns `faint`, because `.btn:hover` is more specific than `.btn-active` |

Unused rules to drop rather than convert include `.chip*`, `.stack` and `button.primary` in `home-page.css`, and `.algo .end`. Confirm each with a search before deleting it.

## 7. Migration steps

Work on `refactor/css`. Make one commit per phase, or per numbered area, and pass section 10 before moving on.

### 7.1 Phase 0: baseline

1. Run `vp install`, `vp check` and `vp run build` on the unmodified branch.
2. Save the built `dist/` outside the repo, for both `/` and `QSP_BASE=/quadratic-sieve/`.
3. Capture the baseline described in section 10.2.
4. Record the trap values from section 6.

### 7.2 Phase 1: spike

In a throwaway copy under `/workspace/Temp/<name>`, install UnoCSS and check:

- `vp dev`, `vp run build` and hydration work with Vite 8.2.2 and `qssg`.
- The CSS file is linked from every prerendered page, under both bases, with no unreplaced UnoCSS placeholder.
- The cascade layer order is `properties, theme, base, preflights, shortcuts, default`.
- Each doubtful form generates the expected CSS: `border`, `text-13`, `bg-panel`, `bg-accent/12`, `max-[600px]:`, `detail:inline-flex!`, `*:data-[chip]:px-8`, `**:[&>a]:block`, `[&+&]:border-l`, `before:content-empty`, `leading-none`, `tracking-[0.06em]`, `stroke-dash-[4_4]`, `fill-accent`.

Stop if the build or prerender step fails. Try the direct `@unocss/*` packages, then an earlier 66.x release, before considering `presetWind3`.

### 7.3 Phase 2: swap the engine

1. Add `uno.config.ts`, update `vite.config.ts`, `main.ts` and dependencies.
2. Move tokens and base rules into the preflight. Delete `main.css`, `theme.css` and `base.css`.
3. Leave `home-page.css` and the three `algo-*` files unlayered and imported where they are. They still win over utilities, as now.
4. Apply section 5.1 across the markup.
5. Remove the footer underline classes. Move nav link colours into `App.vue` as exclusive active and inactive strings.
6. Prove parity on every route.

This is the riskiest phase, so keep it free of any other cleanup.

### 7.4 Phase 3: areas already on utilities

1. **Shell**: use `btn` or `btn-on`, not both. Keep `nav-backdrop` and `min-w-58`.
2. **White Paper**: remove the unneeded `!`, and add the `wp-*` shortcuts. Keep ids, `scroll-mt-[calc(var(--nav-h)+24px)]` and all `print:` utilities.
3. **Variants**: add `chip` and `label`; drop the `data-chip` selector pattern if each chip can carry its class. Keep the tree lines, `detail:` drawers, `inert` and ARIA attributes. Check Types, Langs and Logs separately.

### 7.5 Phase 4: Home

Convert in this order, deleting each section from `home-page.css` as it is replaced:

1. Hero, KPIs, card heads and segmented controls in `pages/index.vue`.
2. `LeaderboardChart`, then `StageBreakdownCard`.
3. `ScalingChart`, `SpeedupRatioChart` and `HistoryChart`, with their shared chart shortcuts.
4. `ConformanceMatrix`, `VectorTable` and `RunSelector`.
5. Replace alias variables with `--color-*` in scripts and SVG attributes.
6. Remove the `.home` class, the import and `home-page.css`.

Keep the reserved space for hidden controls. Toggling Detailed must not change row heights on desktop. `RunSelector`'s `h1` is always hidden today; keep it hidden with `hidden`.

### 7.6 Phase 5: Algorithm

1. **Shell.** Convert `AlgorithmWalkthrough.vue`. `fitCards()` finds `.stagebox`, `.beat-pin` and `.beat-in` by class, so change those to `data-stage-box`, `data-beat-pin` and `data-beat-in` in the same commit. Keep the inline `--bar-h`, `--fit` and `minHeight`.
2. **`AssemblyN`.** Convert the SVG roles, then the side panel.
3. **`AssemblyStage`.** Convert the side panel, then labels and tiles, then cells and dense mode last.
4. **Transition.** Move `pf` to class props in both stages.
5. Delete all three `algo-*` files and their imports.
6. **Detailed mode, in its own commit.** Render both texts and let the class choose:

   ```vue
   <p class="detail:hidden …" v-html="b.brief"></p>
   <p class="hidden detail:block …" v-html="b.body"></p>
   <div class="hidden detail:block"><!-- callouts and scale note --></div>
   ```

   The scroll runway still depends on `detailed.active` through `pace`, so the component still updates and `fitCards()` still runs. Verify that card heights are measured after the class changes. This adds hidden Detailed text to the six prerendered pages, while the visible text stays the same.

The six files in `pages/algorithm/` stay as they are. Each keeps its static `trace-id` or `symbolic` prop.

### 7.7 Phase 6: clean up

Do the deletions in section 8, update the docs, then run the full verification.

## 8. Delete or update after conversion

Delete:

- `web/src/styles/main.css`, `theme.css`, `base.css`, `home-page.css`, `algo-page.css`, `algo-n.css`, `algo-stage.css`
- `tailwindcss` and `@tailwindcss/vite`, `fmt.sortTailwindcss`
- All bridge aliases, `--text-*` variables and `--color-brand`
- Tailwind entries in `web/.vscode/settings.json` and `extensions.json`; recommend `antfu.unocss` instead

Update:

- `web/AGENTS.md`: the project line, Styles entry, Tailwind convention and styling rule
- `web/README.md`: the Stack table, structure list and Styling section
- Comments in `theme.css` that explain decisions, moved to `uno.config.ts` where they still apply

Keep `fonts.css`, `public/fonts/` and the font preload.

Do not add an entry to `metrics/changelog.json`.

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| **Look:** layering base CSS wakes utilities that were being overridden | Section 6, plus computed-style comparison in Phase 2. The footer underline is the one case I found by reading |
| **Look:** borders vanish because UnoCSS sets only the width | Base `border: 0 solid` |
| **Look:** two conflicting utilities resolve differently from Tailwind | Exclusive state strings; audit `App`, `VariantItem` and `variants.vue` |
| **Look:** a class is silently not generated | No interpolated class names. Check that every class token in `dist` has CSS or is a known hook |
| **Look:** colour transitions interpolate differently through `color-mix` | Token rules emit plain `var()` |
| **Touch:** `hover:` now also applies on touch devices for some White Paper links | Use `@hover:` there if the difference is visible |
| **Prerender:** the CSS link is missing or a placeholder remains | Phase 1 gate and the checks in 10.1 |
| **Prerender:** page size grows from long class strings | Shortcuts for bulk elements; compare HTML and CSS sizes, raw and gzipped |
| **Loading:** all CSS moves into one global file | Compare total CSS. It removes late-loading route styles, but every page now loads all of it |
| **Pages base path:** fonts or CSS requested from `/` | Keep `fonts.css`; test the build served under `/quadratic-sieve/` |
| **Hydration:** server and client classes differ | Class strings must depend only on props and state, never on `window` during setup. `initModes()` still runs before the app is created |
| **Hydration:** theme class timing | Not changed. Do not add a head script as part of this work |
| **Behaviour:** `fitCards()` stops finding elements | Change selectors and markup together |
| **Performance:** the 2,550-cell matrix updates while scrolling | Compute class strings from booleans; compare a scroll recording before and after |
| **Tooling:** no automatic class sorting | Accept, and note it in `AGENTS.md` |

## 10. Verification

### 10.1 Build checks

Run from `web/`:

```bash
vp check
vp run data:test
vp run build                              # vue-tsc, then the qssg prerender
QSP_BASE=/quadratic-sieve/ vp run build
```

`vp check` does not type-check `.vue` files. The build does, through `vue-tsc --noEmit`. Never use `vp build`; it only creates the SPA shell. If `vp run data:test` does not resolve the package script, use the CI form, `pnpm run data:test`.

For both bases, check that:

- The same HTML files exist as in the baseline: `/`, `/variants`, `/variants/langs`, `/variants/logs`, `/white-paper`, and six Algorithm routes: `/algorithm`, `/algorithm/119`, `/algorithm/99301`, `/algorithm/50203957`, `/algorithm/10002200057` and `/algorithm/62400206200153`.
- `sitemap.xml` and `data/qsp-dataset-full.json` are unchanged.
- Every CSS and font URL exists and uses the base path.
- No `#--unocss--`, `--tw-` or `tailwind` text remains in the CSS.
- Page titles, descriptions, ids, links and visible text match the baseline.

Compare visible text with `innerText`, because Phase 5 adds hidden Detailed text to the Algorithm HTML.

### 10.2 Visual comparison

Use a throwaway Playwright project outside the repo. Do not add it to `web/package.json`. Serve the baseline and converted builds side by side and compare two things:

1. **Computed styles.** Walk matching elements, including `::before` and `::after`, and compare layout, type, colour, border, shadow, transform, `fill` and `stroke`. This finds the cause of a difference, not just its presence.
2. **Screenshots.** Freeze animations, wait for `document.fonts.ready`, and compare pixels.

| Dimension | Values |
| --- | --- |
| Routes | All 11 |
| Theme | Light, dark |
| Mode | Simple, Detailed (Home, Variants and Algorithm) |
| Widths | 1440, 1024, 900, 820, 720, 640, 600, 420, 380, 340 |
| Heights | 900 and 800, to cover the 860px rule |
| Algorithm scroll | Each of the six beats, a mid-elimination point and the finale |

Target zero differences. The only expected one is the header at exactly 600px wide. Explain any other difference before accepting it.

### 10.3 Manual checks

- Hover, focus ring, disabled and active states on every button type.
- Chart tooltips, including the flip near the right edge of `ScalingChart`.
- Home: all views, sources and chart tabs, table sorting and filters.
- Variants: expand, filter, Details drawer and Logs search.
- Detailed toggle: row heights hold on Home, scroll position holds on Algorithm.
- Theme: saved choice, system default, reload.
- White Paper print preview and hash links.
- `/?detailed=1#run-history` opens and scrolls correctly.
- Direct load and in-app navigation for each route, with no hydration warnings in `vp dev`.
- Reduced motion on Algorithm.
- Keyboard use of the nav, rail and controls.

## 11. Checklist

**Baseline**

- [ ] Build the unmodified site for both bases and save the output
- [ ] Capture computed styles, screenshots, visible text and file sizes
- [ ] Record the section 6 values

**Spike**

- [ ] Prove dev, build, prerender and hydration in a throwaway copy
- [ ] Confirm the doubtful utilities and the layer order
- [ ] Finalise `uno.config.ts`

**Engine**

- [ ] Add UnoCSS and remove Tailwind with `vp`
- [ ] Update `vite.config.ts` and `main.ts`
- [ ] Move tokens and base rules into the preflight
- [ ] Apply the section 5.1 changes
- [ ] Remove the dormant footer underline and move nav colours inline
- [ ] Verify all 11 routes, then commit

**Areas**

- [ ] Shell and footer
- [ ] White Paper
- [ ] Variants: Types, Langs, Logs
- [ ] Home page frame and KPIs
- [ ] Home leaderboard and stage breakdown
- [ ] Home charts
- [ ] Home matrix, table and run selector
- [ ] Delete `home-page.css`
- [ ] Algorithm shell and `fitCards()` hooks
- [ ] `AssemblyN`
- [ ] `AssemblyStage` panel, tiles, cells and dense mode
- [ ] `pf` transitions
- [ ] Delete the `algo-*` files
- [ ] Algorithm Detailed text in the DOM, as a separate commit

**Finish**

- [ ] Confirm `fonts.css` is the only CSS file under `web/src`
- [ ] Search for old aliases, unused class names and leftover `!`
- [ ] Update `web/AGENTS.md`, `web/README.md` and `.vscode`
- [ ] Run all of section 10 for both bases
- [ ] Confirm `metrics/changelog.json` is untouched
