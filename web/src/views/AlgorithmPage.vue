<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import AssemblyStage from "../components/algo/AssemblyStage.vue";
import AssemblySym from "../components/algo/AssemblySym.vue";
import { useRoute } from "../lib/route";
import { fmtInt, loadTraces, useTraces } from "../lib/trace";

const { doc, loading, error } = useTraces();
const { route, patch } = useRoute();
const p0 = route.value.params;
const traces = computed(() => doc.value?.traces ?? []);

const symbolic = ref(p0.s === "1");
const traceId = ref<string | null>(p0.t ?? null);
const selected = computed(() => traces.value.find((t) => t.id === traceId.value) ?? traces.value[0] ?? null);
const refTrace = computed(() => traces.value[traces.value.length - 1] ?? null);
const digits = ref(Number(p0.d) >= 20 && Number(p0.d) <= 50 ? Number(p0.d) : 30);

function pickExact(id: string) { symbolic.value = false; traceId.value = id; sync(); scrollTop(); }
function pickSym() { symbolic.value = true; sync(); scrollTop(); }
function sync() {
  const q: Record<string, string> = { t: selected.value?.id ?? "", d: String(digits.value) };
  if (symbolic.value) q.s = "1";
  patch(null, q);
}
function scrollTop() { requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "auto" })); }

// --- scroll-driven progress ---
const scrolly = ref<HTMLElement | null>(null);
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
});
onBeforeUnmount(() => {
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onScroll);
});

const STATIONS = ["N", "B", "B×M", "Fill", "GF(2)", "p×q"];
const TH = [0, 0.14, 0.3, 0.44, 0.68, 0.84];
const MID = [0.05, 0.22, 0.37, 0.56, 0.76, 0.93];
const activeBeat = computed(() => { let a = 0; for (let i = 0; i < TH.length; i++) if (progress.value >= TH[i] - 0.001) a = i; return a; });
function goStation(i: number) {
  const el = scrolly.value;
  if (!el) return;
  const dist = el.offsetHeight - window.innerHeight;
  const top = window.scrollY + el.getBoundingClientRect().top;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: top + MID[i] * dist, behavior: reduce ? "auto" : "smooth" });
}

interface Beat { station: string; eyebrow: string; title: string; body: string; callout?: { k: string; t: string }; scale: string }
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
    body: "Each recipe multiplies its rows: the x's give <b>X</b>, and the halved even exponents give <b>Y</b>, with <b>X² ≡ Y² (mod N)</b>. Then gcd(X − Y, N) either returns 1 or N (a <b>trivial</b> miss) or a real factor. We rapidly step the precomputed recipes until one splits — and N falls open into p × q.",
    callout: { k: "v2", t: "About half of recipes are trivial; with k null-space vectors the chance all fail is ≈ 2⁻ᵏ. gcd itself is O(log N) — microseconds even at 50 digits." },
    scale: "Same four moves at every size: smooth squares → parity matrix → null space → difference of squares → gcd." },
];
</script>

<template>
  <div class="algo">
    <div class="topbar">
      <div class="bar-row">
        <span class="brand">Quadratic Sieve <span class="brand-sub">· assembly line</span></span>
        <div class="pills" v-if="traces.length">
          <button v-for="t in traces" :key="t.id" :class="{ active: !symbolic && t.id === selected?.id }" @click="pickExact(t.id)">{{ fmtInt(t.n) }}</button>
          <span class="divider"></span>
          <button class="sym" :class="{ active: symbolic }" @click="pickSym()">Symbolic N</button>
        </div>
        <div class="digctl" v-if="symbolic">
          <input type="range" min="20" max="50" step="1" :value="digits" @input="digits = Number(($event.target as HTMLInputElement).value); sync()" aria-label="digits" />
          <span class="mono">{{ digits }}d</span>
        </div>
      </div>
      <div class="rail" role="tablist" aria-label="pipeline stage">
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

    <div v-else class="scrolly" ref="scrolly">
      <div class="left">
        <section v-for="(b, i) in beats" :key="b.station" class="beat" :class="{ active: activeBeat === i }">
          <div class="beat-in">
            <div class="eyebrow">{{ b.eyebrow }}</div>
            <h2>{{ b.title }}</h2>
            <p class="body" v-html="b.body"></p>
            <div v-if="b.callout" class="callout" :class="b.callout.k">
              <span class="ctag">{{ b.callout.k === "why" ? "why it works" : "optimization" }}</span>
              <span>{{ b.callout.t }}</span>
            </div>
            <div class="scale"><span class="sdot">↗</span> {{ b.scale }}</div>
          </div>
        </section>
      </div>
      <div class="right">
        <div class="stagebox">
          <AssemblySym v-if="symbolic" :digits="digits" :progress="progress" :ref11="{ fb: refTrace?.B ?? 25, M: refTrace?.M ?? 26 }" />
          <AssemblyStage v-else-if="selected" :trace="selected" :progress="progress" />
        </div>
      </div>
    </div>

    <footer class="end">
      Driven entirely by <code>metrics/traces.json</code> (real runs of <code>core/trace.py</code>) and formula-only <code>scaling.ts</code> — no solver runs in your browser.
    </footer>
  </div>
</template>

<style scoped>
.algo { display: flex; flex-direction: column; }
.topbar { position: sticky; top: 0; z-index: 20; background: color-mix(in srgb, var(--bg) 88%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border-soft); padding: 8px 2px 6px; display: flex; flex-direction: column; gap: 7px; }
.bar-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.brand { font-weight: 750; font-size: 14px; letter-spacing: -.01em; } .brand-sub { color: var(--text-faint); font-weight: 500; }
.pills { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.pills button { font-family: var(--font-mono); font-size: 12px; padding: 4px 11px; border-radius: 999px; border: 1px solid var(--border); background: var(--panel); color: var(--text-dim); cursor: pointer; }
.pills button.active { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
.pills button.sym.active { border-color: var(--c3); background: var(--c3); color: #fff; }
.divider { width: 1px; height: 18px; background: var(--border); margin: 0 3px; }
.digctl { display: flex; align-items: center; gap: 8px; margin-left: auto; } .digctl input { width: 130px; } .digctl .mono { font-family: var(--font-mono); font-size: 12px; color: var(--text-dim); }
.rail { display: flex; align-items: center; gap: 0; }
.station { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px; background: none; border: none; cursor: pointer; padding: 2px 0; position: relative; }
.station::before { content: ""; position: absolute; top: 6px; left: -50%; width: 100%; height: 2px; background: var(--border); z-index: 0; }
.station:first-child::before { display: none; }
.station.on::before { background: var(--accent); }
.station .node { width: 11px; height: 11px; border-radius: 999px; background: var(--border); border: 2px solid var(--bg); position: relative; z-index: 1; transition: background .2s, transform .2s; }
.station.on .node { background: var(--accent); }
.station.cur .node { background: var(--accent); transform: scale(1.45); box-shadow: 0 0 0 4px var(--accent-soft); }
.slab { font-family: var(--font-mono); font-size: 10.5px; color: var(--text-faint); } .station.cur .slab { color: var(--text); font-weight: 650; }
.scrolly { position: relative; display: grid; grid-template-columns: 38% 62%; gap: 24px; }
@media (max-width: 820px) { .scrolly { grid-template-columns: 1fr; } .right { display: none; } }
.left { display: flex; flex-direction: column; }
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
.right { position: sticky; top: 92px; height: calc(100vh - 104px); }
.stagebox { height: 100%; border: 1px solid var(--border-soft); border-radius: 18px; background: var(--bg-elev); box-shadow: 0 1px 3px rgba(0,0,0,.04); overflow: hidden; }
.card { margin: 40px auto; max-width: 560px; } .card.err { border-color: var(--fail); color: var(--fail); padding: 16px; }
.end { text-align: center; color: var(--text-faint); font-size: 12.5px; line-height: 1.7; padding: 30px 20px 10px; }
</style>
