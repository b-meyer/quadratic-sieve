// Scroll pacing for the Algorithm page.
//
// Scrolling stays 100% native and continuous. Instead of mapping scroll linearly onto the animation, every beat owns a
// small timeline of RAMPS (the state animates) and HOLDS (the state is completely still: a "notch" to stop and read).
// A beat's timeline is a piecewise-linear warp from "real" scroll position (vh) to a virtual animation axis; the
// components evaluate their usual windows on the warped axis, so a hold is simply a flat stretch of the curve.
//
// Reading budget used below (1000px viewport): a wheel click ≈ 11vh, a comfortable stop ≈ 25–55vh (2–5 clicks).
import type { Trace } from './trace';

export type Win = [number, number];
export type Pts = [number, number][];
export interface Notch {
  f: number;
  label: string;
} // f = fraction of the beat's scroll span (middle of the hold)
export interface BeatPace {
  len: number; // beat span in vh
  warp: Pts; // [real fraction, virtual fraction]
  win: Record<string, Win>; // named windows on the virtual axis
  notches: Notch[];
}
export interface Pace {
  vh: number[];
  beats: BeatPace[];
  total: number;
}

// The first and last beats lose 50vh of runway to the viewport (progress is 0 until the stage is pinned and 1 once the
// page bottoms out), so their section height is the effective span + 50.
export const EDGE = 50;

/**
 * Piecewise-linear lookup (clamped); flat stretches are holds.
 */
export function pw(pts: Pts, x: number): number {
  if (x <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    const [x1, y1] = pts[i];
    if (x <= x1) {
      const [x0, y0] = pts[i - 1];
      return x1 > x0 ? y0 + ((y1 - y0) * (x - x0)) / (x1 - x0) : y1;
    }
  }
  return pts[pts.length - 1][1];
}

class TL {
  r = 0; // real scroll, vh
  v = 0; // virtual animation axis
  pts: [number, number][] = [[0, 0]];
  wins: Record<string, Win> = {};
  holds: { r0: number; r1: number; label: string }[] = [];
  ramp(vh: number, units = vh): this {
    this.r += vh;
    this.v += units;
    this.pts.push([this.r, this.v]);
    return this;
  }
  hold(vh: number, label = ''): this {
    if (vh <= 0) return this;
    const r0 = this.r;
    this.r += vh;
    this.pts.push([this.r, this.v]);
    if (label) this.holds.push({ r0, r1: this.r, label });
    return this;
  }
  win(name: string, fn: () => void): this {
    const a = this.v;
    fn();
    this.wins[name] = [a, this.v];
    return this;
  }
  finish(): BeatPace {
    const L = Math.max(1, this.r),
      V = Math.max(1e-9, this.v);
    const win: Record<string, Win> = {};
    for (const k of Object.keys(this.wins)) win[k] = [this.wins[k][0] / V, this.wins[k][1] / V];
    return {
      len: this.r,
      warp: this.pts.map(([r, v]) => [r / L, v / V] as [number, number]),
      win,
      notches: this.holds.map((h) => ({ f: (h.r0 + h.r1) / 2 / L, label: h.label })),
    };
  }
}

const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));
const assemble = (beats: BeatPace[]): Pace => {
  const vh = beats.map((b, i) => Math.round(b.len) + (i === 0 || i === 5 ? EDGE : 0));
  return { vh, beats, total: vh.reduce((a, b) => a + b, 0) };
};

const cache = new Map<string, Pace>();

/**
 * Scroll pacing per mode. Detailed keeps the tuned reading budget (scale 1). Normal hides the
 * explainer cards and shortens the captions, so every ramp and hold is scaled by NORMAL_SCALE: the
 * same animation plays over less scroll, i.e. the story moves briskly. Because the scale is
 * uniform, each beat's warp and notch fractions are unchanged and the stage thresholds (fractions
 * of the whole runway) stay put — toggling Detailed mid-scroll keeps the stage on the same moment
 * once the scroll offset is re-mapped to the same progress.
 */
export const NORMAL_SCALE = 0.6;

function scaled(p: Pace, scale: number): Pace {
  if (scale === 1) return p;
  const vh = p.vh.map((v) => Math.round(v * scale));
  return { vh, beats: p.beats, total: vh.reduce((a, b) => a + b, 0) };
}

export function paceFor(t: Trace, detailed = true): Pace {
  return scaled(paceForFull(t), detailed ? 1 : NORMAL_SCALE);
}

function paceForFull(t: Trace): Pace {
  const hit = cache.get(t.id);
  if (hit) return hit;
  const B = t.factor_base.length,
    M = t.M;
  const steps = t.elimination.steps;
  const nv = t.elimination.null_space.length;
  const recipes = t.square_pairs.filter((q) => q.basis.length === 1);
  const wi = Math.max(
    0,
    recipes.findIndex((q) => q.dep_index === t.first_split_dep),
  );

  // ---- beat 0 · N, ⌈√N⌉, the target ----
  const b0 = new TL();
  b0.hold(30, 'N')
    .win('sqrt', () => b0.ramp(24))
    .hold(46, '⌈√N⌉ — where x starts')
    .win('travel', () => b0.ramp(32))
    .hold(36, 'X² ≡ Y² (mod N): the goal');

  // ---- beat 1 · factor base, Legendre filter ----
  const b1 = new TL();
  b1.win('fall', () => b1.ramp(26))
    .hold(24, 'f(N) = B primes')
    .win('bloom', () => {
      const bl = clamp(36 + 1.2 * B, 40, 92);
      if (B > 20)
        b1.ramp(bl / 2)
          .hold(22, 'primes spreading out')
          .ramp(bl / 2);
      else b1.ramp(bl);
    })
    .hold(48 + 0.4 * Math.min(B, 50), 'Legendre filter: primes kept vs skipped');

  // ---- beat 2 · the empty B × M grid ----
  const b2 = new TL();
  b2.win('frame', () => {
    const fr = clamp(28 + 1.8 * M, 40, 110);
    if (M > 16)
      b2.ramp(fr / 2)
        .hold(24, 'relation slots opening')
        .ramp(fr / 2);
    else b2.ramp(fr);
  })
    .hold(46, 'B × M grid')
    .win('anchor', () => b2.ramp(26))
    .hold(50, 'M ≥ B + 1: a dependency must exist');

  // ---- beat 3 · sieve fill: continuous within a wave, a notch after every wave ----
  const b3 = new TL();
  const g = M <= 10 ? 1 : M <= 20 ? 2 : M <= 30 ? 3 : Math.ceil(M / 9);
  const rowVh = M <= 10 ? 18 : M <= 20 ? 13 : M <= 30 ? 11 : 9;
  const waveHold = g === 1 ? 30 : 28;
  b3.win('scanIn', () => b3.ramp(14));
  b3.win('fill', () => {
    for (let i = 0; i < M; i++) {
      const last = i === M - 1;
      b3.ramp(0.9 * rowVh, 0.9); // the row lands …
      if (last) b3.hold(waveHold, g === 1 ? 'last row' : 'last wave');
      else if ((i + 1) % g === 0)
        b3.hold(waveHold, g === 1 ? 'row ' + (i + 1) : 'rows ' + (i + 2 - g) + '–' + (i + 1));
      b3.ramp(0.1 * rowVh, 0.1);
    }
  });
  b3.hold(40, 'all ' + M + ' rows filled')
    .win('scanOut', () => b3.ramp(10))
    .hold(8);

  // ---- beat 4 · GF(2): parity · transpose · elimination · null space ----
  const b4 = new TL();
  b4.hold(10);
  b4.win('flip', () => {
    const fl = clamp(54 + 1.2 * M, 60, 110);
    if (M > 12)
      b4.ramp(fl / 2)
        .hold(26, 'parity wave: top rows turned over')
        .ramp(fl / 2);
    else b4.ramp(fl);
  }).hold(54, 'exponent → parity (mod 2)');
  b4.win('tp', () => b4.ramp(86)).hold(50, 'transposed: x on every column');
  const units = steps.reduce((a, s) => a + (s.pivot_row >= 0 ? 1 : 0.35), 0);
  const perUnit = clamp(30 - 0.4 * units, 18, 28);
  const G = steps.length > 12 ? Math.ceil(steps.length / 9) : 1e9; // a longer notch after every G steps on big traces
  b4.win('ep', () => {
    let pi = 0;
    steps.forEach((s, i) => {
      if (s.pivot_row < 0) b4.ramp(0.35 * perUnit, 0.35);
      else {
        pi++;
        b4.ramp(0.9 * perUnit, 0.9); // swap + XOR happen …
        b4.hold(17, pi === 1 ? 'first pivot: swap, XOR, settle' : '');
        b4.ramp(0.1 * perUnit, 0.1);
      }
      if ((i + 1) % G === 0 && i < steps.length - 1)
        b4.hold(34, 'columns ' + (i + 2 - G) + '–' + (i + 1) + ' reduced');
    });
  });
  b4.hold(56, 'reduced GF(2) key (rank ' + t.elimination.rank + ')');
  b4.win('nulls', () => b4.ramp(34 + 4 * Math.min(nv, 14))).hold(
    62,
    'null space: ' + nv + ' dependency recipes',
  );

  // ---- beat 5 · recipes (each its own notch run) and the finale ----
  const b5 = new TL();
  b5.win('magicIn', () => b5.ramp(20)).hold(28, 'the key stays · recipes light columns');
  b5.win('mp', () => {
    for (let c = 0; c <= wi; c++) {
      const win = c === wi;
      const f = c >= 2 && !win ? 0.65 : 1; // later trivial misses move a bit quicker
      const tag = win ? 'winning recipe' : 'recipe ' + (c + 1) + ' — trivial';
      b5.ramp(16, 0.3).hold(26 * f, tag + ': columns lit');
      b5.ramp(12, 0.2).hold(24 * f, tag + ': row sums Σ');
      b5.ramp(10, 0.15).hold(20 * f, 'Y = ∏ p^(Σ/2)');
      b5.ramp(10, 0.17).hold(24 * f, 'X² ≡ Y² (mod N)');
      b5.ramp(12, 0.175)
        .hold(win ? 76 : 42 * f, win ? 'gcd(X − Y, N): non-trivial' : 'gcd = 1 or N: trivial')
        .ramp(0.6, 0.005);
    }
  });
  b5.win('finale', () => b5.ramp(34)).hold(14, 'p × q = N');

  const p = assemble([b0, b1, b2, b3, b4, b5].map((b) => b.finish()));
  cache.set(t.id, p);
  return p;
}

// ---- the N tab: abstract stages keyed on the component's own window coordinates (virtual 0..1 per beat) ----
type Key = [number, number, string?]; // [virtual position, hold vh, label]
function keyed(ramp: number, keys: Key[]): BeatPace {
  const t = new TL();
  let cur = 0;
  for (const [v, h, label] of keys) {
    if (v > cur) {
      t.ramp(ramp * (v - cur), v - cur);
      cur = v;
    }
    t.hold(h, label);
  }
  if (cur < 1) t.ramp(ramp * (1 - cur), 1 - cur);
  return t.finish();
}
const paceNFull: Pace = assemble([
  keyed(130, [
    [0, 26, 'N = p × q'],
    [0.3, 28, 'Miller–Rabin guard'],
    [0.5, 28, 'trial division · s² = N'],
    [0.7, 28, '⌈√N⌉ by Newton'],
    [0.95, 52, 'which algorithm? QS for balanced N'],
    [1, 10],
  ]),
  keyed(110, [
    [0, 12],
    [0.25, 24, 'candidate primes'],
    [0.4, 26, 'Legendre / Euler test'],
    [0.74, 52, 'primes kept vs skipped: B ≈ L(N)^(1/√2)'],
    [1, 30],
  ]),
  keyed(100, [
    [0, 18],
    [0.3, 26, 'interval M & polynomials'],
    [0.62, 40, 'M ≥ |FB| + k rows'],
    [0.9, 44, 'log-sieve · polynomial switching'],
    [1, 18],
  ]),
  keyed(150, [
    [0.04, 18],
    [0.3, 28, 'sieve wave 1'],
    [0.55, 28, 'sieve wave 2'],
    [0.8, 28, 'sieve wave 3 · large primes'],
    [0.96, 54, 'matrix filled'],
    [1, 10],
  ]),
  keyed(170, [
    [0, 18],
    [0.2, 46, 'exponent → parity (mod 2)'],
    [0.5, 40, 'bit-packed XOR'],
    [0.8, 50, 'reduced GF(2) key'],
    [0.9, 40, 'dense vs sparse: O(B³) vs O(B²)'],
    [1, 54, 'null space'],
  ]),
  keyed(150, [
    [0, 18],
    [0.12, 28, 'the key stays · recipes'],
    [0.19, 34, 'recipe 1: trivial'],
    [0.3, 34, 'recipe 2: trivial'],
    [0.42, 34, 'recipe 3: trivial'],
    [0.55, 76, 'recipe 4: non-trivial split'],
    [0.9, 22, 'p × q = N'],
    [1, 8],
  ]),
]);
export const paceN: Pace = paceNFull;
/**
 * The N tab's pacing for a mode (see NORMAL_SCALE).
 */
export function paceNFor(detailed: boolean): Pace {
  return scaled(paceNFull, detailed ? 1 : NORMAL_SCALE);
}
