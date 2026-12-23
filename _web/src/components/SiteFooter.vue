<script setup lang="ts">
import { useRoute } from 'vue-router';

/**
 * The downloadable complete dataset; only ever linked to, never fetched. Same path as the current
 * site's FULL_DATASET_URL (web/src/useData.ts); the file itself is not emitted into _web yet.
 */
const FULL_DATASET_URL = '/data/qsp-dataset-full.json';

const route = useRoute();

/**
 * The Variants page and its nested Langs and Logs pages.
 */
const onVariants = () => String(route.name).startsWith('/variants');
</script>

<template>
  <footer
    v-if="!String(route.name).startsWith('/algorithm')"
    class="border-line text-12 text-dim mt-40 flex flex-wrap justify-between gap-x-32 gap-y-8 border-t pt-16 leading-[1.6]"
  >
    <div class="flex min-w-0 flex-col">
      <strong class="text-fg font-semibold">QSP — Quadratic Sieve Portable</strong>
      <span>One Quadratic Sieve algorithm, ported across many language runtimes.</span>
      <span>MIT License · © 2026 Blake Meyer</span>
    </div>
    <p
      v-if="route.name === '/'"
      class="detail:block m-0 hidden max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere"
    >
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Data</span>
      <code class="text-fg">metrics/runs.json</code> (<code class="text-fg"
        >core/verify.py --record</code
      >) · <code class="text-fg">metrics/sweep.json</code> (<code class="text-fg"
        >core/sweep.py --record</code
      >) · <code class="text-fg">metrics/sweep-quick.json</code> (<code class="text-fg"
        >core/sweep.py --quick --record</code
      >) ·
      <a
        :href="FULL_DATASET_URL"
        download="qsp-dataset-full.json"
        class="underline underline-offset-2"
        rel="noopener"
        >Download full dataset</a
      >
    </p>
    <p
      v-if="route.name === '/'"
      class="detail:hidden m-0 max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere"
    >
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Data</span>
      <a
        :href="FULL_DATASET_URL"
        download="qsp-dataset-full.json"
        class="underline underline-offset-2"
        rel="noopener"
        >Download full dataset</a
      >
    </p>
    <p
      v-else-if="String(route.name) === '/algorithm'"
      class="m-0 max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere"
    >
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Data</span>
      <code class="text-fg">metrics/traces.json</code> · regenerate with
      <code class="text-fg">core/trace.py</code> (real
      <code class="text-fg">langs/python</code> runs)
    </p>
    <p v-else-if="onVariants()" class="m-0 max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere">
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Data</span>
      <code class="text-fg">metrics/runs.json</code> ·
      <code class="text-fg">metrics/sweep.json</code> · tree from
      <code class="text-fg">core/langs.json</code> and <code class="text-fg">langs/*/build.sh</code>
    </p>
    <p
      v-else-if="route.name === '/white-paper'"
      class="m-0 max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere"
    >
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Status</span>
      Draft white-paper outline
    </p>
    <p v-else class="m-0 max-w-[640px] min-w-0 [flex:1_1_320px] wrap-anywhere">
      <span class="text-faint block font-semibold tracking-[0.06em] uppercase">Data</span>
      <code class="text-fg">metrics/changelog.json</code> · append with
      <code class="text-fg">core/log_entry.py</code>
    </p>
  </footer>
</template>
