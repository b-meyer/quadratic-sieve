<script setup lang="ts">
import { computed } from "vue";
import { scaleAt, fmtCount, elimFeel } from "../../lib/scaling";

const props = defineProps<{ digits: number; qr: boolean }>();
const at = computed(() => scaleAt(props.digits, props.qr));
const v1 = computed(() => scaleAt(props.digits, false));
const feel = computed(() => elimFeel(at.value.elimOps));
const BOX = 250;
const stair = Array.from({ length: 9 }, (_, i) => i);
const kStrip = 16; // symbolic width of the free-column strip
</script>

<template>
  <div class="sym">
    <div class="shead">Symbolic reduced matrix at {{ digits }} digits — block structure after GF(2) elimination</div>
    <div class="row">
      <svg :viewBox="'0 0 ' + BOX + ' ' + BOX" class="macro" role="img" aria-label="block RREF diagram">
        <rect x="1" y="1" :width="BOX - 2" :height="BOX - 2" rx="6" fill="var(--panel)" stroke="var(--border)" />
        <!-- reduced fill region above the diagonal -->
        <path :d="'M1 1 L' + (BOX - kStrip - 1) + ' 1 L1 ' + (BOX - 1) + ' Z'" fill="var(--accent-soft)" opacity=".5" />
        <!-- identity pivot staircase I_r -->
        <g>
          <rect v-for="s in stair" :key="s" :x="1 + s * ((BOX - kStrip) / 9)" :y="1 + s * ((BOX) / 9)" :width="(BOX - kStrip) / 9 - 3" :height="BOX / 9 - 3" fill="var(--accent)" opacity=".85" rx="2" />
        </g>
        <!-- thin free-column strip on the right -->
        <rect :x="BOX - kStrip" y="1" :width="kStrip - 1" :height="BOX - 2" fill="var(--pass-bg)" stroke="var(--pass)" />
        <text :x="BOX - kStrip / 2" y="14" class="kt" text-anchor="middle">k</text>
        <text x="70" y="36" class="lbl">I<tspan dy="3" font-size="9">r</tspan> pivot block</text>
        <text x="20" :y="BOX - 20" class="lbl2">reduced fill</text>
      </svg>
      <div class="side">
        <div class="kpi"><span>rank r = |FB|</span><b>{{ at.fb.toLocaleString() }}</b></div>
        <div class="kpi"><span>dense bit-ops ≈ |FB|³/64</span><b>{{ fmtCount(at.elimOps) }}</b></div>
        <div class="kpi"><span>feels like</span><b :style="{ color: 'var(--' + feel.cls + ')' }">{{ feel.label }}</b></div>
        <div class="note">
          The pivot staircase is an identity block <span class="mono">I_r</span>; everything to its right is the thin
          <b style="color: var(--pass)">free-column strip</b> — one column per null-space basis vector (<span class="mono">k</span> of them).
          <span v-if="qr">v2 halves |FB|, cutting this cube-law step about 8× (v1: {{ fmtCount(v1.elimOps) }} XORs).</span>
          <span v-else>Dense elimination is instant to ~20 digits; past the 10<sup>5</sup>-column range of 100-digit N, solvers switch to sparse <b>Block Lanczos</b> / <b>Wiedemann</b>.</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sym { border: 1px solid var(--border-soft); border-radius: 14px; padding: 14px 16px; background: var(--bg-elev); }
.shead { font-size: 13px; font-weight: 600; margin-bottom: 10px; }
.row { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 18px; align-items: start; }
@media (max-width: 720px) { .row { grid-template-columns: 1fr; } }
.macro { width: 250px; height: 250px; }
.kt { font-size: 9px; fill: var(--pass); font-family: var(--font-mono); }
.lbl { font-size: 11px; fill: var(--text); font-family: var(--font-mono); }
.lbl2 { font-size: 10px; fill: var(--accent); font-family: var(--font-mono); }
.side { display: flex; flex-direction: column; gap: 8px; }
.kpi { display: flex; justify-content: space-between; align-items: baseline; border: 1px solid var(--border-soft); border-radius: 10px; padding: 7px 12px; background: var(--panel); }
.kpi span { font-size: 11.5px; color: var(--text-dim); }
.kpi b { font-size: 17px; font-variant-numeric: tabular-nums; }
.note { font-size: 12px; color: var(--text-dim); line-height: 1.55; }
.note b { color: var(--text); }
</style>
