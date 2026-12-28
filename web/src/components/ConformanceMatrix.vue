<script setup lang="ts">
import { computed } from 'vue';
import type { Run } from '../metrics';
import { STATUSES } from '../metrics';
import { langLabel } from '../runtimes';
import type { MergedRow } from '../tableData';
import { mergeVectors } from '../tableData';

const props = defineProps<{ run: Run; langs: string[] }>();

const rows = computed(() => mergeVectors(props.run, props.langs));

const STATUS_BG: Record<string, string> = {
  PASS: 'bg-pass',
  XPASS: 'bg-pass',
  XFAIL: 'bg-xfail',
  FAIL: 'bg-fail',
  TIMEOUT: 'bg-timeout',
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
  <div>
    <div class="card-title mb-2">Conformance matrix</div>
    <div class="mb-16 text-13 text-dim">
      Every vector × language. Scales to N languages; hover a cell for detail.
    </div>

    <div class="overflow-x-auto">
      <div
        class="grid min-w-max items-stretch gap-3"
        :style="{ gridTemplateColumns: `140px repeat(${rows.length}, 1fr)` }"
      >
        <div class="sticky left-0 z-2 bg-panel"></div>
        <div
          v-for="r in rows"
          :key="'h-' + r.id"
          class="flex h-96 items-center justify-start pb-4 font-mono text-10 text-faint [transform:rotate(180deg)] [writing-mode:vertical-rl]"
          :title="r.id + '  (n=' + r.n + ')'"
        >
          <span class="max-h-92 truncate">{{ r.id }}</span>
        </div>

        <template v-for="name in langs" :key="name">
          <div class="sticky left-0 z-1 flex items-center bg-panel pr-8 font-mono text-12">
            {{ langLabel(name) }}
          </div>
          <div
            v-for="r in rows"
            :key="name + '-' + r.id"
            class="m-cell"
            :class="r.cells[name].status ? STATUS_BG[r.cells[name].status!] : 'bg-elev-2'"
            :title="cellTitle(name, r)"
          ></div>
        </template>
      </div>
    </div>

    <div class="legend mt-14">
      <span v-for="s in legend" :key="s" class="legend-item">
        <span class="dot" :class="STATUS_BG[s]"></span> {{ s }}
      </span>
    </div>
  </div>
</template>
