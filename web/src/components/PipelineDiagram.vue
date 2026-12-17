<script setup lang="ts">
import { computed } from "vue";

interface Stage { n: number; title: string; desc: string; hot?: boolean; }

const stages: Stage[] = [
  { n: 1, title: "Smoothness bound B", desc: "B from L(N); M = B+1 relations" },
  { n: 2, title: "Factor base", desc: "first B primes (no QR filter in v1)" },
  { n: 3, title: "Sieve relations", desc: "k² mod N smooth over FB → Gödel e", hot: true },
  { n: 4, title: "Parity matrix", desc: "A[i][j] = e_j[i] mod 2" },
  { n: 5, title: "GF(2) linear algebra", desc: "RREF; enumerate 2^nullity deps", hot: true },
  { n: 6, title: "Congruence of squares", desc: "X=∏k, Y=√∏r; X² ≡ Y² (mod N)" },
  { n: 7, title: "Extract factor", desc: "gcd(|X−Y|,N), gcd(X+Y,N) → (p,q)" },
];

const COLS = 4;
const boxW = 206, boxH = 68, gapX = 34, gapY = 54;
const mL = 16, mT = 70, mB = 16;

function pos(i: number) {
  const row = Math.floor(i / COLS);
  const col = row % 2 === 0 ? i % COLS : COLS - 1 - (i % COLS);
  return { x: mL + col * (boxW + gapX), y: mT + row * (boxH + gapY), row, col };
}

const layout = computed(() => stages.map((s, i) => ({ s, ...pos(i) })));
const rows = computed(() => Math.ceil(stages.length / COLS));
const W = mL * 2 + COLS * boxW + (COLS - 1) * gapX;
const H = computed(() => mT + rows.value * boxH + (rows.value - 1) * gapY + mB);

// Arrow between stage i and i+1, serpentine-aware.
function arrow(i: number): { x1: number; y1: number; x2: number; y2: number; down: boolean } {
  const a = pos(i), b = pos(i + 1);
  if (a.row === b.row) {
    const left = Math.min(a.x, b.x), right = Math.max(a.x, b.x);
    const fromRight = b.x > a.x;
    return fromRight
      ? { x1: a.x + boxW, y1: a.y + boxH / 2, x2: b.x, y2: b.y + boxH / 2, down: false }
      : { x1: left + boxW, y1: a.y + boxH / 2, x2: right, y2: b.y + boxH / 2, down: false };
  }
  // drop down to next row (same column)
  return { x1: a.x + boxW / 2, y1: a.y + boxH, x2: b.x + boxW / 2, y2: b.y, down: true };
}
</script>

<template>
  <div class="card">
    <div class="card-title">Abstracted QSP pipeline</div>
    <div class="card-sub">
      Seven stages from <code>core/spec/algorithm.md</code>. Every language implements these against the shared
      <code>core/vectors/semiprimes.json</code>, verified by <code>core/verify.py</code>. Highlighted stages dominate runtime.
    </div>

    <svg class="chart-svg pipeline" :viewBox="`0 0 ${W} ${H}`">
      <defs>
        <marker id="qsp-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="var(--text-faint)" />
        </marker>
      </defs>

      <!-- Input + guards banner -->
      <g>
        <rect :x="mL" y="16" :width="boxW" height="40" rx="9" class="io" />
        <text :x="mL + boxW / 2" y="34" text-anchor="middle" class="io-title">Input: N</text>
        <text :x="mL + boxW / 2" y="48" text-anchor="middle" class="io-sub">arbitrary-precision integer</text>

        <rect :x="mL + boxW + gapX" y="16" :width="boxW * 2 + gapX" height="40" rx="9" class="guard" />
        <text :x="mL + boxW + gapX + 14" y="34" class="guard-title">Preconditions (guards)</text>
        <text :x="mL + boxW + gapX + 14" y="48" class="guard-sub">invalid · prime (1,N) · even (2,N/2) · perfect square (√N,√N)</text>

        <rect :x="W - mL - boxW" y="16" :width="boxW" height="40" rx="9" class="io out" />
        <text :x="W - mL - boxW / 2" y="34" text-anchor="middle" class="io-title">Output: (p, q)</text>
        <text :x="W - mL - boxW / 2" y="48" text-anchor="middle" class="io-sub">p · q = N</text>
      </g>

      <!-- arrows -->
      <template v-for="i in stages.length - 1" :key="'a' + i">
        <line
          :x1="arrow(i - 1).x1" :y1="arrow(i - 1).y1" :x2="arrow(i - 1).x2" :y2="arrow(i - 1).y2"
          class="flow" marker-end="url(#qsp-arrow)"
        />
      </template>

      <!-- stage boxes -->
      <g v-for="item in layout" :key="item.s.n">
        <rect :x="item.x" :y="item.y" :width="boxW" :height="boxH" rx="10" class="stage" :class="{ hot: item.s.hot }" />
        <circle :cx="item.x + 22" :cy="item.y + 22" r="13" class="stage-num" />
        <text :x="item.x + 22" :y="item.y + 26" text-anchor="middle" class="stage-num-text">{{ item.s.n }}</text>
        <text :x="item.x + 42" :y="item.y + 26" class="stage-title">{{ item.s.title }}</text>
        <text :x="item.x + 14" :y="item.y + 50" class="stage-desc">{{ item.s.desc }}</text>
      </g>
    </svg>

    <div class="legend" style="margin-top: 8px">
      <span class="legend-item"><span class="dot" style="background: var(--accent)"></span> stage</span>
      <span class="legend-item"><span class="dot" style="background: var(--fail)"></span> runtime-dominant stage</span>
    </div>
  </div>
</template>

<style scoped>
.pipeline { max-width: 1000px; margin: 8px auto 0; }
.io { fill: var(--accent-soft); stroke: var(--accent); stroke-width: 1.2; }
.io.out { fill: var(--pass-bg); stroke: var(--pass); }
.io-title { fill: var(--text); font-size: 12.5px; font-weight: 650; }
.io-sub { fill: var(--text-dim); font-size: 10px; font-family: var(--font-mono); }
.guard { fill: var(--xfail-bg); stroke: var(--xfail); stroke-width: 1.2; stroke-dasharray: 4 3; }
.guard-title { fill: var(--text); font-size: 12px; font-weight: 650; }
.guard-sub { fill: var(--text-dim); font-size: 9.5px; font-family: var(--font-mono); }
.stage { fill: var(--bg-elev); stroke: var(--border); stroke-width: 1.2; }
.stage.hot { stroke: var(--fail); fill: var(--fail-bg); }
.stage-num { fill: var(--accent); }
.stage.hot .stage-num { fill: var(--fail); }
.stage-num-text { fill: #fff; font-size: 12px; font-weight: 700; font-family: var(--font-mono); }
.stage-title { fill: var(--text); font-size: 12.5px; font-weight: 650; }
.stage-desc { fill: var(--text-dim); font-size: 10px; font-family: var(--font-mono); }
.flow { stroke: var(--text-faint); stroke-width: 1.6; }
</style>
