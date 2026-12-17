<script setup lang="ts">
import { computed } from "vue";
import { scaleAt, fmtCount } from "../../lib/scaling";

const props = defineProps<{ digits: number; qr: boolean; ref11: { B: number; fb: number } }>();
const at = computed(() => scaleAt(props.digits, props.qr));
const v1 = computed(() => scaleAt(props.digits, false));
const W = 600;
// widths proportional to prime count (all bars share the v1 band as 100%)
const full = W - 150;
const keepFrac = computed(() => Math.max(0.5, v1.value.fb ? at.value.fb / v1.value.fb : 0.5));
const refFrac = computed(() => Math.max(0.006, v1.value.B ? props.ref11.B / v1.value.B : 0.006));
const times = computed(() => Math.round(at.value.fb / Math.max(1, props.ref11.fb)));
</script>

<template>
  <div class="sym">
    <div class="shead">Symbolic factor base at {{ digits }} digits — the band of primes 2, 3, 5, … , p<sub>B</sub></div>
    <svg :viewBox="'0 0 ' + W + ' 150'" class="svg" role="img" aria-label="symbolic prime band">
      <!-- full v1 band -->
      <rect x="10" y="18" :width="full" height="30" rx="4" fill="var(--accent-soft)" stroke="var(--accent)" />
      <text x="16" y="38" class="t in">2 3 5 7 11 …</text>
      <text :x="10 + full - 8" y="38" text-anchor="end" class="t in">p<tspan dy="2" font-size="9">B</tspan> = {{ fmtCount(at.maxPrime) }}</text>
      <text :x="10 + full / 2" y="12" text-anchor="middle" class="cap">all B = {{ at.B.toLocaleString() }} primes (spec v1)</text>
      <!-- QR-kept inner band -->
      <rect x="10" y="62" :width="full * keepFrac" height="24" rx="4" :fill="qr ? 'var(--pass-bg)' : 'var(--panel)'" :stroke="qr ? 'var(--pass)' : 'var(--border)'" :stroke-dasharray="qr ? '0' : '5 4'" />
      <text x="16" y="78" class="t" :style="{ fill: qr ? 'var(--pass)' : 'var(--text-dim)' }">(N/p) = 1 only</text>
      <text :x="10 + full" y="78" text-anchor="end" class="cap2">v2 QR filter keeps |FB| = {{ at.fb.toLocaleString() }} (≈ half)</text>
      <!-- 11-digit reference, to scale -->
      <rect x="10" y="104" :width="Math.max(3, full * refFrac)" height="16" rx="3" fill="var(--c3)" />
      <text :x="10 + Math.max(3, full * refFrac) + 8" y="116" class="cap2">the 11-digit trace: {{ ref11.fb }} primes — this whole band is ≈ {{ times.toLocaleString() }}× wider</text>
    </svg>
  </div>
</template>

<style scoped>
.sym { border: 1px solid var(--border-soft); border-radius: 14px; padding: 14px 16px; background: var(--bg-elev); }
.shead { font-size: 13px; font-weight: 600; margin-bottom: 8px; }
.svg { width: 100%; height: auto; }
.t { font-family: var(--font-mono); font-size: 11px; fill: var(--accent); }
.t.in { fill: var(--accent); }
.cap { font-size: 10.5px; fill: var(--text-dim); }
.cap2 { font-size: 10.5px; fill: var(--text-faint); }
</style>
