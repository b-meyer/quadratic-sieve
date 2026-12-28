<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, nextTick, onBeforeUnmount, onMounted, onUpdated, ref, watch } from 'vue';
import AssemblyN from '@/components/algo/AssemblyN.vue';
import AssemblyStage from '@/components/algo/AssemblyStage.vue';
import { paceFor, paceNFor } from '@/lib/pacing';
import { fmtInt, TRACES, traceById } from '@/lib/trace';
import { SITE } from '@/site';
import { useMode } from '@/useModes';

const props = defineProps<{
  traceId?: string;
  symbolic?: boolean;
}>();

const detailed = useMode('detailed');

const traces = TRACES;
const symbolic = computed(() => Boolean(props.symbolic));
const selected = computed(() => (symbolic.value ? null : traceById(props.traceId)));

const traceRoute = (n: string) => '/algorithm/' + n;

useHead(() => ({
  title: symbolic.value
    ? `Algorithm (N) · ${SITE.name}`
    : selected.value
      ? `Algorithm (${fmtInt(selected.value.n)}) · ${SITE.name}`
      : `Algorithm · ${SITE.name}`,
  meta: [
    {
      name: 'description',
      content:
        'Scroll-driven walkthrough of the Quadratic Sieve, replayed from real traces of the Python implementation.',
    },
  ],
}));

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
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  onScroll();
  if (barEl.value && typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => {
      barH.value = Math.ceil(barEl.value?.getBoundingClientRect().height ?? 80);
    });
    ro.observe(barEl.value);
  }
});
// A Detailed card taller than the pinned stage (e.g. the sieve step at 1440x900) is scaled down just enough to fit,
// so it can still be centred beside the stage without running off the bottom of the viewport.
function fitCards() {
  const stage = scrolly.value?.querySelector<HTMLElement>('[data-stagebox]');
  const pins = scrolly.value?.querySelectorAll<HTMLElement>('[data-beat-pin]') ?? [];
  const sh = stage?.getBoundingClientRect().height ?? 0;
  for (const pin of pins) {
    const card = pin.querySelector<HTMLElement>('[data-beat-in]');
    if (!card) continue;
    const h = card.offsetHeight;
    const fit = sh > 0 && h > sh && window.innerWidth > 820 ? sh / h : 1;
    pin.style.setProperty('--fit', fit < 1 ? fit.toFixed(4) : '1');
  }
}
onMounted(() => {
  fitCards();
  window.addEventListener('resize', fitCards);
});
onUpdated(() => fitCards());
onBeforeUnmount(() => {
  ro?.disconnect();
  window.removeEventListener('resize', fitCards);
  window.removeEventListener('scroll', onScroll);
  window.removeEventListener('resize', onScroll);
});

const STATIONS = ['N', 'B', 'B×M', 'Fill', 'GF(2)', 'p×q'];
// Each beat's scroll runway (vh) comes from lib/pacing: ramps (the state animates) alternate with holds (a "notch" where the
// state sits perfectly still to be read). Heights scale with the trace — rows to fill, elimination steps, recipes tried.
// Normal mode shortens every ramp and hold (NORMAL_SCALE in lib/pacing); Detailed keeps the full reading runway.
const pace = computed(() =>
  symbolic.value || !selected.value
    ? paceNFor(detailed.active)
    : paceFor(selected.value, detailed.active),
);
// Keep the stage on the same moment when Detailed is toggled: the runway length changes, so re-map the scroll offset to
// the progress the reader was at (beat fractions are identical in both modes).
watch(
  () => detailed.active,
  async () => {
    const p = progress.value;
    const atTop = window.scrollY <= 4;
    await nextTick();
    fitCards();
    requestAnimationFrame(() => {
      // At the very top stay there: progress 0 maps to the scrolly container's top (~136px down), not the page top.
      if (atTop) {
        window.scrollTo({ top: 0, behavior: 'auto' });
        onScroll();
        return;
      }
      const el = scrolly.value;
      if (!el) return;
      const dist = el.offsetHeight - window.innerHeight;
      const top = window.scrollY + el.getBoundingClientRect().top;
      window.scrollTo({ top: top + p * dist, behavior: 'auto' });
      onScroll();
    });
  },
);
const beatVh = computed<number[]>(() => pace.value.vh);
const thNum = computed<number[]>(() => {
  const h = beatVh.value;
  const total = h.reduce((a, b) => a + b, 0);
  const D = Math.max(1, total - 100);
  let cum = 0;
  return h.map((x) => {
    const v = Math.max(0, Math.min(1, (cum - 50) / D));
    cum += x;
    return v;
  });
});
const TH = computed(() => thNum.value);
const stageTh = computed<number[]>(() => [...thNum.value, 1]);
const activeBeat = computed(() => {
  let a = 0;
  for (let i = 0; i < TH.value.length; i++) if (progress.value >= TH.value[i] - 0.001) a = i;
  return a;
});
function scrollToProgress(p: number) {
  const el = scrolly.value;
  if (!el) return;
  const dist = el.offsetHeight - window.innerHeight;
  const top = window.scrollY + el.getBoundingClientRect().top;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: top + p * dist, behavior: reduce ? 'auto' : 'smooth' });
}
// scroll notches: the readable plateaus of every beat, as tick marks on the rail (click = jump straight to that hold)
const notches = computed(() => {
  const th = stageTh.value,
    out: { k: number; p: number; x: number; label: string }[] = [];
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
  scrollToProgress(
    thNum.value[i] + (first ? first.f : 0.5) * (stageTh.value[i + 1] - thNum.value[i]),
  );
}

const CTAGS: Record<string, string> = {
  why: 'why it works',
  v2: 'spec v2 · built',
  v3: 'spec v3 · built',
  next: 'phase 5 · not built yet',
};
const ctag = (k: string) => CTAGS[k] ?? 'optimization';
interface Beat {
  station: string;
  eyebrow: string;
  title: string;
  body: string;
  /**
   * One-line caption for Normal mode (no callouts, no scale note)
   */
  brief: string;
  callout?: { k: string; t: string };
  callouts?: { k: string; t: string }[];
  scale?: string;
}
const beats: Beat[] = [
  {
    station: 'N',
    eyebrow: 'The target',
    title: 'A number enters the line',
    brief:
      'A semiprime <b>N = p × q</b> enters. The sieve never divides N — it builds a <b>difference of squares</b> X² ≡ Y² (mod N) and splits N with a gcd.',
    body: 'We are handed a semiprime <b>N = p × q</b> and want its two prime factors. Trial division would take about √N steps — hopeless past a handful of digits. The Quadratic Sieve never divides N. Instead it manufactures a <b>difference of squares</b> X² ≡ Y² (mod N), because then gcd(X − Y, N) is very likely a real factor.',
    callouts: [
      {
        k: 'why',
        t: 'Where the squares agree, gcd(X − Y, N) is very likely a real factor — and every language on <b>main</b> runs the same Spec v3 pipeline to find them.',
      },
      {
        k: 'v3',
        t: 'This small interactive trace replays the core <b>single-polynomial</b> pipeline (Q(x) = x² − N marching up from ⌈√N⌉). Spec v3 keeps the same seven stages but scales them with <b>SIQS</b> centered polynomials, <b>1LP</b> partial pairing and a <b>uint8</b> byte sieve — see the symbolic <b>N</b> walkthrough.',
      },
    ],
  },
  {
    station: 'B',
    eyebrow: 'Step 1 · factor base',
    title: 'N ⇒ f(N) = B primes',
    brief:
      'Pick the <b>factor base</b>: the small primes a candidate may factor over. Primes with <b>(N/p) ≠ +1</b> can never divide x² − N, so about half are dropped.',
    body: 'We pick a <b>factor base</b>: the small primes a candidate is allowed to factor over. A number that splits completely over them is <b>B-smooth</b>. A prime <b>p</b> can only divide x² − N when N is a quadratic residue mod p, i.e. the Legendre symbol <b>(N/p) = +1</b> (plus 2). Primes that fail are dropped — about half of them — so every column pulls its weight.',
    callouts: [
      {
        k: 'v2',
        t: 'Quadratic-residue filter: keep only (N/p) = +1. It halves the columns and makes the matrix ~8× cheaper to reduce. The bound itself is B = max(30, ⌈exp(½·√(ln N · ln ln N))⌉).',
      },
      {
        k: 'v3',
        t: 'Sign row: FB[0] = −1 records the sign of Q(x) (negative values are common inside the centered interval [−M, M]), so |FB| = primes + 1.',
      },
    ],
    scale: 'B grows sub-exponentially: ≈ 7 primes at 5 digits, 126 at 20, a few thousand at 50.',
  },
  {
    station: 'B×M',
    eyebrow: 'Step 2 · the matrix',
    title: 'Open the B × M matrix',
    brief:
      'The primes extrude into an empty <b>B × M</b> matrix — one column per prime, one row per smooth relation. <b>M = |FB| + 1</b> rows guarantee a dependency.',
    body: 'The row of primes extrudes downward into an empty <b>B × M</b> matrix: one column per prime, one row per smooth relation we are about to find. We aim for <b>M = |FB| + 1</b> rows — strictly more rows than columns, which is exactly what forces a linear dependency later.',
    callouts: [
      {
        k: 'why',
        t: 'In the trace, starting at x = ⌈√N⌉ keeps Q(x) = x² − N small and smooth-friendly; every batch marches further right.',
      },
      {
        k: 'v3',
        t: 'Spec v3 sieves each SIQS polynomial over the centered window <b>x ∈ [−M, M]</b> (M = 2,048 … 65,536 by bit length). A = ∏ of s factor-base primes is chosen deterministically near √(2N)/M, and 2^(s−1) values of B per A come from Contini Gray-code steps.',
      },
    ],
    scale:
      'The matrix stays near-square (M = |FB| + 1) at every scale — only the cell count explodes.',
  },
  {
    station: 'Fill',
    eyebrow: 'Step 3 · the sieve',
    title: 'Sieve in batches, fill the rows',
    brief:
      'x marches up from ⌈√N⌉; each <b>B-smooth</b> Q(x) = x² − N drops into the next empty row as its prime-exponent vector.',
    body: 'For x = ⌈√N⌉, ⌈√N⌉+1, … we test whether Q(x) = x² − N is B-smooth. A real sieve solves x² ≡ N (mod p) once per prime with <b>Tonelli–Shanks</b>, then strides the window adding <b>log p</b> — divisions become cheap additions. Each smooth hit drops into the next empty row as its prime-exponent vector.',
    callouts: [
      {
        k: 'v2',
        t: 'Log-sieve + Tonelli–Shanks: only the few positions whose log-sum nearly reaches the threshold are ever trial-factored.',
      },
      {
        k: 'v3',
        t: 'SIQS: each polynomial is Q_poly(x) = A·x² + 2·B·x + C with (A·x + B)² ≡ A·Q_poly(x) (mod N), so |Q_poly| stays near M·√(N/2) instead of growing with x. Gray-code B changes update every root in O(1) per prime.',
      },
      {
        k: 'v3',
        t: 'Byte sieve: the accumulator is <b>uint8</b> (byte[] / bytearray), 4× denser in L1/L2 cache. LOG_SCALE = 2, stepping to 1 once log₂(q_ref) ≥ 115 (~62 digits) to avoid uint8 overflow. When s &gt; 0 and B ≥ 500, primes p ≤ 29 are skipped in the inner sieve and root-update loops (still trial-divided on every hit).',
      },
      {
        k: 'v3',
        t: '1LP: a hit whose cofactor c satisfies 1 &lt; c ≤ min(B², 30·B) is kept as a partial; two partials sharing the same c combine into one full relation (c rides into Y).',
      },
    ],
    scale:
      'Smooth hits get rarer as N grows, so more polynomials are sieved rather than one interval stretching further.',
  },
  {
    station: 'GF(2)',
    eyebrow: 'Step 4 · linear algebra',
    title: 'Reduce over GF(2)',
    brief:
      'Only exponent <b>parity</b> matters: the matrix flips to 0/1 and elimination by XOR finds the null-space <b>recipes</b>.',
    body: "A product of Q's is a perfect square exactly when every prime's total exponent is <b>even</b>. So only each exponent's <b>parity</b> matters: the matrix flips to 0/1 and multiplication becomes XOR over <b>GF(2)</b>. Gaussian elimination sweeps column by column, sorting them into <b>pivot</b> and <b>free</b> columns; each free column is one null-space vector — a recipe of rows that XOR to zero.",
    callouts: [
      {
        k: 'why',
        t: 'Rank–nullity: with more relations than columns the nullity is ≥ 1, so a dependency must exist. A little margin gives several.',
      },
      {
        k: 'v2',
        t: 'Built today: dense, online Gaussian elimination on bit-packed uint64 rows (64 columns per XOR), reporting dependencies as they appear. The sign bit (row 0) is one of the columns.',
      },
      {
        k: 'next',
        t: 'Not built yet (Phase 5): sparse matrix filtering (Structured Gauss) and Block Lanczos / Wiedemann, which matter once |FB| reaches ~10⁵ columns.',
      },
    ],
    scale: 'Dense elimination is O(|FB|³) — instant at the sizes solved today.',
  },
  {
    station: 'p×q',
    eyebrow: 'Step 5 · the payoff',
    title: 'The magic trick → p × q',
    brief:
      'Each recipe lights rows that multiply to <b>X² ≡ Y² (mod N)</b>. A non-trivial gcd(X − Y, N) splits N into <b>p × q</b>.',
    body: "The grid does not move: primes down the side, each relation's real <b>x</b> on its column. The reduced GF(2) matrix stays put as the <b>key</b>; each recipe lights a few solution <b>columns</b>, which reveal their real exponents (the parity bit sits in the corner). Those x's multiply to <b>X</b>, and each <b>prime row</b> sums to an even number whose half becomes that prime's exponent in <b>Y</b>, with <b>X² ≡ Y² (mod N)</b>. Then gcd(X − Y, N) either returns 1 or N (a <b>trivial</b> miss) or a real factor. We rapidly step the precomputed recipes until one splits — and N falls open into p × q.",
    callouts: [
      {
        k: 'v2',
        t: 'About half of recipes are trivial; with k null-space vectors the chance all fail is ≈ 2⁻ᵏ. gcd itself is O(log N) — microseconds even at 50 digits.',
      },
      {
        k: 'v3',
        t: "Spec v3: X = ∏ (A·x + B) over the recipe (mod N), and Y also multiplies in each combined relation's large prime c. The sign row's exponent sum is even, so (−1) drops out.",
      },
    ],
    scale:
      'Same four moves at every size: smooth squares → parity matrix → null space → difference of squares → gcd.',
  },
];

const nBeats: Beat[] = [
  {
    station: 'N',
    eyebrow: 'The target',
    title: 'Guard, then choose QS',
    brief:
      'Short-circuit the easy cases, then start the Spec v3 sieve on the balanced <b>N = p × q</b>.',
    body: 'Short-circuit the easy cases, then start the Spec v3 sieve. A balanced <b>N = p × q</b> of 20–110 digits is Quadratic Sieve territory.',
    callouts: [
      {
        k: 'v2',
        t: 'Guards, in order: reject N &lt; 2, Miller–Rabin (prime ⇒ stop), even N ⇒ (2, N/2), trial-divide primes &lt; 100, perfect-square test r² = N.',
      },
      {
        k: 'why',
        t: 'ECM wins only when a factor is small (≲ 40 digits); NFS overtakes QS beyond ~110 digits.',
      },
    ],
  },
  {
    station: 'B',
    eyebrow: 'Step 1 · factor base',
    title: 'N ⇒ B primes, filtered',
    brief: 'Pick the smoothness bound <b>B</b> and keep only primes where N is a square mod p.',
    body: 'Pick the smoothness bound <b>B = max(30, ⌈L(N)^(1/√2)⌉)</b> and keep only primes where N is a square mod p.',
    callouts: [
      {
        k: 'why',
        t: 'Legendre symbol (N/p) = +1 (Euler criterion): the other half can never divide a quadratic residue — half the columns.',
      },
      {
        k: 'v2',
        t: 'Tonelli–Shanks gives both roots t_p, −t_p of t² ≡ N (mod p) once per prime; every later SIQS root is derived from them.',
      },
      {
        k: 'v3',
        t: 'Sign row FB[0] = −1: Q_poly(x) can be negative for x ∈ [−M, M], so the sign is tracked as an extra column. |FB| = primes + 1.',
      },
    ],
  },
  {
    station: 'B×M',
    eyebrow: 'Step 2 · interval & polynomials',
    title: 'Open the B × M matrix',
    brief:
      'One column per factor-base row, one row per relation: <b>M = |FB| + k</b> rows, each SIQS polynomial sieved over <b>x ∈ [−M, M]</b>.',
    body: 'One column per factor-base row, one row per relation: aim for <b>M = |FB| + k</b> rows so a dependency must exist. Each SIQS polynomial is sieved over <b>x ∈ [−M, M]</b>.',
    callouts: [
      {
        k: 'v3',
        t: 'SIQS: Q_poly(x) = A·x² + 2·B·x + C with C = (B² − N)/A and (A·x + B)² ≡ A·Q_poly(x) (mod N), so |Q_poly| stays near M·√(N/2) instead of growing with x.',
      },
      {
        k: 'v3',
        t: 'Self-initializing: A is a deterministic product of s factor-base primes near √(2N)/M; Contini Gray-code steps give 2^(s−1) values of B per A, updating each root in O(1) per prime without redoing Tonelli–Shanks.',
      },
    ],
  },
  {
    station: 'Fill',
    eyebrow: 'Step 3 · the sieve',
    title: 'Sieve, then flow into rows',
    brief:
      'Each prime strides the window <i>adding log p</i>. Positions that reach the threshold are trial-divided and flow into the next row.',
    body: 'Each prime strides the window <i>adding log p</i> — no division. Positions that reach the threshold are trial-divided and flow into the next row, full or partial.',
    callouts: [
      {
        k: 'v3',
        t: 'Byte log-sieve: uint8 accumulator (byte[] / bytearray), 4× smaller than int[] for L1/L2 cache. LOG_SCALE = 2, stepping to 1 at log₂(q_ref) ≥ 115 (~62 digits) to prevent uint8 overflow. Only positions at or above the threshold are verified exactly.',
      },
      {
        k: 'v3',
        t: 'Small-prime skipping: once s &gt; 0 and B ≥ 500, primes p ≤ 29 are skipped in the inner sieve and Gray-code root-update loops; they are still trial-divided on every hit.',
      },
      {
        k: 'v3',
        t: '1LP (LP_MULTIPLIER = 30): cofactors 1 &lt; c ≤ min(B², 30·B) are kept as partials; two partials sharing the same c pair into one full relation, with c carried into Y.',
      },
      {
        k: 'next',
        t: 'Not built yet (Phase 5): 2LP cycles in the partial-relation graph, ECM / Pollard-rho cofactoring, and multi-threaded polynomial sieving.',
      },
    ],
  },
  {
    station: 'GF(2)',
    eyebrow: 'Step 4 · linear algebra',
    title: 'Reduce over GF(2)',
    brief:
      'Only exponent <b>parity</b> matters: the matrix flips to 0/1 and elimination by XOR finds the null-space <b>recipes</b>.',
    body: 'Only exponent parity matters. Rows are bit-packed and combined by XOR; <b>pivot</b> columns settle and each <b>free</b> column is a null-space recipe.',
    callouts: [
      {
        k: 'v2',
        t: 'Built today: dense, online Gaussian elimination on bit-packed uint64 rows — one XOR updates 64 columns at once.',
      },
      {
        k: 'next',
        t: 'Not built yet (Phase 5): Structured Gauss (drop singletons &amp; cliques) and sparse Block Lanczos / Wiedemann, ~O(B²) vs O(B³/64) dense.',
      },
    ],
  },
  {
    station: 'p×q',
    eyebrow: 'Step 5 · the payoff',
    title: 'Dependency → p × q',
    brief:
      'Each recipe gives X² ≡ Y² (mod N); the first non-trivial gcd(X − Y, N) turns green and locks <b>p × q = N</b>.',
    body: 'Each recipe gives X² ≡ Y² (mod N). Trivial <b>X ≡ ±Y</b> misses stay amber; the first non-trivial gcd(X − Y, N) turns green and locks <b>p × q = N</b>.',
    callouts: [
      {
        k: 'v3',
        t: "X = ∏ (A·x + B) mod N; Y = (∏ cofactors c) · ∏ p^(Σe/2) mod N, using each language's big-integer modular multiply. The sign row sums to an even exponent.",
      },
      { k: 'why', t: 'With k recipes all-trivial odds are ≈ 2⁻ᵏ, so we stop at the first split.' },
    ],
  },
];

const calloutBorder: Record<string, string> = {
  why: 'border-l-pass',
  v2: 'border-l-c3',
  v3: 'border-l-accent',
  next: 'border-l-faint border-l-dashed',
};
const calloutTagColor: Record<string, string> = {
  v3: 'text-accent',
  next: 'text-xfail',
};
</script>

<template>
  <div
    class="algo mx-[calc(50%-min(900px,50vw-28px))] -mb-72 flex flex-col"
    :style="{ '--bar-h': barH + 'px' }"
  >
    <div
      ref="barEl"
      class="border-line-soft sticky top-(--nav-h) z-30 flex flex-col gap-7 border-b bg-[color-mix(in_srgb,var(--color-bg)_88%,transparent)] px-2 pt-8 pb-6 backdrop-blur-[8px]"
    >
      <div class="flex flex-wrap items-center gap-12">
        <span class="text-14 font-[750] tracking-[-0.01em]"
          >Quadratic Sieve <span class="text-faint font-medium">· assembly line</span></span
        >
        <div
          v-if="traces.length"
          class="**:[a]:rounded-pill **:[a]:text-12 flex flex-wrap items-center gap-5 **:[a]:inline-flex **:[a]:cursor-pointer **:[a]:items-center **:[a]:border **:[a]:px-11 **:[a]:py-4 **:[a]:font-mono **:[a]:[line-height:normal] **:[a]:no-underline"
        >
          <RouterLink
            v-for="t in traces"
            :key="t.id"
            :to="traceRoute(t.n)"
            :class="
              !symbolic && t.id === selected?.id
                ? 'border-accent bg-accent-soft text-fg'
                : 'border-line bg-panel text-dim'
            "
            :aria-current="!symbolic && t.id === selected?.id ? 'page' : undefined"
          >
            {{ fmtInt(t.n) }}
          </RouterLink>
          <span class="bg-line mx-3 h-18 w-1"></span>
          <RouterLink
            to="/algorithm"
            :class="symbolic ? 'border-c3 bg-c3 text-white' : 'border-line bg-panel text-dim'"
            :aria-current="symbolic ? 'page' : undefined"
            title="The general-N walkthrough: algorithms and optimizations, abstract"
          >
            N
          </RouterLink>
        </div>
      </div>
      <div class="relative flex items-center gap-0" role="tablist" aria-label="pipeline stage">
        <div class="pointer-events-none absolute top-0 right-0 left-0 z-2 h-14">
          <button
            v-for="(n, i) in notches"
            :key="i"
            class="hover:after:bg-accent pointer-events-auto absolute top-2 -ml-4 h-10 w-9 cursor-pointer border-0 bg-transparent p-0 after:absolute after:top-2 after:left-4 after:h-6 after:w-[1.5px] after:rounded-[1px] after:transition-[background,opacity,height] after:duration-150 after:content-[''] hover:after:top-0 hover:after:h-10 hover:after:opacity-100"
            :class="
              progress >= n.p - 0.0005
                ? 'after:bg-accent after:opacity-90'
                : 'after:bg-faint after:opacity-55'
            "
            :style="{ left: n.x + '%' }"
            :title="n.label"
            @click="scrollToProgress(n.p)"
          ></button>
        </div>
        <button
          v-for="(s, i) in STATIONS"
          :key="s"
          class="relative flex flex-1 cursor-pointer flex-col items-center gap-3 border-0 bg-transparent px-0 py-2 before:absolute before:top-6 before:-left-1/2 before:z-0 before:h-2 before:w-full before:content-[''] first:before:hidden"
          :class="activeBeat >= i ? 'before:bg-accent' : 'before:bg-line'"
          @click="goStation(i)"
        >
          <span
            class="rounded-pill border-bg relative z-1 size-11 border-2 transition-[background,transform] duration-200"
            :class="
              activeBeat === i
                ? 'bg-accent scale-[1.45] shadow-[0_0_0_4px_var(--color-accent-soft)]'
                : activeBeat > i
                  ? 'bg-accent'
                  : 'bg-line'
            "
          ></span
          ><span
            class="font-mono text-[10.5px]"
            :class="activeBeat === i ? 'text-fg font-[650]' : 'text-faint'"
            >{{ s }}</span
          >
        </button>
      </div>
    </div>

    <div
      v-if="!selected && !symbolic"
      class="rounded-panel border-fail bg-panel text-fail mx-auto my-40 max-w-560 border p-16"
    >
      <div class="text-16 mb-2 font-semibold">Could not load metrics/traces.json</div>
      <div class="font-mono">no traces — generate with <code>python3 core/trace.py</code></div>
    </div>

    <div
      v-else
      ref="scrolly"
      class="relative grid grid-cols-[minmax(270px,30%)_minmax(0,1fr)] gap-22 pt-10 [--stage-top:calc(var(--nav-h)+var(--bar-h)+10px)] max-[821px]:grid-cols-1"
    >
      <div class="flex flex-col">
        <section
          v-for="(b, i) in symbolic ? nBeats : beats"
          :key="(symbolic ? 'n' : 'x') + b.station"
          class="block min-h-[88vh] px-4 pt-[calc((100vh-var(--stage-top)-12px)/2)] pb-0 [overflow-anchor:none] max-[821px]:!min-h-[70vh] max-[821px]:pt-[4vh]"
          :style="{ minHeight: beatVh[i] + 'vh' }"
        >
          <div
            data-beat-pin
            class="sticky top-[calc(var(--stage-top)+(100vh-var(--stage-top)-12px)/2)] h-0 max-[821px]:static max-[821px]:h-auto"
          >
            <div
              data-beat-in
              class="origin-left border-l-3 pl-16 transition-[opacity,transform] duration-[350ms] ease-in-out"
              :class="
                activeBeat === i
                  ? 'border-l-accent translate-y-[-50%] scale-[var(--fit,1)] opacity-100 max-[821px]:translate-y-0 max-[821px]:scale-100'
                  : 'translate-y-[calc(-50%+8px)] scale-[var(--fit,1)] border-l-transparent opacity-40 max-[821px]:translate-y-8 max-[821px]:scale-100'
              "
            >
              <div class="text-11 text-accent font-bold tracking-[0.1em] uppercase">
                {{ b.eyebrow }}
              </div>
              <h2 class="mt-6 mb-12 text-[clamp(20px,2vw,28px)] leading-[1.15] tracking-[-0.02em]">
                {{ b.title }}
              </h2>
              <p
                class="text-dim detail:hidden **:[b]:text-fg m-0 text-[14.5px] leading-[1.55]"
                v-html="b.brief"
              ></p>
              <p
                class="text-dim detail:block **:[b]:text-fg m-0 hidden text-[14.5px] leading-[1.7]"
                v-html="b.body"
              ></p>
              <div
                v-for="(c, ci) in b.callouts ?? (b.callout ? [b.callout] : [])"
                :key="ci"
                class="border-line-soft text-13 text-dim detail:flex mt-16 hidden flex-col gap-4 rounded-[12px] border border-l-3 px-14 py-11 leading-[1.55]"
                :class="calloutBorder[c.k]"
              >
                <span
                  class="text-10 font-bold tracking-[0.09em] uppercase"
                  :class="calloutTagColor[c.k] ?? 'text-faint'"
                  >{{ ctag(c.k) }}</span
                >
                <span v-html="c.t"></span>
              </div>
              <div v-if="b.scale" class="text-faint detail:block mt-14 hidden text-[12.5px]">
                <span class="text-c3 mr-5">↗</span> {{ b.scale }}
              </div>
            </div>
          </div>
        </section>
      </div>
      <div
        class="sticky top-(--stage-top) h-[calc(100vh-var(--stage-top)-12px)] max-[821px]:hidden"
      >
        <div
          data-stagebox
          class="border-line-soft bg-elev h-full overflow-hidden rounded-[18px] border shadow-[0_1px_3px_rgba(0,0,0,0.04)]"
        >
          <AssemblyN v-if="symbolic" :progress="progress" :th="stageTh" />
          <AssemblyStage
            v-else-if="selected"
            :trace="selected"
            :progress="progress"
            :th="stageTh"
          />
        </div>
      </div>
    </div>
  </div>
</template>
