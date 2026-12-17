<script setup lang="ts">
import { computed } from "vue";
import type { LangSummary, Run } from "../metrics";
import { fmtMs, langColors } from "../metrics";

const props = defineProps<{ run: Run }>();

const names = computed(() => Object.keys(props.run.languages));
const colors = computed(() => langColors(names.value));

const totals = computed(() => {
  let pass = 0, xfail = 0, fail = 0, timeout = 0, total = 0;
  for (const l of Object.values(props.run.languages)) {
    pass += l.pass + l.xpass; xfail += l.xfail; fail += l.fail; timeout += l.timeout; total += l.total;
  }
  return { pass, xfail, fail, timeout, total };
});

// Heaviest passing semiprime (largest digit count) factoring time, per language,
// then the fastest language on it.
function heaviest(l: LangSummary) {
  const cand = l.vectors
    .filter((v) => v.kind === "semiprime" && v.inner_ms != null && v.digits != null && (v.status === "PASS" || v.status === "XPASS"))
    .sort((a, b) => (b.digits ?? 0) - (a.digits ?? 0));
  return cand[0] ?? null;
}

const benchmark = computed(() => {
  let best: { lang: string; ms: number; digits: number; n: string } | null = null;
  let maxDigits = 0;
  for (const l of Object.values(props.run.languages)) {
    const h = heaviest(l);
    if (h?.digits != null) maxDigits = Math.max(maxDigits, h.digits);
  }
  for (const [name, l] of Object.entries(props.run.languages)) {
    const h = heaviest(l);
    if (h?.inner_ms != null && h.digits === maxDigits) {
      if (!best || h.inner_ms < best.ms) best = { lang: name, ms: h.inner_ms, digits: h.digits ?? 0, n: h.n };
    }
  }
  return best;
});
</script>

<template>
  <div class="kpi-grid">
    <div class="card kpi">
      <div class="label">Languages</div>
      <div class="kpi-big">{{ names.length }}</div>
      <div class="kpi-sub mono">{{ names.join(" · ") }}</div>
    </div>
    <div class="card kpi">
      <div class="label">Conformance</div>
      <div class="kpi-big">
        <span :style="{ color: totals.fail || totals.timeout ? 'var(--fail)' : 'var(--pass)' }">
          {{ totals.pass }}</span><span style="color: var(--text-faint); font-size: 18px"> / {{ totals.total }}</span>
      </div>
      <div class="kpi-sub">
        <span class="badge PASS">{{ totals.pass }} PASS</span>
        <span v-if="totals.xfail" class="badge XFAIL">{{ totals.xfail }} XFAIL</span>
        <span v-if="totals.fail" class="badge FAIL">{{ totals.fail }} FAIL</span>
        <span v-if="totals.timeout" class="badge TIMEOUT">{{ totals.timeout }} TO</span>
      </div>
    </div>
    <div class="card kpi">
      <div class="label">Fastest on heaviest semiprime</div>
      <div v-if="benchmark" class="kpi-big" :style="{ color: colors[benchmark.lang] }">{{ fmtMs(benchmark.ms) }}</div>
      <div v-else class="kpi-big" style="color: var(--text-faint)">—</div>
      <div v-if="benchmark" class="kpi-sub mono">{{ benchmark.lang }} · {{ benchmark.digits }} digits</div>
    </div>
    <div class="card kpi" v-for="name in names" :key="name">
      <div class="label"><span class="dot" :style="{ background: colors[name] }"></span> {{ name }}</div>
      <div class="kpi-big">{{ fmtMs(run.languages[name].inner_ms) }}</div>
      <div class="kpi-sub mono">
        {{ run.languages[name].version ?? "—" }} · {{ run.languages[name].pass + run.languages[name].xpass }}/{{ run.languages[name].total }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }
.kpi { padding: 16px 18px; }
.kpi-big { font-size: 30px; font-weight: 700; letter-spacing: -0.02em; margin: 6px 0 8px; font-variant-numeric: tabular-nums; }
.kpi-sub { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; color: var(--text-dim); font-size: 12px; }
.kpi .dot { margin-right: 6px; }
</style>
