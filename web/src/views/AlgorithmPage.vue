<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import AssemblyStage from "../components/algo/AssemblyStage.vue";
import AssemblyN from "../components/algo/AssemblyN.vue";
import { useRoute } from "../lib/route";
import { fmtInt, loadTraces, useTraces } from "../lib/trace";
import { paceFor, paceN } from "../lib/pacing";

const { doc, loading, error } = useTraces();
const { route, patch } = useRoute();
const p0 = route.value.params;
const traces = computed(() => doc.value?.traces ?? []);

const symbolic = ref(p0.s === "1");
const traceId = ref<string | null>(p0.t ?? null);
const selected = computed(() => traces.value.find((t) => t.id === traceId.value) ?? traces.value[0] ?? null);

function pickExact(id: string) { symbolic.value = false; traceId.value = id; sync(); scrollTop(); }
function pickSym() { symbolic.value = true; sync(); scrollTop(); }
function sync() {
  const q: Record<string, string> = { t: selected.value?.id ?? "" };
  if (symbolic.value) q.s = "1";
  patch(null, q);
}
function scrollTop() { requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "auto" })); }

// --- scroll-driven progress ---
const scrolly = ref<HTMLElement | null>(null);
// the page's own pills + rail bar pins right under the main nav; the stage pins under both (heights measured, so wrapping pills just work)
const barEl = ref<HTMLElement | null>(null);
const barH = ref(80);
let ro: ResizeObserver | null = null;
const progress = ref(0);
let raf = 0;
function onScroll() {
  if (raf) return;
  raf = requestAnimationFrame(() => {
    raf = 0;
    const el = scrolly.value;
    if (!el) return;
    const dist = el.offsetHeight - window.innerHeight;
    const top = window.scrollY + el.getBoundingClientRect().top;
    const scrolled = window.scrollY - top;
    progress.value = dist > 0 ? Math.max(0, Math.min(1, scrolled / dist)) : 0;
  });
}
onMounted(() => {
  if (!doc.value) loadTraces();
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  onScroll();
  if (barEl.value && typeof ResizeObserver !== "undefined") {
    ro = new ResizeObserver(() => { barH.value = Math.ceil(barEl.value?.getBoundingClientRect().height ?? 80); });
    ro.observe(barEl.value);
  }
});
// numbered examples end exactly where the stage ends: hide the global footer so there is no scroll past the finale
onMounted(() => document.body.classList.add("algo-numbered"));
onBeforeUnmount(() => {
  ro?.disconnect();
  document.body.classList.remove("algo-numbered");
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onScroll);
});

const STATIONS = ["N", "B", "B×M", "Fill", "GF(2)", "p×q"];
// Each beat's scroll runway (vh) comes from lib/pacing: ramps (the state animates) alternate with holds (a "notch" where the
// state sits perfectly still to be read). Heights scale with the trace — rows to fill, elimination steps, recipes tried.
const pace = computed(() => (symbolic.value || !selected.value ? paceN : paceFor(selected.value)));
const beatVh = computed<number[]>(() => pace.value.vh);
const thNum = computed<number[]>(() => {
  const h = beatVh.value;
  const total = h.reduce((a, b) => a + b, 0);
  const D = Math.max(1, total - 100);
  let cum = 0;
  return h.map((x) => { const v = Math.max(0, Math.min(1, (cum - 50) / D)); cum += x; return v; });
});
const TH = computed(() => thNum.value);
const stageTh = computed<number[]>(() => [...thNum.value, 1]);
const activeBeat = computed(() => { let a = 0; for (let i = 0; i < TH.value.length; i++) if (progress.value >= TH.value[i] - 0.001) a = i; return a; });
function scrollToProgress(p: number) {
  const el = scrolly.value;
  if (!el) return;
  const dist = el.offsetHeight - window.innerHeight;
  const top = window.scrollY + el.getBoundingClientRect().top;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: top + p * dist, behavior: reduce ? "auto" : "smooth" });
}
// scroll notches: the readable plateaus of every beat, as tick marks on the rail (click = jump straight to that hold)
const notches = computed(() => {
  const th = stageTh.value, out: { k: number; p: number; x: number; label: string }[] = [];
  pace.value.beats.forEach((b, k) => {
    b.notches.forEach((n) => {
      const p = th[k] + n.f * (th[k + 1] - th[k]);
      const x = k < 5 ? (k + 0.5 + n.f) / 6 : (5.5 + n.f * 0.5) / 6;
      out.push({ k, p, x: x * 100, label: n.label });
    });
  });
  return out;
});
function goStation(i: number) {
  const first = pace.value.beats[i].notches[0];
  scrollToProgress(thNum.value[i] + (first ? first.f : 0.5) * (stageTh.value[i + 1] - thNum.value[i]));
}

interface Beat { station: string; eyebrow: string; title: string; body: string; callout?: { k: string; t: string }; callouts?: { k: string; t: string }[]; scale?: string }
const beats: Beat[] = [
  { station: "N", eyebrow: "The target", title: "A number enters the line",
    body: "We are handed a semiprime <b>N = p × q</b> and want its two prime factors. Trial division would take about √N steps — hopeless past a handful of digits. The Quadratic Sieve never divides N. Instead it manufactures a <b>difference of squares</b> X² ≡ Y² (mod N), because then gcd(X − Y, N) is very likely a real factor.",
    callout: { k: "why", t: "The search starts at ⌈√N⌉. Just above √N the values x² − N are smallest, so they are the most likely to factor into small primes." },
    scale: "The whole pipeline below is identical from 3 digits to 50 — only the sizes grow." },
  { station: "B", eyebrow: "Step 1 · factor base", title: "N ⇒ f(N) = B primes",
    body: "We pick a <b>factor base</b>: the small primes a candidate is allowed to factor over. A number that splits completely over them is <b>B-smooth</b>. A prime <b>p</b> can only divide x² − N when N is a quadratic residue mod p, i.e. the Legendre symbol <b>(N/p) = +1</b> (plus 2). Primes that fail are dropped — about half of them — so every column pulls its weight.",
    callout: { k: "v2", t: "Quadratic-residue filter: keep only (N/p) = +1. It halves the columns and makes the matrix ~8× cheaper to reduce." },
    scale: "B grows sub-exponentially: ≈ 7 primes at 5 digits, 126 at 20, a few thousand at 50." },
  { station: "B×M", eyebrow: "Step 2 · the matrix", title: "Open the B × M matrix",
    body: "The row of primes extrudes downward into an empty <b>B × M</b> matrix: one column per prime, one row per smooth relation we are about to find. We aim for <b>M = |FB| + 1</b> rows — strictly more rows than columns, which is exactly what forces a linear dependency later.",
    callout: { k: "why", t: "Starting at x = ⌈√N⌉ keeps Q(x) = x² − N small and smooth-friendly; every batch marches further right." },
    scale: "The matrix stays near-square (M = |FB| + 1) at every scale — only the cell count explodes." },
  { station: "Fill", eyebrow: "Step 3 · the sieve", title: "Sieve in batches, fill the rows",
    body: "For x = ⌈√N⌉, ⌈√N⌉+1, … we test whether Q(x) = x² − N is B-smooth. A real sieve solves x² ≡ N (mod p) once per prime with <b>Tonelli–Shanks</b>, then strides the window adding <b>log p</b> — divisions become cheap additions. Each smooth hit drops into the next empty row as its prime-exponent vector.",
    callout: { k: "v2", t: "Log-sieve + Tonelli–Shanks: only the few positions whose log-sum nearly reaches log Q(x) are ever trial-factored." },
    scale: "Smooth hits get rarer as N grows, so the window widens far faster than the matrix does." },
  { station: "GF(2)", eyebrow: "Step 4 · linear algebra", title: "Reduce over GF(2)",
    body: "A product of Q's is a perfect square exactly when every prime's total exponent is <b>even</b>. So only each exponent's <b>parity</b> matters: the matrix flips to 0/1 and multiplication becomes XOR over <b>GF(2)</b>. Gaussian elimination sweeps column by column, sorting them into <b>pivot</b> and <b>free</b> columns; each free column is one null-space vector — a recipe of rows that XOR to zero.",
    callout: { k: "why", t: "Rank–nullity: with more relations than primes the nullity is ≥ 1, so a dependency must exist. A little margin gives several." },
    scale: "Dense elimination is O(|FB|³) — instant to ~20 digits; past 10⁵ columns, solvers switch to sparse Block Lanczos / Wiedemann." },
  { station: "p×q", eyebrow: "Step 5 · the payoff", title: "The magic trick → p × q",
    body: "The grid does not move: primes down the side, each relation's real <b>x</b> on its column. The reduced GF(2) matrix stays put as the <b>key</b>; each recipe lights a few solution <b>columns</b>, which reveal their real exponents (the parity bit sits in the corner). Those x's multiply to <b>X</b>, and each <b>prime row</b> sums to an even number whose half becomes that prime's exponent in <b>Y</b>, with <b>X² ≡ Y² (mod N)</b>. Then gcd(X − Y, N) either returns 1 or N (a <b>trivial</b> miss) or a real factor. We rapidly step the precomputed recipes until one splits — and N falls open into p × q.",
    callout: { k: "v2", t: "About half of recipes are trivial; with k null-space vectors the chance all fail is ≈ 2⁻ᵏ. gcd itself is O(log N) — microseconds even at 50 digits." },
    scale: "Same four moves at every size: smooth squares → parity matrix → null space → difference of squares → gcd." },
];

const nBeats: Beat[] = [
  { station: "N", eyebrow: "The target", title: "Guard, then choose QS",
    body: "Short-circuit the easy cases, then pick the tool for the digit count. A balanced <b>N = p × q</b> of 20–110 digits is Quadratic Sieve territory.",
    callouts: [
      { k: "v2", t: "Miller–Rabin first (prime ⇒ stop), trial-divide tiny primes, test s² = N, then start at ⌈√N⌉ with a Newton isqrt." },
      { k: "why", t: "ECM wins only when a factor is small (≲ 40 digits); NFS overtakes QS beyond ~110 digits." } ] },
  { station: "B", eyebrow: "Step 1 · factor base", title: "N ⇒ B primes, filtered",
    body: "Pick the smoothness bound <b>B ≈ L(N)^(1/√2)</b> and keep only primes where N is a square mod p.",
    callouts: [
      { k: "why", t: "Legendre symbol (N/p) = +1 (Euler criterion): the other half can never divide x² − N — half the columns." },
      { k: "v2", t: "Tonelli–Shanks gives both roots r₁, r₂ of x² ≡ N (mod p) once per prime, so sieving never divides." } ] },
  { station: "B×M", eyebrow: "Step 2 · interval & polynomials", title: "Open the B × M matrix",
    body: "One column per prime, one row per relation: aim for <b>M = |FB| + k</b> rows so a dependency must exist. The sieve interval is cut into cache-sized blocks.",
    callouts: [
      { k: "v2", t: "MPQS / SIQS: switch Q(x) = (ax + b)² − N per block so values stay small instead of growing with x." } ] },
  { station: "Fill", eyebrow: "Step 3 · the sieve", title: "Sieve, then flow into rows",
    body: "Each prime strides a block <i>adding log p</i> — no division. Positions that reach log Q(x) are smooth and flow from the scanner into the next row.",
    callouts: [
      { k: "v2", t: "Approximate logs in bytes inside an L1-sized block; only flagged positions are verified exactly." },
      { k: "v2", t: "Large-prime variations: 1LP pairs and 2LP cycles of partial relations merge into extra full rows." } ] },
  { station: "GF(2)", eyebrow: "Step 4 · linear algebra", title: "Reduce over GF(2)",
    body: "Only exponent parity matters. Rows are bit-packed and combined by XOR; <b>pivot</b> columns settle and each <b>free</b> column is a null-space recipe.",
    callouts: [
      { k: "v2", t: "ulong[] rows: one XOR / SIMD lane updates 64+ columns at once." },
      { k: "v2", t: "Structured Gauss drops singletons &amp; cliques, then Block Lanczos / Wiedemann: ~O(B²) sparse vs O(B³/64) dense." } ] },
  { station: "p×q", eyebrow: "Step 5 · the payoff", title: "Dependency → p × q",
    body: "Each recipe gives X² ≡ Y² (mod N). Trivial <b>X ≡ ±Y</b> misses stay amber; the first non-trivial gcd(X − Y, N) turns green and locks <b>p × q = N</b>.",
    callouts: [
      { k: "v2", t: "Montgomery (or BigInteger) modular squaring keeps products below N; gcd is O(log N)." },
      { k: "why", t: "With k recipes all-trivial odds are ≈ 2⁻ᵏ, so we stop at the first split." } ] },
];
</script>

<template>
  <div class="algo wide" :style="{ '--bar-h': barH + 'px' }">
    <div class="topbar" ref="barEl">
      <div class="bar-row">
        <span class="brand">Quadratic Sieve <span class="brand-sub">· assembly line</span></span>
        <div class="pills" v-if="traces.length">
          <button v-for="t in traces" :key="t.id" :class="{ active: !symbolic && t.id === selected?.id }" @click="pickExact(t.id)">{{ fmtInt(t.n) }}</button>
          <span class="divider"></span>
          <button class="sym" :class="{ active: symbolic }" @click="pickSym()" title="The general-N walkthrough: algorithms and optimizations, abstract">N</button>
        </div>
      </div>
      <div class="rail" role="tablist" aria-label="pipeline stage">
        <div class="ticks"><button v-for="(n, i) in notches" :key="i" class="tick" :class="{ done: progress >= n.p - 0.0005 }" :style="{ left: n.x + '%' }" :title="n.label" @click="scrollToProgress(n.p)"></button></div>
        <button v-for="(s, i) in STATIONS" :key="s" class="station" :class="{ on: activeBeat >= i, cur: activeBeat === i }" @click="goStation(i)">
          <span class="node"></span><span class="slab">{{ s }}</span>
        </button>
      </div>
    </div>

    <div v-if="loading && !doc" class="card empty">Loading traces…</div>
    <div v-else-if="error || (!selected && !symbolic)" class="card err">
      <div class="card-title">Could not load metrics/traces.json</div>
      <div class="mono">{{ error ?? "no traces" }} — generate with <code>python3 core/trace.py</code></div>
    </div>

    <div v-else class="scrolly numbered" ref="scrolly">
      <div class="left">
        <section v-for="(b, i) in (symbolic ? nBeats : beats)" :key="(symbolic ? 'n' : 'x') + b.station" class="beat numbered" :class="{ active: activeBeat === i }" :style="{ minHeight: beatVh[i] + 'vh' }">
          <div class="beat-in">
            <div class="eyebrow">{{ b.eyebrow }}</div>
            <h2>{{ b.title }}</h2>
            <p class="body" v-html="b.body"></p>
            <div v-for="(c, ci) in (b.callouts ?? (b.callout ? [b.callout] : []))" :key="ci" class="callout" :class="c.k">
              <span class="ctag">{{ c.k === "why" ? "why it works" : "optimization" }}</span>
              <span v-html="c.t"></span>
            </div>
            <div v-if="b.scale" class="scale"><span class="sdot">↗</span> {{ b.scale }}</div>
          </div>
        </section>
      </div>
      <div class="right">
        <div class="stagebox">
          <AssemblyN v-if="symbolic" :progress="progress" :th="stageTh" />
          <AssemblyStage v-else-if="selected" :trace="selected" :progress="progress" :th="stageTh" />
        </div>
      </div>
    </div>

  </div>
</template>

<style scoped>
.algo { display: flex; flex-direction: column; }
:global(body.algo-numbered .foot) { display: none; }
.algo.wide { margin-inline: calc(50% - min(900px, 50vw - 28px)); margin-bottom: -72px; } /* cancel the shell's bottom padding: the page ends exactly when the stage finishes */
.topbar { position: sticky; top: var(--nav-h); z-index: 30; background: color-mix(in srgb, var(--bg) 88%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border-soft); padding: 8px 2px 6px; display: flex; flex-direction: column; gap: 7px; }
.bar-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.brand { font-weight: 750; font-size: 14px; letter-spacing: -.01em; } .brand-sub { color: var(--text-faint); font-weight: 500; }
.pills { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.pills button { font-family: var(--font-mono); font-size: 12px; padding: 4px 11px; border-radius: 999px; border: 1px solid var(--border); background: var(--panel); color: var(--text-dim); cursor: pointer; }
.pills button.active { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
.pills button.sym.active { border-color: var(--c3); background: var(--c3); color: #fff; }
.divider { width: 1px; height: 18px; background: var(--border); margin: 0 3px; }
.rail { display: flex; align-items: center; gap: 0; position: relative; }
.ticks { position: absolute; left: 0; right: 0; top: 0; height: 14px; z-index: 2; pointer-events: none; }
.tick { position: absolute; top: 2px; width: 9px; height: 10px; margin-left: -4px; padding: 0; background: none; border: none; cursor: pointer; pointer-events: auto; }
.tick::after { content: ""; position: absolute; left: 4px; top: 2px; width: 1.5px; height: 6px; border-radius: 1px; background: var(--text-faint); opacity: .55; transition: background .15s, opacity .15s, height .15s; }
.tick.done::after { background: var(--accent); opacity: .9; } .tick:hover::after { height: 10px; top: 0; opacity: 1; background: var(--accent); }
.station { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px; background: none; border: none; cursor: pointer; padding: 2px 0; position: relative; }
.station::before { content: ""; position: absolute; top: 6px; left: -50%; width: 100%; height: 2px; background: var(--border); z-index: 0; }
.station:first-child::before { display: none; }
.station.on::before { background: var(--accent); }
.station .node { width: 11px; height: 11px; border-radius: 999px; background: var(--border); border: 2px solid var(--bg); position: relative; z-index: 1; transition: background .2s, transform .2s; }
.station.on .node { background: var(--accent); }
.station.cur .node { background: var(--accent); transform: scale(1.45); box-shadow: 0 0 0 4px var(--accent-soft); }
.slab { font-family: var(--font-mono); font-size: 10.5px; color: var(--text-faint); } .station.cur .slab { color: var(--text); font-weight: 650; }
.scrolly { position: relative; display: grid; grid-template-columns: 38% 62%; gap: 24px; padding-top: 10px; --stage-top: calc(var(--nav-h) + var(--bar-h) + 10px); }
@media (max-width: 820px) { .scrolly { grid-template-columns: 1fr; } .right { display: none; } }
.left { display: flex; flex-direction: column; }
.scrolly.numbered { grid-template-columns: minmax(270px, 30%) minmax(0, 1fr); gap: 22px; }
.beat.numbered { display: block; padding: 12vh 4px 0; }
.beat.numbered .beat-in { position: sticky; top: max(20vh, calc(var(--stage-top) + 24px)); }
.beat.numbered h2 { font-size: clamp(20px, 2vw, 28px); } .beat.numbered .body { font-size: 14.5px; }
@media (max-width: 820px) { .beat.numbered { min-height: 70vh !important; padding-top: 4vh; } .beat.numbered .beat-in { position: static; } }
.beat { min-height: 88vh; display: flex; align-items: center; padding: 20px 4px; }
.beat-in { opacity: .4; transform: translateY(8px); transition: opacity .35s ease, transform .35s ease; border-left: 3px solid transparent; padding-left: 16px; }
.beat.active .beat-in { opacity: 1; transform: none; border-left-color: var(--accent); }
.eyebrow { font-size: 11px; text-transform: uppercase; letter-spacing: .1em; color: var(--accent); font-weight: 700; }
h2 { font-size: clamp(22px, 2.4vw, 30px); letter-spacing: -.02em; margin: 6px 0 12px; line-height: 1.15; }
.body { font-size: 15px; line-height: 1.7; color: var(--text-dim); margin: 0; } .body :deep(b) { color: var(--text); }
.callout { margin-top: 16px; border-radius: 12px; padding: 11px 14px; font-size: 13px; line-height: 1.55; color: var(--text-dim); display: flex; flex-direction: column; gap: 4px; border: 1px solid var(--border-soft); }
.callout.why { border-left: 3px solid var(--pass); } .callout.v2 { border-left: 3px solid var(--c3); }
.ctag { font-size: 10px; text-transform: uppercase; letter-spacing: .09em; font-weight: 700; color: var(--text-faint); }
.scale { margin-top: 14px; font-size: 12.5px; color: var(--text-faint); } .sdot { color: var(--c3); margin-right: 5px; }
.right { position: sticky; top: var(--stage-top); height: calc(100vh - var(--stage-top) - 12px); }
.stagebox { height: 100%; border: 1px solid var(--border-soft); border-radius: 18px; background: var(--bg-elev); box-shadow: 0 1px 3px rgba(0,0,0,.04); overflow: hidden; }
.card { margin: 40px auto; max-width: 560px; } .card.err { border-color: var(--fail); color: var(--fail); padding: 16px; }
.end { text-align: center; color: var(--text-faint); font-size: 12.5px; line-height: 1.7; padding: 30px 20px 10px; }
</style>
