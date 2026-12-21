<script setup lang="ts">
import { computed } from 'vue';
import { fmtTime } from '@/units';
import { useDetailedMode } from '@/useDetailedMode';
import type { VariantNode } from '@/variants';
import type { Rollup, TargetStats } from '@/variantStats';

export interface TreeCtx {
  children: Map<string, VariantNode[]>;
  rollups: Map<string, Rollup>;
  summary: (id: string) => string;
  familyColor: (family: string) => string;
  familyLabel: (family: string) => string;
  open: Set<string>;
  inspected: string | null;
  stats: Record<string, TargetStats>;
  color: (n: VariantNode) => string;
  toggle: (id: string) => void;
  inspect: (id: string) => void;
}

const props = defineProps<{ node: VariantNode; ctx: TreeCtx }>();

const { detailed } = useDetailedMode();

const badges = computed(() =>
  detailed.value ? props.node.badges : props.node.badges.filter((b) => b !== 'Shared source'),
);
const kids = computed(() => props.ctx.children.get(props.node.id) ?? []);
const isOpen = computed(() => props.ctx.open.has(props.node.id));
const st = computed(() =>
  props.node.target ? (props.ctx.stats[props.node.target] ?? null) : null,
);
const inspecting = computed(() => detailed.value && props.ctx.inspected === props.node.id);
const count = computed(() => props.ctx.rollups.get(props.node.id)?.count ?? 0);
const summary = computed(() => props.ctx.summary(props.node.id));

/**
 * Detailed-mode notes as bullet points: split the prose on semicolons and sentence ends, ignoring
 * separators inside parentheses.
 */
const diffItems = computed(() => {
  const text = props.node.differs.trim();
  const parts: string[] = [];
  let depth = 0;
  let cur = '';
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!;
    if (ch === '(') depth++;
    else if (ch === ')') depth = Math.max(0, depth - 1);
    const sentenceEnd = ch === '.' && (i + 1 === text.length || text[i + 1] === ' ');
    if (depth === 0 && (ch === ';' || sentenceEnd)) {
      if (cur.trim()) parts.push(cur.trim());
      cur = '';
      continue;
    }
    cur += ch;
  }
  if (cur.trim()) parts.push(cur.trim().replace(/\.$/, ''));
  return parts.length ? parts : [text];
});
const hasDetails = computed(() => props.node.kind === 'target' || props.node.kind === 'impl');
const showInspect = computed(() => detailed.value && hasDetails.value);
const kicker = computed(() =>
  props.node.kind === 'group'
    ? 'Shared implementation'
    : props.node.kind === 'impl'
      ? 'Implementation'
      : props.node.source === 'separate'
        ? 'Separate implementation'
        : null,
);

const parityText = computed(() => {
  const s = st.value;
  if (!s || s.counterDiffs == null) return null;
  return s.counterDiffs === 0
    ? '0 counter diffs'
    : `${s.counterDiffs} counter ${s.counterDiffs === 1 ? 'diff' : 'diffs'}`;
});
const confOk = computed(() => !!st.value && st.value.total > 0 && st.value.pass === st.value.total);
</script>

<template>
  <li class="vn" :class="[node.kind, { open: isOpen }]" :style="{ '--hue': ctx.color(node) }">
    <div class="vcard" :class="{ inspecting, separate: node.source === 'separate' }">
      <div class="vhead">
        <button
          v-if="kids.length"
          class="vtoggle"
          :aria-expanded="isOpen"
          :aria-label="(isOpen ? 'Collapse ' : 'Expand ') + node.label"
          @click="ctx.toggle(node.id)"
        >
          <span aria-hidden="true">{{ isOpen ? '▾' : '▸' }}</span>
        </button>
        <span v-else class="vtoggle-spacer" aria-hidden="true"></span>
        <template v-if="node.kind === 'group'">
          <span
            v-for="f in node.families"
            :key="f"
            class="vdot"
            :style="{ '--hue': ctx.familyColor(f) }"
            aria-hidden="true"
          ></span>
        </template>
        <span v-else class="vdot" aria-hidden="true"></span>
        <span class="vlabel" :class="{ mono: node.kind === 'target' }">{{ node.label }}</span>
        <code v-if="node.target" class="vkey">{{ node.target }}</code>
        <span v-if="node.headline" class="chip accent" title="Family headline target">
          headline
        </span>
        <span v-if="kicker" class="vkicker">{{ kicker }}</span>
        <span v-if="node.kind !== 'target' && count" class="vcount"> {{ count }} targets </span>
        <button
          v-if="showInspect"
          class="vinspect"
          :class="{ active: inspecting }"
          :aria-expanded="inspecting"
          :aria-label="'Details for ' + node.label"
          @click="ctx.inspect(node.id)"
        >
          Details
        </button>
      </div>

      <div v-if="node.kind === 'group'" class="vpills" aria-label="Languages on this branch">
        <span
          v-for="f in node.families"
          :key="f"
          class="vpill"
          :style="{ '--hue': ctx.familyColor(f) }"
        >
          <span class="vdot" aria-hidden="true"></span>{{ ctx.familyLabel(f) }}
        </span>
      </div>
      <ul v-if="node.kind === 'group' && node.shared" class="vshared">
        <li v-for="t in node.shared" :key="t" class="chip">{{ t }}</li>
      </ul>

      <div v-if="node.kind !== 'group' && badges.length" class="vbadges">
        <span
          v-for="b in badges"
          :key="b"
          class="chip"
          :class="{ accent: b === 'Separate implementation' || b === 'Vectorized sieve' }"
          >{{ b }}</span
        >
      </div>

      <div v-if="detailed" class="vdiff">
        <strong class="vdiff-label">{{
          node.kind === 'spec'
            ? 'Baseline'
            : node.kind === 'group'
              ? 'Shared'
              : 'Differs from parent'
        }}</strong>
        <ul class="vdiff-list">
          <li v-for="(item, i) in diffItems" :key="i">{{ item }}</li>
        </ul>
      </div>

      <p v-if="kids.length && !isOpen && summary" class="vsummary">{{ summary }}</p>

      <div v-if="st" class="vstats">
        <span class="chip" :class="confOk ? 'pass' : 'fail'" title="Conformance (latest run)">
          {{ st.pass }}/{{ st.total }}
        </span>
        <span
          v-if="detailed && parityText"
          class="chip"
          :class="st.counterDiffs === 0 ? 'pass' : 'warn'"
          title="7 algorithmic counters vs the reference target"
        >
          {{ parityText }}
        </span>
        <span
          v-if="st.geoMs != null"
          class="chip"
          title="Geometric mean inner time, Full sweep vectors of 12+ digits"
        >
          ⌀ {{ fmtTime(st.geoMs) }} ·
          <strong>{{ st.multiplier!.toFixed(2) }}×</strong>
        </span>
      </div>

      <dl v-if="inspecting" class="vdetail">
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
        <div v-if="st && st.geoMs != null">
          <dt>Speed</dt>
          <dd>{{ fmtTime(st.geoMs) }} geomean inner · {{ st.multiplier!.toFixed(2) }}× fastest</dd>
        </div>
      </dl>
    </div>

    <ul v-if="kids.length && isOpen" class="vtree">
      <VariantNode v-for="k in kids" :key="k.id" :node="k" :ctx="ctx" />
    </ul>
  </li>
</template>

<style scoped>
.vn {
  list-style: none;
  position: relative;
  min-width: 0;
}
.vcard {
  background: var(--panel);
  border: 1px solid var(--border-soft);
  border-left: 3px solid var(--hue);
  border-radius: 10px;
  padding: 10px 12px;
  box-shadow: var(--shadow);
  min-width: 0;
}
.vcard.separate {
  border-style: dashed;
  border-left-style: solid;
  border-color: var(--accent);
  border-left-color: var(--hue);
}
.vcard.inspecting {
  border-color: var(--hue);
}
.spec > .vcard {
  border-left-width: 3px;
  background: var(--bg-elev);
}
.vhead {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.vtoggle,
.vtoggle-spacer {
  width: 24px;
  height: 24px;
  flex: none;
}
.vtoggle {
  padding: 0;
  line-height: 1;
}
.vtoggle:focus-visible,
.vinspect:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.vdot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: var(--hue);
  flex: none;
}
.vlabel {
  font-weight: 650;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.group > .vcard .vlabel,
.impl > .vcard .vlabel,
.spec > .vcard .vlabel {
  font-size: 15px;
}
.vkey {
  color: var(--text-faint);
  font-size: 12px;
  overflow-wrap: anywhere;
}
.vcount {
  color: var(--text-dim);
  font-size: 12px;
}
.vkicker {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-faint);
}
.vpills,
.vshared {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}
.vpill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 1px 9px;
  border: 1px solid var(--border);
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
}
.vshared .chip {
  font-family: var(--font-sans);
  font-size: 11.5px;
}
.vsummary {
  margin: 8px 0 0;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-dim);
}
.group > .vcard {
  background: var(--bg-elev);
}
.vinspect {
  margin-left: auto;
  padding: 2px 10px;
  font-size: 12px;
}
.vbadges,
.vstats {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.vbadges .chip {
  font-family: var(--font-sans);
  font-size: 11.5px;
}
.vdiff {
  margin: 8px 0 0;
  color: var(--text-dim);
  font-size: 13px;
  overflow-wrap: anywhere;
}
.vdiff-label {
  display: block;
  color: var(--text);
  font-weight: 600;
}
.vdiff-list {
  margin: 4px 0 0;
  padding-left: 18px;
  list-style: disc;
}
.vdiff-list li {
  margin: 2px 0;
}
.vdiff-list li::marker {
  color: var(--hue);
}
.vdetail {
  margin: 10px 0 0;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
  display: grid;
  gap: 4px;
  font-size: 12.5px;
}
.vdetail > div {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.vdetail dt {
  color: var(--text-faint);
  min-width: 84px;
}
.vdetail dd {
  margin: 0;
  overflow-wrap: anywhere;
  min-width: 0;
}

/* connectors: a vertical rail down the children list and an elbow into every child */
.vtree {
  margin: 0;
  padding: 0 0 0 28px;
  display: grid;
  gap: 10px;
  margin-top: 10px;
}
.vtree > .vn::before {
  content: '';
  position: absolute;
  left: -16px;
  top: -10px;
  bottom: 0;
  border-left: 2px solid var(--border);
}
.vtree > .vn:last-child::before {
  bottom: auto;
  height: 28px;
}
.vtree > .vn::after {
  content: '';
  position: absolute;
  left: -16px;
  top: 18px;
  width: 16px;
  border-top: 2px solid var(--border);
}
@media (max-width: 640px) {
  .vtree {
    padding-left: 18px;
  }
  .vtree > .vn::before,
  .vtree > .vn::after {
    left: -10px;
  }
  .vtree > .vn::after {
    width: 10px;
  }
}
</style>
