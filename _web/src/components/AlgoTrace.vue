<script setup lang="ts">
import { BEATS } from '@/algorithmData';
import { fmt, qOf } from '@/algorithmDraw';
import type { Trace } from '@/algorithmTraces';
import AlgoFinale from '@/components/AlgoFinale.vue';
import AlgoMatrix from '@/components/AlgoMatrix.vue';
import AlgoStation from '@/components/AlgoStation.vue';

/**
 * The walkthrough of one real number: every station holds the moment the current site's scroll
 * stops on, drawn from that number's own trace.
 */
const props = defineProps<{ trace: Trace }>();

const { trace } = props;
const { primes, dropped, relations, vectors, pivots, split } = trace;
const n = fmt(trace.n);
const sqrt = fmt(trace.sqrt);
const B = primes.length;
const M = relations.length;

/**
 * Station Fill: the relations in up to four batches, and the tests that led to the last hit.
 */
const perBatch = Math.ceil(M / Math.min(4, M));
const batches = Array.from({ length: Math.ceil(M / perBatch) }, (_, b) =>
  relations.slice(b * perBatch, (b + 1) * perBatch),
);
const hitRate = (M / trace.scanned) * 100;
const [lastX, lastExponents] = relations[M - 1];
const misses = Math.max(0, Number(BigInt(lastX) - BigInt(relations[M - 2][0])) - 1);
const rejected = Array.from({ length: Math.min(3, misses) }, (_, k, all = Math.min(3, misses)) =>
  String(BigInt(lastX) - BigInt(all - k)),
);

/**
 * Station p×q: the winning vector's product, prime by prime.
 */
const winner = vectors[split.vector];
const sums = primes.map((_, j) =>
  winner.reduce((sum, i) => sum + parseInt(relations[i][1][j], 36), 0),
);
const powers = (exponents: number[]) =>
  exponents.map((e, j) => ({ p: primes[j], e })).filter(({ e }) => e > 0);

const r = (cols: number[]) => cols.map((c) => 'r' + (c + 1)).join(' ⊕ ');

const prose = 'text-dim text-14 m-0 leading-[1.55]';
const pill = 'rounded-pill border px-9 py-3 font-mono text-14 font-bold';
</script>

<template>
  <AlgoStation
    :index="0"
    :beat="BEATS[0]"
    heading="The target"
    :cards="[
      { label: 'digits', value: trace.digits },
      { label: 'bits', value: trace.bits },
      { label: '⌈√N⌉ — where we start', value: sqrt, tone: 'hl' },
      { label: 'unknown', value: 'p × q = N' },
    ]"
  >
    <div class="flex h-full flex-col items-center justify-center gap-10 text-center">
      <div class="text-faint text-14 font-bold tracking-[0.16em] uppercase">
        The number to factor
      </div>
      <!-- Long numbers shrink to the stage width, so every digit stays visible. -->
      <div
        class="font-mono font-[750] tracking-[-0.03em]"
        :style="{ fontSize: `min(clamp(40px, 7vw, 92px), ${Math.floor(165 / n.length)}cqw)` }"
      >
        {{ n }}
      </div>
      <div class="text-dim text-16">
        {{ trace.digits }}-digit semiprime · N = p × q · p and q unknown
      </div>
      <div class="text-dim mt-14 font-mono text-[19px]">
        search begins at&nbsp;&nbsp;⌈√N⌉ = <b class="text-accent">{{ sqrt }}</b>
      </div>
    </div>
    <template #figure>
      <div class="font-mono text-[30px] leading-[1.1] font-extrabold tracking-[-0.02em] break-all">
        {{ n }}
      </div>
    </template>
    <template #panel>
      <p :class="prose">We never divide N. We hunt for squares that agree modulo N.</p>
    </template>
  </AlgoStation>

  <AlgoStation
    v-for="(stage, i) in ['base', 'matrix', 'fill', 'gf2', 'split'] as const"
    :key="stage"
    :index="i + 1"
    :beat="BEATS[i + 1]"
    :heading="
      {
        base: 'Factor base · f(N) = B',
        matrix: 'The empty matrix',
        fill: 'Sieve batches',
        gf2: 'Pivot vs free columns',
        split: 'The magic trick',
      }[stage]
    "
    :cards="
      {
        base: [
          { label: 'B primes', value: B, tone: 'hl' as const },
          { label: 'kept (N/p) = +1', value: B - dropped.length, tone: 'ok' as const },
        ],
        matrix: [
          { label: 'columns = primes B', value: B },
          { label: 'rows = relations M = B + 1', value: M, tone: 'hl' as const },
          { label: 'M > B ⇒ nullity ≥', value: 1, tone: 'ok' as const },
          { label: 'cells', value: B * M },
        ],
        fill: [
          { label: 'rows filled', value: `${M} / ${M}`, tone: 'hl' as const },
          { label: 'x scanned', value: fmt(trace.scanned) },
        ],
        gf2: [
          { label: 'rank (pivot columns)', value: pivots.length, tone: 'ok' as const },
          { label: 'nullity (free columns)', value: vectors.length, tone: 'warn' as const },
        ],
        split: undefined,
      }[stage]
    "
  >
    <AlgoMatrix :trace="trace" :stage="stage" />
    <div
      class="text-dim text-16 **:[i]:text-faint absolute inset-x-14 top-14 flex flex-wrap items-center justify-center gap-10 font-mono"
    >
      <span>N = {{ n }}</span
      ><i>·</i><span>⌈√N⌉ = {{ sqrt }}</span
      ><i>·</i><span class="text-accent font-bold">f(N) → B = {{ B }} primes</span>
    </div>

    <template #panel>
      <template v-if="stage === 'base'">
        <div :class="prose" class="font-mono">
          trunc(1.25 * (e^sqrt(ln N * ln ln N))^(sqrt(2)/4))
        </div>
        <div class="flex flex-wrap gap-5">
          <span
            v-for="p in primes"
            :key="p"
            :class="[
              pill,
              dropped.includes(p)
                ? 'border-line bg-elev-2 text-faint line-through'
                : 'border-accent/35 bg-accent-soft text-accent',
            ]"
            >{{ p
            }}<small v-if="p !== 2" class="text-dim ml-3 text-[10.5px] font-semibold">{{
              dropped.includes(p) ? '−1' : '+1'
            }}</small></span
          >
        </div>
        <p :class="prose">
          A prime p can divide x² − N only if N is a square mod p, i.e. (N/p) = +1. Others are
          struck out.
        </p>
      </template>

      <template v-else-if="stage === 'matrix'">
        <p :class="prose">
          Each row will hold one smooth value Q(x) = x² − N written as prime exponents. We begin at
          x = ⌈√N⌉ = <b class="font-mono">{{ sqrt }}</b> and march right.
        </p>
        <p :class="prose">
          This trace replays the core single-polynomial pipeline; Spec v3 sieves SIQS polynomials
          Q_poly(x) = A·x² + 2·B·x + C over x ∈ [−M, M] and adds a −1 sign column.
        </p>
      </template>

      <template v-else-if="stage === 'fill'">
        <div class="flex flex-col gap-5">
          <div
            v-for="(batch, b) in batches"
            :key="b"
            class="text-dim text-13 grid grid-cols-[auto_1fr_auto] items-baseline gap-8 rounded-[10px] border px-10 py-6"
            :class="
              b === batches.length - 1
                ? 'border-accent bg-accent-soft'
                : 'border-line-soft opacity-60'
            "
          >
            <b>Batch {{ b + 1 }}</b
            ><span class="font-mono">x {{ fmt(batch[0][0]) }} … {{ fmt(batch.at(-1)![0]) }}</span
            ><span class="text-pass font-mono font-bold"
              >{{ batch.length }} / {{ batch.length }}</span
            >
          </div>
        </div>
        <div
          class="border-line bg-panel flex flex-col gap-4 rounded-[12px] border px-10 pt-9 pb-10 font-mono text-[12.5px] whitespace-nowrap"
        >
          <div class="text-12 flex items-baseline justify-between font-sans">
            <b>Batch {{ batches.length }} · testing x</b
            ><span class="text-faint font-mono text-[10.5px]">✗ reject · ✓ smooth</span>
          </div>
          <div v-if="misses > 3" class="text-faint px-8">
            ⋯ {{ fmt(misses - 3) }} earlier x rejected
          </div>
          <div v-for="x in rejected" :key="x" class="text-faint flex gap-8 px-8 py-3">
            <span>x {{ fmt(x) }}</span
            ><span class="flex-1 truncate text-right opacity-75"
              >Q {{ fmt(BigInt(x) ** 2n - BigInt(trace.n)) }}</span
            ><span class="text-fail">✗</span>
          </div>
          <div
            class="border-accent bg-accent-soft flex flex-wrap gap-x-8 rounded-[8px] border px-8 py-5 font-semibold"
          >
            <span>x {{ fmt(lastX) }}</span
            ><span class="flex-1 truncate text-right">Q {{ fmt(qOf(lastX, trace.n)) }}</span
            ><span class="text-accent text-14">✓</span>
            <div class="text-accent text-14 w-full font-extrabold whitespace-normal">
              <template
                v-for="({ p, e }, k) in powers([...lastExponents].map((d) => parseInt(d, 36)))"
                :key="p"
                >{{ k ? ' · ' : '' }}{{ p }}<sup v-if="e > 1">{{ e }}</sup></template
              >
            </div>
          </div>
        </div>
        <p :class="prose">
          Smooth hit rate {{ hitRate.toFixed(hitRate < 1 ? 3 : 1) }} % — most x are rejected.
        </p>
        <p :class="prose">
          Spec v3 keeps more hits: a uint8 byte sieve with p ≤ 29 skipped in the inner loop, plus
          1LP partials that pair into full relations.
        </p>
      </template>

      <template v-else-if="stage === 'gf2'">
        <div class="flex flex-wrap gap-5">
          <span v-for="c in pivots" :key="c" :class="[pill, 'border-pass bg-pass-bg text-pass']"
            >r{{ c + 1 }}</span
          ><template v-for="(_, c) in relations" :key="c"
            ><span v-if="!pivots.includes(c)" :class="[pill, 'border-xfail bg-xfail-bg text-xfail']"
              >r{{ c + 1 }}</span
            ></template
          >
        </div>
        <div
          v-for="(v, k) in vectors"
          :key="k"
          class="bg-pass-bg text-14 rounded-[9px] border px-10 py-5 font-mono"
          :class="k === vectors.length - 1 ? 'border-pass text-fg' : 'text-dim border-transparent'"
        >
          <strong class="text-pass mr-6">v{{ k + 1 }}</strong> = {{ r(v) }}
        </div>
        <p :class="prose">
          Each free column peels off one <b>null vector</b>: a set of relations whose parities XOR
          to zero — their product is a perfect square.
        </p>
      </template>

      <template v-else>
        <div class="flex flex-wrap items-center gap-6 font-mono">
          <span
            v-for="(_, k) in vectors.slice(0, 12)"
            :key="k"
            class="rounded-pill text-13 border px-11 py-4"
            :class="[
              k === split.vector
                ? 'border-pass bg-pass-bg text-pass'
                : 'border-line bg-panel text-dim',
              k < split.vector ? 'opacity-55' : '',
              k > split.vector ? 'line-through opacity-35' : '',
            ]"
            :title="k > split.vector ? 'stopped — answer already found' : undefined"
            >v{{ k + 1 }}</span
          >
          <span v-if="vectors.length > 12" class="text-faint text-[11.5px]"
            >{{ vectors.length - 12 }} ›</span
          >
        </div>
        <div
          class="border-pass bg-pass-bg text-14 **:[small]:text-faint **:[em]:text-pass flex flex-col gap-7 rounded-[12px] border px-13 py-11 leading-[1.4] wrap-break-word *:font-mono **:[em]:font-bold **:[em]:not-italic **:[small]:block **:[small]:text-[11.5px]"
        >
          <div><small>columns</small> {{ r(winner) }}</div>
          <div>
            <small>row sums Σ (one per prime)</small> {{ sums.join(' ') }} <em>all even ✓</em>
          </div>
          <div>
            <small>X = ∏ x<sub>i</sub> mod N</small>
            {{
              winner
                .slice(0, 5)
                .map((i) => fmt(relations[i][0]))
                .join(' × ')
            }}{{ winner.length > 5 ? ' …' : '' }} = <b>{{ fmt(split.x) }}</b>
          </div>
          <div>
            <small>Y = ∏ p<sup>Σ/2</sup> mod N</small>
            <template v-for="({ p, e }, k) in powers(sums.map((s) => s / 2))" :key="p"
              >{{ k ? ' · ' : '' }}{{ p }}<sup v-if="e > 1">{{ e }}</sup></template
            >
            = <b>{{ fmt(split.y) }}</b>
          </div>
          <div><small>X² ≡ Y² (mod N)</small> {{ fmt(split.residue) }} <em>✓</em></div>
          <div>
            <small>gcd(X−Y, N)</small> <b>{{ fmt(split.p) }}</b> <small>gcd(X+Y, N)</small>
            <b>{{ fmt(split.q) }}</b>
          </div>
          <strong class="text-pass font-sans font-extrabold tracking-[0.04em]"
            >NON-TRIVIAL SPLIT — stop</strong
          >
        </div>
      </template>
    </template>
  </AlgoStation>

  <AlgoFinale :p="fmt(split.p)" :q="fmt(split.q)" :n="n" note="p × q = N" />
</template>
