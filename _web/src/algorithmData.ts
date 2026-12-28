/**
 * Algorithm page data: the six assembly-line stations, their explanation text, and the static stage
 * snapshot of each station for the default trace 119. Declared here, never fetched.
 */

/**
 * One station of the assembly line.
 */
export interface Station {
  /**
   * Route of the station page.
   */
  to:
    | '/algorithm'
    | '/algorithm/b'
    | '/algorithm/bxm'
    | '/algorithm/fill'
    | '/algorithm/gf2'
    | '/algorithm/pq';
  /**
   * Short label on the station rail.
   */
  label: string;
  /**
   * Which static stage drawing the station shows.
   */
  stage: 'n' | 'b' | 'bxm' | 'fill' | 'gf2' | 'pq';
  eyebrow: string;
  title: string;
  /**
   * Longer explanation shown in Detailed mode.
   */
  body: string;
  /**
   * One-line caption shown in Normal mode.
   */
  brief: string;
  callouts?: { k: string; t: string }[];
  scale?: string;
}

/**
 * Labels of the callout kinds.
 */
export const CTAGS: Record<string, string> = {
  why: 'why it works',
  v2: 'spec v2 · built',
  v3: 'spec v3 · built',
  next: 'phase 5 · not built yet',
};

/**
 * Trace pills of the assembly-line bar. The default trace 119 is selected; the pills are display
 * only.
 */
export const TRACE_PILLS = ['119', '99,301', '50,203,957', '10,002,200,057', '62,400,206,200,153'];

/**
 * Scroll notches of trace 119 on the current page, as positions (%) along the rail. Ticks up to
 * `done` are drawn as passed on that station.
 */
export const NOTCHES = [
  9.82, 15.97, 23.21, 29.55, 38.72, 48.15, 55.76, 61.19, 64.22, 67.25, 70.28, 72.6, 78.24, 82.86,
  85.15, 87.12, 90.63, 92.53, 93.63, 94.58, 95.39, 96.21, 97.79, 99.82,
];

const TEXT = [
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

const ROUTES = [
  { to: '/algorithm', label: 'N', stage: 'n', done: 1 },
  { to: '/algorithm/b', label: 'B', stage: 'b', done: 4 },
  { to: '/algorithm/bxm', label: 'B×M', stage: 'bxm', done: 6 },
  { to: '/algorithm/fill', label: 'Fill', stage: 'fill', done: 11 },
  { to: '/algorithm/gf2', label: 'GF(2)', stage: 'gf2', done: 16 },
  { to: '/algorithm/pq', label: 'p×q', stage: 'pq', done: 23 },
] as const;

/**
 * The six stations in pipeline order, with the index of the last rail tick drawn as passed.
 */
export const STATIONS: (Station & { done: number })[] = ROUTES.map((r, i) =>
  Object.assign({}, r, TEXT[i]),
);

/**
 * Default trace 119 as drawn by the static stages.
 */
export const TRACE = {
  n: '119',
  digits: 3,
  bits: 7,
  sqrt: '11',
  p: '7',
  q: '17',
  bound: 'trunc(1.25 * (e^sqrt(ln N * ln ln N))^(sqrt(2)/4))',
  /**
   * Factor base: prime, the symbol under it, and whether the quadratic-residue filter dropped it.
   */
  fb: [
    { p: 2, sym: '2', cut: false },
    { p: 3, sym: '−1', cut: true },
    { p: 5, sym: '+1', cut: false },
  ],
  /**
   * Smooth relations in sieve order: x, Q(x) and the exponent of each factor-base prime.
   */
  relations: [
    { x: '10', q: '100', exps: [2, 0, 2] },
    { x: '11', q: '2', exps: [1, 0, 0] },
    { x: '12', q: '25', exps: [0, 0, 2] },
    { x: '13', q: '50', exps: [1, 0, 2] },
  ],
  batches: [
    { name: 'Batch 1', range: 'x 10 … 10' },
    { name: 'Batch 2', range: 'x 11 … 11' },
    { name: 'Batch 3', range: 'x 12 … 12' },
    { name: 'Batch 4', range: 'x 13 … 13' },
  ],
  /**
   * Reduced GF(2) matrix after the transpose: primes down the side, relations across.
   */
  reduced: [
    [0, 1, 0, 1],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
  ],
  columns: [
    { r: 'r1', pivot: false },
    { r: 'r2', pivot: true },
    { r: 'r3', pivot: false },
    { r: 'r4', pivot: false },
  ],
  vectors: [
    { name: 'v1', chip: 'v1 · 2r', expr: '= r2 ⊕ r4' },
    { name: 'v2', chip: 'v2 · 1r', expr: '= r3' },
    { name: 'v3', chip: 'v3 · 1r', expr: '= r1' },
  ],
  /**
   * Winning recipe v1 = r2 ⊕ r4: the lit columns, row sums and halves.
   */
  recipe: {
    lit: [false, true, false, true],
    exponents: [
      [1, 1],
      [0, 0],
      [0, 2],
    ],
    sums: [2, 0, 2],
    halves: [1, 0, 1],
  },
};
