<script setup lang="ts">
import { MAX_DIGITS, MIN_DIGITS } from "../../lib/scaling";

/** The shared "5 → 50 digits" box: one slider (and one v1/v2 toggle) drives every section. */
defineProps<{ traceDigits: number; showFilter?: boolean }>();
const digits = defineModel<number>("digits", { required: true });
const qr = defineModel<boolean>("qr", { required: true });
const marks = [5, 10, 20, 30, 40, 50];
</script>

<template>
  <aside class="scale">
    <div class="top">
      <div class="ttl"><span class="spark">↗</span> Scaling from {{ MIN_DIGITS }} to {{ MAX_DIGITS }} digits</div>
      <div class="spacer"></div>
      <div v-if="showFilter" class="control-group tg" title="Factor-base filter">
        <button :class="{ active: !qr }" @click="qr = false">v1 · all primes</button>
        <button :class="{ active: qr }" @click="qr = true">v2 · QR only</button>
      </div>
    </div>
    <div class="slider">
      <div class="dg"><b>{{ digits }}</b><span>digits</span></div>
      <div class="track">
        <input type="range" :min="MIN_DIGITS" :max="MAX_DIGITS" step="1" :value="digits" @input="digits = Number(($event.target as HTMLInputElement).value)" aria-label="digits of N" />
        <div class="marks">
          <span v-for="m in marks" :key="m" :style="{ left: ((m - MIN_DIGITS) / (MAX_DIGITS - MIN_DIGITS)) * 100 + '%' }">{{ m }}</span>
          <span class="you" :style="{ left: (Math.min(MAX_DIGITS, Math.max(MIN_DIGITS, traceDigits)) - MIN_DIGITS) / (MAX_DIGITS - MIN_DIGITS) * 100 + '%' }" title="the N traced above">{{ traceDigits < MIN_DIGITS ? '▲ our N (' + traceDigits + '-digit)' : '▲ our N' }}</span>
        </div>
      </div>
    </div>
    <slot />
  </aside>
</template>

<style scoped>
.scale { border: 1px solid var(--border); border-left: 3px solid var(--c3); border-radius: 14px; background: var(--bg-elev); padding: 16px 20px 18px; display: flex; flex-direction: column; gap: 14px; }
.top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.ttl { font-weight: 650; font-size: 13.5px; }
.spark { color: var(--c3); margin-right: 4px; }
.tg button { padding: 4px 10px; font-size: 12px; }
.slider { display: flex; align-items: center; gap: 16px; }
.dg { display: flex; align-items: baseline; gap: 5px; min-width: 76px; }
.dg b { font-size: 26px; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.dg span { color: var(--text-faint); font-size: 12px; }
.track { flex: 1; position: relative; padding-bottom: 36px; }
.track input { width: 100%; margin: 0; }
.marks { position: absolute; left: 0; right: 0; bottom: 0; height: 34px; font-size: 10.5px; color: var(--text-faint); font-family: var(--font-mono); }
.marks span { position: absolute; transform: translateX(-50%); }
.marks .you { color: var(--accent); font-weight: 700; top: 17px; transform: translateX(-50%); white-space: nowrap; }
</style>
