// Static implementation-first inheritance tree for the Variants page:
// Spec v3 -> shared implementation branches -> language implementations -> runtime/compiler targets.
// Only structure and prose live here; conformance, parity and speed come from metrics at runtime.
export type NodeKind = 'spec' | 'group' | 'impl' | 'target';
/**
 * Shared = same source built / run differently; separate = its own implementation; port = a direct
 * Spec v3 port (family nodes).
 */
export type SourceKind = 'shared' | 'separate' | 'port';

export interface VariantNode {
  id: string;
  kind: NodeKind;
  label: string;
  parent: string | null;
  /**
   * Family key as used by runtimes.ts (c, rust, csharp, go, js, python); null for the root.
   */
  family: string | null;
  /**
   * Language families this node covers (colour dots and filtering); empty for the root.
   */
  families: string[];
  /**
   * Traits shared by every member of a group, or notable techniques of an implementation.
   */
  shared?: string[];
  /**
   * Registry key in metrics/runs.json + sweep.json (target nodes only).
   */
  target?: string;
  source: SourceKind;
  badges: string[];
  differs: string;
  /**
   * Runtime version / build detail shown on inspect.
   */
  detail?: string;
  /**
   * Source path and build command for the inspect panel.
   */
  sourcePath?: string;
  build?: string;
  headline?: boolean;
}

export const ROOT_ID = 'spec-v3';

export interface FamilyDef {
  key: string;
  label: string;
  differs: string;
  badges: string[];
  sourcePath: string;
  build: string;
}

export const FAMILIES: FamilyDef[] = [
  {
    key: 'python',
    label: 'Python',
    differs:
      'Reference port: stdlib int as the big integer, bytearray sieve; identical langs/python source on every Python runtime.',
    badges: ['Stdlib int', 'bytearray sieve', 'Stdlib only'],
    sourcePath: 'langs/python',
    build: 'python -m qsp (no build step)',
  },
  {
    key: 'go',
    label: 'Go',
    differs:
      'Port of langs/python: math/big instead of Python int, []byte sieve; identical langs/go/main.go built with -trimpath -ldflags="-s -w".',
    badges: ['math/big', '[]byte sieve', 'Stdlib only'],
    sourcePath: 'langs/go/main.go',
    build: 'go build -trimpath -ldflags="-s -w"',
  },
  {
    key: 'js',
    label: 'JavaScript',
    differs:
      'Port of langs/python: native BigInt, Uint8Array sieve, zero dependencies; identical langs/js/qsp.mjs on every engine.',
    badges: ['Native BigInt', 'Uint8Array sieve', 'Zero deps'],
    sourcePath: 'langs/js/qsp.mjs',
    build: 'node qsp.mjs (no build step)',
  },
  {
    key: 'c',
    label: 'C',
    differs:
      'Hand-written BigUint (64-bit limbs, 8 inline limbs); Granlund–Montgomery exact divisibility; sparse (index, exp) pairs; blocked 64-byte threshold scan; identical langs/c/src/*.c.',
    badges: ['Hand-written BigUint', 'Granlund–Montgomery', 'Sparse exponents', 'Blocked scan'],
    sourcePath: 'langs/c/src/*.c',
    build: 'gcc -std=c17 -O3 -flto',
  },
  {
    key: 'rust',
    label: 'Rust',
    differs:
      'num-bigint; sparse (u32, u16) exponent pairs; trailing_zeros for p = 2; release fat LTO, codegen-units=1; identical langs/rust/src/*.rs.',
    badges: ['num-bigint', 'Sparse exponents', 'Fat LTO'],
    sourcePath: 'langs/rust/src/*.rs',
    build: 'cargo build --release',
  },
  {
    key: 'csharp',
    label: 'C#',
    differs:
      'System.Numerics.BigInteger; dense int[] exponents; ulong/UInt128 paths; UInt64Factorizer for N ≤ ulong.MaxValue, BigIntegerFactorizer above; identical QSP.Cli + QSP.Core.',
    badges: ['BigInteger', 'Dense exponents', 'ulong fast path'],
    sourcePath: 'langs/csharp/src/QSP.Core',
    build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
  },
];

type T = Omit<VariantNode, 'kind' | 'family' | 'families' | 'source'> & { source?: SourceKind };

function targets(family: string, list: T[]): VariantNode[] {
  return list.map((t) => ({
    ...t,
    kind: 'target' as const,
    family,
    families: [family],
    source: t.source ?? 'shared',
  }));
}

const REF = 'family reference build';

const TARGETS: VariantNode[] = [
  ...targets('c', [
    {
      id: 'c-gcc14',
      label: 'GCC 14.2.0',
      parent: 'c',
      target: 'c-gcc14',
      headline: true,
      badges: ['Shared source', 'Compiler: GCC 14'],
      differs: `GCC 14.2.0, -std=c17 -O3 -flto (${REF}).`,
      detail: 'gcc 14.2.0',
      build: 'gcc -std=c17 -O3 -flto',
    },
    {
      id: 'c-gcc14-native',
      label: 'GCC 14.2.0 (-march=native)',
      parent: 'c-gcc14',
      target: 'c-gcc14-native',
      badges: ['Shared source', 'Flag: -march=native'],
      differs: 'Same as c-gcc14 plus -march=native.',
      detail: 'gcc 14.2.0 (-march=native)',
      build: 'gcc -std=c17 -O3 -flto -march=native',
    },
    {
      id: 'c-clang',
      label: 'Clang 19.1.7',
      parent: 'c',
      target: 'c-clang',
      badges: ['Shared source', 'Compiler: Clang 19'],
      differs: 'Clang 19.1.7 instead of GCC 14, same -std=c17 -O3 -flto.',
      detail: 'clang 19.1.7',
      build: 'clang -std=c17 -O3 -flto',
    },
  ]),
  ...targets('rust', [
    {
      id: 'rust-1.85',
      label: 'rustc 1.85.1',
      parent: 'rust',
      target: 'rust-1.85',
      badges: ['Shared source', 'Toolchain: Rust 1.85'],
      differs: `System rustc 1.85.1 (${REF}).`,
      detail: 'rustc 1.85.1 (system)',
    },
    {
      id: 'rust-1.85-native',
      label: 'rustc 1.85.1 (target-cpu=native)',
      parent: 'rust-1.85',
      target: 'rust-1.85-native',
      badges: ['Shared source', 'Flag: -C target-cpu=native'],
      differs: 'Same toolchain plus RUSTFLAGS="-C target-cpu=native".',
      detail: 'rustc 1.85.1 + target-cpu=native',
      build: 'RUSTFLAGS="-C target-cpu=native" cargo build --release',
    },
    {
      id: 'rust-1.100',
      label: 'rustc 1.100.1',
      parent: 'rust',
      target: 'rust-1.100',
      headline: true,
      badges: ['Shared source', 'Toolchain: Rust 1.100'],
      differs: 'rustup stable rustc 1.100.1 instead of 1.85.1.',
      detail: 'rustc 1.100.1 (rustup stable)',
    },
    {
      id: 'rust-1.100-native',
      label: 'rustc 1.100.1 (target-cpu=native)',
      parent: 'rust-1.100',
      target: 'rust-1.100-native',
      badges: ['Shared source', 'Flag: -C target-cpu=native'],
      differs: 'Same toolchain plus RUSTFLAGS="-C target-cpu=native".',
      detail: 'rustc 1.100.1 + target-cpu=native',
      build: 'RUSTFLAGS="-C target-cpu=native" cargo build --release',
    },
  ]),
  ...targets(
    'csharp',
    [
      { n: '8', ver: '8.0.34', head: false },
      { n: '9', ver: '9.0.23', head: false },
      { n: '10', ver: '10.0.16', head: false },
      { n: '11', ver: '11.0.1', head: true },
    ].flatMap(({ n, ver, head }): T[] => {
      const first = n === '8';
      return [
        {
          id: `csharp-net${n}`,
          label: `.NET ${ver}`,
          parent: 'csharp',
          target: `csharp-net${n}`,
          headline: head,
          badges: ['Shared source', `.NET ${n}`, 'CoreCLR JIT'],
          differs: first
            ? '.NET 8.0.34, framework-dependent, CoreCLR JIT (tiered compilation + dynamic PGO).'
            : `.NET ${ver} JIT instead of .NET 8.`,
          detail: `.NET ${ver}`,
          build: 'dotnet build QSP.Cli/QSP.Cli.csproj -c Release -f netN.0',
        },
        {
          id: `csharp-net${n}-aot`,
          label: `.NET ${ver} NativeAOT`,
          parent: `csharp-net${n}`,
          target: `csharp-net${n}-aot`,
          badges: ['Shared source', `.NET ${n}`, 'NativeAOT'],
          differs: first
            ? 'NativeAOT: compiled ahead of time into a self-contained native linux-x64 executable.'
            : 'NativeAOT build of the same sources.',
          detail: `.NET ${ver} NativeAOT`,
          build: './build.sh netN-aot (NativeAOT publish, linux-x64)',
        },
      ];
    }),
  ),
  ...targets(
    'go',
    [
      { v: '1.22', full: '1.22.12', head: false },
      { v: '1.23', full: '1.23.12', head: false },
      { v: '1.24', full: '1.24.13', head: false },
      { v: '1.25', full: '1.25.14', head: false },
      { v: '1.26', full: '1.26.12', head: false },
      { v: '1.27', full: '1.27.3', head: true },
    ].map(({ v, full, head }): T => ({
      id: `go-${v}`,
      label: `Go ${full}`,
      parent: 'go',
      target: `go-${v}`,
      headline: head,
      badges: ['Shared source', `Toolchain: Go ${v}`],
      differs: v === '1.22' ? `Go 1.22.12 (${REF}).` : `Go ${full} toolchain.`,
      detail: `go ${full}`,
    })),
  ),
  ...targets('go', [
    {
      id: 'go-1.27-pgo',
      label: 'Go 1.27.3 (PGO)',
      parent: 'go-1.27',
      target: 'go-1.27-pgo',
      badges: ['Shared source', 'Toolchain: Go 1.27', 'PGO'],
      differs: 'Same Go 1.27.3 plus -pgo=pgo/qsp.pgo (profile from the 12–39 digit sweep vectors).',
      detail: 'go 1.27.3 + PGO',
      build: 'go build -pgo=pgo/qsp.pgo -trimpath -ldflags="-s -w"',
    },
  ]),
  ...targets('js', [
    {
      id: 'js-node20',
      label: 'Node.js 20.20.2',
      parent: 'js',
      target: 'js-node20',
      badges: ['Shared source', 'Runtime: Node 20', 'Engine: V8'],
      differs: `Node.js 20.20.2 on V8 (${REF}).`,
      detail: 'node 20.20.2',
    },
    {
      id: 'js-node22',
      label: 'Node.js 22.24.0',
      parent: 'js',
      target: 'js-node22',
      badges: ['Shared source', 'Runtime: Node 22', 'Engine: V8'],
      differs: 'Node.js 22.24.0 (V8).',
      detail: 'node 22.24.0',
    },
    {
      id: 'js-node24',
      label: 'Node.js 24.24.0',
      parent: 'js',
      target: 'js-node24',
      headline: true,
      badges: ['Shared source', 'Runtime: Node 24', 'Engine: V8'],
      differs: 'Node.js 24.24.0 (V8).',
      detail: 'node 24.24.0',
    },
    {
      id: 'js-bun',
      label: 'Bun 1.4.5',
      parent: 'js',
      target: 'js-bun',
      badges: ['Shared source', 'Runtime: Bun', 'Engine: JavaScriptCore'],
      differs: 'Bun 1.4.5 on JavaScriptCore instead of V8.',
      detail: 'bun 1.4.5',
    },
    {
      id: 'js-deno',
      label: 'Deno 2.9.9',
      parent: 'js',
      target: 'js-deno',
      badges: ['Shared source', 'Runtime: Deno', 'Engine: V8'],
      differs: 'Deno 2.9.9 (V8).',
      detail: 'deno 2.9.9',
    },
  ]),
  ...targets('python', [
    {
      id: 'python-3.12',
      label: 'CPython 3.12.16',
      parent: 'python',
      target: 'python-3.12',
      badges: ['Shared source', 'Runtime: CPython 3.12'],
      differs: `CPython 3.12.16 (family reference runtime).`,
      detail: 'cpython 3.12.16',
    },
    {
      id: 'python-3.13',
      label: 'CPython 3.13.18',
      parent: 'python',
      target: 'python-3.13',
      badges: ['Shared source', 'Runtime: CPython 3.13'],
      differs: 'CPython 3.13.18.',
      detail: 'cpython 3.13.18',
    },
    {
      id: 'python-numpy',
      label: 'NumPy vectorized (CPython 3.13.18)',
      parent: 'python-3.13',
      target: 'python-numpy',
      source: 'separate',
      badges: [
        'Separate implementation',
        'Library: NumPy',
        'Vectorized sieve',
        'Runtime: CPython 3.13',
      ],
      differs:
        'Separate implementation langs/python-numpy on CPython 3.13.18 + NumPy 2.x: vectorized uint8 sieve (strided slice adds for small primes, np.bincount for large primes, np.flatnonzero scan), vectorized Gray-code root updates, vectorized A-polynomial init, chunked gcd factoring with sparse exponent maps, NumPy prime sieve. GF(2) identical to langs/python.',
      detail: 'cpython 3.13.18 + numpy 2.x',
      sourcePath: 'langs/python-numpy (qsp_numpy)',
    },
    {
      id: 'python-3.14',
      label: 'CPython 3.14.10',
      parent: 'python',
      target: 'python-3.14',
      headline: true,
      badges: ['Shared source', 'Runtime: CPython 3.14'],
      differs: 'CPython 3.14.10.',
      detail: 'cpython 3.14.10',
    },
    {
      id: 'python-3.15',
      label: 'CPython 3.15.2',
      parent: 'python',
      target: 'python-3.15',
      badges: ['Shared source', 'Runtime: CPython 3.15'],
      differs: 'CPython 3.15.2.',
      detail: 'cpython 3.15.2',
    },
    {
      id: 'python-pypy3',
      label: 'PyPy 3.11.17',
      parent: 'python',
      target: 'python-pypy3',
      badges: ['Shared source', 'JIT: PyPy'],
      differs: 'PyPy 3.11.17 (PyPy 8.0.1) tracing JIT instead of CPython, same source.',
      detail: 'pypy 3.11.17',
    },
  ]),
];

export const ROOT: VariantNode = {
  id: ROOT_ID,
  kind: 'spec',
  label: 'Spec v3',
  parent: null,
  family: null,
  families: [],
  source: 'port',
  badges: ['SIQS', '1LP', 'uint8 byte sieve', 'Small-prime skipping'],
  differs: 'The common algorithm: SIQS + 1LP + uint8 byte sieve + small-prime skipping.',
};

const PYTHON_STYLE = ['python', 'go', 'js'];
const PACKED = ['c', 'rust', 'csharp'];

export const GROUP_NODES: VariantNode[] = [
  {
    id: 'grp-python-style',
    kind: 'group',
    label: 'Python-style ports',
    parent: ROOT_ID,
    family: null,
    families: PYTHON_STYLE,
    source: 'shared',
    shared: [
      'Scalar uint8 byte sieve + linear threshold scan',
      'Language big integer as GF(2) bitmask (pivot → bigint map)',
      'Primorial + gcd cofactor stripping',
      'Dense exponent lists',
      'dict/map 1LP hubs',
    ],
    badges: [],
    differs:
      'Go and JavaScript describe themselves as ports of langs/python; all three share the same sieve, GF(2) and factoring structure and differ in language and big-integer type.',
  },
  {
    id: 'grp-packed',
    kind: 'group',
    label: 'Packed-word native implementations',
    parent: ROOT_ID,
    family: null,
    families: PACKED,
    source: 'shared',
    shared: [
      'Scalar uint8 byte sieve',
      'Packed 64-bit-word GF(2) arrays',
      'u64/u128 trial-division fast paths',
      'Typed hash-table 1LP hubs',
    ],
    badges: [],
    differs:
      'Compiled implementations that pack the GF(2) basis into 64-bit words; they differ in big-integer representation and exponent storage (C and Rust sparse, C# dense).',
  },
];

const GROUP_OF: Record<string, string> = {
  python: 'grp-python-style',
  go: 'grp-python-style',
  js: 'grp-python-style',
  c: 'grp-packed',
  rust: 'grp-packed',
  csharp: 'grp-packed',
};

export const IMPL_NODES: VariantNode[] = FAMILIES.map((f) => ({
  id: f.key,
  kind: 'impl' as const,
  label: f.label,
  parent: GROUP_OF[f.key],
  family: f.key,
  families: [f.key],
  source: 'port' as const,
  badges: f.badges,
  shared: f.badges,
  differs: f.differs,
  sourcePath: f.sourcePath,
  build: f.build,
}));

export const STATIC_NODES: VariantNode[] = [ROOT, ...GROUP_NODES, ...IMPL_NODES, ...TARGETS];
