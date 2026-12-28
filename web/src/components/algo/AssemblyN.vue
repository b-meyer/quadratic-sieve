<script setup lang="ts">
import { computed, onMounted, onUpdated, ref, watch } from 'vue';
import { paceN, pw } from '../../lib/pacing';

// Abstract / schematic assembly line for the general-N tab: same stage + sidebar + six beats as the numbered
// examples (AssemblyStage), but the matrix is symbolic (p1..pB, r1..rM) and the spotlight is on the algorithms.
const props = defineProps<{ progress: number; th: number[] }>();

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const sg = (v: number, a: number, b: number) => clamp01((v - a) / (b - a));
const reduced = ref(false);
const ease = (t: number) => (reduced.value ? (t < 0.5 ? 0 : 1) : t * t * (3 - 2 * t));
// the same ramps-and-holds warp as the numbered examples (lib/pacing paceN): windows below are on the warped axis
const wb = (k: number, f0: number, f1: number) => {
  const a = props.th[k],
    b = props.th[k + 1];
  return sg(pw(paceN.beats[k].warp, b > a ? clamp01((props.progress - a) / (b - a)) : 0), f0, f1);
};
const hash = (a: number, b: number): number => {
  let x = Math.imul(a * 374761393 + b * 668265263 + 12345, 1274126177);
  x ^= x >>> 13;
  x = Math.imul(x, 1103515245);
  return ((x ^ (x >>> 16)) >>> 0) / 4294967296;
};
// ---------- stage measure ----------
const root = ref<HTMLElement | null>(null);
const sw = ref(1000),
  sh = ref(700);
onMounted(() => {
  const el = root.value;
  if (el) {
    const mm = () => {
      sw.value = el.clientWidth || 1000;
      sh.value = el.clientHeight || 700;
    };
    mm();
    new ResizeObserver(mm).observe(el);
  }
  reduced.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
});
const wide = computed(() => sw.value >= 800);
const SIDE = computed(() =>
  wide.value ? Math.round(Math.max(290, Math.min(400, sw.value * 0.31))) : 0,
);
const PNH = computed(() => (wide.value ? 0 : 210));
const regW = computed(() => sw.value - SIDE.value);
const regH = computed(() => sh.value - PNH.value);
const VW = 650,
  VH = 640;
const sc0 = computed(() => Math.min(regW.value / VW, regH.value / VH));
const ox = computed(() => (regW.value - VW * sc0.value) / 2);
const oy = computed(() => (regH.value - VH * sc0.value) / 2);

const beat = computed(() => {
  let a = 0;
  for (let i = 0; i < 6; i++) if (props.progress >= props.th[i] - 0.001) a = i;
  return a;
});

// ---------- schematic geometry ----------
const KEEP = [1, 1, 0, 1, 0, 0, 1, 1, 0, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0];
const NT = KEEP.length;
let kc = 0;
const tiles = KEEP.map((k, i) => ({ i, k: k === 1, r: k === 1 ? kc++ : -1 }));
const NK = kc,
  NR = NK + 1;
const GX = 118,
  GY = 236,
  GW = 408,
  GH = 352;
const cw = GW / NK,
  ch = GH / NR,
  tw = GW / NT;
const PIV = [0, 1, 2, 3, 4, 6, 7, 8, 10];
const pivRank = Array.from({ length: NK }, (_, j) => PIV.indexOf(j));
const NF = NK - PIV.length;
const EX = Array.from({ length: NR }, (_r, i) =>
  Array.from({ length: NK }, (_c, j) =>
    hash(i * 31 + 7, j) < 0.3 ? 1 + Math.floor(hash(j * 17 + 3, i) * 3) : 0,
  ),
);
const FIN = Array.from({ length: NR }, (_r, i) =>
  Array.from({ length: NK }, (_c, j) => {
    if (i >= PIV.length) return 0;
    if (pivRank[j] >= 0) return pivRank[j] === i ? 1 : 0;
    return PIV[i] < j && hash(i + 5, j * 3) < 0.55 ? 1 : 0;
  }),
);

// ---------- beat clocks ----------
const closeP = computed(() => ease(wb(2, 0, 0.3)));
const revealP = computed(() => NR * ease(wb(2, 0.08, 0.62)));
const fillF = computed(() => wb(3, 0.04, 0.96) * NR);
const flipP = computed(() => ease(wb(4, 0.02, 0.2)));
const sweepC = computed(() => wb(4, 0.24, 0.8) * NK);
const nullP = computed(() => wb(4, 0.82, 1));
const NV = 5,
  WIN = 3;
const stepF = computed(() => wb(5, 0.08, 0.66) * NV);
const curT = computed(() => Math.min(WIN, Math.floor(stepF.value)));
const matched = computed(() => sg(stepF.value, WIN + 0.5, WIN + 0.9) > 0.5);
const ckVars = computed(() =>
  matched.value
    ? { '--ck': 'var(--color-pass)', '--ck-bg': 'var(--color-pass-bg)', '--ck-fg': '#fff' }
    : {
        '--ck': 'var(--color-xfail)',
        '--ck-bg': 'var(--color-xfail-bg)',
        '--ck-fg': 'var(--color-fg)',
      },
);
const finaleP = computed(() => wb(5, 0.56, 0.9));
const o0 = computed(() => 1 - ease(wb(1, 0, 0.25)));

// ---------- header tiles (p1..pB) ----------
const tilesV = computed(() =>
  tiles.map((t) => {
    const cl = closeP.value;
    const intro = ease(sg(wb(1, 0.02, 0.4) * NT, t.i, t.i + 1.5));
    const cutP = ease(wb(1, 0.42, 0.74));
    const dropped = !t.k;
    const x = t.k ? lerp(GX + t.i * tw, GX + t.r * cw, cl) : GX + t.i * tw;
    const w = (t.k ? lerp(tw, cw, cl) : tw) - 2;
    const k = t.k ? tileState(t.r) : '';
    return {
      i: t.i,
      j: t.r,
      x,
      w,
      y: GY - 50 + (dropped ? 26 * cl : 0),
      op: intro * (dropped ? (1 - 0.65 * cutP) * (1 - cl) : 1),
      cut: dropped && cutP > 0.5,
      st: k,
      kept: t.k && cutP > 0.5,
    };
  }),
);
function tileState(j: number): string {
  const k = Math.floor(sweepC.value);
  if (props.progress < props.th[4]) return '';
  if (j < k) return pivRank[j] >= 0 ? 'piv' : 'free';
  if (j === k && sweepC.value < NK) return 'cur';
  return sweepC.value >= NK ? (pivRank[j] >= 0 ? 'piv' : 'free') : '';
}
const colLabOp = computed(() => ease(wb(2, 0.1, 0.5)));
const rowRev = (i: number) => clamp01(revealRows.value - i);
const revealRows = computed(() => revealP.value);

// ---------- matrix cells ----------
const ir = computed(() => Math.min(NR - 1, Math.floor(fillF.value)));
const fr = computed(() => (fillF.value >= NR ? 1 : fillF.value - Math.floor(fillF.value)));
const cells = computed(() => {
  const out: { k: number; x: number; y: number; v: number; op: number; a: boolean }[] = [];
  const c = sweepC.value,
    f = fillF.value,
    fl = flipP.value;
  for (let i = 0; i < NR; i++) {
    const op = rowRev(i);
    if (op <= 0) continue;
    const rp = sg(f - i, 0.7, 0.95);
    for (let j = 0; j < NK; j++) {
      const e = EX[i][j];
      let v = e > 0 ? (0.2 + 0.2 * e) * rp : 0;
      v = lerp(v, e % 2 === 1 ? 0.95 : 0, fl);
      v = lerp(v, FIN[i][j] ? 0.95 : 0, ease(clamp01(c - j)));
      out.push({
        k: i * NK + j,
        x: GX + j * cw,
        y: GY + i * ch,
        v,
        op,
        a: j === Math.floor(c) && c < NK && beat.value === 4,
      });
    }
  }
  return out;
});
const landRow = computed(() =>
  beat.value === 3 && fillF.value < NR
    ? { y: GY + ir.value * ch, op: sg(fr.value, 0.7, 0.85) * (1 - sg(fr.value, 0.92, 1)) }
    : null,
);
// Spec v3 implements 1LP only; 2LP is Phase 5 (not built), so the schematic only shows smooth and 1LP hits
const kindOf = (i: number) => (i % 5 === 3 || i % 7 === 5 ? '1LP' : 'smooth');
const partialRows = computed(() => {
  const o: { y: number; k: string }[] = [];
  for (let i = 0; i < NR; i++) {
    const k = kindOf(i);
    if (k !== 'smooth' && sg(fillF.value - i, 0.7, 0.95) > 0.5) o.push({ y: GY + i * ch, k });
  }
  return o;
});
const rowLabs = computed(() =>
  [0, 1, 2, NR - 1].map((i) => ({
    i,
    y: GY + (i + 0.5) * ch + 4,
    txt: i === NR - 1 ? 'r_M' : 'r' + '₁₂₃'[i],
    op: rowRev(i),
  })),
);

// ---------- elimination overlays ----------
const elim = computed(() => {
  const c = sweepC.value;
  if (beat.value !== 4 || c <= 0 || c >= NK) return null;
  const k = Math.floor(c),
    u = c - k;
  const op = sg(u, 0.05, 0.22) * (1 - sg(u, 0.84, 1));
  const r = pivRank[k];
  const isPiv = r >= 0;
  const swapTo = isPiv && k % 3 === 1 ? Math.min(NR - 1, r + 2 + (k % 2)) : -1;
  const xs = isPiv
    ? [(r + 3) % NR, (r + 6) % NR, (r + 9) % NR]
        .filter((t) => t !== r && t !== swapTo)
        .slice(0, 2 + (k % 2))
    : [];
  const yc = (i: number) => GY + (i + 0.5) * ch;
  const xr = GX + GW + 16;
  return {
    k,
    op,
    isPiv,
    r,
    colX: GX + k * cw,
    band: isPiv ? GY + r * ch : 0,
    swap: swapTo >= 0 ? { a: yc(r), b: yc(swapTo), yb: GY + swapTo * ch } : null,
    xors: xs.map((t) => ({
      y: yc(t),
      yt: GY + t * ch,
      d:
        'M' +
        (GX + GW) +
        ' ' +
        yc(r) +
        ' C' +
        (xr + 30) +
        ' ' +
        yc(r) +
        ' ' +
        (xr + 30) +
        ' ' +
        yc(t) +
        ' ' +
        (GX + GW) +
        ' ' +
        yc(t),
    })),
  };
});
const vChips = computed(() =>
  Array.from({ length: NF }, (_, k) => ({
    k,
    x: GX + 36 + k * ((GW - 72) / Math.max(1, NF - 1)),
    op: ease(clamp01(nullP.value * (NF + 1) - k)),
  })),
);

// ---------- beat 5 center panel ----------
const mat5 = computed(() => 1 - 0.82 * ease(wb(5, 0, 0.1)));
const verdict = computed(() =>
  curT.value >= WIN && matched.value
    ? 'gcd(X − Y, N) = p  → non-trivial'
    : curT.value % 2 === 0
      ? 'X ≡ Y (mod N)  → gcd = N, trivial'
      : 'X ≡ −Y (mod N)  → gcd = 1, trivial',
);

// ---------- beat 3 scanner (sidebar) → flight into the matrix ----------
const NSC = 26;
const kindNow = computed(() => kindOf(ir.value));
const scan = computed(() => {
  const i = ir.value,
    f = fr.value;
  const head = sg(f, 0, 0.4) * (NSC + 2);
  const hitC = 3 + Math.floor(hash(i, 99) * (NSC - 6));
  const bars = Array.from({ length: NSC }, (_, c) => {
    const reach = clamp01(head - c);
    const base = 0.1 + 0.48 * hash(i * 13 + 1, c);
    const hit = c === hitC;
    return {
      c,
      h: (hit ? lerp(base, 1, ease(reach)) : base * reach) * 62,
      hit,
      dim: !hit && head - c > 1.5,
    };
  });
  return { bars, hitC, head, done: head > hitC + 1 };
});
const hitEl = ref<SVGRectElement | null>(null);
const hitPos = ref({ x: 0, y: 0 });
function measureHit() {
  const e = hitEl.value,
    r = root.value;
  if (!e || !r) return;
  const a = e.getBoundingClientRect(),
    b = r.getBoundingClientRect();
  const x = Math.round(a.left - b.left + a.width / 2),
    y = Math.round(a.top - b.top + a.height / 2);
  if (x !== hitPos.value.x || y !== hitPos.value.y) hitPos.value = { x, y };
}
onUpdated(measureHit);
const bez = (a: number, b: number, c: number, d: number, t: number) => {
  const mm = 1 - t;
  return mm * mm * mm * a + 3 * mm * mm * t * b + 3 * mm * t * t * c + t * t * t * d;
};
const flight = computed(() => {
  if (beat.value !== 3 || fillF.value >= NR || !scan.value.done) return null;
  const f = fr.value;
  const t = ease(sg(f, 0.42, 0.8));
  const on = sg(f, 0.4, 0.46) * (1 - sg(f, 0.8, 0.86));
  if (on <= 0.01) return null;
  const P0 = hitPos.value;
  const P3 = {
    x: ox.value + (GX + GW + 6) * sc0.value,
    y: oy.value + (GY + (ir.value + 0.5) * ch) * sc0.value,
  };
  const dx = Math.max(70, P0.x - P3.x) * 0.5;
  const P1 = { x: P0.x - dx, y: P0.y },
    P2 = { x: P3.x + dx, y: P3.y };
  const at = (tt: number) => ({
    x: bez(P0.x, P1.x, P2.x, P3.x, tt),
    y: bez(P0.y, P1.y, P2.y, P3.y, tt),
  });
  const head = at(t);
  const trail = [0.07, 0.14, 0.21].map((lag, k) => {
    const pt = at(Math.max(0, t - lag));
    return { k, x: pt.x, y: pt.y };
  });
  return {
    d:
      'M' +
      P0.x +
      ' ' +
      P0.y +
      ' C' +
      P1.x +
      ' ' +
      P1.y +
      ' ' +
      P2.x +
      ' ' +
      P2.y +
      ' ' +
      P3.x +
      ' ' +
      P3.y,
    on,
    head,
    trail,
    kind: kindNow.value,
  };
});
watch(beat, () => setTimeout(measureHit, 260));

// ---------- sidebar ----------
const guards = computed(() =>
  [
    { t: 'Miller–Rabin', s: 'is N prime? then stop — nothing to factor' },
    { t: 'Trial division', s: 'tiny primes, then a perfect-square test s² = N' },
    {
      t: 'SIQS window',
      s: 'centered polynomials sieved over x ∈ [−M, M], where |Q(x)| stays small',
    },
    { t: 'Pick the method', s: 'QS when N is balanced, p ≈ q' },
  ].map((g, i) => ({ t: g.t, s: g.s, on: wb(0, 0.12 + i * 0.2, 0.3 + i * 0.2) > 0.5 })),
);
const word = (s: number, off: number) =>
  Array.from({ length: 8 }, (_, b) => (hash(s, off * 8 + b) < 0.45 ? 1 : 0));
const xa = [0, 1, 2].map((w) => word(11, w)),
  xb = [0, 1, 2].map((w) => word(23, w));
const xorP = computed(() => ease(wb(4, 0.1, 0.5)));
const sparseP = computed(() => ease(wb(4, 0.55, 0.9)));
const NVL = Array.from({ length: NV }, (_, t) => t);
const saw =
  'M10 86 ' +
  Array.from(
    { length: 7 },
    (_, k) =>
      'L' + (10 + k * 40 + 38) + ' ' + (50 + (k % 2) * 6) + ' L' + (10 + k * 40 + 40) + ' 88',
  ).join(' ');
const rising = 'M10 90 L290 12';
const methods = [
  { n: 'Trial · ρ', s: 'small N · O(N<sup>1/4</sup>)', hl: false },
  { n: 'ECM', s: 'one small factor · L<sub>p</sub>(1/2)', hl: false },
  { n: 'QS', s: 'balanced p ≈ q · L<sub>N</sub>(1/2, 1)', hl: true },
  { n: 'NFS', s: 'very large N · L<sub>N</sub>(1/3)', hl: false },
];
const WORDS = 4; // schematic: ⌈log₂N / 64⌉ limbs
const MX = (dg: number) => 70 + (dg / 130) * 510;
const polyOp = computed(() => ease(wb(2, 0.3, 0.9)));
const nvStat = (t: number): string =>
  t < curT.value ? 'triv' : t === curT.value ? (matched.value ? 'win' : 'cur') : '';
const found = computed(() => Math.min(NR, Math.floor(fillF.value + 0.2)));

// ---------- classes ----------
// One complete string per role or state, so two conflicting utilities never meet on an element.
const MONO = 'font-mono tabular-nums';
const T = {
  title: 'fill-fg font-mono text-15 font-[750]',
  sub: 'fill-dim text-12.5',
  label: 'fill-faint text-11 font-extrabold tracking-[0.14em]',
  huge: 'fill-fg text-38 font-extrabold tracking-[-0.02em]',
  strong: 'fill-fg text-12.5 font-[750]',
  strongDim: 'fill-faint text-12.5 font-[750]',
  strongAccent: 'fill-accent text-12.5 font-[750]',
  strongSwap: 'fill-c3 text-12.5 font-[750]',
  strongPass: 'fill-pass text-12.5 font-[750]',
  strongWhite: 'fill-white text-12.5 font-[750]',
  small: 'fill-dim text-11.5',
  smallAccent: 'fill-accent text-11.5',
  smallRoot2: 'fill-c3 text-11.5',
  keep: 'fill-accent text-11.5 font-extrabold',
  pivot: 'fill-pass text-11.5 font-extrabold',
  free: 'fill-xfail text-11.5 font-extrabold',
  name: 'fill-dim text-12.5 font-[650]',
  arrow: 'fill-faint text-20',
  line: 'fill-fg text-17',
  verdict: 'fill-ck-fg text-15 font-[750]',
  flight: 'fill-fg text-11 font-[750]',
};
const TILE: Record<string, string> = {
  cut: 'fill-elev-2 stroke-line stroke-[1.2px]',
  kept: 'fill-accent-soft stroke-accent stroke-[1.2px]',
  piv: 'fill-pass-bg stroke-pass stroke-2',
  free: 'fill-xfail-bg stroke-xfail stroke-2',
  cur: 'fill-accent stroke-accent stroke-[1.2px]',
};
const VEC: Record<string, string> = {
  '': 'fill-elev-2 stroke-line',
  triv: 'fill-xfail-bg stroke-xfail opacity-60',
  cur: 'fill-xfail-bg stroke-xfail stroke-2',
  win: 'fill-pass stroke-pass',
};
const CHECK: Record<string, string> = {
  '': 'border-line bg-panel opacity-55',
  triv: 'border-xfail bg-xfail-bg opacity-80',
  cur: 'border-xfail bg-panel',
  win: 'border-pass bg-pass-bg',
};
const STAT = {
  plain: 'asm-stat border-line bg-panel py-8 [&>b]:text-21',
  hl: 'asm-stat border-accent bg-accent-soft py-8 [&>b]:text-21',
  ok: 'asm-stat border-line bg-panel py-8 [&>b]:text-21 [&>b]:text-pass',
  warn: 'asm-stat border-line bg-panel py-8 [&>b]:text-21 [&>b]:text-xfail',
};
</script>

<template>
  <div ref="root" class="relative h-full w-full overflow-hidden" :style="ckVars">
    <svg
      class="absolute top-0 left-0"
      :width="regW"
      :height="regH"
      viewBox="0 0 650 640"
      preserveAspectRatio="xMidYMid meet"
    >
      <!-- scale header: light, unobtrusive -->
      <text x="325" y="30" text-anchor="middle" :class="T.title">
        N = p × q · balanced, p ≈ q ≈ √N
      </text>
      <text x="325" y="52" text-anchor="middle" :class="T.sub">
        Spec v3 · SIQS + 1LP · B ≈ L(N)^(1/√2) · |FB| ≈ π(B)/2 + 1 (sign row) · x ∈ [−M, M]
      </text>

      <!-- BEAT 0: the target, the guards, the method choice -->
      <g v-if="o0 > 0.01" :opacity="o0">
        <rect
          x="70"
          y="84"
          width="510"
          height="104"
          rx="16"
          class="fill-panel stroke-line stroke-[1.2px]"
        />
        <text x="325" y="108" text-anchor="middle" :class="T.label">THE TARGET</text>
        <text x="325" y="152" text-anchor="middle" :class="[T.huge, MONO]">N = p × q</text>
        <text x="325" y="176" text-anchor="middle" :class="T.sub">
          a balanced semiprime — only ever sieved, never divided
        </text>
        <g v-for="w in WORDS" :key="w">
          <rect
            :x="170 + (w - 1) * (310 / WORDS)"
            y="202"
            :width="310 / WORDS - 4"
            height="14"
            rx="3"
            class="fill-elev-2"
          />
          <rect
            :x="170 + (w - 1) * (310 / WORDS)"
            y="202"
            :width="(310 / WORDS - 4) * ease(wb(0, 0.05, 0.4))"
            height="14"
            rx="3"
            class="fill-accent"
          />
        </g>
        <text x="325" y="238" text-anchor="middle" :class="[T.sub, MONO]">
          ⌈log₂ N⌉ bits = ⌈log₂ N / 64⌉ × 64-bit words
        </text>
        <g v-for="(g, i) in guards" :key="g.t">
          <rect
            :x="70 + i * 131"
            y="262"
            width="118"
            height="52"
            rx="12"
            class="[transition:fill_.3s,stroke_.3s]"
            :class="g.on ? 'fill-accent-soft stroke-accent' : 'fill-elev-2 stroke-line'"
          />
          <text
            :x="70 + i * 131 + 59"
            y="284"
            text-anchor="middle"
            :class="[g.on ? T.strong : T.strongDim, MONO]"
          >
            {{ g.t }}
          </text>
          <text :x="70 + i * 131 + 59" y="302" text-anchor="middle" :class="T.small">
            {{ ['prime? → stop', 'p < 100 · s² = N ?', 'x ∈ [−M, M]', 'balanced p ≈ q'][i] }}
          </text>
          <text v-if="i < 3" :x="70 + i * 131 + 125" y="293" text-anchor="middle" :class="T.arrow">
            ›
          </text>
        </g>
        <g :opacity="ease(wb(0, 0.55, 0.95))">
          <text x="70" y="372" :class="T.label">WHICH ALGORITHM?</text>
          <rect
            :x="MX(0)"
            y="384"
            :width="MX(20) - MX(0) - 2"
            height="30"
            rx="8"
            class="fill-elev-2 stroke-line"
          />
          <rect
            :x="MX(20)"
            y="384"
            :width="MX(110) - MX(20) - 2"
            height="30"
            rx="8"
            class="fill-accent-soft stroke-accent stroke-2"
          />
          <rect
            :x="MX(110)"
            y="384"
            :width="MX(130) - MX(110)"
            height="30"
            rx="8"
            class="fill-elev-2 stroke-line"
          />
          <text :x="(MX(0) + MX(20)) / 2" y="404" text-anchor="middle" :class="T.small">
            ρ · trial
          </text>
          <text :x="(MX(20) + MX(110)) / 2" y="404" text-anchor="middle" :class="T.strong">
            Quadratic Sieve · balanced p ≈ q
          </text>
          <text :x="(MX(110) + MX(130)) / 2" y="404" text-anchor="middle" :class="T.small">
            NFS
          </text>
          <rect
            :x="MX(0)"
            y="424"
            :width="MX(40) - MX(0)"
            height="12"
            rx="6"
            class="fill-none stroke-faint stroke-dash-[4_4]"
          />
          <text :x="MX(40) + 8" y="434" :class="T.small">
            ECM — only wins when one factor is small
          </text>
          <line
            :x1="MX(65)"
            :x2="MX(65)"
            y1="372"
            y2="446"
            class="stroke-accent stroke-2 stroke-dash-[4_3]"
          />
          <circle :cx="MX(65)" cy="372" r="5" class="fill-accent" />
          <text :x="MX(65)" y="468" text-anchor="middle" :class="[T.strong, MONO]">
            N = p × q, p ≈ q → QS
          </text>
        </g>
      </g>

      <!-- BEAT 1+: candidate primes → Legendre filter → matrix header -->
      <g :opacity="ease(wb(1, 0, 0.3)) * (1 - closeP)">
        <text :x="GX" y="161" :class="T.small">candidates 2, 3, 5, 7, … p_max</text>
        <rect :x="GX + GW - 190" y="152" width="9" height="9" rx="2" :class="TILE.kept" />
        <text :x="GX + GW - 176" y="161" :class="T.small">(N/p) = +1 keep</text>
        <rect :x="GX + GW - 86" y="152" width="9" height="9" rx="2" :class="TILE.cut" />
        <text :x="GX + GW - 72" y="161" :class="T.small">−1 drop</text>
      </g>
      <g v-for="t in tilesV" :key="'t' + t.i" :opacity="t.op">
        <rect
          :x="t.x"
          :y="t.y"
          :width="t.w"
          height="34"
          rx="4"
          :class="TILE[t.st || (t.cut ? 'cut' : 'kept')]"
        />
        <text v-if="t.cut" :x="t.x + t.w / 2" :y="t.y + 21" text-anchor="middle" :class="T.small">
          −
        </text>
        <text
          v-else-if="t.kept && closeP < 0.5"
          :x="t.x + t.w / 2"
          :y="t.y + 21"
          text-anchor="middle"
          :class="T.keep"
        >
          +
        </text>
      </g>
      <g :opacity="ease(wb(1, 0.74, 1)) * (1 - ease(wb(2, 0, 0.2)))">
        <rect
          :x="GX"
          y="292"
          :width="GW"
          height="152"
          rx="14"
          class="fill-panel stroke-line stroke-[1.2px]"
        />
        <text :x="GX + 16" y="318" :class="T.strong">
          for every kept prime p — Tonelli–Shanks, once:
        </text>
        <text :x="GX + 16" y="340" :class="[T.small, MONO]">x² ≡ N (mod p) → x ≡ ±r (mod p)</text>
        <g v-for="s in 20" :key="'sq' + s">
          <rect
            :x="GX + 4 + (s - 1) * 20"
            y="356"
            width="16"
            height="16"
            rx="3"
            :class="
              (s - 1) % 5 === 1
                ? 'fill-accent stroke-accent'
                : (s - 1) % 5 === 3
                  ? 'fill-c3 stroke-c3'
                  : 'fill-elev-2 stroke-line-soft'
            "
          />
        </g>
        <text :x="GX + 16" y="396" :class="T.smallAccent">r₁, r₁ + p, r₁ + 2p, …</text>
        <text :x="GX + 16" y="414" :class="T.smallRoot2">r₂ = p − r₁, r₂ + p, …</text>
        <text :x="GX + GW - 16" y="414" text-anchor="end" :class="T.small">
          the sieve only visits these
        </text>
      </g>

      <!-- column / row names -->
      <g :opacity="colLabOp">
        <text :x="GX + cw * 0.5" y="164" text-anchor="middle" :class="T.name">p₁</text>
        <text :x="GX + cw * 1.5" y="164" text-anchor="middle" :class="T.name">p₂</text>
        <text :x="GX + cw * 2.5" y="164" text-anchor="middle" :class="T.name">p₃</text>
        <text :x="GX + GW / 2" y="164" text-anchor="middle" :class="T.name">…</text>
        <text :x="GX + GW - cw * 0.5" y="164" text-anchor="middle" :class="T.name">p_B</text>
        <text
          v-for="r in rowLabs"
          :key="'rl' + r.i"
          :x="GX - 12"
          :y="r.y"
          text-anchor="end"
          :class="T.name"
          :opacity="r.op"
        >
          {{ r.txt }}
        </text>
        <text
          :x="GX - 12"
          :y="GY + GH / 2 + 4"
          text-anchor="end"
          :class="T.name"
          :opacity="rowRev(Math.floor(NR / 2))"
        >
          ⋮
        </text>
      </g>

      <!-- matrix -->
      <g :opacity="mat5">
        <rect
          v-if="revealRows > 0.05"
          :x="GX - 4"
          :y="GY - 4"
          :width="GW + 8"
          :height="(GH + 8) * clamp01(revealRows / NR)"
          rx="8"
          class="fill-none stroke-accent stroke-2"
        />
        <g v-for="c in cells" :key="c.k" :opacity="c.op">
          <rect
            :x="c.x + 1"
            :y="c.y + 1"
            :width="cw - 2"
            :height="ch - 2"
            rx="3"
            class="fill-elev-2 stroke-1"
            :class="c.a ? 'stroke-accent' : 'stroke-line-soft'"
          />
          <rect
            v-if="c.v > 0.02"
            :x="c.x + 1"
            :y="c.y + 1"
            :width="cw - 2"
            :height="ch - 2"
            rx="3"
            class="fill-accent"
            :opacity="c.v"
          />
        </g>
        <g v-for="p in partialRows" :key="'pr' + p.y">
          <circle :cx="GX - 4" :cy="p.y + ch / 2" r="3.5" class="fill-xfail" />
        </g>
        <rect
          v-if="landRow && landRow.op > 0.01"
          :x="GX - 2"
          :y="landRow.y"
          :width="GW + 4"
          :height="ch"
          rx="5"
          class="fill-accent-soft stroke-accent stroke-2"
          :opacity="landRow.op"
        />
        <!-- GF(2) elimination cues -->
        <g v-if="elim" :opacity="elim.op">
          <rect
            :x="elim.colX"
            :y="GY - 4"
            :width="cw"
            :height="GH + 8"
            rx="4"
            class="fill-accent/12 stroke-accent stroke-2"
          />
          <rect
            v-if="elim.isPiv"
            :x="GX - 2"
            :y="elim.band"
            :width="GW + 4"
            :height="ch"
            rx="4"
            class="fill-accent-soft stroke-accent stroke-[2.5px]"
          />
          <g v-if="elim.swap">
            <rect
              :x="GX - 2"
              :y="elim.swap.yb"
              :width="GW + 4"
              :height="ch"
              rx="4"
              class="fill-xfail-bg stroke-c3 stroke-[2.5px]"
            />
            <path
              :d="
                'M' +
                (GX + GW) +
                ' ' +
                elim.swap.a +
                ' C' +
                (GX + GW + 34) +
                ' ' +
                elim.swap.a +
                ' ' +
                (GX + GW + 34) +
                ' ' +
                elim.swap.b +
                ' ' +
                (GX + GW) +
                ' ' +
                elim.swap.b
              "
              class="fill-none stroke-c3 stroke-3"
            />
            <text :x="GX + GW + 30" :y="(elim.swap.a + elim.swap.b) / 2 + 5" :class="T.strongSwap">
              ⇅
            </text>
          </g>
          <g v-for="x in elim.xors" :key="'x' + x.y">
            <rect
              :x="GX - 2"
              :y="x.yt"
              :width="GW + 4"
              :height="ch"
              rx="4"
              class="fill-none stroke-accent stroke-2 stroke-dash-[5_3]"
            />
            <path :d="x.d" class="fill-none stroke-accent stroke-[2.2px]" />
            <text :x="GX + GW + 24" :y="x.y + 5" :class="T.strongAccent">⊕</text>
          </g>
          <text
            :x="elim.colX + cw / 2"
            :y="GY - 56"
            text-anchor="middle"
            :class="elim.isPiv ? T.pivot : T.free"
          >
            {{ elim.isPiv ? 'pivot' : 'free' }}
          </text>
        </g>
      </g>
      <g :opacity="ease(wb(2, 0.55, 0.85)) * (1 - ease(wb(3, 0, 0.1)))">
        <path
          :d="'M' + (GX + GW + 12) + ' ' + GY + ' h8 v' + GH + ' h-8'"
          class="fill-none stroke-faint stroke-[1.5px]"
        />
        <text
          :x="GX + GW + 40"
          :y="GY + GH / 2"
          text-anchor="middle"
          :class="T.small"
          :transform="'rotate(90 ' + (GX + GW + 40) + ' ' + (GY + GH / 2) + ')'"
        >
          M = |FB| + k rows
        </text>
        <text :x="GX + GW / 2" :y="GY + GH + 26" text-anchor="middle" :class="T.small">
          |FB| columns — one per kept prime
        </text>
        <text :x="GX + GW / 2" :y="GY + GH + 46" text-anchor="middle" :class="[T.small, MONO]">
          |FB| × M cells · 1 bit each
        </text>
      </g>
      <g v-if="nullP > 0" :opacity="mat5">
        <g v-for="v in vChips" :key="'v' + v.k" :opacity="v.op">
          <rect
            :x="v.x - 28"
            :y="GY + GH + 14"
            width="56"
            height="26"
            rx="13"
            class="fill-pass-bg stroke-pass stroke-[1.5px]"
          />
          <text :x="v.x" :y="GY + GH + 32" text-anchor="middle" :class="T.strongPass">
            v{{ '₁₂₃₄₅₆₇₈'[v.k] }}
          </text>
        </g>
      </g>

      <!-- BEAT 5: recipe check, amber until a non-trivial split -->
      <g v-if="beat === 5" :opacity="ease(wb(5, 0.03, 0.12)) * (1 - 0.5 * finaleP)">
        <rect
          x="60"
          y="120"
          width="530"
          height="380"
          rx="18"
          class="fill-elev stroke-line stroke-[1.5px]"
        />
        <text x="84" y="158" :class="T.strongAccent">
          recipe v{{ '₁₂₃₄₅'[curT] }} of k — null-space vector → rows XOR to zero
        </text>
        <text x="84" y="206" :class="[T.line, MONO]">X = ∏ xᵢ (mod N)</text>
        <text x="84" y="240" :class="[T.line, MONO]">Y = ∏ pⱼ^(eⱼ / 2) (mod N)</text>
        <text x="84" y="274" :class="[T.line, MONO]">X² ≡ Y² (mod N)</text>
        <text x="84" y="300" :class="T.small">
          products reduced mod N at every step — never larger than N
        </text>
        <rect
          x="84"
          y="322"
          width="482"
          height="54"
          rx="14"
          class="fill-ck-bg stroke-ck stroke-2 [transition:fill_.25s,stroke_.25s]"
        />
        <text x="325" y="356" text-anchor="middle" :class="[T.verdict, MONO]">{{ verdict }}</text>
        <g v-for="t in NVL" :key="'nv' + t">
          <rect :x="84 + t * 98" y="408" width="88" height="34" rx="17" :class="VEC[nvStat(t)]" />
          <text
            :x="84 + t * 98 + 44"
            y="430"
            text-anchor="middle"
            :class="nvStat(t) === 'win' ? T.strongWhite : T.strong"
          >
            v{{ '₁₂₃₄₅'[t] }}
          </text>
        </g>
        <text x="84" y="470" :class="T.small">
          amber = trivial split (gcd is 1 or N) · green = first non-trivial gcd(X − Y, N)
        </text>
      </g>
    </svg>

    <!-- hit flight: sidebar scanner → matrix row -->
    <svg
      v-if="flight"
      class="pointer-events-none absolute top-0 left-0 z-8 overflow-visible"
      :width="sw"
      :height="sh"
    >
      <path
        :d="flight.d"
        fill="none"
        class="stroke-accent stroke-2 stroke-dash-[3_6]"
        :opacity="flight.on * 0.5"
      />
      <g :opacity="flight.on">
        <rect
          v-for="tr in flight.trail"
          :key="'tr' + tr.k"
          :x="tr.x - 8"
          :y="tr.y - 8"
          width="16"
          height="16"
          rx="4"
          class="fill-accent"
          :opacity="0.85 - tr.k * 0.22"
        />
        <rect
          :x="flight.head.x - 30"
          :y="flight.head.y - 12"
          width="60"
          height="24"
          rx="12"
          class="fill-elev stroke-accent stroke-2"
        />
        <text :x="flight.head.x" :y="flight.head.y + 4.5" text-anchor="middle" :class="T.flight">
          {{ flight.kind === 'smooth' ? 'x · exps' : flight.kind }}
        </text>
      </g>
    </svg>

    <!-- SIDEBAR -->
    <aside
      class="asm-side"
      :class="wide ? 'asm-side-wide' : 'asm-side-narrow'"
      :style="wide ? { left: regW + 'px', width: SIDE + 'px' } : { height: PNH + 'px' }"
    >
      <Transition
        mode="out-in"
        enter-active-class="asm-fade"
        leave-active-class="asm-fade"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div :key="beat" class="flex flex-col gap-11">
          <template v-if="beat === 0">
            <div class="asm-title">Guards &amp; method</div>
            <ul class="m-0 flex list-none flex-col gap-6 p-0">
              <li
                v-for="g in guards"
                :key="g.t"
                class="flex items-start gap-9 [transition:opacity_.25s]"
                :class="g.on ? '' : 'opacity-50'"
              >
                <i
                  class="grid size-20 flex-none place-items-center rounded-[50%] text-12 not-italic"
                  :class="g.on ? 'bg-pass text-white' : 'bg-elev-2 text-faint'"
                  >{{ g.on ? '✓' : '·' }}</i
                >
                <div>
                  <b class="block text-13 text-fg">{{ g.t }}</b
                  ><span class="text-12 leading-[1.4] text-dim">{{ g.s }}</span>
                </div>
              </li>
            </ul>
            <div class="asm-note">
              <b>Method by size</b>
              <div
                v-for="x in methods"
                :key="x.n"
                class="flex items-baseline gap-8 rounded-[7px] px-6 py-1"
                :class="x.hl ? 'bg-accent-soft [outline:1px_solid_var(--color-accent)]' : ''"
              >
                <em class="w-66 font-bold text-fg not-italic">{{ x.n }}</em
                ><span v-html="x.s"></span>
              </div>
            </div>
          </template>

          <template v-else-if="beat === 1">
            <div class="asm-title">Factor base</div>
            <div class="grid grid-cols-[1fr_1fr] gap-8">
              <div :class="STAT.hl">
                <span>smoothness bound</span><b>B ≈ L(N)<sup>1/√2</sup></b>
              </div>
              <div :class="STAT.ok"><span>kept: (N/p) = +1</span><b>|FB| ≈ π(B)/2</b></div>
            </div>
            <div class="font-mono text-12.5 leading-[1.5] text-dim tabular-nums">
              L(N) = e^√(ln N · ln ln N)
            </div>
            <div class="asm-note">
              <b>Legendre / Euler</b
              ><span
                >(N/p) ≡ N^((p−1)/2) mod p. +1 keep, −1 drop — half the primes can never divide x² −
                N.</span
              >
            </div>
            <div class="asm-note">
              <b>Tonelli–Shanks</b
              ><span
                >solves r² ≡ N (mod p) once per prime: roots r₁, r₂ = p − r₁ in O(log² p). Sieving
                then strides, never divides.</span
              >
            </div>
          </template>

          <template v-else-if="beat === 2">
            <div class="asm-title">Interval &amp; polynomials</div>
            <svg class="w-full rounded-[12px] border border-line bg-panel" viewBox="0 0 300 112">
              <line x1="10" y1="92" x2="292" y2="92" class="stroke-line stroke-[1.5px]" />
              <line x1="10" y1="8" x2="10" y2="92" class="stroke-line stroke-[1.5px]" />
              <path
                :d="rising"
                class="fill-none stroke-faint stroke-2 stroke-dash-[5_4]"
                :opacity="polyOp"
              />
              <path :d="saw" class="fill-none stroke-accent stroke-[2.4px]" :opacity="polyOp" />
              <text x="16" y="20" :class="T.small">x² − N: grows with x</text>
              <text x="14" y="107" :class="T.smallAccent">
                (ax + b)² − N: switch per block → stays small
              </text>
            </svg>
            <div class="grid grid-cols-[1fr_1fr] gap-8">
              <div :class="STAT.plain"><span>sieve window</span><b>x ∈ [−M, M]</b></div>
              <div :class="STAT.plain"><span>L1 blocks</span><b>2M / 32 KiB</b></div>
            </div>
            <div class="asm-note">
              <b>SIQS · Spec v3</b
              ><span
                >many centered polynomials Q_poly(x) = A·x² + 2·B·x + C over x ∈ [−M, M], A a
                deterministic product of factor-base primes: |Q_poly| stays near M·√(N/2). Contini
                Gray-code B steps give 2^(s−1) polynomials per A, updating roots in O(1) per prime.
                A −1 sign row tracks negative Q_poly.</span
              >
            </div>
          </template>

          <template v-else-if="beat === 3">
            <div class="asm-title">Sieve scanner</div>
            <div class="grid grid-cols-[1fr_1fr] gap-8">
              <div :class="STAT.hl">
                <span>rows filled</span><b>{{ found }} / {{ NR }}</b>
              </div>
              <div :class="STAT.plain">
                <span>relation kind</span><b>{{ kindNow }}</b>
              </div>
            </div>
            <div class="asm-panel gap-5 px-10 pt-9 pb-10">
              <div class="flex items-baseline justify-between text-12 text-dim">
                <b class="text-fg">Block · log p added</b><span>threshold ≈ log Q(x)</span>
              </div>
              <svg class="w-full" viewBox="0 0 300 84">
                <line
                  x1="2"
                  x2="298"
                  y1="26"
                  y2="26"
                  class="stroke-xfail stroke-[1.2px] stroke-dash-[4_3]"
                />
                <g v-for="b in scan.bars" :key="'b' + b.c">
                  <rect
                    :x="3 + b.c * 11.3"
                    :y="80 - b.h"
                    width="9.2"
                    :height="b.h"
                    rx="1.5"
                    :class="
                      b.hit && scan.done
                        ? 'fill-accent'
                        : b.dim
                          ? 'fill-faint opacity-30'
                          : 'fill-accent opacity-55'
                    "
                  />
                </g>
                <rect
                  ref="hitEl"
                  :x="3 + scan.hitC * 11.3"
                  y="36"
                  width="9.2"
                  height="44"
                  fill="none"
                />
              </svg>
              <div class="flex justify-between font-mono text-12.5 text-dim tabular-nums">
                <span>{{ scan.done ? 'hit → r' + (ir + 1) : 'scanning…' }}</span
                ><em
                  class="font-extrabold not-italic"
                  :class="kindNow === '1LP' ? 'text-xfail' : 'text-accent'"
                  >{{ scan.done ? kindNow : '' }}</em
                >
              </div>
            </div>
            <div class="asm-note">
              <b>Byte log-sieve · Spec v3</b
              ><span
                >uint8 accumulator (4× denser in cache), LOG_SCALE = 2 (→ 1 at log₂(q_ref) ≥ 115);
                primes p ≤ 29 skipped in the inner loop when B ≥ 500, still trial-divided on hits.
                Only positions at or above the threshold are verified exactly.</span
              >
            </div>
            <div class="asm-note">
              <b>Large-prime variations</b
              ><span
                ><i class="mr-3 inline-block size-9 rounded-[3px] bg-xfail"></i> 1LP (Spec v3,
                built): two partials sharing a large prime c ≤ min(B², 30·B) merge into one row ·
                <i class="mr-3 inline-block size-9 rounded-[3px] bg-c3"></i> 2LP cycles (Phase 5,
                not built yet).</span
              >
            </div>
          </template>

          <template v-else-if="beat === 4">
            <div class="asm-title">GF(2) elimination</div>
            <div class="asm-note" :style="{ opacity: 0.55 + 0.45 * (1 - sparseP) }">
              <b>Bit-packed rows</b>
              <div class="flex items-center gap-6 font-mono text-11 tabular-nums">
                <em class="w-30 text-faint not-italic">a</em
                ><span
                  v-for="(w, wi) in xa"
                  :key="'a' + wi"
                  class="flex gap-1 rounded-[5px] border border-line p-2"
                  ><i
                    v-for="(bit, bi) in w"
                    :key="bi"
                    class="h-11 w-7 rounded-[1px]"
                    :class="bit ? 'bg-accent' : 'bg-elev-2'"
                  ></i
                ></span>
              </div>
              <div class="flex items-center gap-6 font-mono text-11 tabular-nums">
                <em class="w-30 text-faint not-italic">b</em
                ><span
                  v-for="(w, wi) in xb"
                  :key="'b' + wi"
                  class="flex gap-1 rounded-[5px] border border-line p-2"
                  ><i
                    v-for="(bit, bi) in w"
                    :key="bi"
                    class="h-11 w-7 rounded-[1px]"
                    :class="bit ? 'bg-accent' : 'bg-elev-2'"
                  ></i
                ></span>
              </div>
              <div
                class="flex items-center gap-6 font-mono text-11 tabular-nums"
                :style="{ opacity: xorP }"
              >
                <em class="w-30 text-faint not-italic">a⊕b</em
                ><span
                  v-for="(w, wi) in xa"
                  :key="'c' + wi"
                  class="flex gap-1 rounded-[5px] border border-line p-2"
                  ><i
                    v-for="(bit, bi) in w"
                    :key="bi"
                    class="h-11 w-7 rounded-[1px]"
                    :class="bit !== xb[wi][bi] ? 'bg-c3' : 'bg-elev-2'"
                  ></i
                ></span>
              </div>
              <span
                >Bit-packed uint64 rows (Spec v2, built): dense, online Gaussian elimination — one
                XOR clears 64 columns at once.</span
              >
            </div>
            <div class="asm-note" :style="{ opacity: 0.45 + 0.55 * sparseP }">
              <b>Dense vs sparse</b>
              <div class="flex items-center gap-6 text-11.5">
                <em class="w-84 flex-none not-italic">Gauss B³/64</em
                ><i class="mr-3 inline-block h-11 w-260 rounded-[5px] bg-faint"></i
                ><span class="font-mono tabular-nums">O(B³)</span>
              </div>
              <div class="flex items-center gap-6 text-11.5">
                <em class="w-84 flex-none not-italic">Lanczos w·B²</em
                ><i class="inline-block h-11 w-70 rounded-[5px] bg-pass"></i
                ><span class="font-mono tabular-nums">O(B²)</span>
              </div>
              <span
                >Phase 5, not built yet: Structured Gauss dropping singleton columns &amp; cliques,
                then sparse Block Lanczos / Wiedemann.</span
              >
            </div>
            <div class="grid grid-cols-[1fr_1fr] gap-8">
              <div :class="STAT.ok"><span>pivot columns</span><b>rank</b></div>
              <div :class="STAT.warn"><span>free columns</span><b>≥ k</b></div>
            </div>
          </template>

          <template v-else>
            <div class="asm-title">Dependency checks</div>
            <div class="flex flex-col gap-6">
              <div
                v-for="t in NVL"
                :key="'c' + t"
                class="flex items-baseline justify-between rounded-[10px] border px-12 py-6 text-12.5"
                :class="CHECK[nvStat(t)]"
              >
                <b
                  class="font-mono text-15 tabular-nums"
                  :class="nvStat(t) === 'win' ? 'text-pass' : ''"
                  >v{{ '₁₂₃₄₅'[t] }}</b
                ><em class="not-italic" :class="nvStat(t) === 'win' ? 'text-pass' : 'text-dim'">{{
                  t < curT
                    ? 'X ≡ ±Y · trivial'
                    : t === curT
                      ? matched
                        ? 'non-trivial ✓'
                        : 'checking…'
                      : 'queued'
                }}</em>
              </div>
            </div>
            <div class="asm-note">
              <b>Modular products</b
              ><span
                >X = ∏ (A·x + B) and Y = (∏ cofactors) · ∏ p^(Σe/2) are accumulated mod N with each
                language's big-integer arithmetic, so values never exceed N.</span
              >
            </div>
            <div class="asm-note">
              <b>gcd(X − Y, N)</b
              ><span
                >Euclid / Lehmer in O(log N) steps — microseconds. Odds all k recipes are trivial ≈
                2<sup>−k</sup>.</span
              >
            </div>
          </template>
        </div>
      </Transition>
    </aside>

    <div
      class="asm-finale"
      :style="{
        opacity: finaleP,
        transform: 'scale(' + lerp(0.94, 1, finaleP) + ')',
        pointerEvents: finaleP > 0.6 ? 'auto' : 'none',
      }"
    >
      <div class="asm-finale-label">first non-trivial split · stop</div>
      <div
        class="text-[clamp(30px,5vw,62px)] font-extrabold tracking-[-0.02em] text-fg font-mono tabular-nums"
      >
        <b class="text-pass">p</b> × <b class="text-pass">q</b> = N
      </div>
      <div class="px-20 text-center font-mono text-16 text-dim tabular-nums">
        gcd(X − Y, N) = p · q = N / p
      </div>
    </div>
  </div>
</template>
