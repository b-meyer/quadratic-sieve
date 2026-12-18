<script setup lang="ts">
import { computed } from "vue";
import type { Run } from "../metrics";
import { fmtDate, langNames, shortCommit } from "../metrics";
import { langLabel } from "../runtimes";

const props = defineProps<{ runs: Run[]; selectedId: string | null }>();
const emit = defineEmits<{ (e: "select", id: string): void }>();

// Newest first in the dropdown.
const ordered = computed(() => [...props.runs].reverse());
const current = computed(() => props.runs.find((r) => r.id === props.selectedId) ?? null);

function label(r: Run): string {
  const when = fmtDate(r.recorded_at);
  const note = r.note ? ` — ${r.note}` : "";
  return `${when} · ${shortCommit(r.git_commit)} · ${r.tier}${note}`;
}
</script>

<template>
  <div class="card rounded-lg bg-panel p-5 shadow-card ring-1 ring-line sm:p-6 dark:ring-white/10">
    <div class="row flex flex-wrap items-center gap-3">
      <div>
        <div class="label">Run</div>
        <h1 style="font-size: 20px; margin-top: 2px">QSP Metrics Dashboard</h1>
      </div>
      <div class="flex-1"></div>
      <div v-if="runs.length" class="controls">
        <span class="label" style="align-self: center">Snapshot</span>
        <select
          :value="selectedId ?? ''"
          style="min-width: 320px"
          @change="emit('select', ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="r in ordered" :key="r.id" :value="r.id">{{ label(r) }}</option>
        </select>
      </div>
    </div>

    <div v-if="current" class="row flex flex-wrap items-center gap-3" style="margin-top: 16px; gap: 20px">
      <div>
        <div class="label">Commit</div>
        <div class="mono">{{ shortCommit(current.git_commit) }}</div>
      </div>
      <div style="max-width: 360px">
        <div class="label">Subject</div>
        <div class="mono" style="font-size: 12px; color: var(--text-dim)">{{ current.git_subject ?? "—" }}</div>
      </div>
      <div>
        <div class="label">Spec</div>
        <div class="mono">v{{ current.spec_version ?? "?" }}</div>
      </div>
      <div>
        <div class="label">Tier</div>
        <div class="mono">{{ current.tier }}</div>
      </div>
      <div>
        <div class="label">Languages</div>
        <div class="mono">{{ langNames(current).map(langLabel).join(", ") || "—" }}</div>
      </div>
      <div style="max-width: 320px">
        <div class="label">Machine</div>
        <div class="mono" style="font-size: 12px; color: var(--text-dim)">
          {{ current.machine.cpu ?? current.machine.os }} · {{ current.machine.arch }}
        </div>
      </div>
    </div>
  </div>
</template>
