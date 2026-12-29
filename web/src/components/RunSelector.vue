<script setup lang="ts">
import { computed } from 'vue';
import type { Run } from '../metrics';
import { fmtDate, langNames, shortCommit } from '../metrics';
import { langLabel } from '../runtimes';

const props = defineProps<{ runs: Run[]; selectedId: string | null }>();
const emit = defineEmits<{ (e: 'select', id: string): void }>();

// Newest first in the dropdown.
const ordered = computed(() => [...props.runs].reverse());
const current = computed(() => props.runs.find((r) => r.id === props.selectedId) ?? null);

function label(r: Run): string {
  const when = fmtDate(r.recorded_at);
  const note = r.note ? ` — ${r.note}` : '';
  return `${when} · ${shortCommit(r.git_commit)} · ${r.tier}${note}`;
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center gap-12">
      <div>
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Run</div>
      </div>
      <div class="flex-auto"></div>
      <div v-if="runs.length" class="flex flex-wrap items-center gap-8">
        <span class="text-12 text-faint self-center font-semibold tracking-[0.06em] uppercase"
          >Snapshot</span
        >
        <select
          :value="selectedId ?? ''"
          class="min-w-320"
          @change="emit('select', ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="r in ordered" :key="r.id" :value="r.id">{{ label(r) }}</option>
        </select>
      </div>
    </div>

    <div v-if="current" class="mt-16 flex flex-wrap items-center gap-20">
      <div>
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Commit</div>
        <div class="font-mono">{{ shortCommit(current.git_commit) }}</div>
      </div>
      <div class="max-w-360">
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Subject</div>
        <div class="text-12 text-dim font-mono">
          {{ current.git_subject ?? '—' }}
        </div>
      </div>
      <div>
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Spec</div>
        <div class="font-mono">v{{ current.spec_version ?? '?' }}</div>
      </div>
      <div>
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Tier</div>
        <div class="font-mono">{{ current.tier }}</div>
      </div>
      <div>
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Languages</div>
        <div class="font-mono">{{ langNames(current).map(langLabel).join(', ') || '—' }}</div>
      </div>
      <div class="max-w-320">
        <div class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Machine</div>
        <div class="text-12 text-dim font-mono">
          {{ current.machine.cpu ?? current.machine.os }} · {{ current.machine.arch }}
        </div>
      </div>
    </div>
  </div>
</template>
