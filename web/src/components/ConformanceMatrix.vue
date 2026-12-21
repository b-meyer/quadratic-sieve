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

<style scoped>
.matrix {
  display: grid;
  gap: 3px;
  min-width: max-content;
  align-items: stretch;
}
.m-corner {
  position: sticky;
  left: 0;
  background: var(--panel);
  z-index: 2;
}
.m-colhead {
  writing-mode: vertical-rl;
  transform: rotate(180deg);
  font-size: 10px;
  color: var(--text-faint);
  font-family: var(--font-mono);
  height: 96px;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  padding-bottom: 4px;
}
.m-colhead-text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-height: 92px;
}
.m-rowhead {
  position: sticky;
  left: 0;
  background: var(--panel);
  z-index: 1;
  display: flex;
  align-items: center;
  font-size: 12px;
  padding-right: 8px;
}
.m-cell {
  min-width: 16px;
  height: 22px;
  border-radius: 4px;
  background: var(--bg-elev-2);
  cursor: default;
}
.m-cell.PASS {
  background: var(--pass);
}
.m-cell.XFAIL {
  background: var(--xfail);
}
.m-cell.FAIL {
  background: var(--fail);
}
.m-cell.TIMEOUT {
  background: var(--timeout);
}
.m-cell.none {
  background: var(--bg-elev-2);
}
.dot.bg-PASS,
.dot.bg-XPASS {
  background: var(--pass);
}
.dot.bg-XFAIL {
  background: var(--xfail);
}
.dot.bg-FAIL {
  background: var(--fail);
}
.dot.bg-TIMEOUT {
  background: var(--timeout);
}
</style>
