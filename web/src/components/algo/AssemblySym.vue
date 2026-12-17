<script setup lang="ts">
import { computed } from "vue";
import { scaleAt, fmtCount, fmtBytes, elimFeel } from "../../lib/scaling";

const props = defineProps<{ digits: number; progress: number; ref11: { fb: number; M: number } }>();

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const seg = (a: number, b: number) => clamp01((props.progress - a) / (b - a));

const at = computed(() => scaleAt(props.digits, true)); // v2 QR-filtered factor base
const feel = computed(() => elimFeel(at.value.elimOps));
const halfDigits = computed(() => Math.ceil(props.digits / 2));

// beat phases
const nBig = computed(() => 1 - seg(0.08, 0.17));
const sqrtShow = computed(() => seg(0.05, 0.13));
const bandOp = computed(() => seg(0.14, 0.22) * (1 - seg(0.3, 0.37)));
const matOp = computed(() => seg(0.3, 0.37) * (1 - seg(0.84, 0.9)));
const extrude = computed(() => seg(0.3, 0.44));
const fillWave = computed(() => seg(0.47, 0.66));
const rref = computed(() => seg(0.67, 0.83));
const nullsP = computed(() => seg(0.82, 0.9) * (1 - seg(0.86, 0.92)));
const splitOp = computed(() => seg(0.86, 0.93) * (1 - seg(0.93, 0.985)));
const finaleP = computed(() => seg(0.92, 0.97));

// band geometry
const W = 560;
const full = W - 150;
const keepFrac = computed(() => Math.max(0.5, at.value.v1.fb ? at.value.fb / at.value.v1.fb : 0.5));
// macro matrix
const BOX = 288;
const inset = computed(() => Math.max(3, (props.ref11.fb / at.value.fb) * BOX));
const stair = Array.from({ length: 9 }, (_, i) => i);
const kStrip = 16;
</script>

<template>
  <div class="stage">
    <!-- BEAT 0 -->
    <div class="nbig" :style="{ opacity: nBig, pointerEvents: nBig > 0.02 ? 'auto' : 'none' }">
      <div class="nlabel">A symbolic number to factor</div>
      <div class="nval mono">N ~ 10<sup>{{ digits }}</sup></div>
      <div class="ndig">a {{ digits }}-digit semiprime — scaled by formula, nothing is solved</div>
      <div class="sqrt mono" :style="{ opacity: sqrtShow }">search begins at ⌈√N⌉ ≈ a {{ halfDigits }}-digit number</div>
    </div>

    <!-- BEAT 1: prime band -->
    <div class="layer" :style="{ opacity: bandOp }">
      <div class="shead">f(N) → the factor base: primes 2, 3, 5, … , p<sub>B</sub></div>
      <svg :viewBox="'0 0 ' + W + ' 120'" class="svg">
        <rect x="10" y="14" :width="full" height="30" rx="4" fill="var(--accent-soft)" stroke="var(--accent)" stroke-opacity=".4" />
        <text x="16" y="34" class="t">2 3 5 7 11 …</text>
        <text :x="10 + full - 8" y="34" text-anchor="end" class="t">p<tspan dy="2" font-size="9">B</tspan> = {{ fmtCount(at.maxPrime) }}</text>
        <text :x="10 + full / 2" y="60" text-anchor="middle" class="cap">{{ at.B.toLocaleString() }} primes in range</text>
        <rect x="10" y="72" :width="full * keepFrac" height="26" rx="4" fill="var(--pass-bg)" stroke="var(--pass)" />
        <text x="16" y="89" class="t keep">(N/p) = +1</text>
        <text :x="10 + full" y="112" text-anchor="end" class="cap">QR filter keeps |FB| = {{ at.fb.toLocaleString() }}</text>
      </svg>
    </div>

    <!-- BEAT 2-4: one morphing macro matrix -->
    <div class="layer" :style="{ opacity: matOp }">
      <div class="shead">{{ rref > 0.02 ? "GF(2) reduction — block RREF" : "the B × M matrix, to scale" }}</div>
      <div class="matrow">
        <svg :viewBox="'0 0 ' + BOX + ' ' + BOX" class="macro">
          <!-- extruding outline -->
          <rect x="1" y="1" :width="BOX - 2" :height="Math.max(2, (BOX - 2) * extrude)" rx="5" fill="var(--panel)" stroke="var(--accent)" stroke-width="1.5" />
          <!-- 11-digit inset to scale -->
          <g :opacity="extrude">
            <rect x="6" y="6" :width="inset" :height="inset" fill="var(--c3)" />
            <text x="10" :y="Math.max(20, inset + 16)" class="ins">11-digit: {{ ref11.M }}×{{ ref11.fb }}</text>
          </g>
          <!-- fill wave (beat 3) -->
          <g :opacity="clamp01(fillWave * 1.2) * (1 - rref)">
            <rect x="2" y="2" :width="BOX - 4" :height="(BOX - 4) * fillWave" fill="var(--accent)" opacity=".16" />
            <rect x="2" :y="2 + (BOX - 4) * fillWave - 6" :width="BOX - 4" height="6" fill="var(--accent)" opacity=".5" />
          </g>
          <!-- RREF staircase + free-column strip (beat 4) -->
          <g :opacity="rref">
            <path :d="'M1 1 L' + (BOX - kStrip - 1) + ' 1 L1 ' + (BOX - 1) + ' Z'" fill="var(--accent-soft)" opacity=".5" />
            <rect v-for="s in stair" :key="s" :x="1 + s * ((BOX - kStrip) / 9)" :y="1 + s * (BOX / 9)" :width="(BOX - kStrip) / 9 - 3" :height="BOX / 9 - 3" rx="2" fill="var(--accent)" :opacity="clamp01(rref * 10 - s)" />
            <rect :x="BOX - kStrip" y="1" :width="kStrip - 1" :height="BOX - 2" fill="var(--pass-bg)" stroke="var(--pass)" />
            <text :x="BOX - kStrip / 2" y="13" text-anchor="middle" class="kt">k</text>
            <text x="64" y="30" class="lbl">I<tspan dy="3" font-size="9">r</tspan></text>
          </g>
        </svg>
        <div class="side">
          <div class="kpi"><span>columns |FB|</span><b>{{ at.fb.toLocaleString() }}</b></div>
          <div class="kpi"><span>rows M = |FB|+1</span><b>{{ at.M.toLocaleString() }}</b></div>
          <div class="kpi"><span>matrix cells</span><b>{{ fmtCount(at.cells) }}</b><small>{{ fmtBytes(at.matrixBytes) }}</small></div>
          <div class="kpi" :style="{ opacity: rref }"><span>dense bit-ops ≈ |FB|³/64</span><b :style="{ color: 'var(--' + feel.cls + ')' }">{{ fmtCount(at.elimOps) }}</b><small>{{ feel.label }}</small></div>
        </div>
      </div>
      <div class="nulls" :style="{ opacity: nullsP }">null-space basis peels out → <b>k</b> free-column vectors (one per extra relation beyond rank)</div>
    </div>

    <!-- BEAT 5: split schematic -->
    <div class="layer" :style="{ opacity: splitOp }">
      <div class="shead">rapid iteration — difference of squares</div>
      <div class="flow">
        <div class="node"><div class="nt">2<sup>k</sup> − 1</div><div class="ns">recipes</div></div>
        <div class="arr">→</div>
        <div class="node"><div class="recs"><span class="rc triv"></span><span class="rc"></span><span class="rc triv"></span><span class="rc"></span></div><div class="ns">each: {{ digits }}-digit X, Y · X² ≡ Y² (mod N)</div></div>
        <div class="arr">→</div>
        <div class="node win"><div class="nt mono">gcd(X−Y, N)</div><div class="ns">O(log N) — microseconds</div></div>
      </div>
      <div class="odds">≈ 50% trivial (X ≡ ±Y) · failure of all recipes ≈ 2<sup>−k</sup> → a small margin makes success near-certain</div>
    </div>

    <!-- FINALE -->
    <div class="finale" :style="{ opacity: finaleP, pointerEvents: finaleP > 0.02 ? 'auto' : 'none' }">
      <div class="flab">factored</div>
      <div class="feq mono">p × q = N</div>
      <div class="fsub">a {{ halfDigits }}-digit prime × a {{ halfDigits }}-digit prime</div>
    </div>
  </div>
</template>

<style scoped>
.stage { position: relative; width: 100%; height: 100%; overflow: hidden; }
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.nbig, .layer, .finale { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 14px; text-align: center; }
.nlabel, .flab { font-size: 12px; text-transform: uppercase; letter-spacing: .14em; color: var(--text-faint); font-weight: 700; }
.nval { font-size: clamp(30px, 5vw, 56px); font-weight: 750; letter-spacing: -.02em; }
.ndig { font-size: 13px; color: var(--text-dim); } .sqrt { font-size: 14px; color: var(--text-dim); } .sqrt b { color: var(--accent); }
.shead { font-size: 13px; font-weight: 650; color: var(--text); }
.svg { width: 100%; max-width: 560px; height: auto; }
.t { font-family: var(--font-mono); font-size: 11px; fill: var(--accent); } .t.keep { fill: var(--pass); }
.cap { font-size: 10.5px; fill: var(--text-dim); }
.matrow { display: flex; gap: 18px; align-items: center; justify-content: center; flex-wrap: wrap; }
.macro { width: 260px; height: 260px; flex: 0 0 auto; }
.ins { font-size: 9px; fill: var(--c3); font-family: var(--font-mono); }
.kt { font-size: 9px; fill: var(--pass); font-family: var(--font-mono); } .lbl { font-size: 11px; fill: #fff; font-family: var(--font-mono); }
.side { display: flex; flex-direction: column; gap: 6px; min-width: 150px; }
.kpi { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; border: 1px solid var(--border-soft); border-radius: 9px; padding: 5px 11px; background: var(--panel); }
.kpi span { font-size: 10.5px; color: var(--text-dim); } .kpi b { font-size: 15px; font-variant-numeric: tabular-nums; } .kpi small { font-size: 10px; color: var(--text-faint); margin-left: 6px; }
.nulls { font-size: 12px; color: var(--text-dim); max-width: 460px; } .nulls b { color: var(--pass); }
.flow { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: center; }
.node { border: 1px solid var(--border-soft); border-radius: 12px; padding: 10px 14px; background: var(--panel); display: flex; flex-direction: column; gap: 5px; } .node.win { border-color: var(--pass); background: var(--pass-bg); }
.nt { font-size: 16px; font-weight: 700; color: var(--accent); } .node.win .nt { color: var(--pass); font-size: 13px; } .ns { font-size: 10.5px; color: var(--text-faint); }
.arr { color: var(--text-faint); font-size: 18px; }
.recs { display: flex; gap: 4px; } .rc { width: 16px; height: 16px; border-radius: 4px; background: var(--pass); } .rc.triv { background: var(--xfail); opacity: .7; }
.odds { font-size: 11.5px; color: var(--text-dim); max-width: 520px; }
.finale { gap: 8px; } .feq { font-size: clamp(26px, 4vw, 46px); font-weight: 750; color: var(--pass); } .fsub { font-size: 12.5px; color: var(--text-dim); }
</style>
