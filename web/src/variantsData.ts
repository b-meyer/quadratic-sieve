// Variants and Logs data for the nested Variants pages (/variants, /variants/langs, /variants/logs).
// Declared here, not fetched: the tree structure and prose come from the current site's
// web/src/variants.ts, colours from its committed variant palette (web/src/runtimes.ts), conformance,
// counter parity and speed from metrics/runs.json + metrics/sweep.json (as web/src/variantStats.ts
// computes them), and the log entries from metrics/changelog.json. Display strings (times, dates,
// multipliers, collapsed summaries) are formatted ahead of time so the prerendered HTML matches the
// current site.

/**
 * Kind of tree node: the spec root, a shared implementation branch, a language, or a runtime
 * target.
 */
export type VariantKind = 'spec' | 'group' | 'impl' | 'target';

/**
 * Conformance, counter parity and speed of one runtime target.
 */
export interface VariantStats {
  pass: number;
  total: number;
  /**
   * Vectors whose 7 counters differ from the reference target (null = nothing to compare).
   */
  counterDiffs: number | null;
  compared: number;
  /**
   * Formatted geometric mean inner time, or null when not measured.
   */
  time: string | null;
  /**
   * Speed relative to the fastest target, formatted to 2 decimals.
   */
  mult: string | null;
}

/**
 * One node of the implementation-first inheritance tree, with its children nested.
 */
export interface Variant {
  id: string;
  kind: VariantKind;
  label: string;
  /**
   * Language families this node covers (filtering); empty for the root.
   */
  families: string[];
  /**
   * Shared = same source built / run differently; separate = its own implementation; port = a Spec
   * v3 port.
   */
  source: 'shared' | 'separate' | 'port';
  /**
   * Border and dot colour.
   */
  color: string;
  target?: string;
  headline?: boolean;
  badges: string[];
  /**
   * Language pills of a shared implementation branch.
   */
  langs?: { label: string; color: string }[];
  /**
   * Traits shared by every member of a branch.
   */
  shared?: string[];
  /**
   * Detailed-mode notes, split into bullet points.
   */
  notes: string[];
  /**
   * Descendant runtime count (nodes with children).
   */
  count?: number;
  /**
   * Collapsed summary line (nodes with children).
   */
  summary?: string;
  stats?: VariantStats;
  detail?: string;
  sourcePath?: string;
  build?: string;
  children?: Variant[];
}

/**
 * One language family summary card.
 */
export interface FamilySummary {
  key: string;
  label: string;
  count: number;
  pass: number;
  total: number;
  best: { key: string; time: string; mult: string } | null;
}

/**
 * One changelog entry.
 */
export interface LogEntry {
  id: string;
  category: 'algorithm' | 'language' | 'tooling';
  kind: string;
  title: string;
  summary: string;
  commit: string;
  specVersion: number | null;
  language: string | null;
  languageLabel: string | null;
  /**
   * Formatted timestamp (America/Chicago).
   */
  date: string;
  highlights: string[];
  metricsCommit: string | null;
}

/**
 * Language families, in summary-card and filter order.
 */
export const FAMILIES: FamilySummary[] = [
  {
    key: 'python',
    label: 'Python',
    count: 6,
    pass: 264,
    total: 264,
    best: {
      key: 'python-pypy3',
      time: '13.4 ms',
      mult: '10.87',
    },
  },
  {
    key: 'go',
    label: 'Go',
    count: 7,
    pass: 308,
    total: 308,
    best: {
      key: 'go-1.27-pgo',
      time: '8.5 ms',
      mult: '6.90',
    },
  },
  {
    key: 'js',
    label: 'JavaScript',
    count: 5,
    pass: 220,
    total: 220,
    best: {
      key: 'js-deno',
      time: '8.9 ms',
      mult: '7.21',
    },
  },
  {
    key: 'c',
    label: 'C',
    count: 3,
    pass: 132,
    total: 132,
    best: {
      key: 'c-clang',
      time: '1.2 ms',
      mult: '1.00',
    },
  },
  {
    key: 'rust',
    label: 'Rust',
    count: 4,
    pass: 176,
    total: 176,
    best: {
      key: 'rust-1.100-native',
      time: '2.5 ms',
      mult: '2.04',
    },
  },
  {
    key: 'csharp',
    label: 'C#',
    count: 8,
    pass: 352,
    total: 352,
    best: {
      key: 'csharp-net10-aot',
      time: '3.5 ms',
      mult: '2.82',
    },
  },
];

/**
 * Number of runtime targets in the tree.
 */
export const TOTAL_TARGETS = 33;

/**
 * The inheritance tree, rooted at Spec v3.
 */
export const VARIANTS: Variant = {
  id: 'spec-v3',
  kind: 'spec',
  label: 'Spec v3',
  families: [],
  source: 'port',
  color: 'var(--color-accent)',
  badges: ['SIQS', '1LP', 'uint8 byte sieve', 'Small-prime skipping'],
  notes: ['The common algorithm: SIQS + 1LP + uint8 byte sieve + small-prime skipping'],
  count: 33,
  summary: '33 runtimes · 1452/1452 · 1.00–56.19×',
  children: [
    {
      id: 'grp-python-style',
      kind: 'group',
      label: 'Python-style ports',
      families: ['python', 'go', 'js'],
      source: 'shared',
      color: 'var(--color-accent)',
      badges: [],
      langs: [
        {
          label: 'Python',
          color: '#286090',
        },
        {
          label: 'Go',
          color: '#11A8FA',
        },
        {
          label: 'JavaScript',
          color: '#F6BD1F',
        },
      ],
      shared: [
        'Scalar uint8 byte sieve + linear threshold scan',
        'Language big integer as GF(2) bitmask (pivot → bigint map)',
        'Primorial + gcd cofactor stripping',
        'Dense exponent lists',
        'dict/map 1LP hubs',
      ],
      notes: [
        'Go and JavaScript describe themselves as ports of langs/python',
        'all three share the same sieve, GF(2) and factoring structure and differ in language and big-integer type',
      ],
      count: 18,
      summary: '18 runtimes · 792/792 · 6.90–56.19×',
      children: [
        {
          id: 'python',
          kind: 'impl',
          label: 'Python',
          families: ['python'],
          source: 'port',
          color: '#286090',
          badges: ['Stdlib int', 'bytearray sieve', 'Stdlib only'],
          notes: [
            'Reference port: stdlib int as the big integer, bytearray sieve',
            'identical langs/python source on every Python runtime',
          ],
          count: 6,
          summary: '6 runtimes · 264/264 · 10.87–56.19×',
          sourcePath: 'langs/python',
          build: 'python -m qsp (no build step)',
          children: [
            {
              id: 'python-3.12',
              kind: 'target',
              label: 'CPython 3.12.16',
              families: ['python'],
              source: 'shared',
              color: '#1D445F',
              target: 'python-3.12',
              badges: ['Shared source', 'Runtime: CPython 3.12'],
              notes: ['CPython 3.12.16 (family reference runtime)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '64.4 ms',
                mult: '52.26',
              },
              detail: 'cpython 3.12.16',
            },
            {
              id: 'python-3.13',
              kind: 'target',
              label: 'CPython 3.13.18',
              families: ['python'],
              source: 'shared',
              color: '#225678',
              target: 'python-3.13',
              badges: ['Shared source', 'Runtime: CPython 3.13'],
              notes: ['CPython 3.13.18'],
              count: 1,
              summary: '1 runtime · 44/44 · 14.93×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '69.3 ms',
                mult: '56.19',
              },
              detail: 'cpython 3.13.18',
              children: [
                {
                  id: 'python-numpy',
                  kind: 'target',
                  label: 'NumPy vectorized (CPython 3.13.18)',
                  families: ['python'],
                  source: 'separate',
                  color: '#508EC5',
                  target: 'python-numpy',
                  badges: [
                    'Separate implementation',
                    'Library: NumPy',
                    'Vectorized sieve',
                    'Runtime: CPython 3.13',
                  ],
                  notes: [
                    'Separate implementation langs/python-numpy on CPython 3.13.18 + NumPy 2.x: vectorized uint8 sieve (strided slice adds for small primes, np.bincount for large primes, np.flatnonzero scan), vectorized Gray-code root updates, vectorized A-polynomial init, chunked gcd factoring with sparse exponent maps, NumPy prime sieve',
                    'GF(2) identical to langs/python',
                  ],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '18.4 ms',
                    mult: '14.93',
                  },
                  detail: 'cpython 3.13.18 + numpy 2.x',
                  sourcePath: 'langs/python-numpy (qsp_numpy)',
                },
              ],
            },
            {
              id: 'python-3.14',
              kind: 'target',
              label: 'CPython 3.14.10',
              families: ['python'],
              source: 'shared',
              color: '#286090',
              target: 'python-3.14',
              headline: true,
              badges: ['Shared source', 'Runtime: CPython 3.14'],
              notes: ['CPython 3.14.10'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '58.9 ms',
                mult: '47.78',
              },
              detail: 'cpython 3.14.10',
            },
            {
              id: 'python-3.15',
              kind: 'target',
              label: 'CPython 3.15.2',
              families: ['python'],
              source: 'shared',
              color: '#3766A1',
              target: 'python-3.15',
              badges: ['Shared source', 'Runtime: CPython 3.15'],
              notes: ['CPython 3.15.2'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '59.3 ms',
                mult: '48.12',
              },
              detail: 'cpython 3.15.2',
            },
            {
              id: 'python-pypy3',
              kind: 'target',
              label: 'PyPy 3.11.17',
              families: ['python'],
              source: 'shared',
              color: '#3987BD',
              target: 'python-pypy3',
              badges: ['Shared source', 'JIT: PyPy'],
              notes: ['PyPy 3.11.17 (PyPy 8.0.1) tracing JIT instead of CPython, same source'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '13.4 ms',
                mult: '10.87',
              },
              detail: 'pypy 3.11.17',
            },
          ],
        },
        {
          id: 'go',
          kind: 'impl',
          label: 'Go',
          families: ['go'],
          source: 'port',
          color: '#11A8FA',
          badges: ['math/big', '[]byte sieve', 'Stdlib only'],
          notes: [
            'Port of langs/python: math/big instead of Python int, []byte sieve',
            'identical langs/go/main.go built with -trimpath -ldflags="-s -w"',
          ],
          count: 7,
          summary: '7 runtimes · 308/308 · 6.90–8.55×',
          sourcePath: 'langs/go/main.go',
          build: 'go build -trimpath -ldflags="-s -w"',
          children: [
            {
              id: 'go-1.22',
              kind: 'target',
              label: 'Go 1.22.12',
              families: ['go'],
              source: 'shared',
              color: '#036789',
              target: 'go-1.22',
              badges: ['Shared source', 'Toolchain: Go 1.22'],
              notes: ['Go 1.22.12 (family reference build)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.4 ms',
                mult: '8.45',
              },
              detail: 'go 1.22.12',
            },
            {
              id: 'go-1.23',
              kind: 'target',
              label: 'Go 1.23.12',
              families: ['go'],
              source: 'shared',
              color: '#006BA5',
              target: 'go-1.23',
              badges: ['Shared source', 'Toolchain: Go 1.23'],
              notes: ['Go 1.23.12 toolchain'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.5 ms',
                mult: '8.55',
              },
              detail: 'go 1.23.12',
            },
            {
              id: 'go-1.24',
              kind: 'target',
              label: 'Go 1.24.13',
              families: ['go'],
              source: 'shared',
              color: '#0489BA',
              target: 'go-1.24',
              badges: ['Shared source', 'Toolchain: Go 1.24'],
              notes: ['Go 1.24.13 toolchain'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.3 ms',
                mult: '8.32',
              },
              detail: 'go 1.24.13',
            },
            {
              id: 'go-1.25',
              kind: 'target',
              label: 'Go 1.25.14',
              families: ['go'],
              source: 'shared',
              color: '#0295D6',
              target: 'go-1.25',
              badges: ['Shared source', 'Toolchain: Go 1.25'],
              notes: ['Go 1.25.14 toolchain'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.1 ms',
                mult: '8.21',
              },
              detail: 'go 1.25.14',
            },
            {
              id: 'go-1.26',
              kind: 'target',
              label: 'Go 1.26.12',
              families: ['go'],
              source: 'shared',
              color: '#02E7F0',
              target: 'go-1.26',
              badges: ['Shared source', 'Toolchain: Go 1.26'],
              notes: ['Go 1.26.12 toolchain'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.1 ms',
                mult: '8.19',
              },
              detail: 'go 1.26.12',
            },
            {
              id: 'go-1.27',
              kind: 'target',
              label: 'Go 1.27.3',
              families: ['go'],
              source: 'shared',
              color: '#11A8FA',
              target: 'go-1.27',
              headline: true,
              badges: ['Shared source', 'Toolchain: Go 1.27'],
              notes: ['Go 1.27.3 toolchain'],
              count: 1,
              summary: '1 runtime · 44/44 · 6.90×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '8.9 ms',
                mult: '7.24',
              },
              detail: 'go 1.27.3',
              children: [
                {
                  id: 'go-1.27-pgo',
                  kind: 'target',
                  label: 'Go 1.27.3 (PGO)',
                  families: ['go'],
                  source: 'shared',
                  color: '#2AE6FA',
                  target: 'go-1.27-pgo',
                  badges: ['Shared source', 'Toolchain: Go 1.27', 'PGO'],
                  notes: [
                    'Same Go 1.27.3 plus -pgo=pgo/qsp.pgo (profile from the 12–39 digit sweep vectors)',
                  ],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '8.5 ms',
                    mult: '6.90',
                  },
                  detail: 'go 1.27.3 + PGO',
                  build: 'go build -pgo=pgo/qsp.pgo -trimpath -ldflags="-s -w"',
                },
              ],
            },
          ],
        },
        {
          id: 'js',
          kind: 'impl',
          label: 'JavaScript',
          families: ['js'],
          source: 'port',
          color: '#F6BD1F',
          badges: ['Native BigInt', 'Uint8Array sieve', 'Zero deps'],
          notes: [
            'Port of langs/python: native BigInt, Uint8Array sieve, zero dependencies',
            'identical langs/js/qsp.mjs on every engine',
          ],
          count: 5,
          summary: '5 runtimes · 220/220 · 7.21–9.89×',
          sourcePath: 'langs/js/qsp.mjs',
          build: 'node qsp.mjs (no build step)',
          children: [
            {
              id: 'js-node20',
              kind: 'target',
              label: 'Node.js 20.20.2',
              families: ['js'],
              source: 'shared',
              color: '#C0BF08',
              target: 'js-node20',
              badges: ['Shared source', 'Runtime: Node 20', 'Engine: V8'],
              notes: ['Node.js 20.20.2 on V8 (family reference build)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '12.1 ms',
                mult: '9.78',
              },
              detail: 'node 20.20.2',
            },
            {
              id: 'js-node22',
              kind: 'target',
              label: 'Node.js 22.24.0',
              families: ['js'],
              source: 'shared',
              color: '#E9C106',
              target: 'js-node22',
              badges: ['Shared source', 'Runtime: Node 22', 'Engine: V8'],
              notes: ['Node.js 22.24.0 (V8)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '12.2 ms',
                mult: '9.89',
              },
              detail: 'node 22.24.0',
            },
            {
              id: 'js-node24',
              kind: 'target',
              label: 'Node.js 24.24.0',
              families: ['js'],
              source: 'shared',
              color: '#F6BD1F',
              target: 'js-node24',
              headline: true,
              badges: ['Shared source', 'Runtime: Node 24', 'Engine: V8'],
              notes: ['Node.js 24.24.0 (V8)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '11.2 ms',
                mult: '9.07',
              },
              detail: 'node 24.24.0',
            },
            {
              id: 'js-bun',
              kind: 'target',
              label: 'Bun 1.4.5',
              families: ['js'],
              source: 'shared',
              color: '#FDCD3E',
              target: 'js-bun',
              badges: ['Shared source', 'Runtime: Bun', 'Engine: JavaScriptCore'],
              notes: ['Bun 1.4.5 on JavaScriptCore instead of V8'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '10.8 ms',
                mult: '8.77',
              },
              detail: 'bun 1.4.5',
            },
            {
              id: 'js-deno',
              kind: 'target',
              label: 'Deno 2.9.9',
              families: ['js'],
              source: 'shared',
              color: '#F7D46B',
              target: 'js-deno',
              badges: ['Shared source', 'Runtime: Deno', 'Engine: V8'],
              notes: ['Deno 2.9.9 (V8)'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '8.9 ms',
                mult: '7.21',
              },
              detail: 'deno 2.9.9',
            },
          ],
        },
      ],
    },
    {
      id: 'grp-packed',
      kind: 'group',
      label: 'Packed-word native implementations',
      families: ['c', 'rust', 'csharp'],
      source: 'shared',
      color: 'var(--color-accent)',
      badges: [],
      langs: [
        {
          label: 'C',
          color: '#798BB0',
        },
        {
          label: 'Rust',
          color: '#FF4412',
        },
        {
          label: 'C#',
          color: '#6D5ADB',
        },
      ],
      shared: [
        'Scalar uint8 byte sieve',
        'Packed 64-bit-word GF(2) arrays',
        'u64/u128 trial-division fast paths',
        'Typed hash-table 1LP hubs',
      ],
      notes: [
        'Compiled implementations that pack the GF(2) basis into 64-bit words',
        'they differ in big-integer representation and exponent storage (C and Rust sparse, C# dense)',
      ],
      count: 15,
      summary: '15 runtimes · 660/660 · 1.00–4.91×',
      children: [
        {
          id: 'c',
          kind: 'impl',
          label: 'C',
          families: ['c'],
          source: 'port',
          color: '#798BB0',
          badges: [
            'Hand-written BigUint',
            'Granlund–Montgomery',
            'Sparse exponents',
            'Blocked scan',
          ],
          notes: [
            'Hand-written BigUint (64-bit limbs, 8 inline limbs)',
            'Granlund–Montgomery exact divisibility',
            'sparse (index, exp) pairs',
            'blocked 64-byte threshold scan',
            'identical langs/c/src/*.c',
          ],
          count: 3,
          summary: '3 runtimes · 132/132 · 1.00×',
          sourcePath: 'langs/c/src/*.c',
          build: 'gcc -std=c17 -O3 -flto',
          children: [
            {
              id: 'c-gcc14',
              kind: 'target',
              label: 'GCC 14.2.0',
              families: ['c'],
              source: 'shared',
              color: '#798BB0',
              target: 'c-gcc14',
              headline: true,
              badges: ['Shared source', 'Compiler: GCC 14'],
              notes: ['GCC 14.2.0, -std=c17 -O3 -flto (family reference build)'],
              count: 1,
              summary: '1 runtime · 44/44 · 1.00×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 0,
                time: '1.2 ms',
                mult: '1.00',
              },
              detail: 'gcc 14.2.0',
              build: 'gcc -std=c17 -O3 -flto',
              children: [
                {
                  id: 'c-gcc14-native',
                  kind: 'target',
                  label: 'GCC 14.2.0 (-march=native)',
                  families: ['c'],
                  source: 'shared',
                  color: '#ABBDCB',
                  target: 'c-gcc14-native',
                  badges: ['Shared source', 'Flag: -march=native'],
                  notes: ['Same as c-gcc14 plus -march=native'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '1.2 ms',
                    mult: '1.00',
                  },
                  detail: 'gcc 14.2.0 (-march=native)',
                  build: 'gcc -std=c17 -O3 -flto -march=native',
                },
              ],
            },
            {
              id: 'c-clang',
              kind: 'target',
              label: 'Clang 19.1.7',
              families: ['c'],
              source: 'shared',
              color: '#D9E2E9',
              target: 'c-clang',
              badges: ['Shared source', 'Compiler: Clang 19'],
              notes: ['Clang 19.1.7 instead of GCC 14, same -std=c17 -O3 -flto'],
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '1.2 ms',
                mult: '1.00',
              },
              detail: 'clang 19.1.7',
              build: 'clang -std=c17 -O3 -flto',
            },
          ],
        },
        {
          id: 'rust',
          kind: 'impl',
          label: 'Rust',
          families: ['rust'],
          source: 'port',
          color: '#FF4412',
          badges: ['num-bigint', 'Sparse exponents', 'Fat LTO'],
          notes: [
            'num-bigint',
            'sparse (u32, u16) exponent pairs',
            'trailing_zeros for p = 2',
            'release fat LTO, codegen-units=1',
            'identical langs/rust/src/*.rs',
          ],
          count: 4,
          summary: '4 runtimes · 176/176 · 2.04–2.35×',
          sourcePath: 'langs/rust/src/*.rs',
          build: 'cargo build --release',
          children: [
            {
              id: 'rust-1.85',
              kind: 'target',
              label: 'rustc 1.85.1',
              families: ['rust'],
              source: 'shared',
              color: '#A75003',
              target: 'rust-1.85',
              badges: ['Shared source', 'Toolchain: Rust 1.85'],
              notes: ['System rustc 1.85.1 (family reference build)'],
              count: 1,
              summary: '1 runtime · 44/44 · 2.35×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '2.6 ms',
                mult: '2.09',
              },
              detail: 'rustc 1.85.1 (system)',
              children: [
                {
                  id: 'rust-1.85-native',
                  kind: 'target',
                  label: 'rustc 1.85.1 (target-cpu=native)',
                  families: ['rust'],
                  source: 'shared',
                  color: '#D83705',
                  target: 'rust-1.85-native',
                  badges: ['Shared source', 'Flag: -C target-cpu=native'],
                  notes: ['Same toolchain plus RUSTFLAGS="-C target-cpu=native"'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '2.9 ms',
                    mult: '2.35',
                  },
                  detail: 'rustc 1.85.1 + target-cpu=native',
                  build: 'RUSTFLAGS="-C target-cpu=native" cargo build --release',
                },
              ],
            },
            {
              id: 'rust-1.100',
              kind: 'target',
              label: 'rustc 1.100.1',
              families: ['rust'],
              source: 'shared',
              color: '#FF4412',
              target: 'rust-1.100',
              headline: true,
              badges: ['Shared source', 'Toolchain: Rust 1.100'],
              notes: ['rustup stable rustc 1.100.1 instead of 1.85.1'],
              count: 1,
              summary: '1 runtime · 44/44 · 2.04×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '2.7 ms',
                mult: '2.19',
              },
              detail: 'rustc 1.100.1 (rustup stable)',
              children: [
                {
                  id: 'rust-1.100-native',
                  kind: 'target',
                  label: 'rustc 1.100.1 (target-cpu=native)',
                  families: ['rust'],
                  source: 'shared',
                  color: '#FB6849',
                  target: 'rust-1.100-native',
                  badges: ['Shared source', 'Flag: -C target-cpu=native'],
                  notes: ['Same toolchain plus RUSTFLAGS="-C target-cpu=native"'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '2.5 ms',
                    mult: '2.04',
                  },
                  detail: 'rustc 1.100.1 + target-cpu=native',
                  build: 'RUSTFLAGS="-C target-cpu=native" cargo build --release',
                },
              ],
            },
          ],
        },
        {
          id: 'csharp',
          kind: 'impl',
          label: 'C#',
          families: ['csharp'],
          source: 'port',
          color: '#6D5ADB',
          badges: ['BigInteger', 'Dense exponents', 'ulong fast path'],
          notes: [
            'System.Numerics.BigInteger',
            'dense int[] exponents',
            'ulong/UInt128 paths',
            'UInt64Factorizer for N ≤ ulong.MaxValue, BigIntegerFactorizer above',
            'identical QSP.Cli + QSP.Core',
          ],
          count: 8,
          summary: '8 runtimes · 352/352 · 2.82–4.91×',
          sourcePath: 'langs/csharp/src/QSP.Core',
          build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
          children: [
            {
              id: 'csharp-net8',
              kind: 'target',
              label: '.NET 8.0.34',
              families: ['csharp'],
              source: 'shared',
              color: '#3C2093',
              target: 'csharp-net8',
              badges: ['Shared source', '.NET 8', 'CoreCLR JIT'],
              notes: [
                '.NET 8.0.34, framework-dependent, CoreCLR JIT (tiered compilation + dynamic PGO)',
              ],
              count: 1,
              summary: '1 runtime · 44/44 · 3.25×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '5.2 ms',
                mult: '4.25',
              },
              detail: '.NET 8.0.34',
              build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
              children: [
                {
                  id: 'csharp-net8-aot',
                  kind: 'target',
                  label: '.NET 8.0.34 NativeAOT',
                  families: ['csharp'],
                  source: 'shared',
                  color: '#4221A8',
                  target: 'csharp-net8-aot',
                  badges: ['Shared source', '.NET 8', 'NativeAOT'],
                  notes: [
                    'NativeAOT: compiled ahead of time into a self-contained native linux-x64 executable',
                  ],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '4.0 ms',
                    mult: '3.25',
                  },
                  detail: '.NET 8.0.34 NativeAOT',
                  build: './build.sh netN-aot (NativeAOT publish, linux-x64)',
                },
              ],
            },
            {
              id: 'csharp-net9',
              kind: 'target',
              label: '.NET 9.0.23',
              families: ['csharp'],
              source: 'shared',
              color: '#3A26B8',
              target: 'csharp-net9',
              badges: ['Shared source', '.NET 9', 'CoreCLR JIT'],
              notes: ['.NET 9.0.23 JIT instead of .NET 8'],
              count: 1,
              summary: '1 runtime · 44/44 · 3.18×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '5.2 ms',
                mult: '4.22',
              },
              detail: '.NET 9.0.23',
              build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
              children: [
                {
                  id: 'csharp-net9-aot',
                  kind: 'target',
                  label: '.NET 9.0.23 NativeAOT',
                  families: ['csharp'],
                  source: 'shared',
                  color: '#3525CF',
                  target: 'csharp-net9-aot',
                  badges: ['Shared source', '.NET 9', 'NativeAOT'],
                  notes: ['NativeAOT build of the same sources'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '3.9 ms',
                    mult: '3.18',
                  },
                  detail: '.NET 9.0.23 NativeAOT',
                  build: './build.sh netN-aot (NativeAOT publish, linux-x64)',
                },
              ],
            },
            {
              id: 'csharp-net10',
              kind: 'target',
              label: '.NET 10.0.16',
              families: ['csharp'],
              source: 'shared',
              color: '#5338D2',
              target: 'csharp-net10',
              badges: ['Shared source', '.NET 10', 'CoreCLR JIT'],
              notes: ['.NET 10.0.16 JIT instead of .NET 8'],
              count: 1,
              summary: '1 runtime · 44/44 · 2.82×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '5.2 ms',
                mult: '4.20',
              },
              detail: '.NET 10.0.16',
              build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
              children: [
                {
                  id: 'csharp-net10-aot',
                  kind: 'target',
                  label: '.NET 10.0.16 NativeAOT',
                  families: ['csharp'],
                  source: 'shared',
                  color: '#6841DF',
                  target: 'csharp-net10-aot',
                  badges: ['Shared source', '.NET 10', 'NativeAOT'],
                  notes: ['NativeAOT build of the same sources'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '3.5 ms',
                    mult: '2.82',
                  },
                  detail: '.NET 10.0.16 NativeAOT',
                  build: './build.sh netN-aot (NativeAOT publish, linux-x64)',
                },
              ],
            },
            {
              id: 'csharp-net11',
              kind: 'target',
              label: '.NET 11.0.1',
              families: ['csharp'],
              source: 'shared',
              color: '#6D5ADB',
              target: 'csharp-net11',
              headline: true,
              badges: ['Shared source', '.NET 11', 'CoreCLR JIT'],
              notes: ['.NET 11.0.1 JIT instead of .NET 8'],
              count: 1,
              summary: '1 runtime · 44/44 · 3.50×',
              stats: {
                pass: 44,
                total: 44,
                counterDiffs: 0,
                compared: 357,
                time: '6.1 ms',
                mult: '4.91',
              },
              detail: '.NET 11.0.1',
              build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
              children: [
                {
                  id: 'csharp-net11-aot',
                  kind: 'target',
                  label: '.NET 11.0.1 NativeAOT',
                  families: ['csharp'],
                  source: 'shared',
                  color: '#806FDD',
                  target: 'csharp-net11-aot',
                  badges: ['Shared source', '.NET 11', 'NativeAOT'],
                  notes: ['NativeAOT build of the same sources'],
                  stats: {
                    pass: 44,
                    total: 44,
                    counterDiffs: 0,
                    compared: 357,
                    time: '4.3 ms',
                    mult: '3.50',
                  },
                  detail: '.NET 11.0.1 NativeAOT',
                  build: './build.sh netN-aot (NativeAOT publish, linux-x64)',
                },
              ],
            },
          ],
        },
      ],
    },
  ],
};

/**
 * Changelog entries, newest first.
 */
export const LOGS: LogEntry[] = [
  {
    id: 'python-numpy-target',
    category: 'language',
    kind: 'added',
    title: 'Vectorized NumPy Python Spec v3 target (langs/python-numpy)',
    summary:
      'Added a standalone vectorized NumPy (2.5.5 on CPython 3.13) Spec v3 SIQS + 1LP target alongside stdlib langs/python, using a hybrid strided/bincount uint8 sieve, vectorized Contini Gray-code root updates, and SIMD hit scanning.',
    commit: '80d04c8',
    specVersion: 3,
    language: 'python-numpy',
    languageLabel: 'Python (NumPy)',
    date: 'Dec 17, 2026, 07:19 PM',
    highlights: [
      'Quick headline (21/21 solved, 0 parity diffs): Python (NumPy) 1.8 s wall (39d median 242.6 ms) vs CPython 3.14 6.1 s (1,004.1 ms, 4.14x faster) and PyPy 3.11 1.8 s (212.1 ms)',
      'Ceiling spot-checks vs CPython 3.14 / PyPy 3.11 (exact 7-counter parity): 45d 828.0 ms vs 5,413.7 ms (6.54x) / 1,066.3 ms (1.29x faster than PyPy); 50d 2,599.1 ms vs 12,599.0 ms (4.85x) / 2,413.6 ms',
      'Hybrid vectorized uint8 sieve: strided C slices for small primes, batched np.bincount for large primes, and SIMD np.flatnonzero threshold scan; in-place vectorized Gray-code root updates',
      '44/44 conformance PASS across all 11 targets; 9/9 NumPy unit tests + 85/85 stdlib Python unit tests; stdlib langs/python stays 100% pure stdlib',
    ],
    metricsCommit: null,
  },
  {
    id: 'lang-c-spec-v3',
    category: 'language',
    kind: 'added',
    title: 'Native C17 Spec v3 target (langs/c)',
    summary:
      'Added a zero-dependency native compiled C17 implementation (gcc 14.2, -O3 -flto) of Spec v3 (SIQS + 1LP + Phase 3 uint8 byte sieve and small-prime skipping) under langs/c, wired into core/langs.json, core/sweep.py (--headline), and the web dashboard. Uses a realloc-safe inline 512-bit BigUint/BigInt, Granlund-Montgomery exact divisibility (pinv64/pinv128), and a 64-byte block threshold scan while maintaining 100% bit-exact 7-counter parity with Rust, C#, and Python up through 60-digit semiprimes.',
    commit: 'bfc6027',
    specVersion: 3,
    language: 'c',
    languageLabel: 'C',
    date: 'Dec 17, 2026, 07:09 PM',
    highlights: [
      'Quick headline wall time (21 vectors): C 0.1s vs Rust 0.3s, .NET 11 0.8s, PyPy 3.11 1.8s, CPython 3.14 6.0s',
      '39d median: C 15.5 ms vs Rust 29.2 ms (1.88x), .NET 11 83.1 ms (5.36x), PyPy 3.11 211.1 ms (13.6x), CPython 3.14 949.5 ms (61.3x)',
      'Ceiling spot-checks (C vs Rust vs .NET 11, exact 7-counter parity): 45d 50.8 vs 118.3 ms (2.33x) / 462.6 ms, 50d 260.7 vs 433.7 ms (1.66x) / 1156.7 ms, 55d 960.4 vs 1786.0 ms (1.86x) / 4802.1 ms, 60d 4503.5 vs 7331.1 ms (1.63x) / 17439.4 ms',
      '44/44 conformance PASS across all 10 targets; 21/21 quick + 37/37 valid verify + 45d-60d ceiling exact parity across all 7 counters (0 diffs)',
      '13/13 C17 unit tests PASS (0 compiler warnings under -Wall -Wextra -Werror); web dashboard updated with --rt-c color and verified with vue-tsc + vp build',
    ],
    metricsCommit: null,
  },
  {
    id: 'lang-rust-spec-v3',
    category: 'language',
    kind: 'added',
    title: 'Native Rust Spec v3 target (langs/rust)',
    summary:
      'Added a native compiled Rust implementation (rustc 1.85, release LTO) of Spec v3 (SIQS + 1LP + Phase 3 uint8 byte sieve and small-prime skipping) under langs/rust, wired into core/langs.json, core/sweep.py (--headline), and the web dashboard. Uses i128 polynomial evaluation and u64/u128 trial-division fast paths with num-bigint arbitrary-precision fallback and sparse exponent vectors while maintaining 100% bit-exact 7-counter parity with Python and C# up through 60-digit semiprimes.',
    commit: '4e25eef',
    specVersion: 3,
    language: 'rust',
    languageLabel: 'Rust',
    date: 'Dec 17, 2026, 06:49 PM',
    highlights: [
      'Quick headline wall time (21 vectors): Rust 0.3s vs .NET 11 0.7s, PyPy 3.11 1.7s, CPython 3.14 5.9s',
      '39d median: Rust 29.3 ms vs .NET 11 66.1 ms (2.26x), PyPy 3.11 191.1 ms (6.53x), CPython 3.14 959.2 ms (32.8x)',
      'Ceiling spot-checks (Rust vs .NET 11, exact 7-counter parity): 45d 161.7 vs 399.6 ms (2.47x), 50d 609.6 vs 1470.2 ms (2.41x), 55d 1277.6 vs 3272.1 ms (2.56x), 60d 5007.5 vs 12070.8 ms (2.41x)',
      '44/44 conformance PASS on all 9 targets; 21/21 quick + 37/37 valid verify exact parity across all 7 counters',
      '17/17 Rust unit tests PASS (release), 0 compiler warnings; web dashboard updated with --rt-rust color and verified with vue-tsc + vp build',
    ],
    metricsCommit: null,
  },
  {
    id: 'spec-v3-phase3-byte-sieve',
    category: 'algorithm',
    kind: 'tuning',
    title: 'Phase 3 byte sieve accumulator & small-prime skipping',
    summary:
      'Low-level SIQS sieve refinements implemented identically in Python and C# with 100% 7-counter parity: shrank sieve accumulators 4x from int[] to uint8 byte[]/bytearray with LOG_SCALE=2 (automatically stepping down to scale=1 for log2(q_ref) >= 115, ~62d+, to prevent uint8 overflow) and skipped tiny primes p <= 29 in the inner sieve and Gray-code root-update loops when s > 0 and B >= 500 (still trial-divided on every hit). Small prime powers (4, 8, 9, 25, 27) were A/B-tested and dropped after showing net regression on 39d-55d.',
    commit: '99387e4',
    specVersion: 3,
    language: null,
    languageLabel: null,
    date: 'Dec 17, 2026, 05:27 PM',
    highlights: [
      'Quick bench wall time: CPython 3.14 6.9s -> 5.9s, PyPy 3.11 2.2s -> 1.7s, .NET 11 0.9s -> 0.7s',
      '39d median: CPython 3.14 1227 -> 950 ms (1.29x), PyPy 3.11 304 -> 192 ms (1.59x), .NET 11 115 -> 66 ms (1.74x)',
      'Ceiling spot-checks (.NET 11 / PyPy 3.11): 45d 314 / 677 ms, 50d 993 / 2263 ms (sub-second 50d on .NET 11!), 55d 2743 ms (.NET 11)',
      '44/44 conformance PASS on all 8 targets; 21/21 quick + 37/37 valid verify exact parity across all 7 counters',
      '85/85 Python unit tests; 84/84 C# unit tests per TFM (4 TFMs), 0 warnings',
    ],
    metricsCommit: null,
  },
  {
    id: 'spec-v3-siqs',
    category: 'algorithm',
    kind: 'spec',
    title: 'Self-Initializing Quadratic Sieve (SIQS, Spec v3)',
    summary:
      'Upgraded stage 3 in both Python and C# from single-polynomial 1LP to Contini SIQS + 1LP (spec_version 3): centered polynomials Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M], -1 sign row in FB, deterministic A-tuple selection near sqrt(2N)/M, Gray-code B updates with O(1) per-prime root updates, canonical |A*x + B| deduplication, BOUND_FACTOR = 1.0, and the polys counter. Smashes the ~45d ceiling: .NET 11 now factors 45d in 0.44s, 50d in 1.54s, and 55d in 4.48s.',
    commit: 'c150885',
    specVersion: 3,
    language: null,
    languageLabel: null,
    date: 'Dec 17, 2026, 05:08 PM',
    highlights: [
      'Quick bench wall time: CPython 3.14 32.9s -> 6.9s (4.8x), PyPy 3.11 9.5s -> 2.2s (4.3x), .NET 11 3.25s -> 0.9s (3.6x)',
      '39d median: CPython 3.14 6266 -> 1227 ms (5.1x), PyPy 3.11 1952 -> 304 ms (6.4x), .NET 11 536 -> 115 ms (4.7x)',
      'Ceiling spot-checks (.NET 11 / PyPy 3.11): 45d 437 / 1154 ms, 50d 1536 / 3725 ms, 55d 4479 ms (.NET 11)',
      '44/44 conformance PASS on all 8 targets; 21/21 quick + 37/37 valid verify exact parity across all 7 counters',
      '82/82 Python unit tests; 81/81 C# unit tests per TFM (4 TFMs), 0 warnings',
    ],
    metricsCommit: null,
  },
  {
    id: 'spec-v3a-one-large-prime',
    category: 'algorithm',
    kind: 'spec',
    title: 'One Large Prime variation (1LP)',
    summary:
      'Stage 3c keeps a sieve hit whose cofactor c after trial division satisfies 1 < c <= min(B^2, 30*B); that c is prime (every prime <= B outside the factor base is a Legendre non-residue). Partials are paired hub/star: the first partial per c is the hub, each later one combines with it into a full relation X=x1*x2 mod N with c carried into Y (no modular inverse). LP_MULTIPLIER=30, LP_SLACK_FACTOR=0 (no extra sieve slack) won an A/B over multipliers 20-128 and slack 0-150%. New counters partial_relations and combined_relations stay bit-exact across Python and C#. Spec v3a (docs/upgrades.md phase 1); the integer spec_version bump is reserved for SIQS in phase 2.',
    commit: '40dbf98',
    specVersion: 2,
    language: null,
    languageLabel: null,
    date: 'Dec 17, 2026, 04:36 PM',
    highlights: [
      '42d-43d median on PyPy 3: 4300/7314 ms -> 4127/6184 ms; .NET 11: 2775/4564 ms -> 1380/2397 ms',
      '44/44 conformance PASS on all 8 targets; six counters identical PyPy <-> .NET 11 and across all runtimes on every sieved vector',
      '78/78 Python unit tests per runtime (4 runtimes); 78/78 C# tests per TFM (4 TFMs), 0 warnings',
      'LP_MULTIPLIER=0 reproduces the exact v2 sieve (guarded by a disabled-path test in both languages)',
    ],
    metricsCommit: null,
  },
  {
    id: 'spec-v2-stage-3-tuning-pass',
    category: 'algorithm',
    kind: 'tuning',
    title: 'Spec v2 stage 3 tuning pass',
    summary:
      "A/B tuning on PyPy 3 (Quick bench anchors 12-39d plus the full sweep's 42d/43d vectors) retuned the log sieve: threshold slack 4 + 1.5*log2(B) -> 4 + 1.1*log2(B) and candidate budget 2^14*(|FB|+16) -> 2^16*(|FB|+16), so attempts finish instead of discarding their relations and restarting at 2B. Accumulators became scaled integers (round(log2 p * 16), threshold ceil((floor(log2 Q(s)) - slack)*16)), giving exact B / fb_size / relations / deps_tried parity between Python and C#.",
    commit: '2e09b12',
    specVersion: 2,
    language: null,
    languageLabel: null,
    date: 'Dec 17, 2026, 02:14 PM',
    highlights: [
      'No bound widening left anywhere from 12d to 43d (8 of 152 Quick bench vectors widened before, 0 of 163 after)',
      'Quick bench on the same 3 seeds: 1.10-1.15x faster on CPython, 1.41x on PyPy 3, 2.16-2.53x on .NET 8-11; total wall 325 s -> 185 s',
      '42d-43d worst case: PyPy 3 24.3 s -> 9.3 s, .NET 10 34.7 s -> 5.7 s, .NET 11 38.3 s -> 4.3 s',
      'Counter parity Python vs C#: 163/163 Quick bench results identical (8 mismatches before)',
      '44/44 conformance vectors PASS on all 8 runtimes; 68/68 Python unit tests per runtime; 60/60 C# tests per TFM',
    ],
    metricsCommit: '6ec1418',
  },
  {
    id: 'csharp-multi-runtime',
    category: 'language',
    kind: 'updated',
    title: 'C#: multi-runtime targets .NET 8 / 9 / 10 / 11',
    summary:
      'QSP.Core, QSP.Cli and QSP.Tests now multi-target net8.0, net9.0, net10.0 and net11.0; each runtime is its own registered target (csharp-net8 ... csharp-net11, family csharp, .NET 11 as headline) so conformance and the warm sweep compare runtimes side by side on identical inputs.',
    commit: '5f6cdf5',
    specVersion: 2,
    language: 'csharp',
    languageLabel: 'C#',
    date: 'Dec 17, 2026, 10:25 AM',
    highlights: [
      '44/44 conformance PASS on all four .NET runtimes (and Python)',
      '60/60 unit tests per TFM, 0 warnings',
      'Warm sweep geomean >= 12d (181 common vectors): .NET 8 18.4 ms, .NET 9 17.8 ms, .NET 10 17.7 ms, .NET 11 20.0 ms, Python 66.8 ms',
      'Ceilings under 20 s: .NET 11 43d; .NET 8 / 9 / 10 and Python 41d',
    ],
    metricsCommit: '9adcb4d',
  },
  {
    id: 'csharp-spec-v2',
    category: 'language',
    kind: 'updated',
    title: 'C#: spec v2 in UInt64Factorizer + BigIntegerFactorizer (44/44, 57 unit tests)',
    summary:
      'Both factorizers now run guards (UInt128 Miller-Rabin for ulong), then a shared generic SieveEngine (Tonelli-Shanks log-sieve) with a ulong[] bit-packed Gf2Basis. Public API unchanged; N < 2 now throws ArgumentOutOfRangeException.',
    commit: 'd278b81',
    specVersion: 2,
    language: 'csharp',
    languageLabel: 'C#',
    date: 'Dec 17, 2026, 08:38 AM',
    highlights: [
      '44 PASS / 0 FAIL / 0 XFAIL / 0 TIMEOUT (was 31 PASS, 1 FAIL, 4 XFAIL, 8 TIMEOUT)',
      '57 unit tests per TFM on net8.0/net9.0/net10.0 (was 20); Release build 0 warnings, 0 errors',
      'Full vector sweep 254.5 s wall -> 3.2 s; 7944981602881637 in 20 ms (was 1231 ms)',
    ],
    metricsCommit: 'd278b81',
  },
  {
    id: 'spec-v2-guards-log-sieve',
    category: 'algorithm',
    kind: 'spec',
    title:
      'Spec v2: guards, Legendre + Tonelli-Shanks log-sieve, bit-packed GF(2), overflow-free null space',
    summary:
      'Spec v2 replaces the brute-force Goedel scan with guards (N=2, evens, trial division, squares, Miller-Rabin), a Legendre-filtered factor base with Tonelli-Shanks roots, a real log-sieve, online bit-packed GF(2) elimination and overflow-free dependency search with an adaptive bound. Every vector is now a real PASS: 44/44 in both languages.',
    commit: '97650de',
    specVersion: 2,
    language: null,
    languageLabel: null,
    date: 'Dec 17, 2026, 08:38 AM',
    highlights: [
      '44/44 vectors PASS in Python and C# (0 FAIL, 0 XFAIL, 0 TIMEOUT); v1: Python 42 PASS + 2 XFAIL, C# 31 PASS + 1 FAIL + 4 XFAIL + 8 TIMEOUT',
      'Python suite inner time 9367 ms -> 62 ms; C# 11671 ms (+8 timeouts) -> 327 ms',
      '21-digit semiprime 100010000300019000209: Python 4286 -> 21 ms, C# 7274 -> 40 ms',
      'Fixes 69 and 2743 (trial division), N=2, evens, squares, the 27-digit prime, and the 1 << Nullity overflow on 3000001570000187 / 140739635773439',
    ],
    metricsCommit: 'd278b81',
  },
  {
    id: 'python-spec-v2',
    category: 'language',
    kind: 'updated',
    title: 'Python: spec v2 implementation (44/44, 64 unit tests)',
    summary:
      'langs/python gains sieve.py (Legendre factor base, Tonelli-Shanks, log-sieve, adaptive bound) and gf2.IncrementalBasis; v1 stage functions stay for core/trace.py. Stdlib only.',
    commit: 'b749998',
    specVersion: 2,
    language: 'python',
    languageLabel: 'Python',
    date: 'Dec 17, 2026, 08:38 AM',
    highlights: [
      '44 PASS / 0 XFAIL (was 42 PASS / 2 XFAIL)',
      '64 unit tests (was 48), all passing; metrics/traces.json unchanged',
      'Full vector sweep 9367 ms -> 62 ms inner',
    ],
    metricsCommit: 'd278b81',
  },
  {
    id: 'csharp-cli-baseline',
    category: 'language',
    kind: 'added',
    title: 'C# CLI front-end + first C#/Python side-by-side baseline',
    summary:
      'Added langs/csharp/QSP.Cli, a spec-v1 CLI over the existing QSP.Core library (UInt64Factorizer for N <= 2^64-1, BigIntegerFactorizer above it), registered csharp in core/langs.json, and recorded an honest pre-tuning baseline of C# and Python across all 44 vectors.',
    commit: '1d46b94',
    specVersion: 1,
    language: 'csharp',
    languageLabel: 'C#',
    date: 'Dec 16, 2026, 11:34 PM',
    highlights: [
      'C#: 31 PASS, 1 FAIL, 4 XFAIL, 8 TIMEOUT (44 vectors, 30s per-vector cap)',
      'Python: 42 PASS, 2 XFAIL (44 vectors)',
      'Existing C# hangs on r = 0 inputs (evens 4/100/1000000, squares 9/25/10201/1000006000009) and the 27-digit prime',
      'Existing C# throws IndexOutOfRangeException on N = 2 and overflows 1 << Nullity on 140739635773439 / 3000001570000187',
      'Where C# completes it is faster: 7944981602881637 in 1231 ms vs Python 3235 ms',
      'QSP.sln builds Release with 0 warnings/errors; 20/20 unit tests pass on net8.0/net9.0/net10.0',
    ],
    metricsCommit: '1d46b94',
  },
  {
    id: 'python-implementation',
    category: 'language',
    kind: 'added',
    title: 'Python implementation added under langs/python',
    summary:
      'A full Python port of the seven-stage spec: arbitrary-precision QuadraticSieveFactorizer, prime sources, GF(2) linear algebra and a conformance CLI.',
    commit: '7f8b26f',
    specVersion: 1,
    language: 'python',
    languageLabel: 'Python',
    date: 'Dec 16, 2026, 09:23 PM',
    highlights: [
      '48 unit tests (langs/python/tests/test_qsp.py)',
      '42 / 44 shared vectors PASS, 2 documented XFAIL (semiprime-69, semiprime-2743)',
      'Python 3.13.5; arbitrary-precision int covers both C# factorizers',
      'CLI per core/spec/cli.md so core/verify.py can test it',
    ],
    metricsCommit: '7f8b26f',
  },
  {
    id: 'spec-refinement',
    category: 'algorithm',
    kind: 'spec',
    title: 'Abstracted spec refined to seven stages + conformance vectors',
    summary:
      'core/spec/algorithm.md was expanded into the language-agnostic seven-stage specification with guards and invariants, and the shared cross-language test vectors and verifier were added.',
    commit: 'e94bf5c',
    specVersion: 1,
    language: null,
    languageLabel: null,
    date: 'Dec 16, 2026, 09:22 PM',
    highlights: [
      'Seven stages (B, factor base, sieve, parity matrix, GF(2), congruence, extract) + stage-0 guards',
      '44 semiprime vectors and 14 isqrt vectors as decimal strings',
      'core/langs.json registry and core/spec/cli.md CLI contract',
      'core/verify.py cross-language conformance + timing runner',
    ],
    metricsCommit: null,
  },
  {
    id: 'spec-v1-initial',
    category: 'algorithm',
    kind: 'spec',
    title: 'Initial abstracted Quadratic Sieve spec (spec_version 1)',
    summary:
      'Created the shared core/ layout with the first language-agnostic Quadratic Sieve specification and the initial shared semiprime vectors.',
    commit: '8cf3833',
    specVersion: 1,
    language: null,
    languageLabel: null,
    date: 'Dec 16, 2026, 09:06 PM',
    highlights: [
      'core/spec/algorithm.md: abstracted specification shared by every langs/ implementation',
      'core/vectors/semiprimes.json: initial shared cross-language test vectors',
      'Root README describes the core/ + langs/<lang>/ layout',
    ],
    metricsCommit: null,
  },
  {
    id: 'csharp-import',
    category: 'language',
    kind: 'added',
    title: 'C# Quadratic Sieve imported as the reference implementation',
    summary:
      'Imported the original C# QSP project into langs/csharp as the reference the spec is abstracted from (source only; build artifacts excluded).',
    commit: '8cf3833',
    specVersion: 1,
    language: 'csharp',
    languageLabel: 'C#',
    date: 'Dec 16, 2026, 09:06 PM',
    highlights: [
      'UInt64Factorizer (N < 2^64, ~650 ms on a 16-digit semiprime) and BigIntegerFactorizer',
      'IPrimeSource with in-memory, Sieve of Eratosthenes and optional SQL Server sources',
      'Known reference deviations documented in the spec (32-bit nullity shift, r=0 loops, even/square hangs)',
      'Reference behaviour, not spec-conformant on guards: ports fix these',
    ],
    metricsCommit: null,
  },
];
