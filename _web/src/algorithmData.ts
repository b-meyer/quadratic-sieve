/**
 * Algorithm page data: the six tabs (one prerendered route each), the six assembly-line stations
 * every tab walks through, and the explanation beside each station. Declared here, never fetched.
 * The numbers each numbered tab shows are in algorithmTraces.ts.
 */

/**
 * The tabs in pill order: five real numbers, then the symbolic N. `notches` are the ticks along the
 * station rail as positions (%), taken from the current site's scroll pacing of that tab.
 */
export const TABS = [
  {
    to: '/algorithm',
    label: '119',
    notches: [
      9.8, 16, 23.2, 29.5, 38.7, 48.1, 55.8, 61.2, 64.2, 67.2, 70.3, 72.6, 78.2, 82.9, 85.1, 87.1,
      90.6, 92.5, 93.6, 94.6, 95.4, 96.2, 97.8, 99.8,
    ],
  },
  {
    to: '/algorithm/99301',
    label: '99,301',
    notches: [
      9.8, 16, 23.2, 29.3, 38.8, 48.4, 55.8, 59.8, 61.4, 63, 64.6, 66.2, 67.8, 69.4, 70.9, 72.5,
      73.7, 77.4, 80.8, 82.4, 88.3, 90.9, 92.2, 92.9, 93.5, 94, 94.5, 95.2, 96, 96.6, 97.1, 97.6,
      98.6, 99.9,
    ],
  },
  {
    to: '/algorithm/50203957',
    label: '50,203,957',
    notches: [
      9.8, 16, 23.2, 29, 38.8, 49.1, 56, 60.1, 61.9, 63.6, 65.4, 67.2, 69, 70.8, 72.6, 73.7, 75.8,
      76.8, 78.7, 79.4, 80.4, 81.9, 83.1, 84.2, 85.8, 87.4, 88.5, 89.8, 91.2, 92.2, 92.9, 93.5, 94,
      94.5, 95.2, 96, 96.6, 97.1, 97.6, 98.6, 99.9,
    ],
  },
  {
    to: '/algorithm/10002200057',
    label: '10,002,200,057',
    notches: [
      9.8, 16, 23.2, 28.2, 33, 39.2, 45.4, 50.9, 56.4, 60, 61.6, 63.3, 65, 66.6, 68.3, 70, 71.6, 73,
      74, 75.8, 76.7, 78.4, 79.1, 79.9, 81.7, 83.5, 85.4, 86.4, 87.1, 87.8, 88.5, 89.6, 91.3, 92.1,
      92.6, 93, 93.4, 93.7, 94.2, 94.8, 95.3, 95.6, 96, 96.5, 97.1, 97.5, 97.9, 98.3, 99, 99.9,
    ],
  },
  {
    to: '/algorithm/62400206200153',
    label: '62,400,206,200,153',
    notches: [
      9.8, 16, 23.2, 27.7, 32.7, 39.2, 46, 51.9, 56.7, 60.1, 61.8, 63.6, 65.3, 67, 68.8, 70.5, 72.3,
      73.4, 74.2, 75.8, 76.8, 78.2, 78.7, 80.8, 83.3, 85.5, 86.2, 87, 87.7, 88.4, 89.2, 89.8, 91.4,
      92, 92.4, 92.8, 93.1, 93.4, 93.8, 94.3, 94.6, 95, 95.3, 95.7, 96.1, 96.4, 96.6, 96.9, 97.2,
      97.6, 98, 98.3, 98.6, 99.2, 99.9,
    ],
  },
  {
    to: '/algorithm/n',
    label: 'N',
    notches: [
      9.1, 12.7, 15.7, 18.7, 22.7, 28.4, 31.1, 36.1, 45.8, 50.2, 54.9, 62.4, 65.8, 69.3, 72.7, 78,
      81.7, 85.6, 88, 90.6, 92.7, 93.6, 94.6, 95.7, 97.2, 99.3,
    ],
  },
] as const;

/**
 * The stations in pipeline order: anchor id on each tab's page, and label on the rail.
 */
export const STATIONS = [
  { id: 'target', label: 'N' },
  { id: 'base', label: 'B' },
  { id: 'matrix', label: 'B×M' },
  { id: 'fill', label: 'Fill' },
  { id: 'gf2', label: 'GF(2)' },
  { id: 'split', label: 'p×q' },
] as const;

/**
 * Labels of the callout kinds.
 */
export const CTAGS = {
  why: 'why it works',
  v2: 'spec v2 · built',
  v3: 'spec v3 · built',
  next: 'phase 5 · not built yet',
};

/**
 * The explanation beside one station.
 */
export interface Beat {
  eyebrow: string;
  title: string;
  /**
   * One-line caption shown in Normal mode.
   */
  brief: string;
  /**
   * Longer explanation shown in Detailed mode.
   */
  body: string;
  callouts?: { k: keyof typeof CTAGS; t: string }[];
  scale?: string;
}

/**
 * Explanations on the five numbered tabs, in station order.
 */
export const BEATS: Beat[] = [
  {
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

/**
 * Explanations on the symbolic N tab, in station order.
 */
export const N_BEATS: Beat[] = [
  {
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

/**
 * The made-up matrix and sieve block drawn on the symbolic N tab (no real numbers behind them).
 */
export const SCHEMATIC = {
  /**
   * Candidate primes: 1 = kept by the Legendre filter.
   */
  candidates: '1101001101010010110010100110',
  /**
   * Exponents, one string per relation and one digit per kept prime.
   */
  exponents: [
    '33000000000000',
    '00333200001000',
    '11000002000003',
    '00000000231010',
    '30000000020001',
    '20000010030000',
    '01022000000031',
    '00032010000020',
    '01000000100002',
    '30000000100022',
    '02101000030000',
    '00000001000013',
    '00010000013001',
    '00000220030000',
    '01030000030000',
  ],
  /**
   * Relations completed from a pair of 1LP partials.
   */
  partials: [3, 5, 8, 12, 13],
  /**
   * The same matrix reduced over GF(2), and its pivot columns.
   */
  reduced: [
    '10000100010101',
    '01000100010010',
    '00100000000101',
    '00010000000001',
    '00001000000100',
    '00000010010101',
    '00000001000100',
    '00000000100001',
    '00000000001101',
    '00000000000000',
    '00000000000000',
    '00000000000000',
    '00000000000000',
    '00000000000000',
    '00000000000000',
  ],
  pivots: [0, 1, 2, 3, 4, 6, 7, 8, 10],
  /**
   * Bar heights of one sieve block, and which bar reaches the threshold.
   */
  bars: [
    22.4, 35.6, 26.4, 35.2, 28.7, 16.7, 28.9, 19.6, 35.7, 25, 14.9, 21.9, 6.6, 29.8, 62, 22.2, 29.2,
    19.9, 35.1, 8.5, 26.8, 27.2, 28.3, 34.5, 12.2, 12.5,
  ],
  hit: 14,
  /**
   * Two bit-packed rows, as 8-bit words.
   */
  words: [
    ['11011100', '00100011', '00010101'],
    ['10010100', '00000000', '00100110'],
  ],
};
