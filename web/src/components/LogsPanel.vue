<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { langLabel, useChangelog, type LogCategory } from '@/lib/changelog';
import { queryParams, replaceQuery } from '@/lib/query';
import { fmtDate } from '@/metrics';
import { SITE } from '@/site';
import { useDetailedMode } from '@/useDetailedMode';

/**
 * `embedded`: rendered inside the Variants page (Logs pill) instead of as the standalone /log page.
 * Then it leaves the document title alone, does not write its filters into the URL, and renders no
 * heading of its own (the Variants page already has its <h1>).
 */
const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });

const { doc, error, loadChangelog } = useChangelog();
const route = useRoute();
const { detailed } = useDetailedMode();
const router = useRouter();

if (!props.embedded) {
  useHead({
    title: `Log · ${SITE.name}`,
    meta: [
      {
        name: 'description',
        content: 'Algorithm and language changelog for the Quadratic Sieve implementations.',
      },
    ],
  });
}

const p = queryParams(route.query);
const cat = ref<LogCategory | 'all'>(
  ['algorithm', 'language', 'tooling'].includes(p.cat) ? (p.cat as LogCategory) : 'all',
);
const lang = ref<string>(p.lang ?? 'all');
const query = ref<string>(p.q ?? '');

const entries = computed(() => doc.value?.entries ?? []);

const hasTooling = computed(() => entries.value.some((e) => e.category === 'tooling'));
const catPills = computed(() => {
  const base: { id: LogCategory | 'all'; label: string }[] = [
    { id: 'all', label: 'All' },
    { id: 'algorithm', label: 'Algorithm' },
    { id: 'language', label: 'Language' },
  ];
  if (hasTooling.value) base.push({ id: 'tooling', label: 'Tooling' });
  return base;
});
const langPills = computed(() => {
  const set = new Set<string>();
  for (const e of entries.value) if (e.language) set.add(e.language);
  return ['all', ...[...set].sort()];
});

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return entries.value.filter((e) => {
    if (cat.value !== 'all' && e.category !== cat.value) return false;
    if (lang.value !== 'all' && e.language !== lang.value) return false;
    if (q) {
      const hay = (
        e.title +
        ' ' +
        e.summary +
        ' ' +
        e.highlights.join(' ') +
        ' ' +
        e.commit +
        ' ' +
        (e.language ?? '')
      ).toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

// Keep the query in sync so a refresh / shared link lands on the same filter
// (standalone /log only; embedded in Variants it must not rewrite the Variants URL).
if (!props.embedded)
  watch(
    [cat, lang, query],
    () => {
      const params: Record<string, string> = {};
      if (cat.value !== 'all') params.cat = cat.value;
      if (lang.value !== 'all') params.lang = lang.value;
      if (query.value.trim()) params.q = query.value.trim();
      replaceQuery(router, params);
    },
    { deep: true },
  );

onMounted(() => {
  if (!doc.value) loadChangelog();
});

const kindClass = (k: string) =>
  k === 'fix' ? 'warn' : k === 'added' ? 'pass' : k === 'spec' || k === 'tuning' ? 'accent' : '';
function openMetrics() {
  router.push({ path: '/', query: { detailed: '1' }, hash: '#run-history' });
}
</script>

<template>
  <div class="stack">
    <h1 v-if="!embedded" class="log-h1">Log</h1>

    <div v-if="!doc && !error" class="card empty">Loading changelog…</div>
    <div v-else-if="error || !doc" class="card" style="border-color: var(--fail)">
      <div class="card-title" style="color: var(--fail)">Could not load metrics/changelog.json</div>
      <div class="card-sub mono" style="margin: 6px 0 0">{{ error ?? 'no changelog' }}</div>
    </div>

    <template v-else>
      <section class="card filters">
        <div class="fgroup">
          <span class="label">Category</span>
          <div class="pills">
            <button
              v-for="c in catPills"
              :key="c.id"
              :class="{ active: cat === c.id }"
              @click="cat = c.id"
            >
              {{ c.label }}
            </button>
          </div>
        </div>
        <div class="fgroup" v-if="langPills.length > 1">
          <span class="label">Language</span>
          <div class="pills">
            <button
              v-for="l in langPills"
              :key="l"
              :class="{ active: lang === l }"
              @click="lang = l"
            >
              {{ l === 'all' ? 'All languages' : langLabel(l) }}
            </button>
          </div>
        </div>
        <div class="fgroup grow">
          <span class="label">Search</span>
          <input
            type="search"
            v-model="query"
            placeholder="title, summary, commit…"
            style="width: 100%; max-width: 320px"
          />
        </div>
      </section>

      <section class="card">
        <div class="row" style="margin-bottom: 4px">
          <div class="label">{{ filtered.length }} of {{ entries.length }} entries</div>
        </div>
        <div v-if="!filtered.length" class="empty">No entries match the current filter.</div>
        <ol v-else class="timeline">
          <li v-for="e in filtered" :key="e.id" class="entry" :class="'c-' + e.category">
            <div class="rail"><span class="node" :class="'c-' + e.category"></span></div>
            <div class="body">
              <div class="head">
                <span class="chip" :class="kindClass(e.kind)">{{ e.kind }}</span>
                <span v-if="e.language" class="chip">{{ langLabel(e.language) }}</span>
                <span v-if="e.spec_version" class="chip accent">spec v{{ e.spec_version }}</span>
                <h3 class="title">{{ e.title }}</h3>
                <div class="spacer"></div>
                <time class="when">{{ fmtDate(e.timestamp) }}</time>
                <code v-if="detailed" class="sha mono">{{ e.commit }}</code>
              </div>
              <p class="summary">{{ e.summary }}</p>
              <ul v-if="detailed && e.highlights.length" class="hl">
                <li v-for="(h, i) in e.highlights" :key="i">{{ h }}</li>
              </ul>
              <button
                v-if="detailed && e.metrics_commit"
                class="link"
                @click="openMetrics"
                :title="'Recorded run at ' + e.metrics_commit"
              >
                → view in Metrics ({{ e.metrics_commit }})
              </button>
            </div>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
.log-h1 {
  font-size: 26px;
}
.filters {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
  align-items: flex-end;
}
.fgroup {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.fgroup.grow {
  flex: 1 1 220px;
}
.pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.pills button {
  padding: 5px 13px;
}
.timeline {
  list-style: none;
  margin: 10px 0 0;
  padding: 0;
}
.entry {
  display: grid;
  grid-template-columns: 24px 1fr;
  gap: 10px;
}
.rail {
  display: flex;
  justify-content: center;
  position: relative;
}
.rail::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: -4px;
  width: 2px;
  background: var(--border);
}
.entry:last-child .rail::before {
  bottom: auto;
  height: 20px;
}
.node {
  position: relative;
  z-index: 1;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  margin-top: 6px;
  background: var(--text-faint);
  box-shadow: 0 0 0 4px var(--bg);
}
.node.c-algorithm {
  background: var(--accent);
}
.node.c-language {
  background: var(--pass);
}
.node.c-tooling {
  background: var(--xfail);
}
.body {
  padding: 0 0 20px;
  min-width: 0;
}
.head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.title {
  font-size: 15px;
  font-weight: 650;
}
.when {
  color: var(--text-faint);
  font-size: 12px;
}
.sha {
  color: var(--text-dim);
  font-size: 12px;
  background: var(--bg-elev-2);
  padding: 1px 7px;
  border-radius: 6px;
}
.summary {
  color: var(--text-dim);
  font-size: 13px;
  margin: 8px 0 0;
  max-width: 820px;
}
.hl {
  margin: 8px 0 0;
  padding-left: 18px;
  color: var(--text-dim);
  font-size: 12.5px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.link {
  margin-top: 10px;
  font-size: 12px;
  padding: 4px 10px;
}
</style>
