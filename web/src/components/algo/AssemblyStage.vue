<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, onUpdated, ref, watch } from 'vue';
import { paceFor, pw } from '../../lib/pacing';
import { fmtInt, type Trace, type SquarePair } from '../../lib/trace';

const props = defineProps<{ trace: Trace; progress: number; th: number[] }>();
const pace = computed(() => paceFor(props.trace));

// ---------- helpers ----------
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const sg = (v: number, a: number, b: number) => clamp01((v - a) / (b - a));
const reduced = ref(false);
const ease = (t: number) => (reduced.value ? (t < 0.5 ? 0 : 1) : t * t * (3 - 2 * t));
/**
 * Beat k's position on its warped (ramps + holds) animation axis, 0..1 — see lib/pacing.
 */
const vfrac = (k: number) => {
  const a = props.th[k],
    b = props.th[k + 1];
  return pw(pace.value.beats[k].warp, b > a ? clamp01((props.progress - a) / (b - a)) : 0);
};
/**
 * A named ramp window of beat k.
 */
const wn = (k: number, name: string) => {
  const w = pace.value.beats[k].win[name];
  return sg(vfrac(k), w[0], w[1]);
};

// ---------- measure the stage ----------
const root = ref<HTMLElement | null>(null);
const sw = ref(1000);
const sh = ref(700);
let ro: ResizeObserver | null = null;
onMounted(() => {
  const el = root.value;
  if (el) {
    const m = () => {
      sw.value = el.clientWidth || 1000;
      sh.value = el.clientHeight || 700;
    };
    m();
    ro = new ResizeObserver(m);
    ro.observe(el);
  }
  reduced.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
});
onBeforeUnmount(() => ro?.disconnect());

// ---------- data ----------
const fb = computed(() => props.trace.factor_base);
const B = computed(() => fb.value.length);
const M = computed(() => props.trace.M);
const rels = computed(() => props.trace.relations);
const el = computed(() => props.trace.elimination);
const toBits = (r: string): number[] => Array.from(r, (ch): number => (ch === '1' ? 1 : 0));
const fr = computed(() => {
  const out: number[][][] = [el.value.parity_matrix.map(toBits)];
  for (const d of el.value.frame_deltas) {
    const nx = out[out.length - 1].slice();
    for (const [i, r] of d) nx[i] = toBits(r);
    out.push(nx);
  }
  return out;
});
const ident = computed(() => {
  const out: number[][] = [Array.from({ length: B.value }, (_, i) => i)];
  for (const st of el.value.steps) {
    const nx = out[out.length - 1].slice();
    if (st.pivot_row >= 0 && st.swap_from >= 0 && st.swap_from !== st.pivot_row) {
      const t = nx[st.pivot_row];
      nx[st.pivot_row] = nx[st.swap_from];
      nx[st.swap_from] = t;
    }
    out.push(nx);
  }
  return out;
});
const relX = computed(() => rels.value.map((r) => fmtInt(r.x)));
const relQ = computed(() => rels.value.map((r) => fmtInt(r.q)));

// ---------- layout ----------
// dense heat-map mode (e.g. 97 x 98 at 18 digits): cells too small for numerals, so state is carried by colour alone
const dense = computed(() => Math.max(B.value, M.value) > 44);
// long recipe lists (30+ on the big tabs) show a window around the current recipe so the readout below never gets pushed off the stage
const PILLS = 12;
const pillLo = computed(() =>
  cards.value.length <= PILLS
    ? 0
    : Math.max(0, Math.min(cards.value.length - PILLS, curIdx.value - Math.floor(PILLS / 2))),
);
const pillHi = computed(() => Math.min(cards.value.length, pillLo.value + PILLS));
const shownPills = computed(() =>
  cards.value.slice(pillLo.value, pillHi.value).map((c, i) => ({ c, k: pillLo.value + i })),
);
const wide = computed(() => sw.value >= 800);
const SIDE = computed(() =>
  wide.value ? Math.round(Math.max(290, Math.min(400, sw.value * 0.31))) : 0,
);
const PNH = computed(() => (wide.value ? 0 : 210));
const regW = computed(() => sw.value - SIDE.value);
const regH = computed(() => sh.value - PNH.value);
const PAD = 14,
  TS = 76,
  LFS = 12;
const PH = computed(() => (Math.max(B.value, M.value) > 14 ? 38 : 48));
const LW = computed(() =>
  Math.max(70, Math.round(Math.max(...relX.value.map((s) => s.length), 6) * LFS * 0.62 + 18)),
);
const RW = computed(() =>
  dense.value
    ? 92
    : Math.max(92, Math.round(Math.max(...relQ.value.map((s) => s.length), 6) * LFS * 0.62 + 20)),
);
const availW = computed(() => regW.value - 2 * PAD - LW.value - RW.value);
const availH = computed(() => regH.value - 2 * PAD - TS - PH.value - 12);
const nH = computed(() => Math.max(M.value + 2.5, B.value + 2));
const cellRaw = computed(() =>
  Math.min(availW.value / Math.max(B.value, M.value), availH.value / nH.value),
);
const cell = computed(() =>
  cellRaw.value < 12
    ? Math.max(3, Math.floor(cellRaw.value * 2) / 2)
    : Math.min(92, Math.floor(cellRaw.value)),
);
const gap = computed(() => (cell.value >= 30 ? 3 : cell.value >= 18 ? 2 : 1));
const box = computed(() => cell.value - gap.value);
const kLab = computed(() => Math.max(1, Math.ceil(18 / cell.value)));
const cfs = computed(() =>
  dense.value ? 0 : Math.max(10, Math.min(30, Math.round(cell.value * 0.5))),
);
const gx = computed(
  () => PAD + LW.value + Math.max(0, (availW.value - Math.max(B.value, M.value) * cell.value) / 2),
);
const gy = computed(
  () => PAD + TS + PH.value + 12 + Math.max(0, ((availH.value - nH.value * cell.value) / 2) * 0.7),
);
const hdrY = computed(() => gy.value - PH.value - 6);
const pfs = computed(() => {
  const pd = Math.max(...fb.value.map((f) => String(f.p).length), 1);
  return Math.max(9, Math.min(20, Math.floor((cell.value - 4) / (pd * 0.64))));
});

// ---------- scroll windows (all driven by progress + beat thresholds) ----------
// every window below is a ramp on this beat's warped axis (lib/pacing): between ramps the state holds still — a scroll notch
const sqrtShow = computed(() => wn(0, 'sqrt'));
const nTravel = computed(() => wn(0, 'travel'));
const fall = computed(() => wn(1, 'fall'));
const bloom = computed(() => wn(1, 'bloom'));
const frameOpen = computed(() => wn(2, 'frame'));
const anchorP = computed(() => wn(2, 'anchor'));
const fillP = computed(() => wn(3, 'fill'));
const flipP = computed(() => wn(4, 'flip'));
const tpP = computed(() => wn(4, 'tp'));
const ep = computed(() => wn(4, 'ep'));
const nullsP = computed(() => wn(4, 'nulls'));
const magicIn = computed(() => wn(5, 'magicIn'));
const mp = computed(() => wn(5, 'mp'));
const finaleP = computed(() => wn(5, 'finale'));
// S → E hand-off happens the instant the transpose lands; both layers are styled identically, so it is invisible
const eOn = computed(() => (tpP.value >= 1 ? 1 : 0));
const beat = computed(() => {
  let a = 0;
  for (let i = 0; i < 6; i++) if (props.progress >= props.th[i] - 0.001) a = i;
  return a;
});

const inMagic = computed(() => magicIn.value > 0);
// one transpose only: beat 5 keeps the B × M orientation beat 4 ended on (tpP is clamped at 1 from there on)
const tpE = computed(() => ease(tpP.value));
const flipE = computed(() => (inMagic.value ? 1 : flipP.value));
// the transpose reads as one sheet turning over its main diagonal (a 3D half-turn seen from the front):
// every element — cells, prime tiles, relation labels, frame — is foreshortened across the diagonal by the same
// |cos| of the same eased progress, so nothing leads or lags. Cells/labels never mirror; the frame flips exactly.
const diagM = (s: number) => {
  const a = (1 + s) / 2,
    b = (1 - s) / 2;
  return 'matrix(' + a + ',' + b + ',' + b + ',' + a + ',0,0)';
};
const tpMid = computed(() => tpE.value > 0 && tpE.value < 1);
const flipM = computed(() =>
  tpMid.value ? ' ' + diagM(Math.max(0.12, Math.abs(1 - 2 * tpE.value))) : '',
);
// beat 5 hand-off: the reduced GF(2) strips cross-fade into the same-geometry, same-style original matrix in place
// the S layer hands over to the E layer once, when the transpose lands; the E grid then stays put through beat 5
// (the reduced GF(2) matrix is the "key"; only highlighted solution columns reveal their real exponents)
const sOp = computed(() => (inMagic.value ? 0 : 1 - eOn.value));
const eOp = computed(() => eOn.value);
const boardOp = computed(() => clamp01(nTravel.value * 1.4));

// ---------- beat 3: sieve fill ----------
const fp = computed(() => (inMagic.value ? M.value : fillP.value * M.value));
const ir = computed(() => Math.max(0, Math.min(M.value - 1, Math.floor(fp.value))));
const uCur = computed(() => (fp.value >= M.value ? 1 : fp.value - ir.value));
const feedOp = computed(() => wn(3, 'scanIn') * (1 - wn(3, 'scanOut')) * (inMagic.value ? 0 : 1));
const badgeOp = computed(() => boardOp.value);
const batches = computed(() => {
  const r = rels.value;
  const nb = Math.min(4, r.length);
  const per = Math.ceil(r.length / Math.max(1, nb));
  const out: { idx: number; from: string; to: string; hits: number; start: number; end: number }[] =
    [];
  for (let b = 0; b < nb; b++) {
    const grp = r.slice(b * per, (b + 1) * per);
    if (!grp.length) continue;
    out.push({
      idx: b,
      from: grp[0].x,
      to: grp[grp.length - 1].x,
      hits: grp.length,
      start: b * per,
      end: b * per + grp.length,
    });
  }
  return out;
});
const curBatch = computed(
  () =>
    batches.value.find((b) => ir.value < b.end) ?? batches.value[batches.value.length - 1] ?? null,
);
const curRel = computed(() => rels.value[ir.value] ?? null);
const parts = (i: number) =>
  rels.value[i].exponents.map((e, j) => ({ p: fb.value[j].p, e, j })).filter((x) => x.e > 0);
const filledRows = computed(() => Math.min(M.value, Math.floor(fp.value + 0.22)));

// recipes
const cards = computed<SquarePair[]>(() => {
  const list = props.trace.square_pairs.filter((p) => p.basis.length === 1);
  const first = props.trace.first_split_dep;
  if (first && !list.some((p) => p.dep_index === first)) {
    const ex = props.trace.square_pairs.find((p) => p.dep_index === first);
    if (ex) list.push(ex);
  }
  return list.toSorted((a, b) => (a.basis[0] ?? 0) - (b.basis[0] ?? 0));
});
const picked = ref<number | null>(null);
watch(
  () => props.progress,
  () => (picked.value = null),
);
const winnerIdx = computed(() => {
  const fs = props.trace.first_split_dep;
  const i = cards.value.findIndex((c) => c.dep_index === fs);
  return i >= 0 ? i : cards.value.findIndex((c) => !c.trivial);
});
const wN = computed(() => Math.max(0, winnerIdx.value));
const tick = computed(() => Math.min(wN.value, Math.floor(mp.value * (wN.value + 1))));
const ru = computed(() =>
  picked.value !== null ? 1 : clamp01(mp.value * (wN.value + 1) - tick.value),
);
const curIdx = computed(() => picked.value ?? tick.value);
const curCard = computed(() => cards.value[curIdx.value] ?? null);
const names = (p: SquarePair) => p.basis.map((j) => 'v' + (j + 1)).join(' ⊕ ');
const solved = computed(() => (curCard.value && !curCard.value.trivial ? curCard.value : null));
const recOrder = computed(() =>
  curCard.value ? curCard.value.relations.toSorted((a, b) => a - b) : [],
);
const rowsLit = computed(() => (inMagic.value ? sg(ru.value, 0, 0.3) : 0));
const sumsP = computed(() => (inMagic.value ? sg(ru.value, 0.3, 0.5) : 0));
const yP = computed(() => (inMagic.value ? sg(ru.value, 0.5, 0.65) : 0));
const congP = computed(() => (inMagic.value ? sg(ru.value, 0.65, 0.82) : 0));
const verdictP = computed(() => (inMagic.value ? sg(ru.value, 0.82, 0.995) : 0));
// checking = amber, match = green: the colour only turns green when a non-trivial split lands
const matchP = computed(() =>
  inMagic.value && curCard.value && !curCard.value.trivial ? sg(ru.value, 0.82, 0.93) : 0,
);
const matched = computed(() => matchP.value > 0.5);
const ckVars = computed(() =>
  matched.value
    ? { '--ck': 'var(--color-pass)', '--ck-bg': 'var(--color-pass-bg)', '--ck-fg': '#fff' }
    : {
        '--ck': 'var(--color-xfail)',
        '--ck-bg': 'var(--color-xfail-bg)',
        '--ck-fg': 'var(--color-fg)',
      },
);
const litOf = (i: number) => {
  const idx = recOrder.value.indexOf(i);
  return idx < 0 ? 0 : clamp01(rowsLit.value * (recOrder.value.length + 1) - idx);
};

// ---------- S layer: relations x primes cells ----------
interface SCell {
  k: number;
  x: number;
  y: number;
  lit: number;
  zero: boolean;
  op: number;
  has: boolean;
  odd: boolean;
  ex: string;
  exOp: number;
  w: number;
  sc: number;
  glow: number;
  tgt: boolean;
  cut: boolean;
  title: string;
}
const rowU = (i: number) => fp.value - i;
const contentOp = (i: number) => sg(rowU(i), 0.68, 0.88);
const glowOf = (i: number) =>
  reduced.value || inMagic.value
    ? 0
    : sg(rowU(i), 0.7, 0.88) * (1 - sg(rowU(i), 1.0, 1.35)) * (1 - sg(flipP.value, 0, 0.3));
const slotOp = (i: number) => (inMagic.value ? 1 : clamp01(frameOpen.value * (M.value + 1) - i));
// parity wave: rows turn over top → bottom, each with its own eased slice of the flip window
const waveOf = (i: number) =>
  ease(clamp01(flipE.value * 1.5 - 0.5 * (M.value > 1 ? i / (M.value - 1) : 0)));
const sCells = computed<SCell[]>(() => {
  const out: SCell[] = [];
  const Mv = M.value,
    Bv = B.value,
    c = cell.value;
  // transpose = one rigid fold over the main diagonal: cell (i, j) slides straight to (j, i) on exactly the same
  // eased progress (tpE) as the prime tiles and relation labels, so cells and headers move as one object
  const mv = tpE.value;
  const g = gx.value,
    y0 = gy.value;
  const magic = inMagic.value;
  const f = fillP.value;
  for (let i = 0; i < Mv; i++) {
    const rel = rels.value[i];
    const co = contentOp(i);
    // beat 5: cells start as the parity bits beat 4 ended on, then morph in place back to their raw exponents
    const w = inMagic.value ? 1 - ease(sg(magicIn.value, 0.45, 1)) : waveOf(i);
    const so = slotOp(i);
    const glow = glowOf(i);
    const tg = !magic && f > 0 && f < 1 && i === ir.value && uCur.value < 0.9;
    const lit = magic ? litOf(i) : 0;
    const dim = magic ? 1 - 0.72 * rowsLit.value * (1 - lit) : 1;
    for (let j = 0; j < Bv; j++) {
      const e = rel.exponents[j] ?? 0;
      const sx = g + lerp(j, i, mv) * c,
        sy = y0 + lerp(i, j, mv) * c;
      const filled = co > 0;
      out.push({
        k: i * Bv + j,
        x: sx,
        y: sy,
        lit,
        zero: e === 0,
        op: so * dim,
        has: filled && e > 0,
        odd: e % 2 === 1,
        ex: filled && (e > 0 || (magic && lit > 0.5)) ? String(e) : '',
        exOp: co * (1 - w),
        w,
        sc: 1 + (e % 2 === 1 && !magic ? 0.16 * Math.sin(Math.PI * w) : 0) + glow * 0.06,
        glow: Math.max(glow, lit * 0.6),
        tgt: tg,
        cut: !fb.value[j].kept_by_qr_filter,
        title: filled ? 'x=' + rel.x + '  Q=' + rel.q + '  ' + fb.value[j].p + '^' + e : '',
      });
    }
  }
  return out;
});

// ---------- labels that fly during the transpose ----------
const tiles = computed(() =>
  fb.value.map((f, j) => {
    const t = tpE.value;
    const d = Math.abs(j - (B.value - 1) / 2) / Math.max(1, B.value / 2);
    const bl = ease(clamp01(bloom.value * 1.7 - 0.7 * d));
    return {
      j,
      p: f.p,
      sym: f.p === 2 ? '2' : f.legendre === 1 ? '+1' : '−1',
      cut: !f.kept_by_qr_filter,
      left: lerp(gx.value + j * cell.value, gx.value - LW.value, t),
      top: lerp(hdrY.value, gy.value + j * cell.value, t),
      w: lerp(box.value, LW.value - 8, t),
      h: lerp(PH.value, box.value, t),
      tx: ((B.value - 1) / 2 - j) * cell.value * (1 - bl),
      op: bl * sOp.value,
      title:
        'prime ' +
        f.p +
        ' · (N/' +
        f.p +
        ') = ' +
        f.legendre +
        (f.kept_by_qr_filter ? '' : ' — not a QR, dropped by the filter'),
    };
  }),
);
const relLabels = computed(() =>
  rels.value.map((_, i) => {
    const t = tpE.value;
    const rowSlot = slotOp(i);
    const filled = contentOp(i);
    const hasX = filled > 0;
    const lit = inMagic.value ? litOf(i) : 0;
    const dim = inMagic.value ? 1 - 0.7 * rowsLit.value * (1 - lit) : 1;
    return {
      i,
      left: lerp(gx.value - LW.value, gx.value + i * cell.value, t),
      top: lerp(gy.value + i * cell.value, hdrY.value, t),
      w: lerp(LW.value - 8, box.value, t),
      h: lerp(box.value, PH.value, t),
      xOp: rowSlot * (1 - sg(t, 0.0, 0.35)) * sOp.value * dim,
      rOp: rowSlot * sg(t, 0.65, 1) * sOp.value * dim,
      hasX,
      txt: hasX ? relX.value[i] : i === 0 ? 'x ≥ ⌈√N⌉' : 'x = ?',
      glow: glowOf(i),
      lit,
      anc: i === 0 && !hasX ? anchorP.value : 0,
    };
  }),
);
const qLabels = computed(() =>
  rels.value.map((_, i) => ({
    i,
    y: gy.value + i * cell.value,
    op:
      contentOp(i) *
      sOp.value *
      (1 - sg(tpE.value, 0, 0.2)) *
      (inMagic.value ? 1 - 0.7 * rowsLit.value * (1 - litOf(i)) : 1),
  })),
);

// ---------- E layer: GF(2) elimination replay ----------
const steps = computed(() => el.value.steps);
const stepW = computed(() => steps.value.map((s) => (s.pivot_row >= 0 ? 1 : 0.35)));
const stepCum = computed(() => {
  let c = 0;
  return stepW.value.map((w) => (c += w));
});
const es = computed(() => {
  const n = steps.value.length;
  const cum = stepCum.value;
  const tw = cum[n - 1] ?? 1;
  const x = ep.value * tw;
  if (ep.value >= 1) return { k: n, u: 0 };
  let k = 0;
  while (k < n && cum[k] <= x) k++;
  if (k >= n) return { k: n, u: 0 };
  const start = k ? cum[k - 1] : 0;
  return { k, u: (x - start) / stepW.value[k] };
});
interface ERow {
  s: number;
  y: number;
  label: number;
  bits: number[];
  mask: number[] | null;
  cls: string;
}
const eState = computed(() => {
  const n = steps.value.length;
  const { k, u } = es.value;
  const FR = fr.value,
    ID = ident.value;
  if (k >= n) {
    const rows: ERow[] = FR[n].map((bits, s) => ({
      s,
      y: s,
      label: ID[n][s],
      bits,
      mask: null,
      cls: '',
    }));
    return {
      rows,
      k,
      u,
      col: -1,
      pr: -1,
      sf: -1,
      cleared: [] as number[],
      swapU: 0,
      xorU: 0,
      isPivot: false,
    };
  }
  const st = steps.value[k];
  const pre = FR[k];
  if (st.pivot_row < 0) {
    const rows: ERow[] = pre.map((bits, s) => ({
      s,
      y: s,
      label: ID[k][s],
      bits,
      mask: null,
      cls: '',
    }));
    return {
      rows,
      k,
      u,
      col: st.col,
      pr: -1,
      sf: -1,
      cleared: [] as number[],
      swapU: 0,
      xorU: 0,
      isPivot: false,
    };
  }
  const pr = st.pivot_row;
  const sf = st.swap_from >= 0 && st.swap_from !== pr ? st.swap_from : -1;
  const swapU = sf >= 0 ? ease(sg(u, 0.14, 0.46)) : 0;
  const swapped = pre.slice();
  if (sf >= 0) {
    swapped[pr] = pre[sf];
    swapped[sf] = pre[pr];
  }
  const done = sf < 0 || u >= 0.46;
  const base = done ? swapped : pre;
  const labels = done ? ID[k + 1] : ID[k];
  const xorU = sg(u, 0.52, 0.88);
  const pb = swapped[pr];
  const rows: ERow[] = base.map((bits, s) => {
    let y = s;
    let cls = '';
    if (!done) {
      if (s === pr) y = lerp(pr, sf, swapU);
      else if (s === sf) y = lerp(sf, pr, swapU);
      if (s === pr || s === sf) cls = 'swp';
    }
    let b = bits,
      mask: number[] | null = null;
    if (st.cleared.includes(s)) {
      mask = pb;
      cls = u >= 0.46 ? 'tgt' : cls;
      if (xorU >= 0.5) b = bits.map((v, c) => v ^ pb[c]);
    }
    if (done && s === pr && u > 0.08 && u < 0.94) cls = 'piv';
    return { s, y, label: labels[s], bits: b, mask, cls };
  });
  return { rows, k, u, col: st.col, pr, sf, cleared: st.cleared, swapU, xorU, isPivot: true };
});
const colBand = computed(() => {
  const s = eState.value;
  return s.col < 0 ? 0 : sg(s.u, 0, 0.1) * (1 - sg(s.u, 0.92, 1));
});
const colState = (c: number) => {
  const k = es.value.k;
  if (k > c) return steps.value[c].pivot_row >= 0 ? 'piv' : 'free';
  return k === c ? 'cur' : '';
};
const curVec = computed(() =>
  Math.max(
    0,
    Math.min(el.value.null_space.length - 1, Math.floor(nullsP.value * el.value.null_space.length)),
  ),
);
const vecCols = computed(
  () =>
    new Set(
      nullsP.value > 0 && es.value.k >= steps.value.length && !inMagic.value
        ? (el.value.null_space[curVec.value]?.relations ?? [])
        : [],
    ),
);
const rankSoFar = computed(
  () => steps.value.slice(0, es.value.k).filter((s) => s.pivot_row >= 0).length,
);

// ---------- SVG overlay: chips, tracks, connectors ----------
const lbFs = computed(() =>
  dense.value ? 11 : Math.max(8, Math.min(16, Math.round(cell.value * 0.5))),
);
const lbTxt = (n: number) => (cell.value < 22 ? String(n) : 'r' + n);
// ---------- sieve scanner (sidebar) → smooth hit flies into its row ----------
const chipS = computed(() => Math.max(20, Math.min(26, cell.value * 0.9)));
// reserve the same number of reject rows for every hit of this example, so the card never jumps
const gapsOf = computed(() =>
  rels.value.map((r, i) => {
    const prev =
      i > 0 ? BigInt(rels.value[i - 1].x) : BigInt(String(props.trace.sqrt_n_ceil)) - BigInt(1);
    return Math.max(0, Number(BigInt(r.x) - prev - BigInt(1)));
  }),
);
const slotsN = computed(() => Math.min(3, Math.max(0, ...gapsOf.value)));
const hasMore = computed(() => gapsOf.value.some((g) => g > 3));
const scan = computed(() => {
  const rel = rels.value[ir.value];
  if (!rel) return null;
  const x = BigInt(rel.x),
    n = BigInt(props.trace.n);
  const prev =
    ir.value > 0
      ? BigInt(rels.value[ir.value - 1].x)
      : BigInt(String(props.trace.sqrt_n_ceil)) - BigInt(1);
  const xGap = Math.max(0, Number(x - prev - BigInt(1)));
  const show = Math.min(slotsN.value, xGap);
  const rej = Array.from({ length: show }, (_, k) => {
    const xx = x - BigInt(show - k);
    return { x: fmtInt(xx.toString()), q: fmtInt((xx * xx - n).toString()) };
  });
  return {
    gap,
    more: xGap - show,
    rej,
    slots: Array.from({ length: slotsN.value }, (_, sl) => rej[sl - (slotsN.value - show)] ?? null),
  };
});
const scanOp = computed(() => feedOp.value * (1 - sg(uCur.value, 0.9, 1)));
const rejOp = (sl: number) => sg(uCur.value, 0.03 + sl * 0.07, 0.09 + sl * 0.07) * scanOp.value;
const hitOp = computed(() => sg(uCur.value, 0.3, 0.38) * scanOp.value);
const hitEl = ref<HTMLElement | null>(null);
const hitPos = ref({ x: 0, y: 0 });
function measureHit() {
  const e = hitEl.value,
    r = root.value;
  if (!e || !r) return;
  const a = e.getBoundingClientRect(),
    b = r.getBoundingClientRect();
  const x = Math.round(a.left - b.left + 18),
    y = Math.round(a.top - b.top + 14);
  if (x !== hitPos.value.x || y !== hitPos.value.y) hitPos.value = { x, y };
}
onUpdated(measureHit);
const bez = (a: number, b: number, c: number, d: number, t: number) => {
  const m = 1 - t;
  return m * m * m * a + 3 * m * m * t * b + 3 * m * t * t * c + t * t * t * d;
};
const flight = computed(() => {
  const rel = curRel.value;
  if (!rel || panel.value !== 'fill' || feedOp.value <= 0.01) return null;
  const u = uCur.value;
  const on = sg(u, 0.38, 0.42) * (1 - sg(u, 0.74, 0.84)) * feedOp.value;
  if (on <= 0.005) return null;
  const P0 = hitPos.value;
  if (P0.x <= 0) return null;
  const rowY = gy.value + ir.value * cell.value + cell.value / 2;
  const P3 = { x: gx.value + B.value * cell.value + 6, y: rowY };
  const dx = Math.max(60, P0.x - P3.x);
  const C1 = { x: P0.x - dx * 0.45, y: P0.y },
    C2 = { x: P3.x + dx * 0.45, y: rowY };
  const at = (t: number) => ({
    x: bez(P0.x, C1.x, C2.x, P3.x, t),
    y: bez(P0.y, C1.y, C2.y, P3.y, t),
  });
  const s0 = ease(sg(u, 0.4, 0.64));
  const land = ease(sg(u, 0.62, 0.74));
  const nz = rel.exponents.map((e, j) => ({ e, j })).filter((q) => q.e > 0);
  const lag = 0.07,
    tot = nz.length * lag;
  const chipsOut = nz.map((q, k) => {
    const sk = clamp01(s0 * (1 + tot) - k * lag);
    const a = at(sk);
    const cx = gx.value + q.j * cell.value + cell.value / 2;
    return { j: q.j, e: q.e, x: lerp(a.x, cx, land), y: lerp(a.y, rowY, land) };
  });
  const pl = at(s0);
  const pillW = Math.round(relX.value[ir.value].length * 7.6 + 18);
  return {
    on,
    d:
      'M' +
      P0.x +
      ' ' +
      P0.y +
      ' C' +
      C1.x +
      ' ' +
      C1.y +
      ' ' +
      C2.x +
      ' ' +
      C2.y +
      ' ' +
      P3.x +
      ' ' +
      P3.y,
    chips: chipsOut,
    px: pl.x,
    py: pl.y,
    pw: pillW,
    txt: relX.value[ir.value],
    pillOp: on * (1 - land),
    glow: sg(u, 0.4, 0.5) * (1 - land),
  };
});
const fallLine = computed(() => {
  const x = gx.value + (B.value * cell.value) / 2;
  const y1 = PAD + 34,
    y2 = hdrY.value - 4;
  const f = ease(fall.value);
  const op = fall.value * (1 - anchorP.value) * (1 - feedOp.value);
  return { x, y1, y2, ye: lerp(y1, y2, f), op, f };
});
const swapConn = computed(() => {
  const s = eState.value;
  if (!s.isPivot || s.sf < 0) return null;
  const op = sg(s.u, 0.1, 0.2) * (1 - sg(s.u, 0.46, 0.54));
  if (op <= 0) return null;
  const x = gx.value + M.value * cell.value + 12;
  const y1 = gy.value + s.pr * cell.value + cell.value / 2,
    y2 = gy.value + s.sf * cell.value + cell.value / 2;
  return {
    x,
    y1,
    y2,
    op,
    d:
      'M' +
      (x - 8) +
      ' ' +
      y1 +
      ' C' +
      (x + 20) +
      ' ' +
      y1 +
      ' ' +
      (x + 20) +
      ' ' +
      y2 +
      ' ' +
      (x - 8) +
      ' ' +
      y2,
    mid: (y1 + y2) / 2,
  };
});
const xorConn = computed(() => {
  const s = eState.value;
  if (!s.isPivot || !s.cleared.length) return [];
  const op = sg(s.u, 0.46, 0.56) * (1 - sg(s.u, 0.9, 0.98));
  if (op <= 0) return [];
  const x = gx.value + M.value * cell.value + 12;
  const yp = gy.value + s.pr * cell.value + cell.value / 2;
  return s.cleared.map((r) => {
    const yt = gy.value + r * cell.value + cell.value / 2;
    return {
      r,
      op,
      d:
        'M' +
        (x - 8) +
        ' ' +
        yp +
        ' C' +
        (x + 18) +
        ' ' +
        yp +
        ' ' +
        (x + 18) +
        ' ' +
        yt +
        ' ' +
        (x - 8) +
        ' ' +
        yt,
      yt,
    };
  });
});
const peel = computed(() => {
  const nv = el.value.null_space.length;
  if (nullsP.value <= 0 || inMagic.value) return [];
  const w = 66;
  const x0 = dense.value ? gx.value - LW.value + 8 : gx.value; // dense heat-maps are narrow: let the chips use the label gutters too
  const per = Math.max(
    1,
    Math.floor(
      (dense.value ? M.value * cell.value + LW.value + RW.value - 24 : M.value * cell.value) / w,
    ),
  );
  return el.value.null_space.map((v, k) => {
    const t = ease(clamp01(nullsP.value * (nv + 1.2) - k * 0.9));
    const sx = gx.value + v.free_column * cell.value + cell.value / 2,
      sy = hdrY.value + PH.value / 2;
    const tx = x0 + (k % per) * w + w / 2,
      ty = gy.value + B.value * cell.value + 18 + Math.floor(k / per) * 28;
    return {
      name: v.name,
      n: v.relations.length,
      x: lerp(sx, tx, t),
      y: lerp(sy, ty, t),
      op: clamp01(t * 3) * (1 - magicIn.value),
      cur: k === curVec.value,
    };
  });
});
// beat 5 keeps the transposed B × M grid and the reduced GF(2) key: each recipe lights whole r-columns, which reveal
// their real exponents; the Σ gutter sums those exponents across each prime row (row s carries prime finalId[s])
const finalId = computed(() => ident.value[ident.value.length - 1]);
const litArr = computed(() =>
  Array.from({ length: M.value }, (_, i) => (inMagic.value ? litOf(i) : 0)),
);
const colDim = computed(() => litArr.value.map((l) => 1 - 0.5 * rowsLit.value * (1 - l)));
const recBands = computed(() => {
  if (!inMagic.value || !curCard.value) return [];
  const y = hdrY.value - 52;
  return recOrder.value.map((i) => ({
    i,
    x: gx.value + i * cell.value - 1,
    y,
    h: gy.value + B.value * cell.value - y + 3,
    op: litOf(i) * magicIn.value,
  }));
});
const sumX0 = computed(() => gx.value + M.value * cell.value + 10);
const sumW = computed(() => Math.max(12, Math.min(box.value, Math.floor((RW.value - 18) / 2))));
const sumFs = computed(() => (dense.value ? 9 : Math.max(10, Math.min(cfs.value, 16))));
const sumCells = computed(() => {
  if (!inMagic.value || !curCard.value) return [];
  const tot = curCard.value.summed_exponents;
  return finalId.value.map((lab, s) => {
    const t = tot[lab] ?? 0;
    return {
      j: s,
      y: gy.value + s * cell.value,
      sum: Math.round(t * sumsP.value),
      half: Math.round((t / 2) * yP.value),
      t,
      odd: t % 2 === 1,
      skip: dense.value && s % kLab.value !== 0,
    };
  });
});
// the real x of every relation, pinned on the top edge of its column from the moment the transpose lands
// (vertical when the column is narrow; dense heat-maps label every kLab-th column and keep the rest in tooltips)
const xHeads = computed(() => {
  const op = inMagic.value ? 1 : sg(tpP.value, 0.7, 1);
  if (op <= 0.01) return [];
  return rels.value.map((r, i) => {
    const lit = litArr.value[i];
    const vert = dense.value || box.value < r.x.length * 7.2 + 8;
    return {
      i,
      txt: r.x,
      title: 'x = ' + relX.value[i],
      vert,
      lit: lit > 0.5,
      skip: dense.value && i % kLab.value !== 0,
      left: gx.value + i * cell.value,
      op: op * colDim.value[i],
    };
  });
});
const xTerms = computed(() => (curCard.value ? recOrder.value.map((i) => relX.value[i]) : []));
const yTerms = computed(() =>
  curCard.value
    ? curCard.value.summed_exponents
        .map((t, j) => ({ p: fb.value[j].p, k: t / 2 }))
        .filter((q) => q.k > 0)
    : [],
);

// ---------- side panel ----------
const panel = computed(() => {
  const b = beat.value;
  if (b <= 0) return 'n';
  if (b === 1) return 'fb';
  if (b === 2) return 'frame';
  if (b === 3) return 'fill';
  if (b === 4) {
    if (tpP.value <= 0) return 'flip';
    if (eOn.value < 1) return 'tp';
    if (ep.value < 1) return 'elim';
    return 'nulls';
  }
  return 'magic';
});
watch(panel, () => setTimeout(measureHit, 260));
const flipRow = computed(() =>
  Math.max(0, Math.min(M.value - 1, Math.floor(flipE.value * M.value))),
);
const keptCount = computed(() => fb.value.filter((f) => f.kept_by_qr_filter).length);
const stepPhase = computed(() => {
  const s = eState.value;
  if (!s.isPivot) return s.k >= steps.value.length ? 3 : 0;
  if (s.u < 0.14) return 0;
  if (s.sf >= 0 && s.u < 0.5) return 1;
  if (s.u < 0.9) return 2;
  return 3;
});
const showStepN = computed(() =>
  Math.min(steps.value.length, es.value.k + (es.value.k < steps.value.length ? 1 : 0)),
);
const pivotCols = computed(() => el.value.pivot_columns);
const freeCols = computed(() => el.value.free_columns);

function sCellClass(c: { has: boolean; cut: boolean; tgt: boolean; lit: number; zero: boolean }) {
  const isLit = c.lit > 0.5;
  const cls: string[] = [dense.value ? 'border-0 rounded-[1px]' : 'border rounded-[5px]'];
  if (isLit) {
    cls.push(
      dense.value && c.has
        ? 'border-(--ck) bg-[color-mix(in_srgb,var(--ck)_70%,var(--color-elev-2))]'
        : 'border-(--ck) bg-(--ck-bg)',
    );
  } else if (c.tgt) {
    cls.push(
      'border-accent bg-[color-mix(in_srgb,var(--color-accent-soft)_70%,var(--color-elev-2))]',
    );
  } else if (c.has) {
    cls.push(
      dense.value
        ? 'border-[color-mix(in_srgb,var(--color-accent)_40%,transparent)] bg-[color-mix(in_srgb,var(--color-accent)_55%,var(--color-elev-2))]'
        : 'border-[color-mix(in_srgb,var(--color-accent)_40%,transparent)] bg-accent-soft',
    );
  } else {
    cls.push('border-line-soft bg-elev-2');
  }
  if (c.cut) cls.push('[filter:grayscale(0.55)_opacity(0.75)]');
  return cls;
}

function eCellClass(lit: boolean, cut: boolean, one: boolean, fl: boolean, vt: boolean) {
  const cls: string[] = [dense.value ? 'border-0 rounded-[1px]' : 'border rounded-[5px]'];
  if (lit) {
    if (dense.value) {
      cls.push(
        one
          ? 'border-(--ck) bg-(--ck) text-(--ck) font-extrabold'
          : 'border-(--ck) bg-[color-mix(in_srgb,var(--ck)_24%,var(--color-elev-2))] text-(--ck) font-semibold',
      );
    } else {
      cls.push(
        one
          ? 'border-accent bg-(--ck-bg) text-(--ck) font-extrabold'
          : 'border-(--ck) bg-(--ck-bg) text-(--ck) font-semibold',
      );
    }
  } else if (one) {
    cls.push('border-accent bg-accent text-white font-extrabold');
  } else {
    cls.push('border-line-soft bg-elev-2 text-faint font-semibold');
  }
  if (cut) cls.push('[filter:grayscale(0.55)_opacity(0.75)]');
  if (vt) cls.push('shadow-[inset_0_0_0_2px_var(--color-pass)]');
  if (fl)
    cls.push(
      'z-2 shadow-[0_0_0_calc(var(--pulse)*3px)_var(--color-c3)] [transform:scale(calc(1+var(--pulse)*0.16))]',
    );
  return cls;
}

function stripClass(clsName: string) {
  const r = dense.value ? 'rounded-[2px]' : 'rounded-control';
  if (clsName === 'piv') return `z-2 ${r} bg-accent-soft shadow-[0_0_0_3px_var(--color-accent)]`;
  if (clsName === 'swp') return `z-3 ${r} bg-xfail-bg shadow-[0_0_0_3px_var(--color-c3)]`;
  if (clsName === 'tgt') return `${r} shadow-[0_0_0_2px_var(--color-c3)]`;
  return '';
}

function ehBarClass(st: string, lit: boolean) {
  if (st === 'cur') return 'bg-accent';
  if (st === 'piv') return 'bg-pass';
  if (st === 'free') return 'bg-xfail';
  if (lit) return 'bg-(--ck)';
  return 'bg-line';
}

function ehTextClass(st: string, lit: boolean, vr: boolean, skip: boolean) {
  const cls: string[] = [];
  if (skip) cls.push('invisible');
  if (vr) cls.push('text-pass underline');
  else if (st === 'piv') cls.push('text-pass');
  else if (st === 'free') cls.push('text-xfail');
  else if (lit) cls.push('text-(--ck)');
  return cls;
}

function pillClass(isCur: boolean, isWin: boolean, isDone: boolean, isSkipped: boolean) {
  const cls: string[] = [];
  if (isWin) cls.push('border-pass bg-pass-bg text-pass');
  else if (isCur) cls.push('border-accent bg-accent-soft text-fg');
  else cls.push('border-line bg-panel text-dim');
  if (isSkipped) cls.push('opacity-35 line-through');
  else if (isDone) cls.push('opacity-55');
  return cls;
}
</script>

<template>
  <div ref="root" class="relative size-full overflow-hidden" :style="ckVars">
    <!-- BEAT 0: N enters, then travels up into the board -->
    <div
      class="absolute inset-0 z-4 flex flex-col items-center justify-center gap-10 text-center"
      :style="{
        width: regW + 'px',
        opacity: 1 - sg(nTravel, 0.7, 1),
        transform:
          'translateY(' +
          -(sh / 2 - 46) * ease(nTravel) +
          'px) scale(' +
          lerp(1, 0.3, ease(nTravel)) +
          ')',
        pointerEvents: 'none',
      }"
    >
      <div class="text-14 text-faint font-bold tracking-[0.16em] uppercase">
        The number to factor
      </div>
      <div class="font-mono text-[clamp(40px,7vw,92px)] font-[750] tracking-[-0.03em] tabular-nums">
        {{ fmtInt(trace.n) }}
      </div>
      <div class="text-16 text-dim">
        {{ trace.digits }}-digit semiprime · N = p × q · p and q unknown
      </div>
      <div class="text-dim mt-14 font-mono text-[19px] tabular-nums" :style="{ opacity: sqrtShow }">
        search begins at&nbsp;&nbsp;⌈√N⌉ =
        <b class="text-accent">{{ fmtInt(trace.sqrt_n_ceil) }}</b>
      </div>
    </div>

    <!-- BOARD (matrix region) -->
    <div
      class="absolute top-0 left-0"
      :style="{ width: regW + 'px', height: regH + 'px', opacity: boardOp }"
    >
      <div
        class="rounded-pill text-16 text-dim absolute flex min-w-52 flex-wrap items-center justify-center gap-10 px-8 py-2 font-mono font-bold tracking-[0.03em] tabular-nums"
        :style="{
          opacity: badgeOp,
          left: PAD + 'px',
          width: regW - 2 * PAD + 'px',
          top: PAD + 'px',
        }"
      >
        <span>N = {{ fmtInt(trace.n) }}</span
        ><span class="text-faint inline-block size-9 rounded-full">·</span
        ><span>⌈√N⌉ = {{ fmtInt(trace.sqrt_n_ceil) }}</span
        ><span class="text-faint inline-block size-9 rounded-full">·</span
        ><span class="text-accent font-bold" :style="{ opacity: fall }"
          >f(N) → B = {{ B }} primes</span
        >
      </div>

      <svg
        class="pointer-events-none absolute top-0 left-0 z-6 overflow-visible"
        :width="regW"
        :height="regH"
      >
        <g v-if="fallLine.op > 0.01" :opacity="fallLine.op">
          <line
            :x1="fallLine.x"
            :x2="fallLine.x"
            :y1="fallLine.y1"
            :y2="fallLine.ye"
            stroke="var(--color-accent)"
            stroke-width="2"
            stroke-dasharray="5 4"
          />
          <path
            v-if="fallLine.f > 0.9"
            :d="
              'M' +
              (fallLine.x - 6) +
              ' ' +
              (fallLine.ye - 8) +
              ' L' +
              fallLine.x +
              ' ' +
              fallLine.ye +
              ' L' +
              (fallLine.x + 6) +
              ' ' +
              (fallLine.ye - 8)
            "
            fill="none"
            stroke="var(--color-accent)"
            stroke-width="2"
          />
          <text
            :x="fallLine.x + 12"
            :y="(fallLine.y1 + fallLine.y2) / 2 + 4"
            class="fill-accent text-13 font-mono font-bold"
          >
            f(N) = B
          </text>
        </g>
        <g v-for="b in recBands" :key="'rb' + b.i" :opacity="b.op">
          <rect
            :x="b.x"
            :y="b.y"
            :width="cell + 1"
            :height="b.h"
            rx="6"
            class="fill-(--ck) stroke-(--ck) [fill-opacity:0.16]"
            stroke-width="2"
          />
        </g>
        <g v-if="swapConn" :opacity="swapConn.op">
          <path :d="swapConn.d" fill="none" stroke="var(--color-c3)" stroke-width="3" />
          <text
            :x="swapConn.x + 14"
            :y="swapConn.mid + 6"
            class="fill-c3 text-13 font-mono font-bold"
          >
            ⇅
          </text>
        </g>
        <g v-for="xc in xorConn" :key="'x' + xc.r" :opacity="xc.op">
          <path :d="xc.d" fill="none" stroke="var(--color-accent)" stroke-width="2.4" />
          <circle :cx="gx + M * cell + 4" :cy="xc.yt" r="4" fill="var(--color-accent)" />
          <text
            :x="gx + M * cell + 22"
            :y="xc.yt + 6"
            class="fill-accent text-18 font-mono font-bold"
          >
            ⊕
          </text>
        </g>
        <g v-for="pv in peel" :key="pv.name" :opacity="pv.op">
          <rect
            :x="pv.x - 29"
            :y="pv.y - 12"
            width="58"
            height="24"
            rx="12"
            :fill="pv.cur ? 'var(--color-pass)' : 'var(--color-pass-bg)'"
            stroke="var(--color-pass)"
            stroke-width="1.5"
          />
          <text
            :x="pv.x"
            :y="pv.y + 4.5"
            text-anchor="middle"
            class="font-mono font-extrabold"
            :style="{ fontSize: '12px', fill: pv.cur ? '#fff' : 'var(--color-pass)' }"
          >
            {{ pv.name }} · {{ pv.n }}r
          </text>
        </g>
      </svg>

      <!-- extruding frame -->
      <div
        class="border-accent pointer-events-none absolute rounded-[10px] border-2 bg-[color-mix(in_srgb,var(--color-accent-soft)_40%,transparent)]"
        :style="{
          left: gx - 5 + 'px',
          top: gy - 5 + 'px',
          width: (tpMid ? B : lerp(B, M, tpE)) * cell + 4 + 'px',
          height: Math.max(0, ((tpMid ? M : lerp(M, B, tpE)) * cell + 4) * ease(frameOpen)) + 'px',
          transformOrigin: '5px 5px',
          transform: tpMid ? diagM(1 - 2 * tpE) : undefined,
          opacity: sOp * (frameOpen > 0 ? 1 : 0) + eOp,
        }"
      ></div>

      <!-- prime tiles (header → left rows) -->
      <div
        v-for="t in tiles"
        :key="'t' + t.j"
        class="absolute z-3 flex flex-col items-center justify-center overflow-hidden border"
        :class="[
          dense ? 'rounded-[2px]' : 'rounded-[9px]',
          t.cut
            ? 'border-line bg-elev-2'
            : 'bg-accent-soft border-[color-mix(in_srgb,var(--color-accent)_45%,transparent)]',
        ]"
        :title="t.title"
        :style="{
          left: t.left + 'px',
          top: t.top + 'px',
          width: t.w + 'px',
          height: t.h + 'px',
          opacity: t.op,
          transform: 'translateX(' + t.tx + 'px)' + flipM,
          fontSize: pfs + 'px',
        }"
      >
        <b
          class="font-mono leading-[1.1] font-extrabold tabular-nums"
          :class="[dense ? 'hidden' : '', t.cut ? 'text-faint line-through' : 'text-accent']"
          >{{ t.p }}</b
        ><small class="text-11 text-dim leading-[1.2]" :class="{ hidden: dense }">{{
          t.sym
        }}</small>
      </div>
      <template v-if="dense">
        <div
          v-for="t in tiles"
          :key="'dl' + t.j"
          v-show="t.j % kLab === 0"
          class="absolute text-right font-mono font-[750] tabular-nums"
          :class="t.cut ? 'text-faint line-through' : ''"
          :style="{
            left: t.left + 'px',
            top: t.top + 'px',
            width: t.w + 'px',
            height: box + 'px',
            lineHeight: box + 'px',
            zIndex: 4,
            transform: flipM || undefined,
            opacity: t.op * sg(tpE, 0.6, 1),
            fontSize: Math.max(11, Math.min(18, pfs + 2)) + 'px',
          }"
        >
          {{ t.p }}
        </div>
      </template>
      <!-- relation labels (x at left → r_i on top) -->
      <div
        v-for="l in relLabels"
        :key="'l' + l.i"
        class="text-dim absolute z-3 flex items-center justify-end whitespace-nowrap"
        :style="{
          left: l.left + 'px',
          top: l.top + 'px',
          width: l.w + 'px',
          height: l.h + 'px',
          fontSize: LFS + 'px',
          transform: flipM || undefined,
        }"
      >
        <span
          class="absolute right-0 font-mono tabular-nums"
          :class="{ invisible: dense && l.i % kLab !== 0 && l.lit <= 0.5 && l.glow <= 0.2 }"
          :style="{
            opacity: l.xOp * (l.hasX ? 1 : 0.55 + 0.45 * l.anc),
            color: l.glow > 0.2 ? 'var(--color-accent)' : undefined,
            fontWeight: l.glow > 0.2 || l.lit > 0.5 ? 700 : 500,
          }"
          >{{ l.txt }}</span
        >
        <span
          class="text-dim absolute inset-0 flex flex-col items-center justify-end gap-5 pb-2"
          :style="{ opacity: l.rOp }"
          ><b
            class="font-mono tabular-nums"
            :class="{ invisible: dense && l.i % kLab !== 0 && l.lit <= 0.5 && l.glow <= 0.2 }"
            :style="{ fontSize: lbFs + 'px' }"
            >{{ lbTxt(l.i + 1) }}</b
          ><i class="bg-line block w-full rounded-[3px]" :class="dense ? 'h-3' : 'h-5'"></i
        ></span>
      </div>
      <div
        v-for="q in dense ? [] : qLabels"
        :key="'q' + q.i"
        class="text-dim absolute z-3 font-mono whitespace-nowrap tabular-nums"
        :style="{
          left: gx + B * cell + 10 + 'px',
          top: q.y + 'px',
          height: box + 'px',
          lineHeight: box + 'px',
          opacity: q.op,
          fontSize: LFS + 'px',
        }"
      >
        {{ relQ[q.i] }}
      </div>

      <!-- S layer: relations × primes (exponents → parity, then flies to the transpose) -->
      <div class="absolute inset-0 font-mono tabular-nums" :style="{ opacity: sOp }">
        <div
          v-for="c in sCells"
          :key="c.k"
          class="text-faint absolute top-0 left-0 text-center will-change-transform"
          :class="sCellClass(c)"
          :style="{
            transform: 'translate(' + c.x + 'px,' + c.y + 'px)' + flipM + ' scale(' + c.sc + ')',
            width: box + 'px',
            height: box + 'px',
            opacity: c.op,
            fontSize: cfs + 'px',
            lineHeight: box + 'px',
            boxShadow:
              c.glow > 0.02
                ? '0 0 ' +
                  Math.round(c.glow * 14) +
                  'px ' +
                  Math.round(c.glow * 3) +
                  'px ' +
                  (c.lit > 0 ? 'var(--ck)' : 'var(--color-accent)')
                : undefined,
          }"
          :title="c.title"
        >
          <i
            class="absolute inset-0 font-extrabold not-italic"
            :class="[
              c.lit > 0.5 ? 'text-(--ck)' : 'text-accent',
              { 'text-[0px]': dense, '[filter:opacity(0.45)]': c.zero },
            ]"
            :style="{ opacity: c.exOp * (1 - c.w) }"
            >{{ c.ex }}</i
          >
          <i
            v-if="c.w > 0"
            class="absolute not-italic"
            :class="[
              dense
                ? 'top-0 left-0 size-full rounded-[1px] border-0 text-[0px]'
                : '-top-1 -left-1 h-[calc(100%+2px)] w-[calc(100%+2px)] rounded-[5px] border',
              c.odd
                ? 'border-accent bg-accent font-extrabold text-white'
                : 'border-line-soft bg-elev-2 text-faint font-semibold',
            ]"
            :style="{ opacity: c.w }"
            >{{ c.odd ? 1 : 0 }}</i
          >
        </div>
      </div>

      <!-- sums under the matrix (magic trick lineage) -->
      <div
        v-if="xHeads.length"
        class="pointer-events-none absolute inset-0 z-5 font-mono tabular-nums"
      >
        <div
          v-for="x in xHeads"
          :key="'xh' + x.i"
          class="pointer-events-auto absolute flex font-bold whitespace-nowrap"
          :class="[
            x.vert
              ? 'rotate-180 items-center justify-start text-[10.5px] [writing-mode:vertical-rl]'
              : 'text-12 items-end justify-center',
            x.skip ? 'text-transparent' : x.lit ? 'text-(--ck)' : 'text-fg',
          ]"
          :title="x.title"
          :style="{
            left: x.left + 'px',
            top: hdrY - 50 + 'px',
            width: box + 'px',
            height: '44px',
            opacity: x.op,
            fontSize: dense ? '9px' : undefined,
          }"
        >
          {{ x.txt }}
        </div>
      </div>
      <div
        v-if="sumCells.length"
        class="pointer-events-none absolute inset-0 z-5 font-mono tabular-nums"
        :style="{ opacity: magicIn * sumsP }"
      >
        <div
          class="text-dim absolute text-center font-bold"
          :style="{
            left: sumX0 + 'px',
            top: hdrY + PH - 20 + 'px',
            width: sumW + 'px',
            fontSize: LFS - 1 + 'px',
          }"
        >
          Σ
        </div>
        <div
          class="text-dim absolute text-center font-bold"
          :style="{
            left: sumX0 + sumW + 4 + 'px',
            top: hdrY + PH - 20 + 'px',
            width: sumW + 'px',
            fontSize: LFS - 1 + 'px',
            opacity: yP,
          }"
        >
          ÷ 2
        </div>
        <div
          v-for="s in sumCells"
          :key="'sm' + s.j"
          class="absolute text-center font-extrabold transition-[background,color,border-color] duration-[250ms]"
          :class="[
            dense ? 'rounded-[1px] border-0' : 'rounded-[5px] border',
            s.odd ? 'border-fail bg-fail-bg text-fail' : 'border-(--ck) bg-(--ck-bg) text-(--ck)',
            { '!text-transparent': s.skip },
          ]"
          :style="{
            left: sumX0 + 'px',
            top: s.y + 'px',
            width: sumW + 'px',
            height: box + 'px',
            lineHeight: box + 'px',
            fontSize: sumFs + 'px',
          }"
        >
          {{ s.sum }}
        </div>
        <div
          v-for="s in sumCells"
          :key="'hf' + s.j"
          class="absolute border-(--ck) bg-(--ck) text-center font-extrabold text-(--ck-fg) transition-[background,color,border-color] duration-[250ms]"
          :class="[
            dense ? 'rounded-[1px] border-0' : 'rounded-[5px] border',
            { '!text-transparent': s.skip },
          ]"
          :style="{
            left: sumX0 + sumW + 4 + 'px',
            top: s.y + 'px',
            width: sumW + 'px',
            height: box + 'px',
            lineHeight: box + 'px',
            fontSize: sumFs + 'px',
            opacity: yP,
          }"
        >
          {{ s.half }}
        </div>
        <div
          class="absolute text-left font-bold text-(--ck)"
          :style="{
            left: sumX0 + 'px',
            top: gy + B * cell + 8 + 'px',
            height: '18px',
            lineHeight: '18px',
            fontSize: LFS + 'px',
            opacity: sumsP,
          }"
        >
          all even ✓
        </div>
      </div>

      <!-- E layer: B × M parity matrix, row swaps and XORs -->
      <div
        class="pointer-events-none absolute inset-0 z-2 font-mono tabular-nums"
        :style="{ opacity: eOp }"
      >
        <div
          class="rounded-control absolute bg-[color-mix(in_srgb,var(--color-accent)_12%,transparent)] shadow-[0_0_0_2px_var(--color-accent)]"
          :style="{
            left: gx + Math.max(0, eState.col) * cell + 'px',
            top: gy - 4 + 'px',
            width: box + 'px',
            height: B * cell + 'px',
            opacity: colBand,
          }"
        ></div>
        <div
          v-for="c in M"
          :key="'h' + c"
          class="text-dim absolute flex flex-col items-center justify-end gap-5 pb-2"
          :style="{
            left: gx + (c - 1) * cell + 'px',
            top: hdrY + 'px',
            width: box + 'px',
            height: PH + 'px',
            opacity: colDim[c - 1],
          }"
        >
          <b
            :class="
              ehTextClass(
                colState(c - 1),
                litArr[c - 1] > 0.5,
                vecCols.has(c - 1),
                dense && (c - 1) % kLab !== 0,
              )
            "
            :style="{ fontSize: lbFs + 'px' }"
            >{{ lbTxt(c) }}</b
          ><i
            class="block w-full rounded-[3px]"
            :class="[dense ? 'h-3' : 'h-5', ehBarClass(colState(c - 1), litArr[c - 1] > 0.5)]"
          ></i>
        </div>
        <div
          v-for="r in eState.rows"
          :key="'s' + r.s"
          class="absolute top-0 left-0 will-change-transform"
          :class="stripClass(r.cls)"
          :style="{
            transform: 'translate(' + gx + 'px,' + (gy + r.y * cell) + 'px)',
            width: M * cell + 'px',
            height: box + 'px',
            '--pulse': String(Math.sin(Math.PI * eState.xorU)),
          }"
        >
          <div
            class="absolute z-3 flex flex-col items-center justify-center overflow-hidden border font-sans normal-nums"
            :class="[
              dense ? 'rounded-[2px]' : 'rounded-[9px]',
              !fb[r.label].kept_by_qr_filter
                ? 'border-line bg-elev-2'
                : 'bg-accent-soft border-[color-mix(in_srgb,var(--color-accent)_45%,transparent)]',
            ]"
            :style="{
              width: LW - 8 + 'px',
              left: -LW + 'px',
              top: 0,
              height: box + 'px',
              fontSize: pfs + 'px',
            }"
          >
            <b
              class="font-mono leading-[1.1] font-extrabold tabular-nums"
              :class="[
                dense ? 'hidden' : '',
                !fb[r.label].kept_by_qr_filter ? 'text-faint line-through' : 'text-accent',
              ]"
              >{{ fb[r.label].p }}</b
            ><small class="text-11 text-dim leading-[1.2]" :class="{ hidden: dense }">{{
              fb[r.label].p === 2 ? '2' : fb[r.label].legendre === 1 ? '+1' : '−1'
            }}</small>
          </div>
          <div
            v-if="dense"
            class="absolute top-0 text-right font-[750]"
            :class="[
              !fb[r.label].kept_by_qr_filter ? 'text-faint line-through' : 'text-fg',
              { invisible: Math.round(r.y) % kLab !== 0 },
            ]"
            :style="{
              width: LW - 8 + 'px',
              left: -LW + 'px',
              height: box + 'px',
              lineHeight: box + 'px',
              zIndex: 4,
              fontSize: Math.max(11, Math.min(18, pfs + 2)) + 'px',
            }"
          >
            {{ fb[r.label].p }}
          </div>
          <div
            v-for="c in M"
            :key="c"
            class="absolute top-0 text-center"
            :class="
              eCellClass(
                litArr[c - 1] > 0.5,
                !fb[r.label].kept_by_qr_filter,
                r.bits[c - 1] === 1,
                r.mask !== null && r.mask[c - 1] === 1 && eState.xorU > 0 && eState.xorU < 1,
                vecCols.has(c - 1),
              )
            "
            :style="{
              left: (c - 1) * cell + 'px',
              width: box + 'px',
              height: box + 'px',
              lineHeight: box + 'px',
              fontSize: cfs + 'px',
              opacity: colDim[c - 1],
            }"
            :title="
              dense && litArr[c - 1] > 0.5
                ? 'x = ' +
                  relX[c - 1] +
                  ' · ' +
                  fb[r.label].p +
                  '^' +
                  rels[c - 1].exponents[r.label]
                : undefined
            "
          >
            <template v-if="!dense && litArr[c - 1] > 0.02">
              <span class="absolute inset-0" :style="{ opacity: 1 - litArr[c - 1] }">{{
                r.bits[c - 1]
              }}</span>
              <span
                class="absolute inset-0 font-extrabold text-(--ck)"
                :class="{ '!opacity-50': rels[c - 1].exponents[r.label] === 0 }"
                :style="{ opacity: litArr[c - 1] }"
                >{{ rels[c - 1].exponents[r.label] }}</span
              >
              <u
                class="absolute top-2 left-3 leading-none font-bold text-(--ck) no-underline"
                :style="{
                  opacity: litArr[c - 1],
                  fontSize: Math.max(8, Math.min(11, Math.round(box * 0.26))) + 'px',
                }"
                >{{ rels[c - 1].exponents[r.label] % 2 }}</u
              >
            </template>
            <template v-else>{{ r.bits[c - 1] }}</template>
          </div>
        </div>
      </div>
    </div>

    <!-- SIDE PANEL: live readout -->
    <aside
      class="short:pt-14 absolute z-5 overflow-hidden bg-[color-mix(in_srgb,var(--color-elev-2)_55%,transparent)]"
      :class="
        wide
          ? 'border-line-soft top-0 bottom-0 border-l px-18 pt-18 pb-16'
          : 'border-line-soft right-0 bottom-0 left-0 w-auto border-t px-14 py-10'
      "
      :style="wide ? { left: regW + 'px', width: SIDE + 'px' } : { height: PNH + 'px' }"
    >
      <Transition
        mode="out-in"
        enter-active-class="transition-opacity duration-[160ms] ease-in-out motion-reduce:transition-none"
        leave-active-class="transition-opacity duration-[160ms] ease-in-out motion-reduce:transition-none"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div :key="panel" class="short:gap-9 flex flex-col gap-12">
          <template v-if="panel === 'n'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              The target
            </div>
            <div
              class="short:text-[25px] font-mono text-[30px] leading-[1.1] font-extrabold tracking-[-0.02em] break-all tabular-nums"
            >
              {{ fmtInt(trace.n) }}
            </div>
            <div
              class="short:gap-6 *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:text-fg **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div class="border-line bg-panel">
                <span>digits</span><b>{{ trace.digits }}</b>
              </div>
              <div class="border-line bg-panel">
                <span>bits</span><b>{{ trace.bits }}</b>
              </div>
              <div class="border-accent bg-accent-soft">
                <span>⌈√N⌉ — where we start</span><b>{{ fmtInt(trace.sqrt_n_ceil) }}</b>
              </div>
              <div class="border-line bg-panel"><span>unknown</span><b>p × q = N</b></div>
            </div>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              We never divide N. We hunt for squares that agree modulo N.
            </p>
          </template>

          <template v-else-if="panel === 'fb'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Factor base · f(N) = B
            </div>
            <div
              class="short:gap-6 *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div class="border-accent bg-accent-soft">
                <span>B primes</span><b class="text-fg">{{ B }}</b>
              </div>
              <div class="border-line bg-panel">
                <span>kept (N/p) = +1</span><b class="text-pass">{{ keptCount }}</b>
              </div>
            </div>
            <div
              class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 font-mono leading-[1.55] tabular-nums"
            >
              {{ trace.bound_formula }}
            </div>
            <div
              class="short:gap-3 *:rounded-pill *:text-14 *:short:px-7 *:short:py-1 *:short:text-12 **:[small]:text-dim **:[small]:short:text-[9.5px] flex flex-wrap gap-5 font-mono tabular-nums *:border *:px-9 *:py-3 *:font-bold **:[small]:ml-3 **:[small]:text-[10.5px] **:[small]:font-semibold"
            >
              <span
                v-for="f in fb"
                :key="f.p"
                :class="
                  !f.kept_by_qr_filter
                    ? 'border-line bg-elev-2 text-faint line-through'
                    : 'bg-accent-soft text-accent border-[color-mix(in_srgb,var(--color-accent)_35%,transparent)]'
                "
                >{{ f.p }}<small>{{ f.p === 2 ? '' : f.legendre === 1 ? '+1' : '−1' }}</small></span
              >
            </div>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              A prime p can divide x² − N only if N is a square mod p, i.e. (N/p) = +1. Others are
              struck out.
            </p>
          </template>

          <template v-else-if="panel === 'frame'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              The empty matrix
            </div>
            <div
              class="short:gap-6 *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div class="border-line bg-panel">
                <span>columns = primes B</span><b class="text-fg">{{ B }}</b>
              </div>
              <div class="border-accent bg-accent-soft">
                <span>rows = relations M = B + 1</span><b class="text-fg">{{ M }}</b>
              </div>
              <div class="border-line bg-panel">
                <span>M &gt; B ⇒ nullity ≥</span><b class="text-pass">1</b>
              </div>
              <div class="border-line bg-panel">
                <span>cells</span><b class="text-fg">{{ B * M }}</b>
              </div>
            </div>
            <p
              class="text-14 text-dim short:text-13 short:leading-[1.45] **:[b]:text-fg m-0 leading-[1.55]"
            >
              Each row will hold one smooth value Q(x) = x² − N written as prime exponents. We begin
              at x = ⌈√N⌉ =
              <b class="font-mono tabular-nums">{{ fmtInt(trace.sqrt_n_ceil) }}</b> and march right.
            </p>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              This trace replays the core single-polynomial pipeline; Spec v3 sieves SIQS
              polynomials Q_poly(x) = A·x² + 2·B·x + C over x ∈ [−M, M] and adds a −1 sign column.
            </p>
          </template>

          <template v-else-if="panel === 'fill'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Sieve batches
            </div>
            <div
              class="short:gap-6 *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:text-fg **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div class="border-accent bg-accent-soft">
                <span>rows filled</span><b>{{ filledRows }} / {{ M }}</b>
              </div>
              <div class="border-line bg-panel">
                <span>x scanned</span><b>{{ trace.sieve.scanned.toLocaleString() }}</b>
              </div>
            </div>
            <div
              class="short:gap-3 *:text-13 *:text-dim *:short:px-9 *:short:py-3 *:short:text-12 **:[b]:text-fg **:[em]:text-pass flex flex-col gap-5 *:grid *:grid-cols-[auto_1fr_auto] *:items-baseline *:gap-8 *:rounded-[10px] *:border *:px-10 *:py-6 **:[em]:font-mono **:[em]:font-bold **:[em]:not-italic **:[em]:tabular-nums"
            >
              <div
                v-for="bt in batches"
                :key="bt.idx"
                :class="
                  curBatch && curBatch.idx === bt.idx
                    ? 'border-accent bg-accent-soft opacity-100'
                    : 'border-line-soft opacity-60'
                "
              >
                <b>Batch {{ bt.idx + 1 }}</b
                ><span class="font-mono tabular-nums"
                  >x {{ fmtInt(bt.from) }} … {{ fmtInt(bt.to) }}</span
                ><em>{{ Math.max(0, Math.min(filledRows, bt.end) - bt.start) }} / {{ bt.hits }}</em>
              </div>
            </div>
            <div
              v-if="curRel && scan"
              class="border-line bg-panel flex flex-col gap-4 rounded-[12px] border px-10 pt-9 pb-10"
            >
              <div class="text-12 text-dim flex items-baseline justify-between">
                <b class="text-fg font-bold whitespace-nowrap"
                  >Batch {{ curBatch ? curBatch.idx + 1 : 1 }} · testing x</b
                ><span class="text-faint font-mono text-[10.5px] whitespace-nowrap tabular-nums"
                  >✗ reject · ✓ smooth</span
                >
              </div>
              <div
                v-if="hasMore"
                class="text-faint block min-h-18 overflow-hidden rounded-[8px] px-8 py-0 font-mono text-[12.5px] whitespace-nowrap tabular-nums"
                :style="{ opacity: scanOp * sg(uCur, 0.01, 0.05) }"
              >
                {{ scan.more > 0 ? '⋯ ' + scan.more.toLocaleString() + ' earlier x rejected' : '' }}
              </div>
              <div
                v-for="(r, sl) in scan.slots"
                :key="sl"
                class="text-faint grid min-h-25 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-8 overflow-hidden rounded-[8px] px-8 py-3 font-mono text-[12.5px] whitespace-nowrap tabular-nums"
                :style="{ opacity: r ? rejOp(sl) : 0 }"
              >
                <template v-if="r"
                  ><span>x {{ r.x }}</span
                  ><span class="overflow-hidden text-right text-ellipsis opacity-75"
                    >Q {{ r.q }}</span
                  ><i class="text-13 text-fail not-italic">✗</i></template
                >
              </div>
              <div
                ref="hitEl"
                class="border-accent bg-accent-soft text-fg grid min-h-25 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-8 overflow-hidden rounded-[8px] border px-8 py-5 font-mono text-[12.5px] font-semibold whitespace-nowrap tabular-nums"
                :style="{ opacity: hitOp * (1 - 0.55 * sg(uCur, 0.42, 0.5)) }"
              >
                <span>x {{ relX[ir] }}</span
                ><span class="overflow-hidden text-right text-ellipsis">Q {{ relQ[ir] }}</span
                ><i class="text-14 text-accent not-italic">✓</i>
                <div class="text-14 text-accent col-span-full font-extrabold whitespace-normal">
                  <template v-for="(pt, n) in parts(ir)" :key="pt.j"
                    ><span v-if="n"> · </span>{{ pt.p
                    }}<sup v-if="pt.e > 1">{{ pt.e }}</sup></template
                  >
                </div>
              </div>
            </div>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              Smooth hit rate
              {{ (trace.sieve.hit_rate * 100).toFixed(trace.sieve.hit_rate < 0.01 ? 3 : 1) }} % —
              most x are rejected.
            </p>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              Spec v3 keeps more hits: a uint8 byte sieve with p ≤ 29 skipped in the inner loop,
              plus 1LP partials that pair into full relations.
            </p>
          </template>

          <template v-else-if="panel === 'flip'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Transform · exponent → parity
            </div>
            <div
              class="border-accent text-24 text-accent flex items-center justify-center gap-12 rounded-[12px] border border-dashed p-10 font-mono font-extrabold tabular-nums"
            >
              <span>e</span><i class="text-faint not-italic">→</i><span>e mod 2</span>
            </div>
            <div
              class="*:text-15 flex flex-wrap gap-6 font-mono tabular-nums *:rounded-[8px] *:px-10 *:py-4 *:font-bold"
            >
              <span
                v-for="e in [0, 1, 2, 3, 4]"
                :key="e"
                :class="e % 2 ? 'bg-accent text-white' : 'bg-elev-2 text-dim'"
                >{{ e }} → {{ e % 2 }}</span
              >
            </div>
            <div
              class="border-line bg-panel short:px-10 short:py-6 col-span-full flex min-w-0 flex-col gap-3 rounded-[12px] border px-12 py-9"
            >
              <span class="text-12 text-dim leading-[1.25]"
                >row {{ flipRow + 1 }} · x = {{ relX[flipRow] }}</span
              >
              <div
                class="short:mt-2 short:gap-x-2 short:gap-y-3 *:short:min-w-26 *:short:gap-1 **:[b]:rounded-control **:[b]:short:py-1 **:[b]:short:text-14 **:[small]:text-11 **:[small]:text-faint **:[small]:short:text-[9.5px] mt-4 flex flex-wrap gap-4 font-mono tabular-nums *:flex *:min-w-32 *:flex-col *:items-center *:gap-3 **:[b]:w-full **:[b]:py-2 **:[b]:text-center **:[b]:text-[17px]"
              >
                <div v-for="(f, j) in fb" :key="j">
                  <small>{{ f.p }}</small
                  ><b class="text-fg">{{ rels[flipRow].exponents[j] }}</b
                  ><b
                    :class="
                      rels[flipRow].exponents[j] % 2 ? 'bg-accent text-white' : 'bg-elev-2 text-dim'
                    "
                    :style="{ opacity: waveOf(flipRow) > 0.3 ? 1 : 0.2 }"
                    >{{ rels[flipRow].exponents[j] % 2 }}</b
                  >
                </div>
              </div>
            </div>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              Only odd/even matters for a perfect square, so every number collapses to a bit.
            </p>
          </template>

          <template v-else-if="panel === 'tp'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Transpose
            </div>
            <div
              class="short:gap-6 *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:text-fg **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div class="border-line bg-panel">
                <span>was</span><b>{{ M }} × {{ B }}</b>
              </div>
              <div class="border-accent bg-accent-soft">
                <span>now</span><b>{{ B }} × {{ M }}</b>
              </div>
            </div>
            <p
              class="text-14 text-dim short:text-13 short:leading-[1.45] **:[b]:text-fg m-0 leading-[1.55]"
            >
              Primes become rows, relations become columns, so we can add (XOR)
              <b>relations</b> together by combining columns — and find which ones cancel to zero.
            </p>
          </template>

          <template v-else-if="panel === 'elim'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              GF(2) elimination · step {{ showStepN }} / {{ steps.length }}
            </div>
            <div
              class="short:text-[25px] font-mono text-[30px] leading-[1.1] font-extrabold tracking-[-0.02em] break-all tabular-nums"
            >
              column r{{ Math.max(0, eState.col) + 1 }}
            </div>
            <div
              class="text-15 short:px-10 short:py-5 short:text-[13.5px] **:[b]:text-fg flex items-baseline gap-9 rounded-[11px] border px-11 py-8 **:[i]:text-[17px] **:[i]:not-italic"
              :class="
                stepPhase === 0
                  ? 'border-accent bg-accent-soft text-fg'
                  : stepPhase > 0
                    ? 'border-line-soft text-dim'
                    : 'border-line-soft text-faint'
              "
            >
              <i>①</i
              ><span v-if="eState.isPivot"
                >pivot: a 1 in row <b class="font-mono tabular-nums">{{ eState.pr + 1 }}</b> (prime
                {{ fb[ident[eState.k + 1]?.[eState.pr] ?? 0].p }})</span
              ><span v-else
                >no 1 left at or below row {{ rankSoFar + 1 }} →
                <b class="!text-xfail">free column</b></span
              >
            </div>
            <div
              v-if="eState.isPivot"
              class="text-15 short:px-10 short:py-5 short:text-[13.5px] **:[b]:text-fg flex items-baseline gap-9 rounded-[11px] border px-11 py-8 **:[i]:text-[17px] **:[i]:not-italic"
              :class="
                stepPhase === 1
                  ? 'border-accent bg-accent-soft text-fg'
                  : stepPhase > 1
                    ? 'border-line-soft text-dim'
                    : 'border-line-soft text-faint'
              "
            >
              <i>②</i
              ><span v-if="eState.sf >= 0"
                >swap rows <b class="font-mono tabular-nums">{{ eState.pr + 1 }}</b> ⇅
                <b class="font-mono tabular-nums">{{ eState.sf + 1 }}</b></span
              ><span v-else>already in place — no swap</span>
            </div>
            <div
              v-if="eState.isPivot"
              class="text-15 short:px-10 short:py-5 short:text-[13.5px] **:[b]:text-fg flex items-baseline gap-9 rounded-[11px] border px-11 py-8 **:[i]:text-[17px] **:[i]:not-italic"
              :class="
                stepPhase === 2
                  ? 'border-accent bg-accent-soft text-fg'
                  : stepPhase > 2
                    ? 'border-line-soft text-dim'
                    : 'border-line-soft text-faint'
              "
            >
              <i>③</i
              ><span v-if="eState.cleared.length"
                >XOR pivot row into rows
                <b class="font-mono tabular-nums">{{
                  eState.cleared.map((r) => r + 1).join(', ')
                }}</b></span
              ><span v-else>nothing to clear in this column</span>
            </div>
            <div
              class="short:gap-6 *:border-line *:bg-panel *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div>
                <span>pivots so far (rank)</span><b class="text-pass">{{ rankSoFar }}</b>
              </div>
              <div>
                <span>free columns so far</span
                ><b class="text-fg">{{ Math.min(es.k, steps.length) - rankSoFar }}</b>
              </div>
            </div>
            <p class="text-14 text-dim short:text-13 short:leading-[1.45] m-0 leading-[1.55]">
              1 ⊕ 1 = 0. XORing the pivot row clears every other 1 in the column.
            </p>
          </template>

          <template v-else-if="panel === 'nulls'">
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              Pivot vs free columns
            </div>
            <div
              class="short:gap-6 *:border-line *:bg-panel *:short:px-10 *:short:py-6 **:[b]:text-22 **:[b]:short:text-[19px] **:[span]:text-12 **:[span]:text-dim grid grid-cols-2 gap-8 *:flex *:min-w-0 *:flex-col *:gap-3 *:rounded-[12px] *:border *:px-12 *:py-9 **:[b]:font-mono **:[b]:tabular-nums **:[span]:leading-[1.25]"
            >
              <div>
                <span>rank (pivot columns)</span><b class="text-pass">{{ el.rank }}</b>
              </div>
              <div>
                <span>nullity (free columns)</span><b class="text-xfail">{{ el.nullity }}</b>
              </div>
            </div>
            <div
              class="short:gap-3 *:rounded-pill *:text-14 *:short:px-7 *:short:py-1 *:short:text-12 flex flex-wrap gap-5 font-mono tabular-nums *:border *:px-9 *:py-3 *:font-bold"
            >
              <span v-for="c in pivotCols" :key="'pc' + c" class="border-pass bg-pass-bg text-pass"
                >r{{ c + 1 }}</span
              ><span
                v-for="c in freeCols"
                :key="'fc' + c"
                class="border-xfail bg-xfail-bg text-xfail"
                >r{{ c + 1 }}</span
              >
            </div>
            <div
              v-for="(v, k) in el.null_space"
              :key="v.name"
              class="bg-pass-bg text-14 rounded-[9px] border px-10 py-5 font-mono tabular-nums"
              :class="k === curVec ? 'border-pass text-fg' : 'text-dim border-transparent'"
              :style="{ opacity: nullsP * (el.null_space.length + 1) > k ? 1 : 0.15 }"
            >
              <b class="text-pass mr-6">{{ v.name }}</b> =
              {{ v.relations.map((r) => 'r' + (r + 1)).join(' ⊕ ') }}
            </div>
            <p
              class="text-14 text-dim short:text-13 short:leading-[1.45] **:[b]:text-fg m-0 leading-[1.55]"
            >
              Each free column peels off one <b>null vector</b>: a set of relations whose parities
              XOR to zero — their product is a perfect square.
            </p>
          </template>

          <template v-else>
            <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
              The magic trick
            </div>
            <div class="short:gap-4 flex flex-wrap gap-6">
              <span
                v-if="winnerIdx >= 0 && curIdx >= winnerIdx && picked === null && finaleP > 0"
                class="text-pass mr-2 self-center text-[12.5px] font-bold"
                >stopped — answer found</span
              >
              <span v-if="pillLo > 0" class="text-faint self-center px-2 font-mono text-[11.5px]"
                >‹ {{ pillLo }}</span
              >
              <button
                v-for="{ c, k } in shownPills"
                :key="c.dep_index"
                class="rounded-pill text-13 short:px-8 short:py-2 short:text-[11.5px] cursor-pointer border px-11 py-4 font-mono"
                :class="
                  pillClass(
                    k === curIdx,
                    !c.trivial && k === curIdx && matched,
                    picked === null && k < curIdx,
                    k > winnerIdx,
                  )
                "
                :title="k > winnerIdx ? 'stopped — answer already found (click to inspect)' : ''"
                @click="picked = k"
              >
                {{ names(c) }}
              </button>
              <span
                v-if="pillHi < cards.length"
                class="text-faint self-center px-2 font-mono text-[11.5px]"
                >{{ cards.length - pillHi }} ›</span
              >
            </div>
            <div
              v-if="curCard"
              class="short:gap-5 short:px-11 short:py-8 **:[b]:text-fg **:[span]:text-faint **:[span]:short:text-[10.5px] flex flex-col gap-7 rounded-[12px] border px-13 py-11 **:[em]:font-bold **:[em]:text-(--ck) **:[em]:not-italic **:[span]:block **:[span]:text-[11.5px] **:[span]:tracking-normal **:[span]:normal-case"
              :class="
                matched
                  ? 'border-pass bg-pass-bg'
                  : rowsLit > 0
                    ? 'border-xfail bg-xfail-bg'
                    : 'border-line bg-panel'
              "
            >
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] leading-[1.4] break-words"
                :style="{ opacity: 0.35 + 0.65 * rowsLit }"
              >
                <span>columns</span> {{ recOrder.map((i) => 'r' + (i + 1)).join(' ⊕ ') }}
              </div>
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] leading-[1.4] break-words"
                :style="{ opacity: 0.15 + 0.85 * sumsP }"
              >
                <span>row sums Σ (one per prime)</span> {{ curCard.summed_exponents.join(' ') }}
                <em>{{ curCard.all_even ? 'all even ✓' : '' }}</em>
              </div>
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] font-mono leading-[1.4] break-words tabular-nums"
                :style="{ opacity: 0.15 + 0.85 * sumsP }"
              >
                <span>X = ∏ x<sub>i</sub> mod N</span> {{ xTerms.slice(0, 5).join(' × ')
                }}{{ xTerms.length > 5 ? ' …' : '' }} = <b>{{ fmtInt(curCard.X) }}</b>
              </div>
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] font-mono leading-[1.4] break-words tabular-nums"
                :style="{ opacity: 0.15 + 0.85 * yP }"
              >
                <span>Y = ∏ p<sup>Σ/2</sup> mod N</span>
                <template v-for="(q, n) in yTerms" :key="q.p"
                  ><template v-if="n"> · </template>{{ q.p
                  }}<sup v-if="q.k > 1">{{ q.k }}</sup></template
                >
                = <b>{{ fmtInt(curCard.Y) }}</b>
              </div>
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] font-mono leading-[1.4] break-words tabular-nums"
                :style="{ opacity: 0.15 + 0.85 * congP }"
              >
                <span>X² ≡ Y² (mod N)</span> {{ fmtInt(curCard.x2_mod_n) }}
                <em v-if="curCard.congruent">✓</em>
              </div>
              <div
                class="text-14 short:text-[12.5px] short:leading-[1.32] font-mono leading-[1.4] break-words tabular-nums"
                :style="{ opacity: 0.15 + 0.85 * congP }"
              >
                <span>gcd(X−Y, N)</span> <b>{{ fmtInt(curCard.gcd_minus) }}</b> &nbsp;
                <span>gcd(X+Y, N)</span> <b>{{ fmtInt(curCard.gcd_plus) }}</b>
              </div>
              <div
                class="text-14 short:text-13 font-extrabold tracking-[0.04em]"
                :class="curCard.trivial ? 'text-xfail' : 'text-pass'"
                :style="{ opacity: curCard.trivial ? verdictP : matchP }"
              >
                {{ curCard.trivial ? 'TRIVIAL — next recipe' : 'NON-TRIVIAL SPLIT — stop' }}
              </div>
            </div>
          </template>
        </div>
      </Transition>
    </aside>

    <!-- smooth hit flying out of the sidebar into its row -->
    <svg
      v-if="flight"
      class="pointer-events-none absolute top-0 left-0 z-8 overflow-visible"
      :width="sw"
      :height="sh"
    >
      <path
        :d="flight.d"
        fill="none"
        stroke="var(--color-accent)"
        stroke-width="2"
        stroke-dasharray="3 6"
        :opacity="flight.on * 0.5"
      />
      <g v-for="ch in flight.chips" :key="'fc' + ch.j" :opacity="flight.on">
        <rect
          :x="ch.x - chipS / 2"
          :y="ch.y - chipS / 2"
          :width="chipS"
          :height="chipS"
          rx="6"
          fill="var(--color-accent)"
          stroke="var(--color-elev)"
          stroke-width="2"
        />
        <text
          :x="ch.x"
          :y="ch.y + chipS * 0.17"
          text-anchor="middle"
          class="fill-white font-mono font-extrabold"
          :style="{ fontSize: Math.round(chipS * 0.56) + 'px' }"
        >
          {{ ch.e }}
        </text>
      </g>
      <g :opacity="flight.pillOp">
        <rect
          :x="flight.px - flight.pw / 2"
          :y="flight.py - 12"
          :width="flight.pw"
          height="24"
          rx="12"
          fill="var(--color-elev)"
          stroke="var(--color-accent)"
          stroke-width="2"
        />
        <text
          :x="flight.px"
          :y="flight.py + 4.5"
          text-anchor="middle"
          class="fill-accent text-13 font-mono font-bold"
        >
          {{ flight.txt }}
        </text>
      </g>
    </svg>

    <!-- FINALE -->
    <div
      v-if="solved"
      class="absolute inset-0 z-9 flex flex-col items-center justify-center gap-12 bg-[color-mix(in_srgb,var(--color-elev)_88%,transparent)] backdrop-blur-[3px]"
      :style="{
        opacity: finaleP,
        transform: 'scale(' + lerp(0.94, 1, finaleP) + ')',
        pointerEvents: finaleP > 0.6 ? 'auto' : 'none',
      }"
    >
      <div class="text-14 text-pass font-extrabold tracking-[0.16em] uppercase">
        first non-trivial split · stop
      </div>
      <div
        class="text-center font-mono text-[clamp(26px,4.4vw,56px)] font-extrabold tracking-[-0.02em] tabular-nums"
      >
        <b class="text-pass">{{ fmtInt(solved.factors![0]) }}</b> ×
        <b class="text-pass">{{ fmtInt(solved.factors![1]) }}</b> = {{ fmtInt(trace.n) }}
      </div>
      <div class="text-20 text-dim font-mono tabular-nums">p × q = N</div>
    </div>
  </div>
</template>
