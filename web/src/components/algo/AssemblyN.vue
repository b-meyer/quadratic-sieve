<script setup lang="ts">
import { computed } from "vue";
import { scaleAt, fmtCount, fmtBytes, lnNFromDigits, bigL, nthPrime } from "../../lib/scaling";

const props = defineProps<{ digits: number; progress: number; ref11: { fb: number; M: number } }>();

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const seg = (a: number, b: number) => clamp01((props.progress - a) / (b - a));
const win = (a: number, b: number) => seg(a, a + 0.025) * (1 - seg(b - 0.025, b));

const SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹";
const sup = (n: number) => String(n).split("").map((c) => (c === "-" ? "⁻" : SUP[Number(c)])).join("");
const sci = (x: number): string => {
  if (!isFinite(x) || x <= 0) return "—";
  if (x < 1e4) return Math.round(x).toLocaleString();
  const e = Math.floor(Math.log10(x));
  return (x / Math.pow(10, e)).toFixed(1) + "×10" + sup(e);
};
const LN10 = Math.LN10;
const K = 10; // extra relations beyond |FB|: guarantees nullity >= K

// ---- every number below is a closed form of d (no factoring happens here) ----
const m = computed(() => {
  const d = props.digits;
  const at = scaleAt(d, true);
  const lnN = lnNFromDigits(d);
  const lnlnN = Math.log(lnN);
  const root = Math.sqrt(lnN * lnlnN);
  const L = bigL(lnN);
  const bits = Math.ceil(d * Math.log2(10));
  const words = Math.ceil(bits / 64);
  const B = at.B;
  const BHalf = Math.trunc(1.25 * Math.pow(L, 0.5));
  const fb = at.fb;
  const pmax = at.maxPrime;
  const pmaxEst = B * Math.log(B);
  const pmaxFull = nthPrime(2 * fb);
  const R = fb + K;
  // Dickman: u = ln(2M√N)/ln(pmax), rho(u) ~ u^-u. Solve M = (R/2)/rho(u(M)) by bisection on ln M.
  const lnP = Math.log(pmax);
  const uOf = (x: number) => (lnN / 2 + Math.LN2 + x) / lnP;
  const lnRho = (u: number) => (u <= 1 ? 0 : -u * Math.log(u));
  const h = (x: number) => x - (Math.log(R / 2) - lnRho(uOf(x)));
  let lo = 0, hi = 120;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (h(mid) < 0) lo = mid; else hi = mid;
  }
  const lnM = (lo + hi) / 2;
  const u = uOf(lnM);
  const rho = Math.exp(lnRho(u));
  const Mw = Math.exp(lnM);
  const W64 = Math.ceil(fb / 64);
  const ram = R * W64 * 8;
  const dense = (fb * fb * R) / 64;
  const wgt = lnlnN * 2;
  const sparse = fb * fb * wgt;
  const blockW = 32768;
  const blocks = (2 * Mw) / blockW;
  const qDigits = Math.round((lnN / 2 + Math.log(2 * Mw)) / LN10);
  const gcdSteps = 0.843 * lnN;
  return { d, at, lnN, lnlnN, root, L, log10L: root / LN10, bits, words, B, BHalf, fb, pmax, pmaxEst, pmaxFull, R, u, rho, Mw, W64, ram, dense, sparse, wgt, blockW, blocks, qDigits, gcdSteps, sqrtDigits: Math.ceil(d / 2) };
});

// ---- scroll phases ----
const o0 = computed(() => 1 - seg(0.125, 0.15));
const o1 = computed(() => win(0.13, 0.31));
const o2 = computed(() => win(0.29, 0.45));
const o3 = computed(() => win(0.43, 0.69));
const o4 = computed(() => win(0.67, 0.85));
const o5 = computed(() => seg(0.83, 0.86) * (1 - seg(0.92, 0.95)));
const fin = computed(() => seg(0.93, 0.97));
const s0 = computed(() => seg(0, 0.12));
const s1 = computed(() => seg(0.14, 0.28));
const s2 = computed(() => seg(0.3, 0.43));
const s3 = computed(() => seg(0.45, 0.67));
const s4 = computed(() => seg(0.69, 0.83));
const s5 = computed(() => seg(0.86, 0.92));
const pe = (o: number) => (o > 0.04 ? "auto" : "none");

// ---- beat 0: L_N curve vs sqrt(N) ----
const CW = 300, CH = 190, cl = 28, cb = 18;
const DS = Array.from({ length: 31 }, (_, i) => 20 + i);
const yL = (d: number) => { const lnN = lnNFromDigits(d); return Math.sqrt(lnN * Math.log(lnN)) / LN10; };
const cx = (d: number) => cl + ((d - 20) / 30) * (CW - cl - 14);
const cy = (v: number) => 6 + (1 - v / 26) * (CH - 6 - cb);
const pathL = DS.map((d, i) => (i ? "L" : "M") + cx(d).toFixed(1) + " " + cy(yL(d)).toFixed(1)).join(" ");
const pathS = DS.map((d, i) => (i ? "L" : "M") + cx(d).toFixed(1) + " " + cy(d / 2).toFixed(1)).join(" ");
const checks = ["N even? → (2, N/2)", "trial-divide tiny primes", "s = ⌈√N⌉ by Newton, O(M(b))", "s² == N ? → (s, s)"];

// ---- beat 1: prime band ----
const BW = 460;
// ---- beat 2: macro matrix ----
const BOX = 190;
const inset = computed(() => Math.max(3, (props.ref11.fb / m.value.fb) * BOX));
const rowsH = computed(() => Math.min(BOX * 1.25, (BOX * m.value.R) / m.value.fb));
// ---- beat 3: stride schematic ----
const SP = [3, 5, 7, 11, 13];
const NPOS = 66;
const acc = Array.from({ length: NPOS }, (_, i) => SP.reduce((a, p) => a + (i % p === 1 % p || i % p === (p - 1) % p ? Math.log2(p) : 0), 0));
const maxAcc = Math.max(...acc);
const thr = maxAcc * 0.72;
const head = computed(() => Math.floor(s3.value * (NPOS + 4)));
const hitIdx = acc.map((a, i) => (a >= thr ? i : -1)).filter((i) => i >= 0);
const hitsSeen = computed(() => hitIdx.filter((i) => i <= head.value).length);
const dropRows = computed(() => Math.round(s3.value * 12));
const batchNo = computed(() => Math.min(4, 1 + Math.floor(s3.value * 4)));
// ---- beat 4: staircase + lanes ----
const stair = Array.from({ length: 8 }, (_, i) => i);
const SB = 200;
const lanes = computed(() => Math.min(8, m.value.W64));
const laneOn = computed(() => Math.min(lanes.value - 1, Math.floor(s4.value * lanes.value * 1.3)));
// ---- beat 5: recipes ----
const stepIdx = computed(() => (s5.value < 0.5 ? 0 : 1));
const meter = computed(() => (stepIdx.value === 0 ? 0.5 : 0.75));
const cells = computed(() => Math.min(m.value.d, 50));
</script>

<template>
  <div class="stage">
    <!-- BEAT 0: input, bit-width, complexity -->
    <div class="layer" :style="{ opacity: o0, pointerEvents: pe(o0) }">
      <div class="hd"><b>Input N</b><span class="sub">d = {{ m.d }} digits · semiprime N = p·q</span></div>
      <div class="bitbar">
        <div class="bitlab mono">b = ⌈d·log₂10⌉ = <b>{{ m.bits }} bits</b> = {{ m.words }} × 64-bit words</div>
        <div class="words"><i v-for="w in m.words" :key="w" :style="{ width: 100 / m.words + '%', background: 'linear-gradient(90deg,var(--accent) ' + (w < m.words ? 100 : ((m.bits % 64) || 64) / 64 * 100) * s0 + '%, var(--accent-soft) 0)' }"></i></div>
      </div>
      <div class="cards c3">
        <div class="cd"><span>ln N</span><b class="mono">{{ m.lnN.toFixed(1) }}</b></div>
        <div class="cd"><span>ln ln N</span><b class="mono">{{ m.lnlnN.toFixed(3) }}</b></div>
        <div class="cd"><span>√(ln N · ln ln N)</span><b class="mono">{{ m.root.toFixed(2) }}</b></div>
        <div class="cd hl"><span>L<sub>N</sub>[½,1] = exp(√(lnN·lnlnN))</span><b class="mono">{{ sci(m.L) }}</b></div>
        <div class="cd"><span>trial division ≈ √N</span><b class="mono">10<sup>{{ m.sqrtDigits }}</sup></b></div>
        <div class="cd ok"><span>speed-up vs √N</span><b class="mono">10<sup>{{ Math.round(m.sqrtDigits - m.log10L) }}</sup>×</b></div>
      </div>
      <div class="cards c3">
        <div class="cd"><span>Newton ⌈√N⌉ iterations ≈ log₂ b</span><b class="mono">{{ Math.ceil(Math.log2(m.bits)) }}</b></div>
        <div class="cd"><span>s = ⌈√N⌉ size</span><b class="mono">{{ Math.ceil(m.bits / 2) }} bits · {{ m.sqrtDigits }} d</b></div>
        <div class="cd"><span>total work vs d = 20</span><b class="mono">×{{ sci(m.L / Math.exp(Math.sqrt(lnNFromDigits(20) * Math.log(lnNFromDigits(20))))) }}</b></div>
      </div>
      <div class="row2">
        <svg :viewBox="'0 0 ' + CW + ' ' + CH" class="curve">
          <text :x="cl" y="9" class="ax">log₁₀ work</text>
          <path :d="pathS" fill="none" stroke="var(--fail)" stroke-width="1.6" stroke-dasharray="4 3" />
          <path :d="pathL" fill="none" stroke="var(--accent)" stroke-width="2.2" />
          <line :x1="cx(m.d)" :x2="cx(m.d)" y1="6" :y2="CH - cb" stroke="var(--c3)" stroke-opacity=".6" />
          <circle :cx="cx(m.d)" :cy="cy(m.log10L)" r="4" fill="var(--accent)" :opacity="s0" />
          <circle :cx="cx(m.d)" :cy="cy(m.d / 2)" r="4" fill="var(--fail)" :opacity="s0" />
          <text v-for="t in [20, 30, 40, 50]" :key="t" :x="cx(t)" :y="CH - 4" text-anchor="middle" class="ax">{{ t }}d</text>
          <text :x="CW - 8" :y="cy(24)" text-anchor="end" class="lg" style="fill:var(--fail)">√N trial division</text>
          <text :x="CW - 8" :y="cy(11.5)" text-anchor="end" class="lg" style="fill:var(--accent)">L<tspan font-size="8" dy="2">N</tspan><tspan dy="-2">[½,1]</tspan></text>
        </svg>
        <div class="checks">
          <div class="chk-t">pre-checks (spec §2)</div>
          <div v-for="(c, i) in checks" :key="c" class="chk mono" :class="{ on: s0 * 5 > i + 0.5 }"><i>{{ s0 * 5 > i + 0.5 ? "✓" : "·" }}</i>{{ c }}</div>
          <div class="lock mono" :style="{ opacity: seg(0.07, 0.13) }">s = ⌈√N⌉ ≈ 10<sup>{{ m.sqrtDigits - 1 }}</sup> ({{ m.sqrtDigits }} digits) ← search starts</div>
        </div>
      </div>
    </div>

    <!-- BEAT 1: factor base B(N) + Legendre -->
    <div class="layer" :style="{ opacity: o1, pointerEvents: pe(o1) }">
      <div class="hd"><b>Factor base B(N)</b><span class="sub">B = ⌊c · L<sub>N</sub>[½,α]⌋ · c = 1.25 · α = √2/4 ≈ 0.3536</span></div>
      <div class="cards c3">
        <div class="cd hl"><span>B (α = √2/4)</span><b class="mono">{{ m.B.toLocaleString() }}</b></div>
        <div class="cd"><span>B if α = ½ (bigger base)</span><b class="mono">{{ m.BHalf.toLocaleString() }}</b></div>
        <div class="cd ok"><span>|FB| after (N/p)=+1</span><b class="mono">{{ m.fb.toLocaleString() }}</b></div>
      </div>
      <svg :viewBox="'0 0 ' + BW + ' 102'" class="band">
        <rect x="2" y="4" :width="(BW - 4) * s1" height="26" rx="4" fill="var(--accent-soft)" stroke="var(--accent)" stroke-opacity=".5" />
        <text x="8" y="21" class="t">2 3 5 7 11 13 …</text>
        <text :x="(BW - 4) * s1 - 4" y="21" text-anchor="end" class="t">p<tspan font-size="8" dy="2">max</tspan><tspan dy="-2"> = {{ fmtCount(m.pmax) }}</tspan></text>
        <rect x="2" y="38" :width="(BW - 4) * s1 * 0.5" height="22" rx="4" fill="var(--pass-bg)" stroke="var(--pass)" />
        <text x="8" y="53" class="t keep">(N/p) = +1 → keep</text>
        <rect :x="2 + (BW - 4) * s1 * 0.5 + 2" y="38" :width="(BW - 4) * s1 * 0.5 - 2" height="22" rx="4" fill="var(--bg-elev-2)" opacity=".7" />
        <text :x="BW - 8" y="53" text-anchor="end" class="t dim" :opacity="s1">(N/p) = −1 → drop</text>
        <text x="2" y="80" class="cap">PNT: p<tspan font-size="8" dy="2">max</tspan><tspan dy="-2"> ≈ B·ln B = {{ fmtCount(m.pmaxEst) }} (exact {{ fmtCount(m.pmax) }})</tspan></text>
        <text x="2" y="96" class="cap">keep |FB| = B primes instead → scan 2B: p<tspan font-size="8" dy="2">max</tspan><tspan dy="-2"> ≈ 2B·ln 2B ≈ {{ fmtCount(m.pmaxFull) }}</tspan></text>
      </svg>
      <div class="rowf">
        <div class="flow">
          <div class="fb">prime p</div><i>→</i>
          <div class="fb mono">(N/p) ≡ N<sup>(p−1)/2</sup> mod p</div><i>→</i>
          <div class="fcol"><div class="fo keep mono">+1 → 2 roots ±r</div><div class="fo drop mono">−1 → no root</div><div class="fo dim mono"> 0 → p | N</div></div>
        </div>
        <table class="tb mono">
          <tr><td>B</td><td>{{ m.B.toLocaleString() }}</td></tr>
          <tr><td>|FB| ≈ B/2 + 1 (2 always kept)</td><td>{{ m.fb.toLocaleString() }}</td></tr>
          <tr><td>p<sub>max</sub> (B-th prime)</td><td>{{ m.pmax.toLocaleString() }}</td></tr>
          <tr><td>QR retention</td><td>≈ 50 %</td></tr>
          <tr><td>roots per kept prime</td><td>2 (±r mod p)</td></tr>
          <tr><td>x² ≡ N (mod p) solvable iff</td><td>(N/p) = +1</td></tr>
        </table>
      </div>
    </div>

    <!-- BEAT 2: matrix shape + window -->
    <div class="layer" :style="{ opacity: o2, pointerEvents: pe(o2) }">
      <div class="hd"><b>Matrix B × M &amp; window sizing</b><span class="sub">columns |FB| · rows R = |FB| + k · Q(x) = (s+i)² − N ≈ 2i√N</span></div>
      <div class="row2 top">
        <svg :viewBox="'0 0 ' + (BOX + 4) + ' ' + (BOX * 1.25 + 14)" class="macro">
          <rect x="2" y="2" :width="BOX" :height="Math.max(2, rowsH * s2)" rx="4" fill="var(--panel)" stroke="var(--accent)" stroke-width="1.5" />
          <g :opacity="s2"><rect x="5" y="5" :width="inset" :height="inset" fill="var(--c3)" /><text x="8" :y="Math.max(16, inset + 14)" class="ins">11-digit {{ ref11.M }}×{{ ref11.fb }}</text></g>
          <text x="2" :y="rowsH * s2 + 12" class="cap" :opacity="s2">{{ m.fb.toLocaleString() }} cols × {{ m.R.toLocaleString() }} rows</text>
        </svg>
        <div class="cards c2 g1">
          <div class="cd"><span>columns |FB|</span><b class="mono">{{ m.fb.toLocaleString() }}</b></div>
          <div class="cd"><span>rows R = |FB| + k, k = {{ K }}</span><b class="mono">{{ m.R.toLocaleString() }}</b></div>
          <div class="cd ok"><span>nullity ≥ k</span><b class="mono">≥ {{ K }} recipes</b></div>
          <div class="cd"><span>bit-packed RAM</span><b class="mono">{{ fmtBytes(m.ram) }}</b></div>
          <div class="cd hl"><span>window half-width M</span><b class="mono">{{ sci(m.Mw) }}</b></div>
          <div class="cd"><span>|Q(x)| at i = M</span><b class="mono">~10<sup>{{ m.qDigits }}</sup></b></div>
        </div>
      </div>
      <div class="cards c3">
        <div class="cd"><span>sieve cells 2M</span><b class="mono">{{ sci(2 * m.Mw) }}</b></div>
        <div class="cd"><span>expected smooth hits 2M·ρ</span><b class="mono">≈ {{ m.R.toLocaleString() }}</b></div>
        <div class="cd"><span>L1 blocks of W = 32 KiB</span><b class="mono">{{ sci(m.blocks) }}</b></div>
      </div>
      <div class="dick">
        <div class="dl mono">u = ln(2M√N) / ln p<sub>max</sub> = <b>{{ m.u.toFixed(2) }}</b> &nbsp;·&nbsp; ρ(u) ≈ u<sup>−u</sup> = <b>{{ m.rho.toExponential(1) }}</b> &nbsp;·&nbsp; hits ≈ 2M·ρ = R</div>
        <div class="trade">
          <div class="tr"><span>larger B</span><i>→ smaller u → higher ρ</i><em>but bigger matrix (∝ B²)</em></div>
          <div class="tr"><span>larger M</span><i>→ more candidates (2M)</i><em>but Q(x) grows ≈ 2M√N → u rises</em></div>
          <div class="tr"><span>start at s = ⌈√N⌉</span><i>→ Q(x) ≈ 2i√N is minimal</i><em>below √N: x² &lt; N → X = Y trivial</em></div>
        </div>
      </div>
    </div>

    <!-- BEAT 3: Tonelli–Shanks + block log-sieve -->
    <div class="layer" :style="{ opacity: o3, pointerEvents: pe(o3) }">
      <div class="hd"><b>Tonelli–Shanks roots &amp; block log-sieve</b><span class="sub">per p ∈ FB: solve x² ≡ N (mod p) once → r₁, r₂ = p − r₁</span></div>
      <div class="steps4 mono">
        <div><i>1</i> r₁,r₂ ← TS(N, p)</div>
        <div><i>2</i> sieve[·] ← ⌊log₂ p⌉ strided <b>+p</b></div>
        <div><i>3</i> flag sieve[i] ≥ log₂Q(x) − slack</div>
        <div><i>4</i> trial-divide <b>only hits</b></div>
      </div>
      <svg viewBox="0 0 460 112" class="stride">
        <g v-for="(p, r) in SP" :key="p">
          <text x="2" :y="14 + r * 12" class="ax">p={{ p }}</text>
          <circle v-for="i in NPOS" :key="i" :cx="26 + (i - 1) * 6.55" :cy="11 + r * 12" r="2.1" :fill="(i - 1) % p === 1 % p || (i - 1) % p === (p - 1) % p ? (i - 1 <= head ? 'var(--c3)' : 'var(--border)') : 'var(--bg-elev-2)'" />
        </g>
        <g>
          <rect v-for="(a, i) in acc" :key="i" :x="24 + i * 6.55" :y="108 - (a / maxAcc) * 40 * (i <= head ? 1 : 0)" width="5.2" :height="(a / maxAcc) * 40 * (i <= head ? 1 : 0)" :fill="a >= thr ? 'var(--pass)' : 'var(--accent)'" :opacity="a >= thr ? 1 : 0.45" />
          <line x1="24" x2="456" :y1="108 - (thr / maxAcc) * 40" :y2="108 - (thr / maxAcc) * 40" stroke="var(--fail)" stroke-dasharray="3 3" />
          <text x="458" :y="106 - (thr / maxAcc) * 40" text-anchor="end" class="lg" style="fill:var(--fail)">log₂Q − slack</text>
          <line :x1="26 + head * 6.55" :x2="26 + head * 6.55" y1="2" y2="110" stroke="var(--accent)" stroke-opacity=".7" />
        </g>
      </svg>
      <div class="row2">
        <div class="cards c2 g1">
          <div class="cd"><span>sieve cell</span><b class="mono">uint8 / int16</b></div>
          <div class="cd"><span>L1 block width W</span><b class="mono">{{ (m.blockW / 1024).toFixed(0) }} KiB</b></div>
          <div class="cd"><span>blocks ≈ 2M / W</span><b class="mono">{{ sci(m.blocks) }}</b></div>
          <div class="cd ok"><span>hit rate ρ(u)</span><b class="mono">{{ m.rho.toExponential(1) }}</b></div>
        </div>
        <div class="fillbox">
          <div class="chip mono">Batch {{ batchNo }}/4 · hits so far {{ hitsSeen }}</div>
          <div class="mrows"><i v-for="r in 12" :key="r" :class="{ on: r <= dropRows }"><b v-for="c in 14" :key="c" :class="{ o: (r * 7 + c * 3) % 5 === 0 }"></b></i></div>
          <div class="cap2 mono">{{ Math.min(dropRows, 12) }} / R = {{ m.R.toLocaleString() }} rows (schematic)</div>
        </div>
      </div>
    </div>

    <!-- BEAT 4: bit-packed GF(2) -->
    <div class="layer" :style="{ opacity: o4, pointerEvents: pe(o4) }">
      <div class="hd"><b>Bit-packed GF(2) elimination</b><span class="sub">row = W₆₄ = ⌈|FB| / 64⌉ uint64 words · row[w] ^= pivot[w]</span></div>
      <div class="row2 top row4">
        <svg :viewBox="'0 0 ' + (SB + 4) + ' ' + (SB + 4)" class="macro">
          <rect x="2" y="2" :width="SB" :height="SB" rx="4" fill="var(--panel)" stroke="var(--border)" />
          <path :d="'M2 2 L' + (SB - 10) + ' 2 L2 ' + (SB) + ' Z'" fill="var(--accent-soft)" opacity=".55" />
          <rect v-for="s in stair" :key="s" :x="2 + s * ((SB - 14) / 8)" :y="2 + s * (SB / 8)" :width="(SB - 14) / 8 - 2" :height="SB / 8 - 2" rx="2" fill="var(--accent)" :opacity="clamp01(s4 * 9 - s)" />
          <rect :x="SB - 12" y="2" width="12" :height="SB" fill="var(--pass-bg)" stroke="var(--pass)" />
          <text :x="SB - 6" y="12" text-anchor="middle" class="kt">k</text>
          <text x="40" y="20" class="lg" style="fill:var(--text)">I<tspan font-size="8" dy="2">r</tspan></text>
        </svg>
        <div class="lanes">
          <div class="ln-t mono">one row = {{ m.W64.toLocaleString() }} word{{ m.W64 === 1 ? "" : "s" }}{{ m.W64 > lanes ? " (first " + lanes + " shown)" : "" }}</div>
          <div v-for="(lab, r) in ['pivot', 'row', 'row ⊕ pivot']" :key="lab" class="lane">
            <span class="mono ll">{{ lab }}</span>
            <i v-for="w in lanes" :key="w" class="wd" :class="{ on: w - 1 === laneOn, x: r === 2 }"><b v-for="b in 8" :key="b" :class="{ o: ((w * 5 + b * 3 + r * 2) % 4) === 0 }"></b></i>
          </div>
          <div class="cap2 mono">64 bit-flips per XOR instruction · active lane w{{ laneOn }}</div>
        </div>
      </div>
      <div class="dl mono">RREF sweeps columns left → right: <b>pivot</b> columns form I<sub>r</sub>; each <b>free</b> column f gives a null vector v<sub>f</sub> (bit 0 = last free column). Each v<sub>f</sub> is a <b>recipe</b>: a subset of rows whose parities XOR to 0.</div>
      <div class="cards c3">
        <div class="cd"><span>W₆₄ words / row</span><b class="mono">{{ m.W64.toLocaleString() }}</b></div>
        <div class="cd hl"><span>matrix RAM R·W₆₄·8 B</span><b class="mono">{{ fmtBytes(m.ram) }}</b></div>
        <div class="cd"><span>rank r ≈ |FB| · nullity k = R − r</span><b class="mono">≥ {{ K }}</b></div>
        <div class="cd"><span>dense O(|FB|³/64)</span><b class="mono">{{ fmtCount(m.dense) }} ops</b></div>
        <div class="cd"><span>sparse O(|FB|²·w), w≈2 ln ln N</span><b class="mono">{{ fmtCount(m.sparse) }}</b></div>
        <div class="cd ok"><span>Block Lanczos / Wiedemann</span><b class="mono">only past ~10⁵ cols</b></div>
      </div>
    </div>

    <!-- BEAT 5: X, Y, gcd, odds -->
    <div class="layer" :style="{ opacity: o5, pointerEvents: pe(o5) }">
      <div class="hd"><b>Modular (X, Y) &amp; gcd extraction</b><span class="sub">v·A ≡ 0 (mod 2) ⇒ every E<sub>p</sub> = Σ e<sub>i,p</sub> is even</span></div>
      <div class="fx mono">
        <div>X = (∏<sub>i∈S</sub> x<sub>i</sub>) mod N</div>
        <div>Y = (∏<sub>p∈FB</sub> pow(p, E<sub>p</sub> // 2, N)) mod N</div>
        <div class="pf">X² ≡ ∏ Q(x<sub>i</sub>) = ∏ p<sup>E<sub>p</sub></sup> ≡ Y² (mod N) ⇒ N | (X−Y)(X+Y)</div>
      </div>
      <div class="ticker">
        <div class="tk mono" :class="{ cur: stepIdx === 0, done: stepIdx > 0 }"><b>recipe 1</b><span>gcd = 1 or N</span><em class="triv">TRIVIAL → next</em></div>
        <i class="ar">→</i>
        <div class="tk mono" :class="{ cur: stepIdx === 1 }"><b>recipe 2</b><span>gcd(X−Y, N) = p</span><em class="win">SPLIT — halt</em></div>
        <div class="tk dim mono"><b>recipe 3…</b><span>never run</span><em>stopped</em></div>
      </div>
      <div class="xy">
        <div class="xr"><span class="mono">X</span><div class="bar"><i v-for="c in cells" :key="'x' + c"></i></div><em class="mono">{{ m.d }} digits</em></div>
        <div class="xr"><span class="mono">Y</span><div class="bar"><i v-for="c in cells" :key="'y' + c"></i></div><em class="mono">{{ m.d }} digits</em></div>
      </div>
      <div class="meter">
        <div class="ml mono">Pr[split] after j recipes = 1 − 2<sup>−j</sup> (each vector: Pr[X ≡ ±Y] ≤ ½)</div>
        <div class="mb"><i :style="{ width: meter * 100 + '%' }"></i><b class="mono">j = {{ stepIdx + 1 }} → {{ (meter * 100).toFixed(0) }}%</b></div>
        <div class="ml mono">all k = {{ K }} tried: 1 − 2<sup>−{{ K }}</sup> = {{ ((1 - Math.pow(2, -K)) * 100).toFixed(2) }}% · 2<sup>k</sup> − 1 = {{ (Math.pow(2, K) - 1).toLocaleString() }} recipes</div>
      </div>
      <div class="cards c3">
        <div class="cd"><span>gcd steps ≈ 0.843·ln N</span><b class="mono">~{{ Math.round(m.gcdSteps) }}</b></div>
        <div class="cd ok"><span>gcd cost</span><b class="mono">O(log N) · µs</b></div>
        <div class="cd"><span>mod-pow cost per prime</span><b class="mono">O(log E · M(b))</b></div>
      </div>
    </div>

    <!-- FINALE -->
    <div class="finale" :style="{ opacity: fin, pointerEvents: pe(fin) }">
      <div class="flab">first non-trivial split → halt</div>
      <div class="feq mono">p × q = N</div>
      <div class="fsub mono">p, q ≈ 10<sup>{{ m.sqrtDigits - 1 }}</sup> · {{ m.d }}-digit N · {{ Math.round(m.gcdSteps) }} Euclid steps</div>
    </div>
  </div>
</template>

<style scoped>
.stage { position: relative; width: 100%; height: 100%; overflow: hidden; }
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.layer { position: absolute; inset: 0; padding: 14px 16px; display: flex; flex-direction: column; gap: 12px; justify-content: space-between; }
.hd { display: flex; flex-direction: column; gap: 1px; } .hd b { font-size: 18px; letter-spacing: -.01em; } .sub { font-size: 12.5px; color: var(--text-dim); font-family: var(--font-mono); }
.cards { display: grid; gap: 6px; } .c3 { grid-template-columns: repeat(3, 1fr); } .c2 { grid-template-columns: repeat(2, 1fr); } .g1 { gap: 5px; }
.cd { border: 1px solid var(--border-soft); border-radius: 10px; padding: 8px 11px; background: var(--panel); display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.cd span { font-size: 11.5px; color: var(--text-dim); line-height: 1.25; } .cd b { font-size: 19px; }
.cd.hl { border-color: var(--accent); background: var(--accent-soft); } .cd.ok b { color: var(--pass); }
.row2 { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 10px; align-items: stretch; } .row2.top { grid-template-columns: 210px minmax(0, 1fr); align-items: start; min-height: 262px; } .row4 { min-height: 238px; align-items: center; }
.ax { font-size: 9px; fill: var(--text-faint); font-family: var(--font-mono); } .lg { font-size: 10px; font-family: var(--font-mono); } .curve, .band, .stride, .macro { width: 100%; height: auto; }
.t { font-family: var(--font-mono); font-size: 12px; fill: var(--accent); } .t.keep { fill: var(--pass); } .t.dim { fill: var(--text-faint); } .cap { font-size: 11px; fill: var(--text-dim); font-family: var(--font-mono); } .ins, .kt { font-size: 8px; fill: var(--c3); font-family: var(--font-mono); } .kt { fill: var(--pass); }
.bitlab { font-size: 14px; color: var(--text-dim); margin-bottom: 3px; } .bitlab b { color: var(--text); }
.words { display: flex; gap: 3px; height: 24px; } .words i { display: block; border-radius: 3px; border: 1px solid var(--accent); }
.checks { display: flex; flex-direction: column; gap: 7px; justify-content: center; } .chk-t { font-size: 11.5px; text-transform: uppercase; letter-spacing: .08em; color: var(--text-faint); font-weight: 700; }
.chk { font-size: 12.5px; color: var(--text-faint); display: flex; gap: 6px; } .chk.on { color: var(--text); } .chk i { color: var(--pass); font-style: normal; width: 10px; }
.lock { margin-top: 4px; font-size: 12px; color: var(--accent); border: 1px dashed var(--accent); border-radius: 7px; padding: 3px 7px; }
.rowf { display: flex; flex-direction: column; gap: 10px; } .flow { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: nowrap; font-size: 12.5px; } .flow i { color: var(--text-faint); font-style: normal; }
.fb { border: 1px solid var(--border); border-radius: 8px; padding: 5px 9px; background: var(--panel); } .fcol { display: flex; flex-direction: column; gap: 3px; } .fo { font-size: 12px; border-radius: 6px; padding: 4px 8px; } .fo.keep { background: var(--pass-bg); color: var(--pass); } .fo.drop { background: var(--fail-bg); color: var(--fail); } .fo.dim { background: var(--bg-elev-2); color: var(--text-faint); }
.tb { width: 100%; font-size: 12px; border-collapse: collapse; } .tb td { padding: 5px 7px; border-bottom: 1px solid var(--border-soft); color: var(--text-dim); } .tb td:nth-child(2n) { text-align: right; color: var(--text); font-weight: 650; } .tb td:last-child { text-align: right; color: var(--text); font-weight: 650; }
.dick { display: flex; flex-direction: column; gap: 6px; } .dl { font-size: 13px; color: var(--text-dim); border: 1px solid var(--border-soft); border-radius: 9px; padding: 8px 11px; background: var(--panel); } .dl b { color: var(--accent); }
.trade { display: grid; gap: 4px; } .tr { display: grid; grid-template-columns: 130px 1fr 1.2fr; gap: 8px; font-size: 12px; align-items: baseline; border-bottom: 1px solid var(--border-soft); padding: 5px 0; } .tr span { font-weight: 700; color: var(--text); font-family: var(--font-mono); } .tr i { font-style: normal; color: var(--pass); } .tr em { font-style: normal; color: var(--text-faint); }
.steps4 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; font-size: 12.5px; color: var(--text-dim); } .steps4 div { border: 1px solid var(--border-soft); border-radius: 8px; padding: 6px 9px; background: var(--panel); } .steps4 i { font-style: normal; color: #fff; background: var(--accent); border-radius: 999px; padding: 0 5px; margin-right: 5px; font-size: 9px; } .steps4 b { color: var(--accent); }
.fillbox { border: 1px solid var(--border-soft); border-radius: 9px; background: var(--panel); padding: 6px; display: flex; flex-direction: column; gap: 4px; } .chip { font-size: 12px; color: var(--accent); }
.mrows { display: grid; gap: 1.5px; } .mrows i { display: grid; grid-template-columns: repeat(14, 1fr); gap: 1.5px; opacity: .25; } .mrows i.on { opacity: 1; } .mrows b { height: 9px; border-radius: 1.5px; background: var(--bg-elev-2); } .mrows i.on b.o { background: var(--accent); } .mrows i.on b { background: var(--accent-soft); } .cap2 { font-size: 11px; color: var(--text-faint); }
.lanes { display: flex; flex-direction: column; gap: 8px; justify-content: center; min-width: 0; } .ln-t { font-size: 12.5px; color: var(--text-dim); } .lane { display: flex; gap: 4px; align-items: center; } .ll { font-size: 11px; width: 74px; color: var(--text-faint); flex: 0 0 auto; }
.wd { flex: 1; display: grid; grid-template-columns: repeat(8, 1fr); gap: 1px; padding: 2px; border: 1px solid var(--border); border-radius: 4px; background: var(--bg-elev-2); min-width: 0; } .wd b { height: 9px; background: var(--bg-elev); border-radius: 1px; } .wd b.o { background: var(--accent); } .wd.x b.o { background: var(--pass); } .wd.on { border-color: var(--c3); box-shadow: 0 0 0 1.5px var(--c3); }
.fx { border: 1px solid var(--border-soft); border-radius: 10px; padding: 10px 13px; background: var(--panel); font-size: 13.5px; color: var(--text); display: flex; flex-direction: column; gap: 4px; } .fx .pf { color: var(--accent); margin-top: 3px; }
.ticker { display: flex; align-items: stretch; gap: 6px; } .ar { color: var(--text-faint); align-self: center; font-style: normal; }
.tk { flex: 1; border: 1px solid var(--border); border-radius: 10px; padding: 9px 10px; background: var(--panel); display: flex; flex-direction: column; gap: 2px; font-size: 11.5px; color: var(--text-dim); opacity: .55; } .tk b { font-size: 16px; color: var(--text); } .tk em { font-style: normal; font-weight: 750; letter-spacing: .03em; }
.tk.cur { opacity: 1; border-color: var(--accent); } .tk.done { opacity: .6; } .tk .triv { color: var(--xfail); } .tk .win { color: var(--pass); } .tk.cur:nth-of-type(2) { border-color: var(--pass); background: var(--pass-bg); } .tk.dim { opacity: .3; text-decoration: line-through; }
.xy { display: flex; flex-direction: column; gap: 8px; } .xr { display: flex; align-items: center; gap: 8px; } .xr span { width: 14px; color: var(--text-dim); font-size: 15px; } .xr em { font-style: normal; font-size: 11px; color: var(--text-faint); width: 58px; } .bar { display: flex; gap: 1px; flex: 1; flex-wrap: wrap; } .bar i { width: 9px; height: 16px; background: var(--accent-soft); border: 1px solid var(--accent); border-radius: 1px; }
.meter { display: flex; flex-direction: column; gap: 3px; } .ml { font-size: 12.5px; color: var(--text-dim); } .mb { position: relative; height: 26px; border-radius: 13px; background: var(--bg-elev-2); overflow: hidden; display: flex; align-items: center; } .mb i { position: absolute; left: 0; top: 0; bottom: 0; background: var(--pass); opacity: .35; } .mb b { position: relative; margin: 0 auto; font-size: 13px; }
.finale { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; background: color-mix(in srgb, var(--bg-elev) 86%, transparent); backdrop-filter: blur(2px); } .flab { font-size: 11px; text-transform: uppercase; letter-spacing: .14em; color: var(--pass); font-weight: 700; } .feq { font-size: clamp(28px, 4.4vw, 52px); font-weight: 750; color: var(--pass); } .fsub { font-size: 12px; color: var(--text-dim); }
</style>
