<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AssemblyStage from "../components/algo/AssemblyStage.vue";
import AssemblyN from "../components/algo/AssemblyN.vue";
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
// numbered examples end exactly where the stage ends: hide the global footer so there is no scroll past the finale
const syncBody = () => document.body.classList.toggle("algo-numbered", !symbolic.value);
watch(symbolic, syncBody);
onMounted(syncBody);
onBeforeUnmount(() => {
  document.body.classList.remove("algo-numbered");
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onScroll);
});

const STATIONS = ["N", "B", "B×M", "Fill", "GF(2)", "p×q"];
// N tab keeps its original fixed beat thresholds.
const TH_N = [0, 0.14, 0.3, 0.44, 0.68, 0.84];
const MID_N = [0.05, 0.22, 0.37, 0.56, 0.76, 0.93];
// Numbered examples: each beat's scroll runway (in vh) follows how much there is to watch —
// rows to fill in beat 3, elimination steps in beat 4, recipes tried in beat 5.
const beatVh = computed<number[]>(() => {
  const t = selected.value;
  if (!t) return [120, 150, 150, 300, 400, 260];
  const units = t.elimination.steps.reduce((a, s) => a + (s.pivot_row >= 0 ? 1 : 0.35), 0);
  const recipes = t.square_pairs.filter((q) => q.basis.length === 1);
  const first = t.first_split_dep;
  const wi = Math.max(0, recipes.findIndex((q) => q.dep_index === first));
  // past ~40 rows / pivot units the pace per step eases (dense heat-map matrices) so 18 digits stays scrollable
  const fillRows = 15 * Math.min(t.M, 40) + 7 * Math.max(0, t.M - 40);
  const eliU = Math.min(units, 40) + 0.55 * Math.max(0, units - 40);
  return [120, 150, 150, 150 + fillRows, Math.max(300, Math.round((18 * eliU) / 0.57)), 170 + (t.M > 40 ? 55 : 85) * (wi + 1)];
});
const thNum = computed<number[]>(() => {
  const h = beatVh.value;
  const total = h.reduce((a, b) => a + b, 0);
  const D = Math.max(1, total - 100);
  let cum = 0;
  return h.map((x) => { const v = Math.max(0, Math.min(1, (cum - 50) / D)); cum += x; return v; });
});
const TH = computed(() => (symbolic.value ? TH_N : thNum.value));
const MID = computed(() => {
  if (symbolic.value) return MID_N;
  const t = thNum.value;
  return t.map((a, i) => { const b = i < 5 ? t[i + 1] : 1; return i === 0 ? 0.02 : a + (b - a) * (i === 5 ? 0.35 : 0.55); });
});
const stageTh = computed<number[]>(() => [...thNum.value, 1]);
const activeBeat = computed(() => { let a = 0; for (let i = 0; i < TH.value.length; i++) if (progress.value >= TH.value[i] - 0.001) a = i; return a; });
function goStation(i: number) {
  const el = scrolly.value;
  if (!el) return;
  const dist = el.offsetHeight - window.innerHeight;
  const top = window.scrollY + el.getBoundingClientRect().top;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: top + MID.value[i] * dist, behavior: reduce ? "auto" : "smooth" });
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

interface NBeat { station: string; eyebrow: string; title: string; paras: string[]; bubbles: { icon: string; title: string; text: string }[] }
const nBeats: NBeat[] = [
  { station: "N", eyebrow: "The input", title: "Start with a big semiprime",
    paras: [
      "Pick any size between 20 and 50 digits — the slider in the bar above. Everything on the right is computed from that one number of digits, using closed-form formulas. Nothing is factored here; this tab is the <b>specification</b> of what the algorithm does at any size.",
      "The target is a <b>semiprime</b> N = p × q. Brute force would try about √N divisors, which at 50 digits is 10²⁵ — hopeless. The Quadratic Sieve instead runs in <b>sub-exponential</b> time: slower than polynomial, far faster than √N. The curve on the right shows the gap opening up as digits grow.",
    ],
    bubbles: [
      { icon: "🧮", title: "Why bit length matters", text: "A d-digit number needs about 3.32·d bits. Everything later — matrix rows, sieve cells, gcd — is sized in 64-bit machine words." },
      { icon: "🛡️", title: "Cheap guards first", text: "Before any sieving: is N even, does a tiny prime divide it, is it a perfect square? Each is a one-line check that can finish the job instantly." },
      { icon: "📍", title: "Where the search starts", text: "s = ⌈√N⌉ is the smallest integer whose square exceeds N. Starting there keeps x² − N as small as it can possibly be, and small numbers are the ones that factor easily." },
    ] },
  { station: "B", eyebrow: "Step 1 · factor base", title: "Choose the small primes that matter",
    paras: [
      "We never try to factor N directly. We factor <i>lots of other numbers</i>, and keep the ones that break completely into small primes. The list of allowed primes is the <b>factor base</b>; how many it holds is called B.",
      "B follows a formula in N — it grows slowly, in the same sub-exponential way as the running time. Then comes the cleverest saving: a prime p can only ever divide x² − N if N is a <b>square modulo p</b>. Half of all primes fail that test, so we drop them before doing any work.",
    ],
    bubbles: [
      { icon: "⚖️", title: "The B trade-off", text: "Too few primes and almost nothing is smooth, so the search drags on. Too many and the matrix balloons. The formula picks the sweet spot; the right panel compares two exponents." },
      { icon: "✂️", title: "The Legendre test in plain words", text: "(N/p) = +1 means some number squared lands on N modulo p. If it is −1, no square ever can, so p could never appear in any candidate. Dropping it costs nothing." },
      { icon: "2️⃣", title: "Why 2 is special", text: "2 is always kept: it needs its own rule (N mod 8), and it is cheap and frequent, so it earns its column." },
    ] },
  { station: "B×M", eyebrow: "Step 2 · matrix & window", title: "Size the matrix and the search window",
    paras: [
      "Each smooth number we find becomes one <b>row</b> of a matrix; each prime in the base is one <b>column</b>. We want slightly more rows than columns — the small extra margin k guarantees that several dependencies exist, which gives us several chances to split N.",
      "How far must we search? That is decided by <b>smoothness probability</b>. The chance that a number of size Q is built only from primes below p<sub>max</sub> depends on the ratio u = ln Q / ln p<sub>max</sub>, and falls like u<sup>−u</sup> (Dickman's ρ). The window M is whatever makes the expected number of hits equal to the rows we need.",
    ],
    bubbles: [
      { icon: "🔁", title: "B versus M", text: "A bigger factor base lowers u, so more candidates are smooth — but the matrix grows with B². A bigger window gives more candidates but larger values, which are harder to factor. The two are balanced against each other." },
      { icon: "🎯", title: "Why Q(x) is small near √N", text: "Q(x) = (s+i)² − N ≈ 2i√N grows only linearly in i. Below √N the square is smaller than N and gives a useless trivial pair (X = Y)." },
      { icon: "📦", title: "Honest sizes", text: "The inset shows the 11-digit matrix from the numbered examples at true scale — a speck inside the rectangle you would need at this size." },
    ] },
  { station: "Fill", eyebrow: "Step 3 · the sieve", title: "Find smooth numbers without dividing",
    paras: [
      "Dividing every candidate by every prime is wasteful. A <b>sieve</b> flips it around: for each prime p, work out once <i>where</i> in the window p divides x² − N, then jump along the window in steps of p.",
      "Finding those starting positions means solving x² ≡ N (mod p) — a square root modulo a prime, done fast by <b>Tonelli–Shanks</b>. Each prime has exactly two roots. Instead of multiplying, the sieve <i>adds</i> log p into an array; a position whose total reaches log Q(x) has been hit by enough primes to be smooth. Only those few positions are verified by real division.",
    ],
    bubbles: [
      { icon: "➕", title: "Adding logs instead of dividing", text: "Multiplying primes becomes adding their logs, and an addition into a byte array is far cheaper than a big-integer division." },
      { icon: "🧠", title: "Cache-sized blocks", text: "The window is cut into blocks that fit in the processor's L1 cache, so each prime's stride stays in fast memory instead of thrashing RAM." },
      { icon: "🔎", title: "Verify only winners", text: "Rounding means the sieve is approximate, so a small slack is allowed. Every flagged position is double-checked exactly — nothing wrong ever reaches the matrix." },
    ] },
  { station: "GF(2)", eyebrow: "Step 4 · linear algebra", title: "Turn parity into a null space",
    paras: [
      "A product of numbers is a perfect square exactly when every prime appears an <b>even</b> number of times. So only each exponent's parity matters, and the matrix becomes zeros and ones where addition is XOR — arithmetic over the two-element field GF(2).",
      "Because bits pack 64 to a machine word, one XOR instruction updates 64 columns at once. Gaussian elimination sorts the columns into <b>pivot</b> columns and <b>free</b> columns; every free column yields a null-space vector — a recipe of rows whose parities cancel to zero.",
    ],
    bubbles: [
      { icon: "🧱", title: "Why more rows than columns", text: "Rank is at most the number of primes. With R = |FB| + k rows, nullity is at least k — so at least k independent recipes are guaranteed to exist." },
      { icon: "⚡", title: "Dense now, sparse later", text: "Elimination costs about |FB|³/64 word operations — trivial at these sizes. Only at hundreds of thousands of columns do real implementations switch to sparse methods (Block Lanczos, Wiedemann)." },
      { icon: "🪶", title: "Rows are light", text: "Each row has only a handful of ones (roughly ln ln N), which is exactly the structure sparse solvers exploit." },
    ] },
  { station: "p×q", eyebrow: "Step 5 · the payoff", title: "Turn a recipe into a factor",
    paras: [
      "Each recipe multiplies its chosen rows together. The x values give <b>X</b>; the even exponent totals, halved, give <b>Y</b>. Both are reduced modulo N as we go, so numbers never grow beyond the size of N. By construction, X² ≡ Y² (mod N).",
      "That means N divides (X − Y)(X + Y), without necessarily dividing either one. A single <b>gcd</b> then pulls out a factor — unless the pair is trivial. For a semiprime a random recipe is trivial about half the time, so the algorithm tries recipes in order and <b>stops at the very first non-trivial split</b>.",
    ],
    bubbles: [
      { icon: "🎲", title: "Odds improve exponentially", text: "With k independent recipes, the chance every one is trivial is at most 2⁻ᵏ. A margin of 10 extra rows already gives over 99.9% success." },
      { icon: "⏱️", title: "The finish is instant", text: "The gcd uses Euclid's algorithm, whose cost grows with the number of digits, not the size of the matrix. It takes microseconds even at 50 digits." },
      { icon: "🛑", title: "Halt on the answer", text: "As soon as gcd(X − Y, N) is neither 1 nor N, we have p and q = N/p. No further recipes are examined." },
    ] },
];
</script>

<template>
  <div class="algo" :class="{ wide: !symbolic }">
    <div class="topbar">
      <div class="bar-row">
        <span class="brand">Quadratic Sieve <span class="brand-sub">· assembly line</span></span>
        <div class="pills" v-if="traces.length">
          <button v-for="t in traces" :key="t.id" :class="{ active: !symbolic && t.id === selected?.id }" @click="pickExact(t.id)">{{ fmtInt(t.n) }}</button>
          <span class="divider"></span>
          <button class="sym" :class="{ active: symbolic }" @click="pickSym()" title="The general-N technical walkthrough (20–50 digits)">N</button>
        </div>
        <div class="digctl" v-if="symbolic">
          <button v-for="t in [20, 30, 40, 50]" :key="t" class="tick" :class="{ on: digits === t }" @click="digits = t; sync()">{{ t }}</button>
          <input type="range" min="20" max="50" step="1" :value="digits" @input="digits = Number(($event.target as HTMLInputElement).value); sync()" aria-label="digits" />
          <span class="mono">d = {{ digits }}</span>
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

    <div v-else class="scrolly" :class="{ numbered: !symbolic }" ref="scrolly">
      <div class="left">
        <template v-if="symbolic">
          <section v-for="(b, i) in nBeats" :key="'n' + b.station" class="beat n" :class="{ active: activeBeat === i }">
            <div class="beat-in">
              <div class="eyebrow">{{ b.eyebrow }}</div>
              <h2>{{ b.title }}</h2>
              <p v-for="(t, k) in b.paras" :key="k" class="body" v-html="t"></p>
              <div class="bubbles">
                <div v-for="bb in b.bubbles" :key="bb.title" class="bubble"><span class="bi">{{ bb.icon }}</span><div><b>{{ bb.title }}</b><span>{{ bb.text }}</span></div></div>
              </div>
            </div>
          </section>
        </template>
        <template v-else>
        <section v-for="(b, i) in beats" :key="b.station" class="beat numbered" :class="{ active: activeBeat === i }" :style="{ minHeight: beatVh[i] + 'vh' }">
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
        </template>
      </div>
      <div class="right">
        <div class="stagebox">
          <AssemblyN v-if="symbolic" :digits="digits" :progress="progress" :ref11="{ fb: refTrace?.B ?? 25, M: refTrace?.M ?? 26 }" />
          <AssemblyStage v-else-if="selected" :trace="selected" :progress="progress" :th="stageTh" />
        </div>
      </div>
    </div>

    <footer v-if="symbolic" class="end">
      Driven entirely by <code>metrics/traces.json</code> (real runs of <code>core/trace.py</code>) and formula-only <code>scaling.ts</code> — no solver runs in your browser.
    </footer>
  </div>
</template>

<style scoped>
.algo { display: flex; flex-direction: column; }
:global(body.algo-numbered .foot) { display: none; }
.algo.wide { margin-inline: calc(50% - min(900px, 50vw - 28px)); margin-bottom: -72px; } /* cancel the shell's bottom padding: the page ends exactly when the stage finishes */
.topbar { position: sticky; top: 0; z-index: 20; background: color-mix(in srgb, var(--bg) 88%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border-soft); padding: 8px 2px 6px; display: flex; flex-direction: column; gap: 7px; }
.bar-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.brand { font-weight: 750; font-size: 14px; letter-spacing: -.01em; } .brand-sub { color: var(--text-faint); font-weight: 500; }
.pills { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.pills button { font-family: var(--font-mono); font-size: 12px; padding: 4px 11px; border-radius: 999px; border: 1px solid var(--border); background: var(--panel); color: var(--text-dim); cursor: pointer; }
.pills button.active { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
.pills button.sym.active { border-color: var(--c3); background: var(--c3); color: #fff; }
.divider { width: 1px; height: 18px; background: var(--border); margin: 0 3px; }
.digctl { display: flex; align-items: center; gap: 6px; margin-left: auto; } .digctl input { width: 110px; } .digctl .tick { font-family: var(--font-mono); font-size: 11px; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--border); background: var(--panel); color: var(--text-dim); cursor: pointer; } .digctl .tick.on { border-color: var(--c3); background: var(--c3); color: #fff; } .digctl .mono { font-family: var(--font-mono); font-size: 12px; color: var(--text-dim); }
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
.scrolly.numbered { grid-template-columns: minmax(270px, 30%) minmax(0, 1fr); gap: 22px; }
.beat.numbered { display: block; padding: 12vh 4px 0; }
.beat.numbered .beat-in { position: sticky; top: 20vh; }
.beat.numbered h2 { font-size: clamp(20px, 2vw, 28px); } .beat.numbered .body { font-size: 14.5px; }
@media (max-width: 820px) { .beat.numbered { min-height: 70vh !important; padding-top: 4vh; } .beat.numbered .beat-in { position: static; } }
.beat { min-height: 88vh; display: flex; align-items: center; padding: 20px 4px; }
.beat-in { opacity: .4; transform: translateY(8px); transition: opacity .35s ease, transform .35s ease; border-left: 3px solid transparent; padding-left: 16px; }
.beat.active .beat-in { opacity: 1; transform: none; border-left-color: var(--accent); }
.eyebrow { font-size: 11px; text-transform: uppercase; letter-spacing: .1em; color: var(--accent); font-weight: 700; }
h2 { font-size: clamp(22px, 2.4vw, 30px); letter-spacing: -.02em; margin: 6px 0 12px; line-height: 1.15; }
.body { font-size: 15px; line-height: 1.7; color: var(--text-dim); margin: 0; } .body :deep(b) { color: var(--text); }
.beat.n { min-height: 78vh; padding: 14px 4px; } .beat.n .body { margin-bottom: 10px; }
.bubbles { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; }
.bubble { display: flex; gap: 10px; align-items: flex-start; border: 1px solid var(--border-soft); border-radius: 14px; padding: 10px 13px; background: var(--bg-elev); box-shadow: 0 1px 2px rgba(0,0,0,.03); }
.bubble .bi { font-size: 17px; line-height: 1.3; } .bubble b { display: block; font-size: 13px; color: var(--text); margin-bottom: 1px; } .bubble span:not(.bi) { font-size: 12.5px; line-height: 1.55; color: var(--text-dim); }
.callout { margin-top: 16px; border-radius: 12px; padding: 11px 14px; font-size: 13px; line-height: 1.55; color: var(--text-dim); display: flex; flex-direction: column; gap: 4px; border: 1px solid var(--border-soft); }
.callout.why { border-left: 3px solid var(--pass); } .callout.v2 { border-left: 3px solid var(--c3); }
.ctag { font-size: 10px; text-transform: uppercase; letter-spacing: .09em; font-weight: 700; color: var(--text-faint); }
.scale { margin-top: 14px; font-size: 12.5px; color: var(--text-faint); } .sdot { color: var(--c3); margin-right: 5px; }
.right { position: sticky; top: 92px; height: calc(100vh - 104px); }
.stagebox { height: 100%; border: 1px solid var(--border-soft); border-radius: 18px; background: var(--bg-elev); box-shadow: 0 1px 3px rgba(0,0,0,.04); overflow: hidden; }
.card { margin: 40px auto; max-width: 560px; } .card.err { border-color: var(--fail); color: var(--fail); padding: 16px; }
.end { text-align: center; color: var(--text-faint); font-size: 12.5px; line-height: 1.7; padding: 30px 20px 10px; }
</style>
