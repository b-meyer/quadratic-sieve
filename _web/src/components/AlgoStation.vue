<script setup lang="ts">
import { CTAGS, TRACE, type Station } from '@/algorithmData';

const props = defineProps<{
  /**
   * Station whose explanation, stage drawing and info panel are rendered.
   */
  station: Station & { done: number };
}>();

const callouts = props.station.callouts ?? [];

/**
 * Callout label for a callout kind.
 */
function ctag(k: string) {
  return CTAGS[k] ?? 'optimization';
}

const tile =
  'flex flex-col items-center justify-center rounded-[9px] border leading-[1.1] *:font-mono';
const tileKept = 'border-accent/45 bg-accent-soft **:[b]:text-accent';
const tileCut = 'border-line bg-elev-2 **:[b]:text-faint';
const cell =
  'flex size-85 items-center justify-center rounded-[5px] border font-mono text-30 leading-none';
const cellEmpty = 'border-line-soft bg-elev-2';
const cellHas = 'border-accent/40 bg-accent-soft text-accent font-extrabold';
const card = 'border-line bg-panel flex min-w-0 flex-col gap-3 rounded-[12px] border px-12 py-9';
const cardHl = 'border-accent bg-accent-soft';
</script>

<template>
  <!-- Left explanation: brief caption normally, full body, callouts and scale note in Detailed. -->
  <section
    class="flex min-h-[calc(100vh-var(--nav-h)-92px)] items-center px-4 max-[820px]:min-h-0 max-[820px]:py-[4vh]"
  >
    <div class="border-l-accent **:[b]:text-fg w-full border-l-[3px] pl-16">
      <div class="text-accent text-[11px] font-bold tracking-[0.1em] uppercase">
        {{ station.eyebrow }}
      </div>
      <h2
        class="mt-6 mb-12 text-[clamp(20px,2vw,28px)] leading-[1.15] font-bold tracking-[-0.02em]"
      >
        {{ station.title }}
      </h2>
      <!-- eslint-disable vue/no-v-html -->
      <p class="text-dim text-16 detail:hidden m-0 leading-[1.55]" v-html="station.brief"></p>
      <p
        class="text-dim detail:block m-0 hidden text-[14.5px] leading-[1.7]"
        v-html="station.body"
      ></p>
      <div class="detail:block hidden">
        <div
          v-for="(c, ci) in callouts"
          :key="ci"
          class="border-line-soft text-dim text-13 mt-16 flex flex-col gap-4 rounded-[12px] border px-14 py-11 leading-[1.55]"
          :class="{
            'border-l-pass border-l-[3px]': c.k === 'why',
            'border-l-c3 border-l-[3px]': c.k === 'v2',
            'border-l-accent border-l-[3px]': c.k === 'v3',
            'border-l-faint border-l-[3px] border-dashed': c.k === 'next',
          }"
        >
          <span
            class="text-faint text-[10px] font-bold tracking-[0.09em] uppercase"
            :class="{ 'text-accent': c.k === 'v3', 'text-xfail': c.k === 'next' }"
            >{{ ctag(c.k) }}</span
          >
          <span v-html="c.t"></span>
        </div>
        <div v-if="station.scale" class="text-faint mt-14 text-[12.5px]">
          <span class="text-c3 mr-5">↗</span> {{ station.scale }}
        </div>
      </div>
      <!-- eslint-enable vue/no-v-html -->
    </div>
  </section>

  <!-- Stage: static snapshot of the station for trace 119, with its info panel on the right. -->
  <div
    class="border-line-soft bg-elev sticky top-[calc(var(--nav-h)+92px)] h-[calc(100vh-var(--nav-h)-104px)] overflow-hidden rounded-[18px] border shadow-[0_1px_3px_rgba(0,0,0,0.04)] max-[820px]:hidden"
  >
    <div class="relative flex h-full">
      <div class="relative min-w-0 flex-1">
        <!-- Station N: the number to factor -->
        <div
          v-if="station.stage === 'n'"
          class="flex h-full flex-col items-center justify-center text-center"
        >
          <div class="text-faint text-14 font-bold tracking-[0.16em] uppercase">
            The number to factor
          </div>
          <div class="font-mono text-[clamp(40px,7vw,92px)] font-[750] tracking-[-0.03em]">
            {{ TRACE.n }}
          </div>
          <div class="text-dim text-16">
            {{ TRACE.digits }}-digit semiprime · N = p × q · p and q unknown
          </div>
          <div class="text-dim mt-14 font-mono text-[19px]">
            search begins at&nbsp;&nbsp;⌈√N⌉ = <b class="text-accent font-bold">{{ TRACE.sqrt }}</b>
          </div>
        </div>

        <template v-else>
          <div
            class="text-dim text-16 absolute inset-x-0 top-15 flex flex-wrap items-center justify-center gap-10 font-mono font-bold"
          >
            <span>N = {{ TRACE.n }}</span
            ><span class="text-faint">·</span><span>⌈√N⌉ = {{ TRACE.sqrt }}</span
            ><span class="text-faint">·</span
            ><span class="text-accent">f(N) → B = {{ TRACE.fb.length }} primes</span>
          </div>

          <!-- Station B: the factor base and the Legendre filter -->
          <div v-if="station.stage === 'b'" class="flex h-full flex-col items-center pt-48">
            <svg class="text-accent h-46 w-200" viewBox="0 0 200 46" aria-hidden="true">
              <line
                x1="60"
                x2="60"
                y1="0"
                y2="45"
                stroke="currentColor"
                stroke-width="2"
                stroke-dasharray="5 4"
              />
              <path d="M54 37 L60 45 L66 37" fill="none" stroke="currentColor" stroke-width="2" />
              <text x="72" y="27" class="fill-accent text-14">f(N) = B</text>
            </svg>
            <div class="flex gap-3">
              <div
                v-for="f in TRACE.fb"
                :key="f.p"
                :class="[tile, f.cut ? tileCut : tileKept, 'h-48 w-85']"
                :title="
                  f.cut
                    ? 'prime ' + f.p + ' · (N/' + f.p + ') = -1 — not a QR, dropped by the filter'
                    : 'prime ' + f.p + ' · (N/' + f.p + ') = 1'
                "
              >
                <b class="text-20 font-extrabold">{{ f.p }}</b
                ><small class="text-dim text-[11px]">{{ f.sym }}</small>
              </div>
            </div>
          </div>

          <!-- Stations B×M and Fill: relations × primes -->
          <div
            v-else-if="station.stage === 'bxm' || station.stage === 'fill'"
            class="flex h-full items-start justify-center pt-97"
          >
            <div class="relative">
              <div
                class="border-accent pointer-events-none absolute top-46 left-[58.5px] -z-1 h-356 w-268 rounded-[10px] border-2 bg-[rgb(42_85_153/0.036)]"
              ></div>
              <div class="grid grid-cols-[62px_repeat(3,88px)_auto] gap-y-3">
                <div></div>
                <div
                  v-for="f in TRACE.fb"
                  :key="f.p"
                  :class="[tile, f.cut ? tileCut : tileKept, 'mx-auto h-48 w-85']"
                >
                  <b class="text-20 font-extrabold">{{ f.p }}</b
                  ><small class="text-dim text-[11px]">{{ f.sym }}</small>
                </div>
                <div></div>
                <template v-for="(rel, ri) in TRACE.relations" :key="ri">
                  <div
                    class="text-dim text-12 flex h-85 items-center justify-end pr-5 font-mono font-medium"
                    :class="{
                      'text-accent font-bold': station.stage === 'fill' && ri === 3,
                      'opacity-55': station.stage === 'bxm' && ri > 0,
                    }"
                  >
                    <template v-if="station.stage === 'fill'">{{ rel.x }}</template>
                    <template v-else-if="ri === 0">x ≥ ⌈√N⌉</template>
                    <template v-else>x = ?</template>
                  </div>
                  <div v-for="(_, fi) in TRACE.fb" :key="fi" class="relative mx-auto">
                    <div
                      :class="[
                        cell,
                        station.stage === 'fill' && rel.exps[fi] > 0 ? cellHas : cellEmpty,
                        station.stage === 'fill' && ri === 3
                          ? 'outline-accent scale-[1.06] outline-3'
                          : '',
                      ]"
                    >
                      <template v-if="station.stage === 'fill' && rel.exps[fi] > 0">{{
                        rel.exps[fi]
                      }}</template>
                    </div>
                  </div>
                  <div
                    v-if="station.stage === 'fill'"
                    class="text-dim text-12 flex h-85 items-center pl-10 font-mono"
                  >
                    {{ rel.q }}
                  </div>
                  <div v-else></div>
                </template>
              </div>
            </div>
          </div>

          <!-- Stations GF(2) and p×q: transposed reduced matrix, primes × relations -->
          <div v-else class="flex h-full items-start justify-center pt-48">
            <div class="relative">
              <div
                class="border-accent pointer-events-none absolute top-93 left-[58.5px] -z-1 h-268 w-356 rounded-[10px] border-2 bg-[rgb(42_85_153/0.036)]"
              ></div>
              <div class="grid grid-cols-[62px_repeat(4,88px)_auto] gap-y-3">
                <div></div>
                <div
                  v-for="(rel, ci) in TRACE.relations"
                  :key="ci"
                  class="text-12 flex h-44 items-end justify-center pb-4 font-mono font-bold"
                  :class="
                    station.stage === 'pq'
                      ? TRACE.recipe.lit[ci]
                        ? 'text-pass'
                        : 'opacity-50'
                      : ''
                  "
                >
                  {{ rel.x }}
                </div>
                <div
                  v-if="station.stage === 'pq'"
                  class="text-dim flex h-44 items-end gap-3 pb-2 pl-10 font-mono text-[11px] font-bold"
                >
                  <span class="w-37 text-center">Σ</span><span class="w-37 text-center">÷ 2</span>
                </div>
                <div v-else></div>

                <div></div>
                <div
                  v-for="(c, ci) in TRACE.columns"
                  :key="c.r"
                  class="flex h-48 flex-col items-center justify-center gap-4"
                  :class="{ 'opacity-50': station.stage === 'pq' && !TRACE.recipe.lit[ci] }"
                >
                  <b
                    class="text-16 font-mono font-bold"
                    :class="
                      c.pivot || (ci === 0 && station.stage === 'gf2') ? 'text-pass' : 'text-xfail'
                    "
                    >{{ c.r }}</b
                  >
                  <i class="h-5 w-85 rounded-[3px]" :class="c.pivot ? 'bg-pass' : 'bg-xfail'"></i>
                </div>
                <div></div>

                <template v-for="(row, ri) in TRACE.reduced" :key="ri">
                  <div
                    :class="[tile, TRACE.fb[ri].cut ? tileCut : tileKept, 'my-auto mr-8 h-85 w-62']"
                  >
                    <b class="text-20 font-extrabold">{{ TRACE.fb[ri].p }}</b
                    ><small class="text-dim text-[11px]">{{ TRACE.fb[ri].sym }}</small>
                  </div>
                  <div v-for="(v, ci) in row" :key="ci" class="relative mx-auto">
                    <div
                      v-if="station.stage === 'gf2'"
                      :class="[
                        cell,
                        v
                          ? 'border-accent bg-accent font-extrabold text-white'
                          : cellEmpty + ' text-faint font-semibold',
                        ci === 0 ? 'shadow-[inset_0_0_0_2px_var(--color-pass)]' : '',
                      ]"
                    >
                      {{ v }}
                    </div>
                    <div
                      v-else
                      :class="[
                        cell,
                        TRACE.recipe.lit[ci]
                          ? 'border-accent bg-pass-bg text-pass'
                          : cellEmpty + ' text-faint font-semibold opacity-50',
                      ]"
                    >
                      <template v-if="TRACE.recipe.lit[ci]">
                        <span
                          class="font-extrabold"
                          :class="{ 'opacity-50': TRACE.relations[ci].exps[ri] === 0 }"
                          >{{ TRACE.relations[ci].exps[ri] }}</span
                        >
                        <u
                          class="absolute top-3 left-3 font-mono text-[11px] font-bold no-underline"
                          >{{ v }}</u
                        >
                      </template>
                      <template v-else>{{ v }}</template>
                    </div>
                  </div>
                  <div
                    v-if="station.stage === 'pq'"
                    class="text-16 flex gap-3 pl-10 font-mono font-extrabold"
                  >
                    <span
                      class="border-pass bg-pass-bg text-pass flex h-85 w-37 items-center justify-center rounded-[5px] border"
                      >{{ TRACE.recipe.sums[ri] }}</span
                    >
                    <span
                      class="border-pass bg-pass flex h-85 w-37 items-center justify-center rounded-[5px] border text-white"
                      >{{ TRACE.recipe.halves[ri] }}</span
                    >
                  </div>
                  <div v-else></div>
                </template>

                <div></div>
                <div class="col-span-4 flex justify-center gap-8 pt-2">
                  <span
                    v-for="(v, vi) in TRACE.vectors"
                    :key="v.name"
                    class="rounded-pill border-pass text-12 flex h-24 w-58 items-center justify-center border-[1.5px] font-mono"
                    :class="
                      vi === 2 && station.stage === 'gf2'
                        ? 'bg-pass text-white'
                        : 'bg-pass-bg text-pass'
                    "
                    >{{ station.stage === 'gf2' ? v.chip : '' }}</span
                  >
                </div>
                <div
                  v-if="station.stage === 'pq'"
                  class="text-pass text-12 pt-6 pl-10 text-center font-mono font-bold"
                >
                  all even ✓
                </div>
              </div>
            </div>
          </div>
        </template>
      </div>

      <!-- Right info panel -->
      <aside
        class="border-line-soft w-290 shrink-0 border-l bg-[color-mix(in_srgb,var(--color-elev-2)_55%,transparent)] px-18 pt-18 pb-16"
      >
        <div class="flex flex-col gap-12 **:[b]:font-mono">
          <template v-if="station.stage === 'n'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              The target
            </div>
            <div class="text-30 -mt-6 font-mono font-extrabold">{{ TRACE.n }}</div>
            <div class="grid grid-cols-2 gap-8">
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">digits</span
                ><b class="text-22">{{ TRACE.digits }}</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">bits</span
                ><b class="text-22">{{ TRACE.bits }}</b>
              </div>
              <div :class="[card, cardHl]">
                <span class="text-dim text-12 leading-[1.25]">⌈√N⌉ — where we start</span
                ><b class="text-22">{{ TRACE.sqrt }}</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">unknown</span
                ><b class="text-22">p × q = N</b>
              </div>
            </div>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              We never divide N. We hunt for squares that agree modulo N.
            </p>
          </template>

          <template v-else-if="station.stage === 'b'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Factor base · f(N) = B
            </div>
            <div class="grid grid-cols-2 gap-8">
              <div :class="[card, cardHl]">
                <span class="text-dim text-12 leading-[1.25]">B primes</span
                ><b class="text-22">3</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">kept (N/p) = +1</span
                ><b class="text-pass text-22">2</b>
              </div>
            </div>
            <div class="text-dim text-14 font-mono leading-[1.55]">{{ TRACE.bound }}</div>
            <div class="flex flex-wrap gap-5">
              <span
                v-for="f in TRACE.fb"
                :key="f.p"
                class="rounded-pill text-14 border px-10 py-3 font-mono font-bold"
                :class="
                  f.cut
                    ? 'border-line bg-elev-2 text-faint'
                    : 'border-accent/35 bg-accent-soft text-accent'
                "
                >{{ f.p
                }}<small v-if="f.p !== 2" class="text-dim ml-3 text-[10.5px] font-semibold">{{
                  f.sym
                }}</small></span
              >
            </div>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              A prime p can divide x² − N only if N is a square mod p, i.e. (N/p) = +1. Others are
              struck out.
            </p>
          </template>

          <template v-else-if="station.stage === 'bxm'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              The empty matrix
            </div>
            <div class="grid grid-cols-2 gap-8">
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">columns = primes B</span
                ><b class="text-22">3</b>
              </div>
              <div :class="[card, cardHl]">
                <span class="text-dim text-12 leading-[1.25]">rows = relations M = B + 1</span
                ><b class="text-22">4</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">M &gt; B ⇒ nullity ≥</span
                ><b class="text-pass text-22">1</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">cells</span><b class="text-22">12</b>
              </div>
            </div>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              Each row will hold one smooth value Q(x) = x² − N written as prime exponents. We begin
              at x = ⌈√N⌉ = <b class="text-fg font-mono font-bold">11</b> and march right.
            </p>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              This trace replays the core single-polynomial pipeline; Spec v3 sieves SIQS
              polynomials Q_poly(x) = A·x² + 2·B·x + C over x ∈ [−M, M] and adds a −1 sign column.
            </p>
          </template>

          <template v-else-if="station.stage === 'fill'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Sieve batches
            </div>
            <div class="grid grid-cols-2 gap-8">
              <div :class="[card, cardHl]">
                <span class="text-dim text-12 leading-[1.25]">rows filled</span
                ><b class="text-22">4 / 4</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">x scanned</span
                ><b class="text-22">4</b>
              </div>
            </div>
            <div class="flex flex-col gap-5">
              <div
                v-for="(bt, bi) in TRACE.batches"
                :key="bt.name"
                class="text-13 flex items-center gap-8 rounded-[10px] border px-10 py-6"
                :class="
                  bi === 3
                    ? 'border-accent bg-accent-soft text-dim'
                    : 'border-line-soft text-dim opacity-60'
                "
              >
                <b class="text-fg font-sans font-bold">{{ bt.name }}</b
                ><span class="flex-1 font-mono">{{ bt.range }}</span
                ><em class="text-pass font-mono font-bold not-italic">1 / 1</em>
              </div>
            </div>
            <div class="border-line bg-panel text-12 rounded-[12px] border px-10 py-9">
              <div class="text-dim flex justify-between gap-6 whitespace-nowrap">
                <b class="text-fg font-sans font-bold">Batch 4 · testing x</b
                ><span class="text-faint font-mono text-[10.5px]">✗ reject · ✓ smooth</span>
              </div>
            </div>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              Smooth hit rate 100.0 % — most x are rejected.
            </p>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              Spec v3 keeps more hits: a uint8 byte sieve with p ≤ 29 skipped in the inner loop,
              plus 1LP partials that pair into full relations.
            </p>
          </template>

          <template v-else-if="station.stage === 'gf2'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Pivot vs free columns
            </div>
            <div class="grid grid-cols-2 gap-8">
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">rank (pivot columns)</span
                ><b class="text-pass text-22">1</b>
              </div>
              <div :class="card">
                <span class="text-dim text-12 leading-[1.25]">nullity (free columns)</span
                ><b class="text-xfail text-22">3</b>
              </div>
            </div>
            <div class="flex flex-wrap gap-5">
              <span
                v-for="c in [
                  TRACE.columns[1],
                  TRACE.columns[0],
                  TRACE.columns[2],
                  TRACE.columns[3],
                ]"
                :key="c.r"
                class="rounded-pill text-14 border px-10 py-3 font-mono font-bold"
                :class="
                  c.pivot
                    ? 'border-pass bg-pass-bg text-pass'
                    : 'border-xfail bg-xfail-bg text-xfail'
                "
                >{{ c.r }}</span
              >
            </div>
            <div
              v-for="(v, vi) in TRACE.vectors"
              :key="v.name"
              class="bg-pass-bg text-dim text-14 rounded-[9px] border px-10 py-6 font-mono"
              :class="vi === 2 ? 'border-pass text-fg' : 'border-transparent'"
            >
              <b class="text-pass font-bold">{{ v.name }}</b> {{ v.expr }}
            </div>
            <p class="text-dim text-14 m-0 leading-[1.55]">
              Each free column peels off one <b class="text-fg font-sans font-bold">null vector</b>:
              a set of relations whose parities XOR to zero — their product is a perfect square.
            </p>
          </template>
        </div>
      </aside>

      <!-- Station p×q finale -->
      <div
        v-if="station.stage === 'pq'"
        class="absolute inset-0 z-9 flex flex-col items-center justify-center gap-12 bg-[color-mix(in_srgb,var(--color-elev)_88%,transparent)]"
      >
        <div class="text-pass text-14 font-extrabold tracking-[0.16em] uppercase">
          first non-trivial split · stop
        </div>
        <div
          class="text-center font-mono text-[clamp(26px,4.4vw,56px)] font-extrabold tracking-[-0.02em]"
        >
          <b class="text-pass font-black">{{ TRACE.p }}</b> ×
          <b class="text-pass font-black">{{ TRACE.q }}</b> = {{ TRACE.n }}
        </div>
        <div class="text-dim text-20 font-mono">p × q = N</div>
      </div>
    </div>
  </div>
</template>
