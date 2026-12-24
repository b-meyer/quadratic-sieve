<script setup lang="ts">
import { N_BEATS, SCHEMATIC, STATIONS } from '@/algorithmData';
import { boxes } from '@/algorithmDraw';
import AlgoFinale from '@/components/AlgoFinale.vue';
import AlgoStation, { type Card } from '@/components/AlgoStation.vue';

/**
 * The general-N walkthrough: the same six stations with a schematic matrix (p₁…p_B, r₁…r_M) and the
 * algorithms and optimizations in place of real numbers.
 */
const { candidates, exponents, partials, reduced, pivots, bars, hit, words } = SCHEMATIC;

// Schematic matrix on a 650 × 640 drawing.
const [GX, GY, GW, GH] = [118, 236, 408, 352];
const NK = exponents[0].length;
const NR = exponents.length;
const cw = GW / NK;
const ch = GH / NR;

/**
 * One path over every matrix cell whose digit passes the test.
 */
const cells = (rows: string[], test: (digit: string) => boolean) =>
  boxes(
    rows.flatMap((row, i) =>
      [...row].flatMap((digit, j) => (test(digit) ? [[GX + j * cw + 1, GY + i * ch + 1]] : [])),
    ),
    cw - 2,
    ch - 2,
    3,
  );
const grid = cells(exponents, () => true);
/**
 * What the matrix holds at each station, as [path, opacity].
 */
const shades: Record<number, [string, number][]> = {
  2: [],
  3: ['1', '2', '3'].map((e) => [cells(exponents, (digit) => digit === e), 0.2 + 0.2 * +e]),
  4: [[cells(reduced, (digit) => digit === '1'), 0.95]],
};
shades[5] = shades[4];

const rowLabels: [number, string][] = [
  [0, 'r₁'],
  [1, 'r₂'],
  [2, 'r₃'],
  [NR / 2 - 0.5, '⋮'],
  [NR - 1, 'r_M'],
];
const colLabels: [number, string][] = [
  [0, 'p₁'],
  [1, 'p₂'],
  [2, 'p₃'],
  [NK / 2 - 0.5, '…'],
  [NK - 1, 'p_B'],
];

const GUARDS = [
  { t: 'Miller–Rabin', s: 'is N prime? then stop — nothing to factor', short: 'prime? → stop' },
  {
    t: 'Trial division',
    s: 'tiny primes, then a perfect-square test s² = N',
    short: 'p < 100 · s² = N ?',
  },
  {
    t: 'SIQS window',
    s: 'centered polynomials sieved over x ∈ [−M, M], where |Q(x)| stays small',
    short: 'x ∈ [−M, M]',
  },
  { t: 'Pick the method', s: 'QS when N is balanced, p ≈ q', short: 'balanced p ≈ q' },
];
/**
 * Position of a digit count on the "which algorithm" scale (0–130 digits).
 */
const scaleX = (digits: number) => 70 + (digits / 130) * 510;
const V = ['v₁', 'v₂', 'v₃', 'v₄', 'v₅'];
/**
 * The recipe that splits N on this tab; the ones before it are trivial.
 */
const WIN = 3;

/**
 * Two bit-packed rows and their XOR.
 */
const wordRows = {
  a: words[0],
  b: words[1],
  'a⊕b': words[0].map((word, w) =>
    [...word].map((bit, k) => (bit === words[1][w][k] ? '0' : '1')).join(''),
  ),
};

const label = 'text-[12.5px] font-[750]';
const note = 'fill-dim text-[11.5px]';
const alg =
  'border-line bg-panel text-dim flex flex-col gap-5 rounded-[12px] border px-12 py-9 text-[12.5px] leading-[1.5] *:[b]:text-13';
const HEADINGS = [
  'Guards & method',
  'Factor base',
  'Interval & polynomials',
  'Sieve scanner',
  'GF(2) elimination',
  'Dependency checks',
];
const CARDS: (Card[] | undefined)[] = [
  undefined,
  [
    { label: 'smoothness bound', value: 'B ≈ L(N)', power: '1/√2', tone: 'hl' },
    { label: 'kept: (N/p) = +1', value: '|FB| ≈ π(B)/2', tone: 'ok' },
  ],
  [
    { label: 'sieve window', value: 'x ∈ [−M, M]' },
    { label: 'L1 blocks', value: '2M / 32 KiB' },
  ],
  [
    { label: 'rows filled', value: `${NR} / ${NR}`, tone: 'hl' },
    { label: 'relation kind', value: 'smooth' },
  ],
  [
    { label: 'pivot columns', value: 'rank', tone: 'ok' },
    { label: 'free columns', value: '≥ k', tone: 'warn' },
  ],
  undefined,
];
</script>

<template>
  <AlgoStation
    v-for="(beat, i) in N_BEATS"
    :key="STATIONS[i].id"
    :index="i"
    :beat="beat"
    :heading="HEADINGS[i]"
    :cards="CARDS[i]"
  >
    <svg
      class="fill-fg absolute inset-0 size-full"
      viewBox="0 0 650 640"
      role="img"
      :aria-label="`${beat.title}: schematic for a general N`"
    >
      <g text-anchor="middle">
        <text x="325" y="30" class="font-mono text-[15px] font-[750]">
          N = p × q · balanced, p ≈ q ≈ √N
        </text>
        <text x="325" y="52" class="fill-dim text-[12.5px]">
          Spec v3 · SIQS + 1LP · B ≈ L(N)^(1/√2) · |FB| ≈ π(B)/2 + 1 (sign row) · x ∈ [−M, M]
        </text>
      </g>

      <!-- N: the target, the guards, the method choice -->
      <g v-if="i === 0" text-anchor="middle">
        <rect x="70" y="84" width="510" height="104" rx="16" class="fill-panel stroke-line" />
        <text x="325" y="108" class="fill-faint text-[11px] font-extrabold tracking-[0.14em]">
          THE TARGET
        </text>
        <text x="325" y="152" class="font-mono text-[38px] font-extrabold tracking-[-0.02em]">
          N = p × q
        </text>
        <text x="325" y="176" class="fill-dim text-[12.5px]">
          a balanced semiprime — only ever sieved, never divided
        </text>
        <rect
          v-for="w in 4"
          :key="w"
          :x="92.5 + w * 77.5"
          y="202"
          width="73.5"
          height="14"
          rx="3"
          class="fill-accent"
        />
        <text x="325" y="238" class="fill-dim font-mono text-[12.5px]">
          ⌈log₂ N⌉ bits = ⌈log₂ N / 64⌉ × 64-bit words
        </text>
        <g v-for="(g, k) in GUARDS" :key="g.t" :transform="`translate(${70 + k * 131} 262)`">
          <rect width="118" height="52" rx="12" class="fill-accent-soft stroke-accent" />
          <text x="59" y="22" class="font-mono" :class="label">{{ g.t }}</text>
          <text x="59" y="40" :class="note">{{ g.short }}</text>
          <text v-if="k < 3" x="125" y="31" class="fill-faint text-20">›</text>
        </g>
        <text
          x="70"
          y="372"
          text-anchor="start"
          class="fill-faint text-[11px] font-extrabold tracking-[0.14em]"
        >
          WHICH ALGORITHM?
        </text>
        <g class="fill-elev-2 stroke-line">
          <rect :x="scaleX(0)" y="384" :width="scaleX(20) - 72" height="30" rx="8" />
          <rect
            :x="scaleX(20)"
            y="384"
            :width="scaleX(110) - scaleX(20) - 2"
            height="30"
            rx="8"
            class="fill-accent-soft stroke-accent stroke-2"
          />
          <rect :x="scaleX(110)" y="384" :width="scaleX(130) - scaleX(110)" height="30" rx="8" />
        </g>
        <text :x="scaleX(10)" y="404" :class="note">ρ · trial</text>
        <text :x="scaleX(65)" y="404" :class="label">Quadratic Sieve · balanced p ≈ q</text>
        <text :x="scaleX(120)" y="404" :class="note">NFS</text>
        <rect
          x="70"
          y="424"
          :width="scaleX(40) - 70"
          height="12"
          rx="6"
          class="stroke-faint fill-none"
          stroke-dasharray="4 4"
        />
        <text :x="scaleX(40) + 8" y="434" text-anchor="start" :class="note">
          ECM — only wins when one factor is small
        </text>
        <path d="M325 372V446" class="stroke-accent stroke-2" stroke-dasharray="4 3" />
        <circle cx="325" cy="372" r="5" class="fill-accent" />
        <text x="325" y="468" class="font-mono" :class="label">N = p × q, p ≈ q → QS</text>
      </g>

      <!-- B: candidate primes, the Legendre filter, the sieve roots -->
      <g v-else-if="i === 1">
        <g :class="note">
          <text :x="GX" y="161">candidates 2, 3, 5, 7, … p_max</text>
          <rect
            :x="GX + GW - 190"
            y="152"
            width="9"
            height="9"
            rx="2"
            class="fill-accent-soft stroke-accent"
          />
          <text :x="GX + GW - 176" y="161">(N/p) = +1 keep</text>
          <rect
            :x="GX + GW - 86"
            y="152"
            width="9"
            height="9"
            rx="2"
            class="fill-elev-2 stroke-line"
          />
          <text :x="GX + GW - 72" y="161">−1 drop</text>
        </g>
        <g
          v-for="(kept, k) in candidates"
          :key="k"
          :transform="`translate(${GX + (k * GW) / candidates.length} 186)`"
          :class="{ 'opacity-35': kept === '0' }"
        >
          <rect
            :width="GW / candidates.length - 2"
            height="34"
            rx="4"
            :class="kept === '1' ? 'fill-accent-soft stroke-accent' : 'fill-elev-2 stroke-line'"
          />
          <text
            x="6.3"
            y="21"
            text-anchor="middle"
            class="text-[11.5px]"
            :class="kept === '1' ? 'fill-accent font-extrabold' : 'fill-dim'"
          >
            {{ kept === '1' ? '+' : '−' }}
          </text>
        </g>
        <rect :x="GX" y="292" :width="GW" height="152" rx="14" class="fill-panel stroke-line" />
        <text :x="GX + 16" y="318" :class="label">
          for every kept prime p — Tonelli–Shanks, once:
        </text>
        <text :x="GX + 16" y="340" class="font-mono" :class="note">
          x² ≡ N (mod p) → x ≡ ±r (mod p)
        </text>
        <rect
          v-for="s in 20"
          :key="s"
          :x="GX - 16 + s * 20"
          y="356"
          width="16"
          height="16"
          rx="3"
          :class="
            s % 5 === 2 ? 'fill-accent' : s % 5 === 4 ? 'fill-c3' : 'fill-elev-2 stroke-line-soft'
          "
        />
        <g class="text-[11.5px]">
          <text :x="GX + 16" y="396" class="fill-accent">r₁, r₁ + p, r₁ + 2p, …</text>
          <text :x="GX + 16" y="414" class="fill-c3">r₂ = p − r₁, r₂ + p, …</text>
          <text :x="GX + GW - 16" y="414" text-anchor="end" class="fill-dim">
            the sieve only visits these
          </text>
        </g>
      </g>

      <!-- B×M onwards: the symbolic matrix -->
      <g v-else :class="{ 'opacity-18': i === 5 }">
        <g class="fill-dim text-[12.5px] font-[650]">
          <text
            v-for="[c, text] in colLabels"
            :key="text"
            :x="GX + (c + 0.5) * cw"
            y="164"
            text-anchor="middle"
          >
            {{ text }}
          </text>
          <text
            v-for="[row, text] in rowLabels"
            :key="text"
            :x="GX - 12"
            :y="GY + (row + 0.5) * ch + 4"
            text-anchor="end"
          >
            {{ text }}
          </text>
        </g>
        <rect
          v-for="(_, k) in NK"
          :key="k"
          :x="GX + k * cw"
          y="186"
          :width="cw - 2"
          height="34"
          rx="4"
          :class="
            i < 4
              ? 'fill-accent-soft stroke-accent'
              : pivots.includes(k)
                ? 'fill-pass-bg stroke-pass stroke-2'
                : 'fill-xfail-bg stroke-xfail stroke-2'
          "
        />
        <rect
          :x="GX - 4"
          :y="GY - 4"
          :width="GW + 8"
          :height="GH + 8"
          rx="8"
          class="stroke-accent fill-none stroke-2"
        />
        <path :d="grid" class="fill-elev-2 stroke-line-soft" />
        <path v-for="[d, o] in shades[i]" :key="o" :d="d" :opacity="o" class="fill-accent" />
        <template v-if="i > 2">
          <circle
            v-for="row in partials"
            :key="row"
            :cx="GX - 4"
            :cy="GY + (row + 0.5) * ch"
            r="3.5"
            class="fill-xfail"
          />
        </template>
        <g v-if="i === 2" text-anchor="middle" :class="note">
          <path
            :d="`M${GX + GW + 12} ${GY}h8v${GH}h-8`"
            class="stroke-faint fill-none"
            stroke-width="1.5"
          />
          <text :transform="`translate(${GX + GW + 40} ${GY + GH / 2}) rotate(90)`">
            M = |FB| + k rows
          </text>
          <text :x="GX + GW / 2" :y="GY + GH + 26">|FB| columns — one per kept prime</text>
          <text :x="GX + GW / 2" :y="GY + GH + 46" class="font-mono">
            |FB| × M cells · 1 bit each
          </text>
        </g>
        <g v-if="i > 3" text-anchor="middle">
          <g v-for="(v, k) in V" :key="v" :transform="`translate(${GX + 36 + k * 84} 602)`">
            <rect
              x="-28"
              width="56"
              height="26"
              rx="13"
              class="fill-pass-bg stroke-pass"
              stroke-width="1.5"
            />
            <text y="18" class="fill-pass" :class="label">{{ v }}</text>
          </g>
        </g>
      </g>

      <!-- p×q: the recipe that splits N -->
      <g v-if="i === 5">
        <rect
          x="60"
          y="120"
          width="530"
          height="380"
          rx="18"
          class="fill-elev stroke-line"
          stroke-width="1.5"
        />
        <text x="84" y="158" class="fill-accent" :class="label">
          recipe {{ V[WIN] }} of k — null-space vector → rows XOR to zero
        </text>
        <g class="font-mono text-[17px]">
          <text x="84" y="206">X = ∏ xᵢ (mod N)</text>
          <text x="84" y="240">Y = ∏ pⱼ^(eⱼ / 2) (mod N)</text>
          <text x="84" y="274">X² ≡ Y² (mod N)</text>
        </g>
        <text x="84" y="300" :class="note">
          products reduced mod N at every step — never larger than N
        </text>
        <rect
          x="84"
          y="322"
          width="482"
          height="54"
          rx="14"
          class="fill-pass-bg stroke-pass stroke-2"
        />
        <text
          x="325"
          y="354"
          text-anchor="middle"
          class="fill-pass font-mono text-[15px] font-[750]"
        >
          gcd(X − Y, N) = p → non-trivial
        </text>
        <g
          v-for="(v, k) in V"
          :key="v"
          text-anchor="middle"
          :transform="`translate(${84 + k * 98} 408)`"
        >
          <rect
            width="88"
            height="34"
            rx="17"
            :class="
              k === WIN
                ? 'fill-pass stroke-pass'
                : k < WIN
                  ? 'fill-xfail-bg stroke-xfail opacity-60'
                  : 'fill-elev-2 stroke-line'
            "
          />
          <text x="44" y="22" :class="[label, k === WIN ? 'fill-white' : '']">{{ v }}</text>
        </g>
        <text x="84" y="470" :class="note">
          amber = trivial split (gcd is 1 or N) · green = first non-trivial gcd(X − Y, N)
        </text>
      </g>
    </svg>

    <template #figure>
      <svg
        v-if="i === 2"
        class="border-line bg-panel fill-dim w-full rounded-[12px] border text-[11.5px]"
        viewBox="0 0 300 112"
      >
        <path d="M10 8V92H292" class="stroke-line fill-none" stroke-width="1.5" />
        <path
          d="M10 90L290 12"
          class="stroke-faint fill-none"
          stroke-width="2"
          stroke-dasharray="5 4"
        />
        <path
          d="M10 86L48 50L50 88L88 56L90 88L128 50L130 88L168 56L170 88L208 50L210 88L248 56L250 88L288 50L290 88"
          class="stroke-accent fill-none"
          stroke-width="2.4"
        />
        <text x="16" y="20">x² − N: grows with x</text>
        <text x="14" y="107" class="fill-accent">
          (ax + b)² − N: switch per block → stays small
        </text>
      </svg>

      <template v-else-if="i === 4">
        <div :class="alg">
          <b>Bit-packed rows</b>
          <div
            v-for="(row, name) in wordRows"
            :key="name"
            class="flex items-center gap-6 font-mono text-[11px]"
          >
            <span class="text-faint w-30">{{ name }}</span>
            <span
              v-for="(word, w) in row"
              :key="w"
              class="border-line flex gap-1 rounded-[5px] border p-2"
            >
              <span
                v-for="(bit, k) in word"
                :key="k"
                class="h-11 w-7 rounded-[1px]"
                :class="bit === '0' ? 'bg-elev-2' : name === 'a⊕b' ? 'bg-c3' : 'bg-accent'"
              ></span>
            </span>
          </div>
          <span
            >Bit-packed uint64 rows (Spec v2, built): dense, online Gaussian elimination — one XOR
            clears 64 columns at once.</span
          >
        </div>
        <div :class="alg">
          <b>Dense vs sparse</b>
          <div class="flex items-center gap-6 text-[11.5px]">
            <span class="w-84 flex-none">Gauss B³/64</span
            ><span class="bg-faint h-11 w-260 rounded-[5px]"></span
            ><span class="font-mono">O(B³)</span>
          </div>
          <div class="flex items-center gap-6 text-[11.5px]">
            <span class="w-84 flex-none">Lanczos w·B²</span
            ><span class="bg-pass h-11 w-70 rounded-[5px]"></span
            ><span class="font-mono">O(B²)</span>
          </div>
          <span
            >Phase 5, not built yet: Structured Gauss dropping singleton columns &amp; cliques, then
            sparse Block Lanczos / Wiedemann.</span
          >
        </div>
      </template>
    </template>

    <template #panel>
      <template v-if="i === 0">
        <ul class="m-0 flex list-none flex-col gap-6 p-0">
          <li v-for="g in GUARDS" :key="g.t" class="flex items-start gap-9">
            <span
              class="bg-pass text-12 grid size-20 flex-none place-items-center rounded-full text-white"
              >✓</span
            >
            <div class="text-dim text-12 leading-[1.4]">
              <b class="text-13 block">{{ g.t }}</b
              >{{ g.s }}
            </div>
          </li>
        </ul>
        <div :class="alg" class="**:[strong]:text-fg **:[strong]:inline-block **:[strong]:w-74">
          <b>Method by size</b>
          <div class="px-6"><strong>Trial · ρ</strong>small N · O(N<sup>1/4</sup>)</div>
          <div class="px-6"><strong>ECM</strong>one small factor · L<sub>p</sub>(1/2)</div>
          <div class="bg-accent-soft outline-accent rounded-[7px] px-6 outline-1">
            <strong>QS</strong>balanced p ≈ q · L<sub>N</sub>(1/2, 1)
          </div>
          <div class="px-6"><strong>NFS</strong>very large N · L<sub>N</sub>(1/3)</div>
        </div>
      </template>

      <template v-else-if="i === 1">
        <div class="text-dim font-mono text-[12.5px] leading-[1.5]">L(N) = e^√(ln N · ln ln N)</div>
        <div :class="alg">
          <b>Legendre / Euler</b>
          <span
            >(N/p) ≡ N^((p−1)/2) mod p. +1 keep, −1 drop — half the primes can never divide x² −
            N.</span
          >
        </div>
        <div :class="alg">
          <b>Tonelli–Shanks</b>
          <span
            >solves r² ≡ N (mod p) once per prime: roots r₁, r₂ = p − r₁ in O(log² p). Sieving then
            strides, never divides.</span
          >
        </div>
      </template>

      <div v-else-if="i === 2" :class="alg">
        <b>SIQS · Spec v3</b>
        <span
          >many centered polynomials Q_poly(x) = A·x² + 2·B·x + C over x ∈ [−M, M], A a
          deterministic product of factor-base primes: |Q_poly| stays near M·√(N/2). Contini
          Gray-code B steps give 2^(s−1) polynomials per A, updating roots in O(1) per prime. A −1
          sign row tracks negative Q_poly.</span
        >
      </div>

      <template v-else-if="i === 3">
        <div :class="alg">
          <div class="text-12 flex items-baseline justify-between">
            <b>Block · log p added</b><span>threshold ≈ log Q(x)</span>
          </div>
          <svg class="w-full" viewBox="0 0 300 84" aria-hidden="true">
            <path d="M2 26H298" class="stroke-xfail" stroke-width="1.2" stroke-dasharray="4 3" />
            <rect
              v-for="(h, k) in bars"
              :key="k"
              :x="3 + k * 11.3"
              :y="80 - h"
              width="9.2"
              :height="h"
              rx="1.5"
              :class="k === hit ? 'fill-accent' : 'fill-faint opacity-30'"
            />
          </svg>
          <div class="flex justify-between font-mono">
            <span>hit → r{{ NR }}</span
            ><strong class="text-accent font-extrabold">smooth</strong>
          </div>
        </div>
        <div :class="alg">
          <b>Byte log-sieve · Spec v3</b>
          <span
            >uint8 accumulator (4× denser in cache), LOG_SCALE = 2 (→ 1 at log₂(q_ref) ≥ 115);
            primes p ≤ 29 skipped in the inner loop when B ≥ 500, still trial-divided on hits. Only
            positions at or above the threshold are verified exactly.</span
          >
        </div>
        <div :class="alg">
          <b>Large-prime variations</b>
          <span
            ><i class="bg-xfail mr-3 inline-block size-9 rounded-[3px]"></i> 1LP (Spec v3, built):
            two partials sharing a large prime c ≤ min(B², 30·B) merge into one row ·
            <i class="bg-c3 mr-3 inline-block size-9 rounded-[3px]"></i> 2LP cycles (Phase 5, not
            built yet).</span
          >
        </div>
      </template>

      <template v-else-if="i === 5">
        <div class="flex flex-col gap-6">
          <div
            v-for="(v, k) in V"
            :key="v"
            class="flex items-baseline justify-between rounded-[10px] border px-12 py-6 text-[12.5px]"
            :class="
              k === WIN
                ? 'border-pass bg-pass-bg text-pass'
                : k < WIN
                  ? 'border-xfail bg-xfail-bg text-dim opacity-80'
                  : 'border-line bg-panel text-dim opacity-55'
            "
          >
            <strong class="font-mono text-[15px]" :class="{ 'text-fg': k !== WIN }">{{ v }}</strong
            ><span>{{
              k === WIN ? 'non-trivial ✓' : k < WIN ? 'X ≡ ±Y · trivial' : 'queued'
            }}</span>
          </div>
        </div>
        <div :class="alg">
          <b>Modular products</b>
          <span
            >X = ∏ (A·x + B) and Y = (∏ cofactors) · ∏ p^(Σe/2) are accumulated mod N with each
            language's big-integer arithmetic, so values never exceed N.</span
          >
        </div>
        <div :class="alg">
          <b>gcd(X − Y, N)</b>
          <span
            >Euclid / Lehmer in O(log N) steps — microseconds. Odds all k recipes are trivial ≈
            2<sup>−k</sup>.</span
          >
        </div>
      </template>
    </template>
  </AlgoStation>
  <AlgoFinale p="p" q="q" n="N" note="gcd(X − Y, N) = p · q = N / p" />
</template>
