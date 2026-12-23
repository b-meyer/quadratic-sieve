<script setup lang="ts">
import { useRoute } from 'vue-router';
import { useDetailedMode } from '@/useDetailedMode';

/**
 * The downloadable complete dataset; only ever linked to, never fetched. Same path as the current
 * site's FULL_DATASET_URL (web/src/useData.ts); the file itself is not emitted into _web yet.
 */
const FULL_DATASET_URL = '/data/qsp-dataset-full.json';

const route = useRoute();
const { detailed } = useDetailedMode();
</script>

<template>
  <footer class="foot">
    <div class="foot-id">
      <strong>QSP — Quadratic Sieve Portable</strong>
      <span>One Quadratic Sieve algorithm, ported across many language runtimes.</span>
      <span>MIT License · © 2026 Blake Meyer</span>
    </div>
    <p v-if="route.name === '/' && detailed" class="foot-data">
      <span class="foot-label">Data</span>
      <code>metrics/runs.json</code> (<code>core/verify.py --record</code>) ·
      <code>metrics/sweep.json</code> (<code>core/sweep.py --record</code>) ·
      <code>metrics/sweep-quick.json</code> (<code>core/sweep.py --quick --record</code>) ·
      <a :href="FULL_DATASET_URL" download="qsp-dataset-full.json" rel="noopener"
        >Download full dataset</a
      >
    </p>
    <p v-else-if="route.name === '/'" class="foot-data">
      <span class="foot-label">Data</span>
      <a :href="FULL_DATASET_URL" download="qsp-dataset-full.json" rel="noopener"
        >Download full dataset</a
      >
    </p>
    <p v-else-if="route.name === '/algorithm'" class="foot-data">
      <span class="foot-label">Data</span>
      <code>metrics/traces.json</code> · regenerate with <code>core/trace.py</code> (real
      <code>langs/python</code> runs)
    </p>
    <p v-else-if="route.name === '/variants'" class="foot-data">
      <span class="foot-label">Data</span>
      <code>metrics/runs.json</code> · <code>metrics/sweep.json</code> · tree from
      <code>core/langs.json</code> and <code>langs/*/build.sh</code>
    </p>
    <p v-else-if="route.name === '/white-paper'" class="foot-data">
      <span class="foot-label">Status</span>
      Draft white-paper outline
    </p>
    <p v-else class="foot-data">
      <span class="foot-label">Data</span>
      <code>metrics/changelog.json</code> · append with <code>core/log_entry.py</code>
    </p>
  </footer>
</template>

<style scoped>
.foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px 32px;
  margin-top: 40px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  color: var(--text-dim);
  font-size: var(--fs-12);
  line-height: 1.6;
}
.foot-id {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.foot-id strong {
  color: var(--text);
  font-weight: 600;
}
.foot-data {
  flex: 1 1 320px;
  max-width: 640px;
  min-width: 0;
  margin: 0;
  overflow-wrap: anywhere;
}
.foot-label {
  display: block;
  color: var(--text-faint);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-weight: 600;
}
.foot a {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.foot code {
  color: var(--text);
}
</style>
