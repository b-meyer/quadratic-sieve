<script setup lang="ts">
import { boxes, fmt, qOf } from '@/algorithmDraw';
import type { Trace } from '@/algorithmTraces';

/**
 * The matrix of one trace as a static drawing: the factor base alone (base), the empty grid
 * (matrix), the sieved exponents (fill), then transposed and reduced over GF(2) (gf2), and with the
 * winning null-space vector lit up (split).
 */
const props = defineProps<{
  trace: Trace;
  stage: 'base' | 'matrix' | 'fill' | 'gf2' | 'split';
}>();

const { trace, stage } = props;
const turned = stage === 'gf2' || stage === 'split';
const B = trace.primes.length;
const M = trace.relations.length;
const xs = trace.relations.map(([x]) => fmt(x));
const qs = trace.relations.map(([x]) => fmt(qOf(x, trace.n)));

// Layout: the current site's sizing rules, on a drawing of fixed size that scales to the stage.
const [W, H, PAD] = [543, 740, 14];
const size = Math.max(B, M);
/**
 * Too many cells for numerals: the state is carried by colour alone.
 */
const dense = size > 44;
const headH = size > 14 ? 38 : 48;
const leftW = Math.max(70, Math.round(Math.max(6, ...xs.map((s) => s.length)) * 7.44 + 18));
const rightW = dense
  ? 92
  : Math.max(92, Math.round(Math.max(6, ...qs.map((s) => s.length)) * 7.44 + 20));
const availW = W - 2 * PAD - leftW - rightW;
const availH = H - 2 * PAD - 88 - headH;
const rowsH = Math.max(M + 2.5, B + 2);
const raw = Math.min(availW / size, availH / rowsH);
const cell = raw < 12 ? Math.max(3, Math.floor(raw * 2) / 2) : Math.min(92, Math.floor(raw));
const box = cell - (cell >= 30 ? 3 : cell >= 18 ? 2 : 1);
const gx = PAD + leftW + Math.max(0, (availW - size * cell) / 2);
const gy = PAD + 88 + headH + Math.max(0, (availH - rowsH * cell) * 0.35);
const headY = gy - headH - 6;
/**
 * Label every n-th row or column, so labels never overlap.
 */
const every = Math.max(1, Math.ceil(18 / cell));
const digitSize = Math.max(10, Math.min(30, Math.round(cell * 0.5)));
const relSize = dense ? 11 : Math.max(8, Math.min(16, digitSize));
const primeDigits = String(trace.primes[B - 1]).length;
const primeSize = Math.max(9, Math.min(20, Math.floor((cell - 4) / (primeDigits * 0.64))));
const denseSize = Math.max(11, Math.min(18, primeSize + 2));

const rows = stage === 'base' ? 0 : turned ? B : M;
const cols = turned ? M : B;
const colX = (c: number) => gx + c * cell;
const rowY = (r: number) => gy + r * cell;

/**
 * Relations the drawing points at: the winning vector (split) or the last one peeled off (gf2).
 */
const vector =
  stage === 'split'
    ? trace.vectors[trace.split.vector]
    : stage === 'gf2'
      ? trace.vectors.at(-1)!
      : [];

const isDropped = (j: number) => trace.dropped.includes(trace.primes[j]);
const exponent = (i: number, j: number) => parseInt(trace.relations[i][1][j], 36);

/**
 * Cells that look the same are drawn as one path, and their numerals as one text per row.
 */
const KINDS = {
  empty: ['fill-elev-2 stroke-line-soft', 'fill-faint font-semibold'],
  has: ['fill-accent-soft stroke-accent/40', 'fill-accent font-extrabold'],
  hasDense: ['fill-[color-mix(in_srgb,var(--color-accent)_55%,var(--color-elev-2))]', ''],
  one: ['fill-accent stroke-accent', 'fill-white font-extrabold'],
  lit: ['fill-pass-bg stroke-pass', 'fill-pass font-extrabold'],
  litZero: ['fill-pass-bg stroke-pass', 'fill-pass font-extrabold opacity-50'],
  litDense: ['fill-[color-mix(in_srgb,var(--color-pass)_24%,var(--color-elev-2))]', ''],
  litOneDense: ['fill-pass', ''],
};

/**
 * Kind and numeral of the cell at row r, column c.
 */
function cellAt(r: number, c: number): [keyof typeof KINDS, string] {
  if (stage === 'matrix') return ['empty', ''];
  if (stage === 'fill') {
    const e = exponent(r, c);
    return e ? [dense ? 'hasDense' : 'has', String(e)] : ['empty', ''];
  }
  const bit = trace.reduced[r][c];
  if (stage === 'gf2' || !vector.includes(c)) return [bit === '1' ? 'one' : 'empty', bit];
  if (dense) return [bit === '1' ? 'litOneDense' : 'litDense', ''];
  const e = exponent(c, trace.rowOrder[r]);
  return [e ? 'lit' : 'litZero', String(e)];
}

interface Layer {
  kind: keyof typeof KINDS;
  faded: string;
  corners: number[][];
  digits: Map<string, { x: number[]; y: number; text: string }>;
}
const layers = new Map<string, Layer>();
for (let r = 0; r < rows; r++) {
  for (let c = 0; c < cols; c++) {
    const [kind, text] = cellAt(r, c);
    const cut = isDropped(turned ? trace.rowOrder[r] : c);
    const dim = stage === 'split' && !vector.includes(c);
    const faded = dim ? 'opacity-50' : cut ? 'opacity-75 grayscale-55' : '';
    const layer: Layer = layers.get(kind + faded) ?? {
      kind,
      faded,
      corners: [],
      digits: new Map(),
    };
    layers.set(kind + faded, layer);
    layer.corners.push([colX(c), rowY(r)]);
    if (text && !dense) {
      // A list of x positions places one character each, so longer numerals get their own text.
      const key = text.length > 1 ? r + ':' + c : String(r);
      const run = layer.digits.get(key) ?? { x: [], y: rowY(r) + box / 2, text: '' };
      layer.digits.set(key, run);
      run.x.push(colX(c) + box / 2);
      run.text += text;
    }
  }
}

/**
 * Prime tiles: along the top, or down the side once transposed.
 */
const tiles = trace.primes.map((_, k) => {
  const j = turned ? trace.rowOrder[k] : k;
  const p = trace.primes[j];
  const [x, y, w, h] = turned
    ? [gx - leftW, rowY(k), leftW - 8, box]
    : [colX(k), headY, box, headH];
  const small = h >= primeSize * 1.1 + 13;
  const sign = isDropped(j) ? '−1' : '+1';
  return {
    p,
    cut: isDropped(j),
    x,
    y,
    w,
    h,
    small,
    symbol: p === 2 ? '2' : sign,
    mid: y + h / 2 - (small ? 6.6 : 0),
    label: !dense || (turned && k % every === 0),
  };
});

/**
 * Relation headings above the transposed matrix: x, r-number and the pivot / free bar.
 */
const heads = trace.relations.map(([x], i) => ({
  x,
  r: cell < 22 ? String(i + 1) : 'r' + (i + 1),
  left: colX(i),
  mid: colX(i) + box / 2,
  upright: dense || box < x.length * 7.2 + 8,
  pivot: trace.pivots.includes(i),
  on: vector.includes(i),
  label: !dense || i % every === 0,
}));
const barH = dense ? 3 : 5;

/**
 * Null-space vectors peeled off under the reduced matrix.
 */
const chipX = dense ? gx - leftW + 8 : gx;
const chipsPerRow = Math.max(1, Math.floor((M * cell + (dense ? leftW + rightW - 24 : 0)) / 66));
const chips = trace.vectors.map((v, k) => ({
  text: `v${k + 1} · ${v.length}r`,
  x: chipX + (k % chipsPerRow) * 66 + 33,
  y: gy + B * cell + 18 + Math.floor(k / chipsPerRow) * 28,
  last: k === trace.vectors.length - 1,
}));

/**
 * Row sums of the winning vector's exponents, and their halves.
 */
const sumX = gx + M * cell + 10;
const sumW = Math.max(12, Math.min(box, Math.floor((rightW - 18) / 2)));
const sumSize = dense ? 9 : Math.min(digitSize, 16);
const sums = trace.rowOrder.map((j) => vector.reduce((sum, i) => sum + exponent(i, j), 0));
const sumBoxes = (x: number) =>
  boxes(
    sums.map((_, r) => [x, rowY(r)]),
    sumW,
    box,
    dense ? 1 : 5,
  );
</script>

<template>
  <svg
    class="fill-dim absolute inset-0 size-full font-mono [dominant-baseline:central]"
    :viewBox="`0 0 ${W} ${H}`"
    role="img"
    :aria-label="`${stage} drawing for N = ${fmt(trace.n)}: ${B} primes, ${M} relations`"
  >
    <!-- The bound picks the primes -->
    <g v-if="stage === 'base'" class="stroke-accent fill-none" stroke-width="2">
      <path :d="`M${gx + (B * cell) / 2} ${PAD + 34}V${headY - 4}`" stroke-dasharray="5 4" />
      <path :d="`M${gx + (B * cell) / 2 - 6} ${headY - 12}l6 8l6 -8`" />
      <text
        :x="gx + (B * cell) / 2 + 12"
        :y="(PAD + 30 + headY) / 2"
        class="fill-accent text-13 stroke-none font-bold"
      >
        f(N) = B
      </text>
    </g>

    <!-- Grid frame and cells -->
    <rect
      v-if="rows"
      :x="gx - 4"
      :y="gy - 4"
      :width="cols * cell + 2"
      :height="rows * cell + 2"
      rx="9"
      class="fill-accent-soft stroke-accent [fill-opacity:0.4]"
      stroke-width="2"
    />
    <g v-if="stage === 'split'" class="fill-pass/16 stroke-pass" stroke-width="2">
      <path
        :d="
          boxes(
            vector.map((i) => [colX(i) - 1, headY - 52]),
            cell + 1,
            gy + B * cell - headY + 55,
            6,
          )
        "
      />
    </g>
    <g v-for="[key, l] in layers" :key="key" :class="l.faded">
      <path
        :d="boxes(l.corners, box, box, dense ? 0 : 5)"
        :class="KINDS[l.kind][0]"
        :stroke-width="dense ? 0 : 1"
      />
      <g :class="KINDS[l.kind][1]" :font-size="digitSize" text-anchor="middle">
        <text v-for="[k, d] in l.digits" :key="k" :x="d.x.join(' ')" :y="d.y">{{ d.text }}</text>
      </g>
    </g>
    <!-- Parity bit in the corner of each lit cell -->
    <g
      v-if="stage === 'split' && !dense"
      class="fill-pass font-bold"
      :font-size="Math.max(8, Math.min(11, Math.round(box * 0.26)))"
    >
      <template v-for="(row, k) in trace.reduced" :key="k">
        <text v-for="c in vector" :key="c" :x="colX(c) + 3" :y="rowY(k) + 7">{{ row[c] }}</text>
      </template>
    </g>
    <path
      v-if="stage === 'gf2'"
      :d="
        boxes(
          vector.flatMap((c) => tiles.map((_, r) => [colX(c) + 1, rowY(r) + 1])),
          box - 2,
          box - 2,
          dense ? 0 : 4,
        )
      "
      class="stroke-pass fill-none"
      stroke-width="2"
    />

    <!-- Prime tiles -->
    <g v-for="t in tiles" :key="t.p" text-anchor="middle">
      <rect
        :x="t.x + 0.5"
        :y="t.y + 0.5"
        :width="t.w - 1"
        :height="t.h - 1"
        :rx="dense ? 2 : Math.min(9, t.h / 2)"
        :class="t.cut ? 'fill-elev-2 stroke-line' : 'fill-accent-soft stroke-accent/45'"
      />
      <text
        v-if="t.label"
        :x="dense ? t.x + t.w : t.x + t.w / 2"
        :y="t.mid"
        :text-anchor="dense ? 'end' : undefined"
        :font-size="dense ? denseSize : primeSize"
        class="font-extrabold"
        :class="t.cut ? 'fill-faint line-through' : dense ? 'fill-fg' : 'fill-accent'"
      >
        {{ t.p }}
      </text>
      <text
        v-if="t.small && !dense"
        :x="t.x + t.w / 2"
        :y="t.mid + primeSize * 0.55 + 6.6"
        font-size="11"
        class="font-sans"
      >
        {{ t.symbol }}
      </text>
    </g>

    <!-- Relations down the side: x on the left, Q(x) on the right -->
    <g v-if="rows && !turned" class="text-12 font-medium">
      <template v-for="(x, i) in xs" :key="x">
        <text
          v-if="!dense || i % every === 0"
          :x="gx - 8"
          :y="rowY(i) + box / 2"
          text-anchor="end"
          :class="{
            'opacity-55': stage === 'matrix' && i > 0,
            'fill-accent font-bold': stage === 'fill' && i === M - 1,
          }"
        >
          {{ stage === 'fill' ? x : i ? 'x = ?' : 'x ≥ ⌈√N⌉' }}
        </text>
        <text v-if="stage === 'fill' && !dense" :x="gx + B * cell + 10" :y="rowY(i) + box / 2">
          {{ qs[i] }}
        </text>
      </template>
    </g>

    <!-- Relations across the top -->
    <g
      v-for="h in turned ? heads : []"
      :key="h.x"
      class="font-bold"
      :class="{ 'opacity-50': stage === 'split' && !h.on }"
      text-anchor="middle"
    >
      <template v-if="h.label">
        <text
          v-if="h.upright"
          :transform="`translate(${h.mid} ${headY - 6}) rotate(-90)`"
          text-anchor="start"
          :font-size="dense ? 9 : 10.5"
          :class="stage === 'split' && h.on ? 'fill-pass' : 'fill-fg'"
        >
          {{ h.x }}
        </text>
        <text
          v-else
          :x="h.mid"
          :y="headY - 15"
          class="text-12"
          :class="stage === 'split' && h.on ? 'fill-pass' : 'fill-fg'"
        >
          {{ h.x }}
        </text>
        <text
          :x="h.mid"
          :y="headY + headH - 7 - barH - relSize * 0.75"
          :font-size="relSize"
          :class="[
            h.pivot || h.on ? 'fill-pass' : 'fill-xfail',
            stage === 'gf2' && h.on ? 'underline' : '',
          ]"
        >
          {{ h.r }}
        </text>
      </template>
      <rect
        :x="h.left"
        :y="headY + headH - 2 - barH"
        :width="box"
        :height="barH"
        :rx="barH / 2"
        :class="h.pivot || (stage === 'split' && h.on) ? 'fill-pass' : 'fill-xfail'"
      />
    </g>

    <!-- Null-space vectors -->
    <g v-if="stage === 'gf2'" class="text-12 font-extrabold" text-anchor="middle">
      <g v-for="c in chips" :key="c.text">
        <rect
          :x="c.x - 29"
          :y="c.y - 12"
          width="58"
          height="24"
          rx="12"
          class="stroke-pass"
          :class="c.last ? 'fill-pass' : 'fill-pass-bg'"
          stroke-width="1.5"
        />
        <text :x="c.x" :y="c.y" :class="c.last ? 'fill-white' : 'fill-pass'">{{ c.text }}</text>
      </g>
    </g>

    <!-- Row sums and halves of the winning vector -->
    <g v-if="stage === 'split'" text-anchor="middle" class="font-extrabold">
      <g class="text-[11px] font-bold">
        <text :x="sumX + sumW / 2" :y="headY + headH - 12">Σ</text>
        <text :x="sumX + sumW * 1.5 + 4" :y="headY + headH - 12">÷ 2</text>
      </g>
      <g :stroke-width="dense ? 0 : 1" class="stroke-pass">
        <path :d="sumBoxes(sumX)" class="fill-pass-bg" />
        <path :d="sumBoxes(sumX + sumW + 4)" class="fill-pass" />
      </g>
      <template v-for="(s, r) in sums" :key="r">
        <template v-if="!dense || r % every === 0">
          <text :x="sumX + sumW / 2" :y="rowY(r) + box / 2" :font-size="sumSize" class="fill-pass">
            {{ s }}
          </text>
          <text
            :x="sumX + sumW * 1.5 + 4"
            :y="rowY(r) + box / 2"
            :font-size="sumSize"
            class="fill-white"
          >
            {{ s / 2 }}
          </text>
        </template>
      </template>
      <text
        :x="sumX"
        :y="gy + B * cell + 17"
        text-anchor="start"
        class="fill-pass text-12 font-bold"
      >
        all even ✓
      </text>
    </g>
  </svg>
</template>
