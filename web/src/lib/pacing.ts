// Scroll pacing for the Algorithm page: every beat's runway is assembled from sub-windows measured in vh,
// so each step gets a steady, readable span no matter how big the trace is. Fractions are relative to the
// beat's own progress span (the same convention as AssemblyStage's wb(k, f0, f1)).
import type { Trace } from "./trace";

export type Win = [number, number];
export interface Pace {
  vh: number[]; // section min-heights (vh) for beats 0..5
  fill: Win; // beat 3: relations stream into rows
  flip: Win; // beat 4: exponent → mod-2 parity
  tp: Win; // beat 4: transpose (one rigid fold over the diagonal)
  ep: Win; // beat 4: GF(2) row swaps + XORs
  nulls: Win; // beat 4: pivot/free → null-space vectors
  magicIn: Win; // beat 5
  mp: Win; // beat 5: recipe checks
  finale: Win; // beat 5: p × q = N card (bottoms out at progress 1)
}

// The first and last beats lose 50vh of runway to the viewport (progress is 0 until the stage is pinned and
// 1 once the page bottoms out), so their section height is the effective span + 50.
const EDGE = 50;
const decay = (n: number, at: number, hi: number, lo: number, k: number) => lo + (hi - lo) * Math.exp(-Math.max(0, n - at) / k);

export function paceFor(t: Trace): Pace {
  const M = t.M;
  const units = t.elimination.steps.reduce((a, s) => a + (s.pivot_row >= 0 ? 1 : 0.35), 0);
  const nv = t.elimination.null_space.length;
  const recipes = t.square_pairs.filter((q) => q.basis.length === 1);
  const wi = Math.max(0, recipes.findIndex((q) => q.dep_index === t.first_split_dep));

  // beat 3: a steady per-relation cadence — ~34vh a row on tiny traces, easing to ~14vh on 50-row ones
  const perRow = decay(M, 4, 34, 13, 15);
  const fillVh = M * perRow;
  const b3 = Math.round(fillVh / 0.9);

  // beat 4: lead · flip · settle · transpose · settle · elimination · null space · tail
  const LEAD = 14, FLIP = 72, S1 = 18, TP = 84, S2 = 16, TAIL = 14;
  const perUnit = decay(units, 2, 24, 13, 14);
  const ELIM = Math.max(70, units * perUnit);
  const NULLS = 48 + 5 * Math.min(nv, 14);
  const b4 = LEAD + FLIP + S1 + TP + S2 + ELIM + NULLS + TAIL;
  let c = LEAD;
  const w4 = (len: number): Win => { const a = c / b4; c += len; return [a, c / b4]; };
  const flip = w4(FLIP); c += S1;
  const tp = w4(TP); c += S2;
  const ep = w4(ELIM);
  const nulls = w4(NULLS);

  // beat 5: intro · one steady slot per recipe tried · breath · finale card landing at progress 1
  const cards = wi + 1;
  const perCard = M > 40 ? 62 : 74;
  const INTRO = 26, GAP = 10, FIN = 64, END = 4;
  const b5 = INTRO + cards * perCard + GAP + FIN + END;
  const mp: Win = [INTRO / b5, (INTRO + cards * perCard) / b5];
  const finale: Win = [(b5 - FIN - END) / b5, (b5 - END) / b5];

  return {
    vh: [80 + EDGE, 130, 130, b3, Math.round(b4), Math.round(b5) + EDGE],
    fill: [0.05, 0.95], flip, tp, ep, nulls,
    magicIn: [-0.02, Math.min(0.1, mp[0] * 0.9)], mp, finale,
  };
}

// the N tab is a schematic: same rhythm, fixed runway
export const N_VH = [80 + EDGE, 130, 130, 230, 300, 150 + EDGE];
