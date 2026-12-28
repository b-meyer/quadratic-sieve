<script setup lang="ts">
import { computed, inject } from 'vue';
import type { Variant } from '@/variantsData';
import type { VariantTreeState } from '@/variantTree';

const props = defineProps<{ variant: Variant }>();

const tree = inject<VariantTreeState>('variantTree')!;

const node = computed(() => props.variant);
const kids = computed(() =>
  (node.value.children ?? []).filter(
    (c) => tree.filter === 'all' || c.families.includes(tree.filter),
  ),
);
const isOpen = computed(() => tree.open.has(node.value.id));
const inspecting = computed(() => tree.inspected === node.value.id);
const hasDetails = computed(() => node.value.kind === 'target' || node.value.kind === 'impl');

/**
 * Visible descendant targets (follows the language filter).
 */
const descendants = computed(() => {
  const out: Variant[] = [];
  const walk = (n: Variant) => {
    for (const c of n.children ?? []) {
      if (tree.filter !== 'all' && !c.families.includes(tree.filter)) continue;
      if (c.kind === 'target') out.push(c);
      walk(c);
    }
  };
  walk(node.value);
  return out;
});
const count = computed(() =>
  tree.filter === 'all' && node.value.count != null ? node.value.count : descendants.value.length,
);
/**
 * Collapsed summary: runtime count, conformance and multiplier range of the visible descendants.
 */
const summary = computed(() => {
  if (tree.filter === 'all' && node.value.summary != null) return node.value.summary;
  const ds = descendants.value;
  const parts = [ds.length + ' ' + (ds.length === 1 ? 'runtime' : 'runtimes')];
  let pass = 0,
    total = 0,
    min: number | null = null,
    max: number | null = null;
  for (const d of ds) {
    const s = d.stats;
    if (!s) continue;
    pass += s.pass;
    total += s.total;
    if (s.mult != null) {
      min = min == null ? Number(s.mult) : Math.min(min, Number(s.mult));
      max = max == null ? Number(s.mult) : Math.max(max, Number(s.mult));
    }
  }
  if (total) parts.push(pass + '/' + total);
  if (min != null && max != null) {
    const a = min.toFixed(2);
    const b = max.toFixed(2);
    parts.push(a === b ? a + '×' : a + '–' + b + '×');
  }
  return parts.join(' · ');
});

const kicker = computed(() =>
  node.value.kind === 'group'
    ? 'Shared implementation'
    : node.value.kind === 'impl'
      ? 'Implementation'
      : node.value.source === 'separate'
        ? 'Separate implementation'
        : null,
);
const st = computed(() => node.value.stats ?? null);
const confOk = computed(() => !!st.value && st.value.total > 0 && st.value.pass === st.value.total);
const parityText = computed(() => {
  const s = st.value;
  if (!s || s.counterDiffs == null) return null;
  return s.counterDiffs === 0
    ? '0 counter diffs'
    : s.counterDiffs + ' counter ' + (s.counterDiffs === 1 ? 'diff' : 'diffs');
});
</script>

<template>
  <li
    class="before:border-line after:border-line relative min-w-0 list-none before:absolute before:-top-10 before:bottom-0 before:-left-16 before:border-l-2 before:content-[''] after:absolute after:top-18 after:-left-16 after:w-16 after:border-t-2 after:content-[''] last:before:bottom-auto last:before:h-28 max-[640px]:before:-left-10 max-[640px]:after:-left-10 max-[640px]:after:w-10"
    :class="node.kind"
  >
    <div
      class="bg-panel border-line-soft rounded-panel min-w-0 border border-l-[3px] border-l-(--hue) px-12 py-10"
      :class="[
        node.kind === 'spec' || node.kind === 'group' ? 'bg-elev' : '',
        node.source === 'separate'
          ? 'border-accent! [border-top-style:dashed] [border-right-style:dashed] [border-bottom-style:dashed] border-l-(--hue)'
          : '',
        inspecting ? 'detail:border-(--hue)' : '',
      ]"
      :style="{ '--hue': node.color }"
    >
      <div class="flex flex-wrap items-center gap-8">
        <button
          v-if="kids.length"
          class="btn h-24 w-24 flex-none p-0 leading-none"
          :aria-expanded="isOpen"
          :aria-label="(isOpen ? 'Collapse ' : 'Expand ') + node.label"
          @click="tree.toggle(node.id)"
        >
          <span aria-hidden="true">{{ isOpen ? '▾' : '▸' }}</span>
        </button>
        <span v-else class="h-24 w-24 flex-none" aria-hidden="true"></span>
        <template v-if="node.kind === 'group'">
          <span
            v-for="l in node.langs"
            :key="l.label"
            class="size-10 flex-none rounded-[3px] bg-(--hue)"
            :style="{ '--hue': l.color }"
            aria-hidden="true"
          ></span>
        </template>
        <span v-else class="size-10 flex-none rounded-[3px] bg-(--hue)" aria-hidden="true"></span>
        <span
          class="font-[650] [overflow-wrap:anywhere]"
          :class="
            node.kind === 'target' ? 'text-14 font-mono leading-[1.5]' : 'text-[15px] leading-[1.5]'
          "
          >{{ node.label }}</span
        >
        <code v-if="node.target" class="text-faint text-12 [overflow-wrap:anywhere]">{{
          node.target
        }}</code>
        <span
          v-if="node.headline"
          class="bg-accent-soft text-accent rounded-pill text-12 inline-flex items-center gap-4 border border-transparent px-8 py-1 font-mono"
          title="Family headline target"
        >
          headline
        </span>
        <span v-if="kicker" class="text-faint text-[11px] tracking-[0.04em] uppercase">{{
          kicker
        }}</span>
        <span v-if="node.kind !== 'target' && count" class="text-dim text-12">
          {{ count }} targets
        </span>
        <button
          v-if="hasDetails"
          class="btn detail:inline-block text-12 ml-auto hidden px-10 py-2"
          :class="{ 'btn-active': inspecting }"
          :aria-expanded="inspecting"
          :aria-label="'Details for ' + node.label"
          @click="tree.inspect(node.id)"
        >
          Details
        </button>
      </div>

      <div
        v-if="node.kind === 'group'"
        class="mt-8 flex flex-wrap gap-6"
        aria-label="Languages on this branch"
      >
        <span
          v-for="l in node.langs"
          :key="l.label"
          class="border-line rounded-pill inline-flex items-center gap-6 border px-9 py-1 text-[12.5px] font-semibold"
          :style="{ '--hue': l.color }"
        >
          <span class="size-10 flex-none rounded-[3px] bg-(--hue)" aria-hidden="true"></span
          >{{ l.label }}
        </span>
      </div>
      <ul
        v-if="node.kind === 'group' && node.shared"
        class="*:bg-elev-2 *:text-dim *:border-line-soft *:rounded-pill mt-8 flex list-none flex-wrap gap-6 p-0 *:inline-flex *:items-center *:gap-4 *:border *:px-8 *:py-1 *:font-sans *:text-[11.5px]"
      >
        <li v-for="t in node.shared" :key="t">{{ t }}</li>
      </ul>

      <div
        v-if="node.kind !== 'group' && node.badges.length"
        class="*:rounded-pill mt-8 flex flex-wrap gap-6 *:inline-flex *:items-center *:gap-4 *:border *:px-8 *:py-1 *:font-sans *:text-[11.5px]"
      >
        <span
          v-for="b in node.badges"
          :key="b"
          :class="[
            b === 'Separate implementation' || b === 'Vectorized sieve'
              ? 'bg-accent-soft text-accent border-transparent'
              : 'bg-elev-2 text-dim border-line-soft',
            b === 'Shared source' ? 'detail:inline-flex! hidden!' : '',
          ]"
          >{{ b }}</span
        >
      </div>

      <ul
        v-if="node.notes.length"
        class="text-dim detail:block text-13 mt-8 hidden list-disc pl-18 [overflow-wrap:anywhere] *:my-2 marker:text-(--hue)"
      >
        <li v-for="(item, i) in node.notes" :key="i">{{ item }}</li>
      </ul>

      <p
        v-if="summary && (kids.length ? !isOpen : true)"
        class="text-dim mt-8 mb-0 text-[12.5px] tabular-nums"
      >
        {{ summary }}
      </p>

      <div
        v-if="st"
        class="*:rounded-pill *:text-12 mt-8 flex flex-wrap gap-6 *:inline-flex *:items-center *:gap-4 *:border *:border-transparent *:px-8 *:py-1 *:font-mono"
      >
        <span
          :class="confOk ? 'bg-pass-bg text-pass' : 'bg-fail-bg text-fail'"
          title="Conformance (latest run)"
        >
          {{ st.pass }}/{{ st.total }}
        </span>
        <span
          v-if="parityText"
          class="detail:inline-flex! hidden!"
          :class="st.counterDiffs === 0 ? 'bg-pass-bg text-pass' : 'bg-xfail-bg text-xfail'"
          title="7 algorithmic counters vs the reference target"
        >
          {{ parityText }}
        </span>
        <span
          v-if="st.time != null"
          class="bg-elev-2 text-dim !border-line-soft"
          title="Geometric mean inner time, Full sweep vectors of 12+ digits"
        >
          ⌀ {{ st.time }} ·
          <strong>{{ st.mult }}×</strong>
        </span>
      </div>

      <dl
        v-if="inspecting"
        class="border-line detail:grid [&_dt]:text-faint mt-10 hidden gap-4 border-t border-dashed pt-8 text-[12.5px] *:flex *:flex-wrap *:gap-10 [&_dd]:m-0 [&_dd]:min-w-0 [&_dd]:[overflow-wrap:anywhere] [&_dt]:min-w-84"
      >
        <div v-if="node.detail">
          <dt>Runtime</dt>
          <dd>{{ node.detail }}</dd>
        </div>
        <div v-if="node.sourcePath">
          <dt>Source</dt>
          <dd>
            <code>{{ node.sourcePath }}</code>
          </dd>
        </div>
        <div v-if="node.build">
          <dt>Build</dt>
          <dd>
            <code>{{ node.build }}</code>
          </dd>
        </div>
        <div v-if="st">
          <dt>Conformance</dt>
          <dd>{{ st.pass }}/{{ st.total }} vectors</dd>
        </div>
        <div v-if="st && st.compared">
          <dt>Parity</dt>
          <dd>{{ parityText }} over {{ st.compared }} compared vectors</dd>
        </div>
        <div v-if="st && st.time != null">
          <dt>Speed</dt>
          <dd>{{ st.time }} geomean inner · {{ st.mult }}× fastest</dd>
        </div>
      </dl>
    </div>

    <ul v-if="kids.length && isOpen" class="mt-10 grid min-w-0 gap-10 p-0 pl-28 max-[640px]:pl-18">
      <VariantItem v-for="k in kids" :key="k.id" :variant="k" />
    </ul>
  </li>
</template>
