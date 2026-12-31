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
    <div class="text-16 mb-2 font-semibold">Conformance matrix</div>
    <div class="text-13 text-dim mb-16">
      Every language (rows) × vector (columns). Scales to N languages; hover a cell for detail.
    </div>

    <div class="overflow-x-auto">
      <div
        class="grid min-w-max items-stretch gap-3"
        :style="{ gridTemplateColumns: `140px repeat(${rows.length}, 1fr)` }"
      >
        <div class="bg-panel sticky left-0 z-2"></div>
        <div
          v-for="r in rows"
          :key="'h-' + r.id"
          class="text-10 text-faint flex h-96 rotate-180 items-center justify-start pb-4 font-mono [writing-mode:vertical-rl]"
          :title="r.id + '  (n=' + r.n + ')'"
        >
          <span class="max-h-92 overflow-hidden text-ellipsis whitespace-nowrap">{{ r.id }}</span>
        </div>

        <template v-for="name in langs" :key="name">
          <div class="bg-panel text-12 sticky left-0 z-1 flex items-center pr-8 font-mono">
            {{ langLabel(name) }}
          </div>
          <div
            v-for="r in rows"
            :key="name + '-' + r.id"
            class="rounded-panel h-22 min-w-16 cursor-default"
            :class="r.cells[name].status ? statusClass[r.cells[name].status!] : 'bg-elev-2'"
            :title="cellTitle(name, r)"
          ></div>
        </template>
      </div>
    </div>

    <div
      class="text-12 text-dim mt-14 flex flex-wrap gap-14 select-none *:inline-flex *:cursor-pointer *:items-center *:gap-6"
    >
      <span v-for="s in legend" :key="s">
        <span class="inline-block size-9 rounded-full" :class="statusClass[s]"></span> {{ s }}
      </span>
    </div>
  </div>
</template>
