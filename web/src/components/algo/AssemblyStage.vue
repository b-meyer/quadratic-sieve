<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { fmtInt, type Trace, type SquarePair } from "../../lib/trace";

const props = defineProps<{ trace: Trace; progress: number }>();

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const seg = (a: number, b: number) => clamp01((props.progress - a) / (b - a));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

const fb = computed(() => props.trace.factor_base);
const B = computed(() => fb.value.length);
const M = computed(() => props.trace.M);
const rels = computed(() => props.trace.relations);
const el = computed(() => props.trace.elimination);

// --- beat opacities / phases, all derived from scroll progress ---
const nBig = computed(() => 1 - seg(0.08, 0.17));
const sqrtShow = computed(() => seg(0.05, 0.13));
const board = computed(() => seg(0.13, 0.2));
const primesOpen = computed(() => seg(0.15, 0.3));
const matOpen = computed(() => seg(0.3, 0.45));
const fillP = computed(() => seg(0.47, 0.66));
const flip = computed(() => seg(0.655, 0.705));
const nullsP = computed(() => seg(0.81, 0.9));
const magicP = computed(() => seg(0.865, 1));
const finaleP = computed(() => seg(0.92, 0.97));

const cell = computed(() => Math.max(8, Math.floor(Math.min(392 / B.value, 268 / Math.max(M.value, B.value), 34))));

// --- sieve fill ---
const filled = computed(() => Math.round(rels.value.length * fillP.value));
const rowOp = (i: number) => clamp01(M.value * matOpen.value * 1.15 - i);
const latest = computed(() => (filled.value > 0 ? rels.value[filled.value - 1] : null));
const latestParts = computed(() =>
  latest.value ? latest.value.exponents.map((e, i) => ({ p: fb.value[i].p, e })).filter((x) => x.e > 0) : [],
);
const batches = computed(() => {
  const r = rels.value;
  const nb = Math.min(4, r.length);
  const per = Math.ceil(r.length / nb);
  const out: { idx: number; from: string; to: string; hits: number; startRow: number; endRow: number }[] = [];
  for (let b = 0; b < nb; b++) {
    const grp = r.slice(b * per, (b + 1) * per);
    if (!grp.length) continue;
    out.push({ idx: b, from: grp[0].x, to: grp[grp.length - 1].x, hits: grp.length, startRow: b * per, endRow: b * per + grp.length });
  }
  return out;
});
const curBatch = computed(() => {
  const f = Math.max(1, filled.value);
  return batches.value.find((b) => f <= b.endRow) ?? batches.value[batches.value.length - 1] ?? null;
});

// --- GF(2) elimination replay (frames are B rows x M cols of "0/1" strings) ---
const frame = computed(() => Math.min(el.value.cols, Math.round(el.value.cols * seg(0.715, 0.83))));
const elimRows = computed(() => el.value.frames[frame.value] ?? el.value.parity_matrix);
const isPivotCol = (c: number) => frame.value > c && el.value.pivot_columns.includes(c);
const isFreeCol = (c: number) => frame.value > c && el.value.free_columns.includes(c);
const sweepCol = computed(() => (frame.value > 0 && frame.value <= el.value.cols ? frame.value - 1 : -1));

// --- magic trick recipe ticker ---
const cards = computed<SquarePair[]>(() => {
  const list = props.trace.square_pairs.filter((p) => p.basis.length === 1);
  const first = props.trace.first_split_dep;
  if (first && !list.some((p) => p.dep_index === first)) {
    const ex = props.trace.square_pairs.find((p) => p.dep_index === first);
    if (ex) list.push(ex);
  }
  return list.slice().sort((a, b) => (a.basis[0] ?? 0) - (b.basis[0] ?? 0));
});
const picked = ref<number | null>(null);
watch(() => props.progress, () => (picked.value = null));
// the first non-trivial recipe (first_split) — processing halts here and locks onto the answer
const winnerIdx = computed(() => {
  const fs = props.trace.first_split_dep;
  const i = cards.value.findIndex((c) => c.dep_index === fs);
  return i >= 0 ? i : cards.value.findIndex((c) => !c.trivial);
});
const tick = computed(() => {
  const w = Math.max(0, winnerIdx.value);
  // step v1..winner only, then stay on the winner through progress = 1
  return Math.min(w, Math.floor(seg(0.865, 0.985) * (w + 1)));
});
const curIdx = computed(() => picked.value ?? tick.value);
const curCard = computed(() => cards.value[curIdx.value] ?? null);
const recipeCols = computed(() => new Set(curCard.value ? curCard.value.relations : []));
const names = (p: SquarePair) => p.basis.map((j) => "v" + (j + 1)).join(" ⊕ ");
const solved = computed(() => (curCard.value && !curCard.value.trivial ? curCard.value : null));
</script>

<template>
  <div class="stage">
    <!-- BEAT 0: N enters -->
    <div class="nbig" :style="{ opacity: nBig, transform: 'scale(' + lerp(1, 0.86, 1 - nBig) + ')', pointerEvents: nBig > 0.02 ? 'auto' : 'none' }">
      <div class="nlabel">The number to factor</div>
      <div class="nval mono">{{ fmtInt(trace.n) }}</div>
      <div class="ndig">{{ trace.digits }}-digit semiprime · N = p × q</div>
      <div class="sqrt mono" :style="{ opacity: sqrtShow }">search begins at&nbsp;&nbsp;⌈√N⌉ = <b>{{ fmtInt(trace.sqrt_n_ceil) }}</b></div>
    </div>

    <!-- PERSISTENT ASSEMBLY BOARD -->
    <div class="board" :style="{ opacity: board }">
      <div class="badge mono"><span>N = {{ fmtInt(trace.n) }}</span><span class="dot">·</span><span>⌈√N⌉ = {{ fmtInt(trace.sqrt_n_ceil) }}</span><span class="dot">·</span><span class="fn" :style="{ opacity: primesOpen }">f(N) → B = {{ B }}</span></div>

      <!-- prime header tiles -->
      <div class="primes" :style="{ opacity: primesOpen }">
        <div v-for="(f, j) in fb" :key="f.p" class="ptile" :class="{ cut: !f.kept_by_qr_filter }"
          :style="{ opacity: clamp01(primesOpen * (B + 1) - j), transform: 'translateY(' + lerp(12, 0, clamp01(primesOpen * (B + 1) - j)) + 'px)', width: cell + 'px' }"
          :title="'prime ' + f.p + ' · (N/' + f.p + ') = ' + f.legendre + (f.kept_by_qr_filter ? '' : ' — not a QR, dropped by the filter')">
          <b class="mono">{{ f.p }}</b><small>{{ f.p === 2 ? "2" : f.legendre === 1 ? "+1" : "−1" }}</small>
        </div>
      </div>

      <!-- matrix wrap: sieve grid cross-fades into elimination grid -->
      <div class="matwrap" :style="{ height: Math.max(M, B) * cell + 2 + 'px', opacity: matOpen }">
        <!-- SIEVE: M rows (relations) x B cols (primes), exponents -->
        <div class="grid" :style="{ opacity: 1 - flip, gridTemplateColumns: 'repeat(' + B + ', ' + cell + 'px)', transform: 'scale(' + lerp(1, 0.9, flip) + ')' }">
          <template v-for="i in M" :key="'r' + i">
            <div v-for="(f, j) in fb" :key="j" class="c"
              :class="{ on: (i - 1) < filled && (rels[i - 1]?.exponents[j] ?? 0) % 2 === 1, has: (i - 1) < filled && (rels[i - 1]?.exponents[j] ?? 0) > 0, cutc: !f.kept_by_qr_filter }"
              :style="{ width: cell + 'px', height: cell + 'px', opacity: rowOp(i - 1), lineHeight: cell + 'px', fontSize: Math.min(12, cell - 3) + 'px' }"
              :title="(i - 1) < filled && rels[i - 1] ? 'x=' + rels[i - 1].x + '  Q=' + rels[i - 1].q + '  ' + f.p + '^' + (rels[i - 1].exponents[j] ?? 0) : ''">
              <span v-if="(i - 1) < filled && (rels[i - 1]?.exponents[j] ?? 0) > 0">{{ rels[i - 1].exponents[j] }}</span>
            </div>
          </template>
        </div>
        <!-- GF(2): B rows (primes) x M cols (relations), parity + elimination sweep -->
        <div class="grid elim" :style="{ opacity: flip, gridTemplateColumns: 'repeat(' + el.cols + ', ' + cell + 'px)', pointerEvents: flip > 0.5 ? 'auto' : 'none' }">
          <template v-for="r in el.rows" :key="'e' + r">
            <div v-for="c in el.cols" :key="c" class="c bit"
              :class="{ one: elimRows[r - 1]?.charAt(c - 1) === '1', piv: isPivotCol(c - 1), free: isFreeCol(c - 1), sweep: sweepCol === c - 1, rec: magicP > 0 && recipeCols.has(c - 1) }"
              :style="{ width: cell + 'px', height: cell + 'px', lineHeight: cell + 'px', fontSize: Math.min(12, cell - 3) + 'px' }">
              {{ elimRows[r - 1]?.charAt(c - 1) === "1" ? "1" : "" }}
            </div>
          </template>
        </div>
      </div>

      <!-- transient panels share the lower band -->
      <div class="panel">
        <!-- BEAT 3 feed -->
        <div class="feed" :style="{ opacity: clamp01((fillP > 0 ? 1 : 0) * (1 - flip) * (matOpen >= 1 ? 1 : 0)) }">
          <div class="feedline" v-if="curBatch"><span class="tag">Batch {{ curBatch.idx + 1 }}</span> scanning Q(x) = x² − N for x = {{ fmtInt(curBatch.from) }} … {{ fmtInt(curBatch.to) }} → <b>{{ Math.min(filled, curBatch.endRow) - curBatch.startRow }} / {{ curBatch.hits }}</b> smooth</div>
          <div class="feedrow" v-if="latest"><span class="chip mono">x = {{ fmtInt(latest.x) }}</span><span class="arr">→</span><span class="chip mono">Q = {{ fmtInt(latest.q) }}</span><span class="arr">=</span><span class="chip mono" v-for="part in latestParts" :key="part.p">{{ part.p }}<sup v-if="part.e > 1">{{ part.e }}</sup></span><span class="drop">↳ row {{ filled }} filled</span></div>
          <div class="prog"><i :style="{ width: Math.round((filled / M) * 100) + '%' }"></i><span class="mono">{{ filled }} / {{ M }} smooth rows</span></div>
        </div>

        <!-- BEAT 4 null vectors -->
        <div class="nulls" :style="{ opacity: nullsP * (1 - magicP) }">
          <div class="nlab">rank {{ el.rank }} · nullity {{ el.nullity }} → null-space basis peels out:</div>
          <div class="vecs"><span v-for="(v, k) in el.null_space" :key="v.name" class="vec mono" :style="{ opacity: clamp01(nullsP * (el.null_space.length + 1) - k) }">{{ v.name }}<small>{{ v.relations.length }}r</small></span></div>
        </div>

        <!-- BEAT 5 magic trick -->
        <div class="magic" :style="{ opacity: magicP * (1 - finaleP * 0.85) }">
          <div class="ticker">
            <span v-if="winnerIdx >= 0 && curIdx >= winnerIdx && picked === null" class="stopnote">stopped — answer found</span>
            <button v-for="(c, k) in cards" :key="c.dep_index" class="pill" :class="{ cur: k === curIdx, win: !c.trivial, done: picked === null && k < curIdx, skipped: k > winnerIdx }" :title="k > winnerIdx ? 'stopped — answer already found (click to inspect)' : ''" @click="picked = k">{{ names(c) }}</button>
          </div>
          <div v-if="curCard" class="mwork" :class="{ win: !curCard.trivial }">
            <div class="mline mono">X = {{ fmtInt(curCard.X) }}<span class="sp"></span>Y = {{ fmtInt(curCard.Y) }}</div>
            <div class="mline mono small">X² ≡ Y² (mod N) = {{ fmtInt(curCard.x2_mod_n) }} <span class="ok" v-if="curCard.congruent">✓</span></div>
            <div class="mline mono">gcd(X−Y, N) = <b>{{ fmtInt(curCard.gcd_minus) }}</b><span class="sp"></span>gcd(X+Y, N) = <b>{{ fmtInt(curCard.gcd_plus) }}</b></div>
            <div class="verdict" :class="curCard.trivial ? 'triv' : 'win'">{{ curCard.trivial ? "TRIVIAL — next recipe" : "NON-TRIVIAL SPLIT" }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- FINALE -->
    <div v-if="solved" class="finale" :style="{ opacity: finaleP, transform: 'scale(' + lerp(0.9, 1, finaleP) + ')' }">
      <div class="flab">factored</div>
      <div class="feq mono"><b>{{ fmtInt(solved.factors![0]) }}</b> × <b>{{ fmtInt(solved.factors![1]) }}</b> = {{ fmtInt(trace.n) }}</div>
    </div>
  </div>
</template>

<style scoped>
.stage { position: relative; width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 10px; overflow: hidden; }
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
/* Beat 0 */
.nbig { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; text-align: center; }
.nlabel { font-size: 12px; text-transform: uppercase; letter-spacing: .14em; color: var(--text-faint); font-weight: 700; }
.nval { font-size: clamp(34px, 6vw, 68px); font-weight: 750; letter-spacing: -.03em; color: var(--text); }
.ndig { font-size: 13px; color: var(--text-dim); }
.sqrt { margin-top: 10px; font-size: 15px; color: var(--text-dim); } .sqrt b { color: var(--accent); }
/* Board */
.board { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; padding: 6px; }
.badge { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--text-dim); flex-wrap: wrap; justify-content: center; }
.badge .dot { color: var(--text-faint); } .badge .fn { color: var(--accent); font-weight: 650; }
.primes { display: flex; gap: 3px; justify-content: center; flex-wrap: nowrap; }
.ptile { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 4px 0; border-radius: 6px; background: var(--accent-soft); min-width: 0; }
.ptile b { color: var(--accent); font-size: 13px; } .ptile small { font-size: 8.5px; color: var(--text-faint); }
.ptile.cut { background: var(--bg-elev-2); opacity: .5; } .ptile.cut b { color: var(--text-faint); text-decoration: line-through; }
.matwrap { position: relative; display: flex; align-items: center; justify-content: center; }
.grid { position: absolute; display: grid; gap: 1px; transition: opacity .12s linear; }
.c { background: var(--bg-elev-2); border-radius: 2px; text-align: center; color: var(--text-faint); }
.c.has { background: var(--accent-soft); color: var(--accent); }
.c.on { background: var(--accent); color: #fff; font-weight: 700; }
.c.cutc { filter: grayscale(.6) opacity(.72); }
.c.bit { background: var(--bg-elev-2); color: transparent; }
.c.bit.one { background: var(--accent); color: #fff; font-weight: 700; }
.c.bit.piv { outline: 1.5px solid var(--pass); outline-offset: -1.5px; }
.c.bit.free { outline: 1.5px solid var(--xfail); outline-offset: -1.5px; }
.c.bit.sweep { box-shadow: 0 0 0 2px var(--accent); z-index: 2; }
.c.bit.rec { background: var(--pass); color: #fff; }
/* lower panel */
.panel { position: relative; width: 100%; max-width: 560px; min-height: 128px; }
.feed, .nulls, .magic { position: absolute; inset: 0; display: flex; flex-direction: column; gap: 7px; justify-content: center; }
.feedline { font-size: 12px; color: var(--text-dim); } .feedline .tag { background: var(--accent-soft); color: var(--accent); padding: 1px 7px; border-radius: 6px; font-weight: 650; font-size: 11px; }
.feedrow { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; font-size: 11.5px; }
.chip { background: var(--panel); border: 1px solid var(--border-soft); border-radius: 6px; padding: 1px 6px; font-size: 11px; }
.arr { color: var(--text-faint); } .drop { color: var(--pass); font-size: 11px; margin-left: 4px; }
.prog { position: relative; height: 16px; background: var(--bg-elev-2); border-radius: 8px; overflow: hidden; display: flex; align-items: center; }
.prog i { position: absolute; left: 0; top: 0; bottom: 0; background: var(--accent); opacity: .3; } .prog span { position: relative; margin: 0 auto; font-size: 10.5px; color: var(--text-dim); }
.nlab { font-size: 12px; color: var(--text-dim); } .vecs { display: flex; gap: 6px; flex-wrap: wrap; }
.vec { background: var(--pass-bg); color: var(--pass); border-radius: 7px; padding: 3px 9px; font-size: 12px; font-weight: 650; } .vec small { color: var(--text-faint); margin-left: 3px; font-weight: 400; }
.ticker { display: flex; gap: 5px; flex-wrap: wrap; }
.pill { font-family: var(--font-mono); font-size: 11px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--panel); color: var(--text-dim); cursor: pointer; }
.pill.cur { border-color: var(--accent); color: var(--text); background: var(--accent-soft); }
.pill.win.cur { border-color: var(--pass); background: var(--pass-bg); color: var(--pass); }
.pill.done { opacity: .5; }
.pill.skipped { opacity: .32; text-decoration: line-through; }
.stopnote { font-size: 10.5px; color: var(--pass); font-weight: 650; align-self: center; margin-right: 2px; }
.mwork { margin-top: 2px; border: 1px solid var(--border-soft); border-radius: 10px; padding: 8px 12px; background: var(--panel); display: flex; flex-direction: column; gap: 3px; }
.mwork.win { border-color: var(--pass); background: var(--pass-bg); }
.mline { font-size: 12px; color: var(--text-dim); word-break: break-all; } .mline.small { font-size: 11px; } .mline b { color: var(--text); } .mline .sp { display: inline-block; width: 16px; } .mline .ok { color: var(--pass); }
.verdict { font-size: 12px; font-weight: 750; letter-spacing: .04em; } .verdict.triv { color: var(--xfail); } .verdict.win { color: var(--pass); }
/* finale */
.finale { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; background: color-mix(in srgb, var(--bg-elev) 82%, transparent); backdrop-filter: blur(2px); }
.flab { font-size: 12px; text-transform: uppercase; letter-spacing: .16em; color: var(--pass); font-weight: 700; }
.feq { font-size: clamp(22px, 3.6vw, 40px); font-weight: 750; letter-spacing: -.02em; color: var(--text); } .feq b { color: var(--pass); }
@media (prefers-reduced-motion: reduce) { .grid { transition: none; } }
</style>
