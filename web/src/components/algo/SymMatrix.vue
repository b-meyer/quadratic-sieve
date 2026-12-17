<script setup lang="ts">
import { computed } from "vue";
import { scaleAt, fmtCount, fmtBytes } from "../../lib/scaling";

const props = defineProps<{ digits: number; qr: boolean; ref11: { fb: number; M: number } }>();
const at = computed(() => scaleAt(props.digits, props.qr));
const BOX = 240;
// macro matrix is near-square (M = |FB| + 1); draw it as a square blueprint
const inset = computed(() => Math.max(3, (props.ref11.fb / at.value.fb) * BOX));
// a few symbolic sparse rows (each real row has ~log N ones)
const rows = [0.08, 0.26, 0.40, 0.55, 0.70, 0.86];
const marks = (seed: number) => [0.12, 0.3, 0.52, 0.74, 0.9].map((f, i) => ((f + seed * 0.37 + i * 0.13) % 1));
</script>

<template>
  <div class="sym">
    <div class="shead">Symbolic matrix blueprint at {{ digits }} digits — {{ at.M.toLocaleString() }} rows × {{ at.fb.toLocaleString() }} columns</div>
    <div class="row">
      <svg :viewBox="'0 0 ' + BOX + ' ' + BOX" class="macro" role="img" aria-label="macro matrix with to-scale inset">
        <rect x="1" y="1" :width="BOX - 2" :height="BOX - 2" rx="6" fill="var(--panel)" stroke="var(--accent)" stroke-width="1.5" />
        <g stroke="var(--accent)" stroke-opacity=".28">
          <line v-for="r in rows" :key="'h' + r" x1="1" :x2="BOX - 1" :y1="r * BOX" :y2="r * BOX" />
        </g>
        <!-- to-scale inset of the 11-digit matrix -->
        <rect x="6" y="6" :width="inset" :height="inset" fill="var(--c3)" stroke="var(--c3)" />
        <text x="12" :y="Math.max(22, inset + 18)" class="ins">11-digit: {{ ref11.M }}×{{ ref11.fb }}</text>
      </svg>
      <div class="side">
        <div class="kpi"><span>matrix cells</span><b :class="{ hl: qr }">{{ fmtCount(at.cells) }}</b></div>
        <div class="kpi"><span>as a bitfield</span><b>{{ fmtBytes(at.matrixBytes) }}</b></div>
        <div class="kpi"><span>sieve window M</span><b>≈ {{ fmtCount(at.M) }}+ rows</b></div>
        <div class="dens">
          <div class="dl">each row is sparse — only ≈ log N ones:</div>
          <svg viewBox="0 0 220 44" class="dbar" role="img" aria-label="sparse density">
            <g v-for="i in 4" :key="i">
              <line x1="2" x2="218" :y1="6 + (i - 1) * 11" :y2="6 + (i - 1) * 11" stroke="var(--border)" />
              <circle v-for="(m, j) in marks(i - 1)" :key="j" :cx="2 + m * 216" :cy="6 + (i - 1) * 11" r="2.1" fill="var(--accent)" />
            </g>
          </svg>
          <div class="dl">the 11-digit matrix (blue) is a speck inside the projected rectangle — same shape, far bigger.</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sym { border: 1px solid var(--border-soft); border-radius: 14px; padding: 14px 16px; background: var(--bg-elev); }
.shead { font-size: 13px; font-weight: 600; margin-bottom: 10px; }
.row { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 18px; align-items: start; }
@media (max-width: 720px) { .row { grid-template-columns: 1fr; } }
.macro { width: 240px; height: 240px; }
.ins { font-size: 9.5px; fill: var(--c3); font-family: var(--font-mono); }
.side { display: flex; flex-direction: column; gap: 8px; }
.kpi { display: flex; justify-content: space-between; align-items: baseline; border: 1px solid var(--border-soft); border-radius: 10px; padding: 7px 12px; background: var(--panel); }
.kpi span { font-size: 11.5px; color: var(--text-dim); }
.kpi b { font-size: 17px; font-variant-numeric: tabular-nums; }
.kpi b.hl { color: var(--pass); }
.dens { margin-top: 2px; display: flex; flex-direction: column; gap: 5px; }
.dl { font-size: 11px; color: var(--text-faint); line-height: 1.4; }
.dbar { width: 100%; max-width: 240px; }
</style>
