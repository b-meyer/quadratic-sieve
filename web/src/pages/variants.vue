<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, onMounted, reactive, ref, watch, watchEffect } from 'vue';
import LogsPanel from '@/components/LogsPanel.vue';
import VariantNodeView, { type TreeCtx } from '@/components/VariantNode.vue';
import { colorFor, registerMeta } from '@/runtimes';
import { SITE } from '@/site';
import { fmtTime } from '@/units';
import { useMetrics } from '@/useData';
import { useDetailedMode } from '@/useDetailedMode';
import { FAMILIES, ROOT, ROOT_ID, STATIC_NODES, type VariantNode } from '@/variants';
import { computeStats, rollup, rollupText } from '@/variantStats';

useHead({
  title: `Variants · ${SITE.name}`,
  meta: [
    {
      name: 'description',
      content:
        'Implementation-first inheritance tree of the QSP solvers, rooted at Spec v3: languages that are virtually identical share a branch, with live conformance, counter parity and speed.',
    },
  ],
});

const { runs, sweep, loadMetrics, loadSweep } = useMetrics();
const { detailed } = useDetailedMode();

// Details drawers only exist in Detailed mode; close an open one when it is turned off.
watch(detailed, (d) => {
  if (!d) inspected.value = null;
});

onMounted(() => {
  void Promise.all([loadMetrics(), loadSweep()]);
});

watchEffect(() => registerMeta(runs.value, sweep.value));

const latestRun = computed(() => runs.value[runs.value.length - 1] ?? null);

/**
 * Targets in the metrics that the static tree does not know (new variants), minus dropped ones.
 */
const extraNodes = computed<VariantNode[]>(() => {
  const known = new Set(STATIC_NODES.map((n) => n.target).filter(Boolean));
  const keys = new Set([
    ...Object.keys(latestRun.value?.languages ?? {}),
    ...Object.keys(sweep.value?.languages ?? {}),
  ]);
  const out: VariantNode[] = [];
  for (const k of [...keys].sort()) {
    if (known.has(k) || /musl/.test(k) || /-\d+(\.\d+)?t$/.test(k) || !k.includes('-')) continue;
    const family = k.split('-')[0];
    if (!FAMILIES.some((f) => f.key === family)) continue;
    out.push({
      id: k,
      kind: 'target',
      label: k,
      parent: family,
      family,
      families: [family],
      target: k,
      source: 'shared',
      badges: ['New variant'],
      differs: 'Not yet described in the variants tree; attached to its language family.',
    });
  }
  return out;
});

const nodes = computed<VariantNode[]>(() => [...STATIC_NODES, ...extraNodes.value]);
const targetKeys = computed(() => nodes.value.flatMap((n) => (n.target ? [n.target] : [])));
const stats = computed(() => computeStats(targetKeys.value, latestRun.value, sweep.value));

const filter = ref<string>('all');
const open = reactive(new Set<string>());
type Mode = 'impl' | 'all' | 'logs';
const mode = ref<Mode>('impl');
/**
 * Toolbar highlight: the preset the tree currently matches ('impl' = Types, 'all' = Langs), 'logs'
 * while the nested Logs panel is shown, or null when individual chevrons have left it in a custom
 * state.
 */
const activePreset = ref<Mode | null>('impl');
const inspected = ref<string | null>(null);

const visible = computed(() =>
  nodes.value.filter(
    (n) => filter.value === 'all' || n.id === ROOT_ID || n.families.includes(filter.value),
  ),
);
const children = computed(() => {
  const m = new Map<string, VariantNode[]>();
  for (const n of visible.value) {
    if (!n.parent) continue;
    (m.get(n.parent) ?? m.set(n.parent, []).get(n.parent)!).push(n);
  }
  return m;
});
const expandable = computed(() => [...children.value.keys()]);

/**
 * Descendant target keys per node, for collapsed summaries and counts.
 */
const rollups = computed(() => {
  const out = new Map<string, ReturnType<typeof rollup>>();
  const walk = (id: string): string[] => {
    const keys: string[] = [];
    for (const c of children.value.get(id) ?? []) {
      if (c.kind === 'target') keys.push(c.target!);
      keys.push(...walk(c.id));
    }
    out.set(id, rollup(keys, stats.value));
    return keys;
  };
  walk(ROOT_ID);
  return out;
});

function colorOf(n: VariantNode): string {
  if (n.kind === 'spec') return 'var(--accent)';
  if (n.kind === 'group') return 'var(--accent)';
  if (n.kind === 'impl') {
    const rep = nodes.value.find((t) => t.family === n.family && t.headline)?.target;
    return rep ? colorFor(targetKeys.value, rep) : 'var(--accent)';
  }
  return colorFor(targetKeys.value, n.target!);
}

const ctx = computed<TreeCtx>(() => ({
  children: children.value,
  rollups: rollups.value,
  summary: (id) => {
    const r = rollups.value.get(id);
    return r ? rollupText(r) : '';
  },
  familyColor: (f) => {
    const rep = nodes.value.find((t) => t.family === f && t.headline)?.target;
    return rep ? colorFor(targetKeys.value, rep) : 'var(--accent)';
  },
  familyLabel: (f) => FAMILIES.find((x) => x.key === f)?.label ?? f,
  open,
  inspected: inspected.value,
  stats: stats.value,
  color: colorOf,
  toggle: (id) => {
    if (open.has(id)) open.delete(id);
    else open.add(id);
    syncMode();
  },
  inspect: (id) => {
    inspected.value = inspected.value === id ? null : id;
  },
}));

/**
 * Ids applyMode(m) would leave open, for the nodes currently visible.
 */
function presetOpen(m: Mode): Set<string> {
  const want = new Set<string>([ROOT_ID]);
  if (m === 'all') {
    for (const id of expandable.value) want.add(id);
  } else if (m === 'impl') {
    // Shared branches open; implementation nodes show their summaries, runtime lists stay closed.
    for (const n of visible.value) if (n.kind === 'group') want.add(n.id);
  }
  return want;
}

function applyMode(m: Mode, remember = true) {
  if (remember) mode.value = m;
  const want = presetOpen(m);
  open.clear();
  for (const id of want) open.add(id);
  activePreset.value = m;
}

/**
 * Toolbar presets. Types always shows every language, so it clears any family filter; the filter
 * watcher then re-applies the Types layout to the unfiltered tree.
 */
function choosePreset(m: Mode) {
  if (m === 'logs') {
    // Show the nested changelog; the tree underneath keeps its layout for when Types or Langs returns.
    mode.value = 'logs';
    activePreset.value = 'logs';
    return;
  }
  const fromLogs = mode.value === 'logs';
  mode.value = m;
  if (m === 'impl') filter.value = 'all';
  // Coming back from Logs, always restore the chosen preset (the watcher only fires if the filter changed).
  if (fromLogs || m === 'all' || filter.value === 'all') applyMode(m, false);
}

/**
 * After a chevron click, highlight whichever preset the tree now matches, if any.
 */
function syncMode() {
  const expandableIds = new Set(expandable.value);
  const current = [...open]
    .filter((id) => expandableIds.has(id))
    .sort()
    .join('|');
  const matches = (m: Mode) => [...presetOpen(m)].sort().join('|') === current;
  activePreset.value = matches('all') ? 'all' : matches('impl') ? 'impl' : null;
}
applyMode('impl');

// Filtering to one family opens everything under it; clearing the filter restores the chosen mode.
watch(filter, (f) => (f === 'all' ? applyMode(mode.value) : applyMode('all', false)));

const chips = computed(() => [
  { key: 'all', label: 'All' },
  ...FAMILIES.map((f) => ({ key: f.key, label: f.label })),
]);

const summaries = computed(() =>
  FAMILIES.map((f) => {
    const ts = nodes.value.filter((n) => n.kind === 'target' && n.family === f.key);
    let pass = 0,
      total = 0,
      best: { key: string; mult: number; ms: number } | null = null;
    for (const t of ts) {
      const s = stats.value[t.target!];
      if (!s) continue;
      pass += s.pass;
      total += s.total;
      if (s.multiplier != null && (!best || s.multiplier < best.mult))
        best = { key: t.target!, mult: s.multiplier, ms: s.geoMs! };
    }
    return { family: f, count: ts.length, pass, total, best };
  }),
);
const totalTargets = computed(() => targetKeys.value.length);
</script>

<template>
  <main class="variants">
    <header class="vhero">
      <h1>Variants</h1>
      <p class="lead">
        How {{ FAMILIES.length }} languages and {{ totalTargets }} runtimes inherit
        <strong>Spec v3</strong>, sharing a branch when implementations match and forking only on
        real differences.
      </p>
    </header>

    <section class="summary" aria-label="Family summary">
      <div v-for="s in summaries" :key="s.family.key" class="card sum">
        <div class="sum-title">{{ s.family.label }}</div>
        <div class="sum-line">
          {{ s.count }} targets
          <span v-if="s.total" class="chip" :class="s.pass === s.total ? 'pass' : 'fail'"
            >{{ s.pass }}/{{ s.total }}</span
          >
        </div>
        <div v-if="s.best" class="sum-line dim">
          Fastest <code>{{ s.best.key }}</code> {{ fmtTime(s.best.ms) }} ·
          {{ s.best.mult.toFixed(2) }}×
        </div>
      </div>
    </section>

    <div class="toolbar">
      <!-- Language filters only apply in Langs mode; hidden (not removed) in Types and Logs so the toolbar keeps its size. -->
      <div
        class="chips"
        :class="{ 'chips-hidden': mode !== 'all' }"
        :inert="mode !== 'all'"
        :aria-hidden="mode !== 'all'"
        role="group"
        aria-label="Filter by language family"
      >
        <button
          v-for="c in chips"
          :key="c.key"
          :class="{ active: filter === c.key }"
          :aria-pressed="filter === c.key"
          @click="filter = c.key"
        >
          {{ c.label }}
        </button>
      </div>
      <div class="actions">
        <button
          :class="{ active: activePreset === 'impl' }"
          :aria-pressed="activePreset === 'impl'"
          title="Show the implementation types and languages, with runtime lists collapsed"
          @click="choosePreset('impl')"
        >
          Types
        </button>
        <button
          :class="{ active: activePreset === 'all' }"
          :aria-pressed="activePreset === 'all'"
          title="Expand every branch and runtime"
          @click="choosePreset('all')"
        >
          Langs
        </button>
        <button
          :class="{ active: activePreset === 'logs' }"
          :aria-pressed="activePreset === 'logs'"
          title="Show the algorithm and language changelog"
          @click="choosePreset('logs')"
        >
          Logs
        </button>
      </div>
    </div>

    <LogsPanel v-if="mode === 'logs'" embedded />
    <ul v-else class="root-tree">
      <VariantNodeView :node="ROOT" :ctx="ctx" />
    </ul>
  </main>
</template>

<style scoped>
.variants {
  display: grid;
  gap: 16px;
  min-width: 0;
}
.vhero h1 {
  font-size: 26px;
}
.lead {
  margin: 8px 0 0;
  color: var(--text-dim);
  max-width: 110ch;
}
.lead strong {
  color: var(--text);
}
.summary {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 12px;
}
.sum {
  padding: 12px 14px;
  min-width: 0;
}
.sum-title {
  font-weight: 650;
  margin-bottom: 4px;
}
.sum-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  font-size: 12.5px;
}
.dim {
  color: var(--text-dim);
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: space-between;
  align-items: center;
}
.chips,
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chips button {
  border-radius: 999px;
}
.chips-hidden {
  visibility: hidden;
}
.actions {
  margin-left: auto;
}
.root-tree {
  margin: 0;
  padding: 0;
  min-width: 0;
}
</style>
