import { defineConfig, presetWind4 } from 'unocss';
import type { Rule } from 'unocss';

const light = {
  bg: '#fafaf9',
  elev: '#ffffff',
  'elev-2': '#f0f0ee',
  panel: '#ffffff',
  line: '#d2d2cd',
  'line-soft': '#e3e3df',
  fg: '#1b1b1a',
  dim: '#55554f',
  faint: '#6e6e68',
  accent: '#2a5599',
  'accent-soft': 'rgba(42, 85, 153, 0.09)',
  'on-accent': '#ffffff',
  grid: '#e8e8e4',
  pass: '#157a5c',
  'pass-bg': 'rgba(21, 122, 92, 0.12)',
  fail: '#c0293f',
  'fail-bg': 'rgba(192, 41, 63, 0.1)',
  xfail: '#98600f',
  'xfail-bg': 'rgba(152, 96, 15, 0.12)',
  timeout: '#7a3fc2',
  'timeout-bg': 'rgba(122, 63, 194, 0.12)',
  // Chart series colours.
  c1: '#3366ff',
  c2: '#1a9e78',
  c3: '#c98415',
  c4: '#d83a52',
  c5: '#8a4bd6',
  c6: '#1296b0',
  c7: '#cf4aa6',
  c8: '#5f9e2a',
};

const dark: Record<keyof typeof light, string> = {
  bg: '#141414',
  elev: '#1b1b1b',
  'elev-2': '#252525',
  panel: '#181818',
  line: '#363636',
  'line-soft': '#2a2a2a',
  fg: '#e8e8e6',
  dim: '#a8a8a2',
  faint: '#90908a',
  accent: '#8ab0e8',
  'accent-soft': 'rgba(138, 176, 232, 0.14)',
  'on-accent': '#101214',
  grid: '#2a2a2a',
  pass: '#3fcaa0',
  'pass-bg': 'rgba(63, 202, 160, 0.14)',
  fail: '#ff6b7d',
  'fail-bg': 'rgba(255, 107, 125, 0.14)',
  xfail: '#e0a44a',
  'xfail-bg': 'rgba(224, 164, 74, 0.14)',
  timeout: '#b57bff',
  'timeout-bg': 'rgba(181, 123, 255, 0.14)',
  c1: '#5b8cff',
  c2: '#3fcaa0',
  c3: '#e0a44a',
  c4: '#ff6b7d',
  c5: '#b57bff',
  c6: '#4ecde6',
  c7: '#f08fd0',
  c8: '#9ad55a',
};

/**
 * Colour name in a utility -> CSS value. `hue` and the `ck` set are CSS variables an element sets
 * inline (a branch colour; the amber or green of the current recipe check).
 */
const colors: Record<string, string> = {
  ...Object.fromEntries(Object.keys(light).map((name) => [name, `var(--color-${name})`])),
  hue: 'var(--hue)',
  ck: 'var(--ck)',
  'ck-bg': 'var(--ck-bg)',
  'ck-fg': 'var(--ck-fg)',
};
const ruleColors: Record<string, string> = { ...colors, transparent: 'transparent', white: '#fff' };

function declare(set: Record<string, string>): string {
  return Object.entries(set)
    .map(([name, value]) => `--color-${name}:${value};`)
    .join('');
}

/**
 * One rule for `<prefix>-<colour>` that emits a plain `var()`. The preset's own colour utilities
 * wrap the value in `color-mix()`, which changes how colours animate; they still handle opacity
 * suffixes such as `bg-accent/12`.
 */
function colorRule(prefix: string, ...properties: string[]): Rule {
  const names = Object.keys(ruleColors).join('|');
  return [
    new RegExp(`^${prefix}-(${names})$`),
    ([, name]) => Object.fromEntries(properties.map((p) => [p, ruleColors[name]])),
  ];
}

const sans =
  "'Inter','Inter Fallback',ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";
const mono = "ui-monospace,'SF Mono','JetBrains Mono','Fira Code',Menlo,Consolas,monospace";

const base = `
:root{${declare(light)}--shadow-pop:0 4px 16px rgba(20,20,20,.14);--nav-h:56px;--text-12:12px;--text-13:13px;--text-14:14px;--text-16:16px;--text-18:18px;--text-22:22px;--text-28:28px;--text-36:36px;--radius-panel:4px;--radius-control:6px;--radius-pill:999px;--font-sans:${sans};--font-mono:${mono}}
@media (max-width:600px){:root{--nav-h:96px}}
:root.dark{${declare(dark)}--shadow-pop:0 4px 16px rgba(0,0,0,.5)}
*{box-sizing:border-box}
*,::before,::after{border:0 solid}
html,body{margin:0;padding:0}
body{background:var(--color-bg);color:var(--color-fg);font-family:${sans};font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
#app{min-height:100vh}
h1,h2,h3{margin:0;font-weight:600;letter-spacing:0}
a{color:var(--color-accent);text-decoration:none}
:focus-visible{outline:2px solid var(--color-accent);outline-offset:2px}
code{font-family:${mono}}
button{font-family:inherit}
select,input[type='text'],input[type='search']{border:1px solid var(--color-line);border-radius:6px;background:var(--color-elev);padding:6px 10px;color:var(--color-fg);font-family:inherit;font-size:13px}
select:focus-visible,input:focus-visible{border-color:var(--color-accent)}
input[type='range']{accent-color:var(--color-accent)}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{border-radius:6px;background:var(--color-line)}
::-webkit-scrollbar-thumb:hover{background:var(--color-faint)}
table{width:100%;border-collapse:collapse;font-size:13px}
`;

export default defineConfig({
  presets: [presetWind4({ preflights: { reset: false } })],
  outputToCssLayers: true,
  // Class names in the remaining page stylesheets that UnoCSS would also read as utilities.
  blocklist: ['pt', 'pb', 'ml1'],
  theme: {
    colors,
    spacing: { DEFAULT: '1px' },
    radius: { panel: '4px', control: '6px', pill: '999px' },
    font: { sans, mono },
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
    colorRule('border-y', 'border-top-color', 'border-bottom-color'),
    colorRule('border-t', 'border-top-color'),
    colorRule('border-r', 'border-right-color'),
    colorRule('border-b', 'border-bottom-color'),
    colorRule('border-l', 'border-left-color'),
    ['shadow-pop', { 'box-shadow': 'var(--shadow-pop)' }],
    [
      'nav-backdrop',
      {
        'box-shadow': '0 0 0 100vmax var(--color-bg), 0 1px 0 100vmax var(--color-line-soft)',
        'clip-path': 'inset(0 -100vmax -1px -100vmax)',
      },
    ],
  ],
  // Patterns shared by several elements. No layout margins in here: the caller adds those. A state is
  // its own shortcut or class string used instead of the default one, never stacked on top of it.
  shortcuts: {
    'btn-shape':
      'cursor-pointer border rounded-control px-12 py-6 text-13 [font-family:inherit] [transition:background_.12s,border-color_.12s,color_.12s] disabled:opacity-45 disabled:cursor-not-allowed',
    btn: 'btn-shape bg-elev border-line text-fg hover:border-faint disabled:hover:border-line',
    'btn-on': 'btn-shape bg-accent-soft border-accent text-accent hover:border-faint',
    card: 'bg-panel border border-line rounded-panel p-20',
    label: 'text-12 uppercase tracking-[0.06em] text-faint font-semibold',
    chip: 'inline-flex items-center gap-4 border rounded-pill px-8 py-1 font-mono text-12',

    // Segmented control. Buttons add their own text colour (text-fg, or text-accent when selected).
    seg: 'inline-flex overflow-hidden border border-line rounded-control',
    'seg-btn':
      'cursor-pointer bg-elev px-12 py-6 text-13 [font-family:inherit] [transition:background_.12s,border-color_.12s,color_.12s] [&+&]:border-l [&+&]:border-l-line disabled:opacity-45 disabled:cursor-not-allowed',
    dot: 'inline-block size-9 rounded-[50%]',
    badge:
      'inline-flex items-center justify-center min-w-52 px-8 py-2 rounded-pill text-12 font-bold tracking-[0.03em] font-mono',

    // Home
    'kpi-label':
      'flex justify-between items-baseline gap-8 text-12 font-[650] tracking-[0.04em] uppercase text-faint',
    'kpi-meta': 'text-11 font-medium tracking-[0px] normal-case text-dim whitespace-nowrap',
    'kpi-value': 'text-22 font-[750] tracking-[-0.02em] leading-[1.2]',
    'kpi-note': 'text-13 leading-[1.45] text-dim min-h-[calc(2*1.45em)]',
    'card-title': 'text-16 font-semibold',
    empty: 'p-24 text-center text-13 text-faint',

    // Charts
    chart: 'block w-full h-auto overflow-visible',
    'axis-line': 'stroke-line stroke-1',
    'grid-line': 'stroke-grid stroke-1',
    'axis-text': 'fill-faint text-10.5 font-mono',
    'axis-title': 'fill-dim text-11 font-semibold',
    legend: 'flex flex-wrap gap-14',
    'legend-item': 'inline-flex items-center gap-6 text-12 text-dim cursor-pointer select-none',
    tip: 'fixed pointer-events-none z-50 bg-elev-2 border border-line rounded-control px-10 py-8 text-12 shadow-pop max-w-280',
    'tip-title': 'font-[650]',
    'tip-row': 'text-dim font-mono text-12',

    // Vector table and conformance matrix: one class per cell, because there are thousands
    'th-cell':
      'sticky top-0 z-1 bg-elev text-left font-semibold text-dim px-12 py-9 border-b border-line whitespace-nowrap select-none',
    'td-cell': 'px-12 py-8 border-b border-line-soft',
    'td-num': 'td-cell text-right font-mono tabular-nums',
    'm-cell': 'min-w-16 h-22 rounded-[4px] cursor-default',

    // Algorithm stages (the numbered traces and the symbolic N)
    'asm-side': 'absolute bottom-0 z-5 overflow-hidden bg-elev-2/55 border-line-soft',
    'asm-side-wide': 'top-0 border-l px-18 pt-18 pb-16',
    'asm-side-narrow': 'left-0 right-0 border-t px-14 py-10',
    'asm-panel': 'flex flex-col border border-line rounded-[12px] bg-panel',
    'asm-title': 'text-12.5 uppercase tracking-[0.12em] text-faint font-extrabold',
    'asm-note':
      'asm-panel gap-5 px-12 py-9 text-12.5 leading-[1.5] text-dim [&>b]:text-13 [&>b]:text-fg',
    // A labelled figure: a <span> label over a <b> value.
    'asm-stat':
      'flex flex-col gap-3 min-w-0 border rounded-[12px] px-12 [&>span]:text-12 [&>span]:text-dim [&>span]:leading-[1.25] [&>b]:text-fg [&>b]:font-mono [&>b]:tabular-nums',
    'asm-finale':
      'absolute inset-0 z-9 flex flex-col items-center justify-center gap-12 bg-elev/88 [backdrop-filter:blur(3px)]',
    'asm-finale-label': 'text-14 uppercase tracking-[0.16em] text-pass font-extrabold',
    'asm-fade': '[transition:opacity_.16s_ease] motion-reduce:[transition:none]',

    // White Paper
    'wp-h2': 'flex gap-10 text-[21px] leading-[1.3] font-bold tracking-[-0.01em]',
    'wp-h3': 'flex gap-10 text-16 leading-[1.4] font-[650] scroll-mt-[calc(var(--nav-h)+24px)]',
    'wp-list': 'text-dim marker:text-faint pl-24 *:my-3',
    'wp-toc':
      'flex list-none flex-col gap-2 p-0 [&_a]:block [&_a]:rounded-r-[6px] [&_a]:border-l-2 [&_a]:border-l-transparent [&_a]:px-10 [&_a]:py-5 [&_a]:text-dim [&_a]:text-12.5 [&_a]:leading-[1.4] [&_a:hover]:border-l-accent [&_a:hover]:bg-accent-soft [&_a:hover]:text-accent',
  },
  preflights: [{ layer: 'base', getCSS: () => base }],
});
