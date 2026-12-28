<script setup lang="ts">
import { computed } from 'vue';
import type { Run } from '../metrics';
import { STATUSES } from '../metrics';
import { langLabel } from '../runtimes';
import type { MergedRow } from '../tableData';
import { mergeVectors } from '../tableData';

const props = defineProps<{ run: Run; langs: string[] }>();

const rows = computed(() => mergeVectors(props.run, props.langs));

const statusClass: Record<string, string> = {
  PASS: 'PASS',
  XPASS: 'PASS',
  XFAIL: 'XFAIL',
  FAIL: 'FAIL',
  TIMEOUT: 'TIMEOUT',
};

const legend = STATUSES;

function cellTitle(name: string, r: MergedRow): string {
  const c = r.cells[name];
  const t = c.inner_ms != null ? '  ' + c.inner_ms + ' ms' : '';
  const e = c.error ? '  ' + c.error : '';
  return name + ' · ' + r.id + ': ' + (c.status ?? 'n/a') + t + e;
}
</script>

<template>
  <div class="card">
    <div class="card-title">Conformance matrix</div>
    <div class="card-sub">
      Every vector × language. Scales to N languages; hover a cell for detail.
    </div>

    <div class="scroll-x">
      <div class="matrix" :style="{ gridTemplateColumns: `140px repeat(${rows.length}, 1fr)` }">
        <div class="m-corner"></div>
        <div
          v-for="r in rows"
          :key="'h-' + r.id"
          class="m-colhead"
          :title="r.id + '  (n=' + r.n + ')'"
        >
          <span class="m-colhead-text">{{ r.id }}</span>
        </div>

        <template v-for="name in langs" :key="name">
          <div class="m-rowhead mono">{{ langLabel(name) }}</div>
          <div
            v-for="r in rows"
            :key="name + '-' + r.id"
            class="m-cell"
            :class="r.cells[name].status ? statusClass[r.cells[name].status!] : 'none'"
            :title="cellTitle(name, r)"
          ></div>
        </template>
      </div>
    </div>

    <div class="legend" style="margin-top: 14px">
      <span v-for="s in legend" :key="s" class="legend-item">
        <span class="dot" :class="'bg-' + s"></span> {{ s }}
      </span>
    </div>
  </div>
</template>
