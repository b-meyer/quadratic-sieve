import { onBeforeUnmount, onMounted, ref } from 'vue';

/**
 * Reactive tick that bumps whenever the theme attribute changes, so canvases can redraw.
 */
export const themeTick = ref(0);
let observer: MutationObserver | null = null;
function ensureObserver() {
  if (observer || typeof MutationObserver === 'undefined' || typeof document === 'undefined')
    return;
  observer = new MutationObserver(() => {
    themeTick.value++;
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
}

export interface Palette {
  bg: string;
  panel: string;
  elev: string;
  border: string;
  grid: string;
  text: string;
  dim: string;
  faint: string;
  accent: string;
  accentSoft: string;
  pass: string;
  passBg: string;
  fail: string;
  failBg: string;
  warn: string;
  warnBg: string;
  mono: string;
}

export function readPalette(): Palette {
  const cs = getComputedStyle(document.documentElement);
  const v = (n: string) => cs.getPropertyValue(n).trim();
  return {
    bg: v('--bg'),
    panel: v('--panel'),
    elev: v('--bg-elev-2'),
    border: v('--border'),
    grid: v('--grid'),
    text: v('--text'),
    dim: v('--text-dim'),
    faint: v('--text-faint'),
    accent: v('--accent'),
    accentSoft: v('--accent-soft'),
    pass: v('--pass'),
    passBg: v('--pass-bg'),
    fail: v('--fail'),
    failBg: v('--fail-bg'),
    warn: v('--xfail'),
    warnBg: v('--xfail-bg'),
    mono: v('--font-mono'),
  };
}

/**
 * Tracks an element's content width (for responsive canvases).
 */
export function useWidth(el: { value: HTMLElement | null }) {
  const width = ref(600);
  let ro: ResizeObserver | null = null;
  onMounted(() => {
    ensureObserver();
    if (!el.value) return;
    width.value = el.value.clientWidth || 600;
    ro = new ResizeObserver(() => {
      if (el.value) width.value = el.value.clientWidth || width.value;
    });
    ro.observe(el.value);
  });
  onBeforeUnmount(() => ro?.disconnect());
  return width;
}

/**
 * Sizes a canvas for devicePixelRatio and returns a CSS-pixel context.
 */
export function setupCanvas(
  c: HTMLCanvasElement,
  w: number,
  h: number,
): CanvasRenderingContext2D | null {
  const dpr = Math.max(1, window.devicePixelRatio || 1);
  c.width = Math.round(w * dpr);
  c.height = Math.round(h * dpr);
  c.style.width = w + 'px';
  c.style.height = h + 'px';
  const ctx = c.getContext('2d');
  if (!ctx) return null;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return ctx;
}
