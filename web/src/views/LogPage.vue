<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { langLabel, useChangelog, type LogCategory, type LogEntry } from "../lib/changelog";
import { fmtDate } from "../metrics";
import { useRoute } from "../lib/route";

const { doc, loading, error, loadChangelog } = useChangelog();
const { route, go, patch } = useRoute();

const p = route.value.params;
const cat = ref<LogCategory | "all">(["algorithm", "language", "tooling"].includes(p.cat) ? (p.cat as LogCategory) : "all");
const lang = ref<string>(p.lang ?? "all");
const query = ref<string>(p.q ?? "");

const entries = computed(() => doc.value?.entries ?? []);

const hasTooling = computed(() => entries.value.some((e) => e.category === "tooling"));
const catPills = computed(() => {
  const base: { id: LogCategory | "all"; label: string }[] = [
    { id: "all", label: "All" },
    { id: "algorithm", label: "Algorithm" },
    { id: "language", label: "Language" },
  ];
  if (hasTooling.value) base.push({ id: "tooling", label: "Tooling" });
  return base;
});
const langPills = computed(() => {
  const set = new Set<string>();
  for (const e of entries.value) if (e.language) set.add(e.language);
  return ["all", ...[...set].sort()];
});

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return entries.value.filter((e) => {
    if (cat.value !== "all" && e.category !== cat.value) return false;
    if (lang.value !== "all" && e.language !== lang.value) return false;
    if (q) {
      const hay = (e.title + " " + e.summary + " " + e.highlights.join(" ") + " " + e.commit + " " + (e.language ?? "")).toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

const kpis = computed(() => {
  const es = entries.value;
  const langs = new Map<string, string>();
  for (const e of es) if (e.language) langs.set(e.language, e.kind);
  return {
    total: es.length,
    spec: Math.max(1, ...es.map((e) => e.spec_version ?? 0)),
    algorithm: es.filter((e) => e.category === "algorithm").length,
    language: es.filter((e) => e.category === "language").length,
    tooling: es.filter((e) => e.category === "tooling").length,
    langs: [...langs.keys()].sort(),
  };
});

// keep the hash in sync so a refresh / shared link lands on the same filter
watch(
  [cat, lang, query],
  () => {
    const params: Record<string, string> = {};
    if (cat.value !== "all") params.cat = cat.value;
    if (lang.value !== "all") params.lang = lang.value;
    if (query.value.trim()) params.q = query.value.trim();
    patch(null, params);
  },
  { deep: true },
);

onMounted(() => {
  if (!doc.value) loadChangelog();
});

const badge = (e: LogEntry) => (e.category === "algorithm" ? "algo" : e.category === "language" ? "lang" : "tool");
const kindClass = (k: string) => (k === "fix" ? "warn" : k === "added" ? "pass" : k === "spec" || k === "tuning" ? "accent" : "");
function openMetrics() {
  go("metrics");
}
</script>

<template>
  <div class="stack flex flex-col gap-5">
    <section class="card rounded-lg bg-panel p-5 shadow-card ring-1 ring-line sm:p-6 dark:ring-white/10">
      <div class="row flex flex-wrap items-center gap-3">
        <div>
          <div class="eyebrow text-[11px] font-semibold uppercase tracking-wider text-faint">Project log</div>
          <h1 class="mt-1 mb-1 text-2xl font-semibold tracking-tight text-fg sm:text-3xl">Algorithm &amp; language changelog</h1>
        </div>
        <div class="flex-1"></div>
        <span class="chip">source: <code>metrics/changelog.json</code></span>
        <span class="chip mono">append with core/log_entry.py</span>
      </div>
      <p class="card-sub mt-1.5 max-w-[820px] text-sm text-dim">
        Every spec/math change to the algorithm (B, M, sieve, GF(2)) and every language added or updated under <code>langs/</code>, newest first. Seeded from git history.
      </p>

      <div v-if="doc" class="kpi-grid mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-lg bg-line ring-1 ring-line sm:grid-cols-3 lg:grid-cols-6 dark:bg-white/10 dark:ring-white/10">
        <div class="kbox bg-panel px-4 py-4"><div class="label">Entries</div><div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-fg">{{ kpis.total }}</div></div>
        <div class="kbox bg-panel px-4 py-4"><div class="label">Spec version</div><div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-fg">v{{ kpis.spec }}</div></div>
        <div class="kbox bg-panel px-4 py-4">
          <div class="label">Languages tracked</div>
          <div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-fg">{{ kpis.langs.length }}</div>
          <div class="kpi-sub mt-1 flex flex-wrap gap-1"><span v-for="l in kpis.langs" :key="l" class="chip">{{ langLabel(l) }}</span></div>
        </div>
        <div class="kbox bg-panel px-4 py-4"><div class="label">Algorithm updates</div><div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-accent">{{ kpis.algorithm }}</div></div>
        <div class="kbox bg-panel px-4 py-4"><div class="label">Language updates</div><div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-pass">{{ kpis.language }}</div></div>
        <div v-if="kpis.tooling" class="kbox"><div class="label">Tooling</div><div class="kbig mt-1 text-3xl font-semibold tracking-tight tabular-nums text-dim">{{ kpis.tooling }}</div></div>
      </div>
    </section>

    <div v-if="loading && !doc" class="card rounded-lg bg-panel p-5 shadow-card ring-1 ring-line sm:p-6 dark:ring-white/10 empty">Loading changelog…</div>
    <div v-else-if="error || !doc" class="rounded-lg bg-panel p-5 shadow-card ring-1 ring-fail/50 sm:p-6">
      <div class="card-title text-base font-semibold text-fail">Could not load metrics/changelog.json</div>
      <div class="card-sub mono mt-1.5 text-sm text-dim">{{ error ?? "no changelog" }}</div>
    </div>

    <template v-else>
      <section class="card rounded-lg bg-panel p-5 shadow-card ring-1 ring-line sm:p-6 dark:ring-white/10 filters flex flex-wrap items-end gap-5">
        <div class="fgroup flex flex-col gap-1.5">
          <span class="label">Category</span>
          <div class="pills flex flex-wrap gap-1.5">
            <button v-for="c in catPills" :key="c.id" :class="{ active: cat === c.id }" @click="cat = c.id">{{ c.label }}</button>
          </div>
        </div>
        <div class="fgroup flex flex-col gap-1.5" v-if="langPills.length > 1">
          <span class="label">Language</span>
          <div class="pills flex flex-wrap gap-1.5">
            <button v-for="l in langPills" :key="l" :class="{ active: lang === l }" @click="lang = l">{{ l === "all" ? "All languages" : langLabel(l) }}</button>
          </div>
        </div>
        <div class="fgroup min-w-[220px] flex-1 flex flex-col gap-1.5">
          <span class="label">Search</span>
          <input type="search" v-model="query" placeholder="title, summary, commit…" style="width: 100%; max-width: 320px" />
        </div>
      </section>

      <section class="card rounded-lg bg-panel p-5 shadow-card ring-1 ring-line sm:p-6 dark:ring-white/10">
        <div class="row mb-1 flex flex-wrap items-center gap-3">
          <div class="label">{{ filtered.length }} of {{ entries.length }} entries</div>
        </div>
        <div v-if="!filtered.length" class="empty">No entries match the current filter.</div>
        <ol v-else class="timeline">
          <li v-for="e in filtered" :key="e.id" class="entry" :class="'c-' + e.category">
            <div class="rail"><span class="node" :class="'c-' + e.category"></span></div>
            <div class="body">
              <div class="head">
                <span class="tag" :class="'c-' + e.category">{{ badge(e) }}</span>
                <span class="chip" :class="kindClass(e.kind)">{{ e.kind }}</span>
                <span v-if="e.language" class="chip">{{ langLabel(e.language) }}</span>
                <span v-if="e.spec_version" class="chip accent">spec v{{ e.spec_version }}</span>
                <h3 class="title text-[15px] font-semibold text-fg">{{ e.title }}</h3>
                <div class="flex-1"></div>
                <time class="when">{{ fmtDate(e.timestamp) }}</time>
                <code class="sha mono">{{ e.commit }}</code>
              </div>
              <p class="summary">{{ e.summary }}</p>
              <ul v-if="e.highlights.length" class="hl">
                <li v-for="(h, i) in e.highlights" :key="i">{{ h }}</li>
              </ul>
              <button v-if="e.metrics_commit" class="link mt-2.5 px-2.5 py-1 text-xs" @click="openMetrics" :title="'Recorded run at ' + e.metrics_commit">→ view in Metrics ({{ e.metrics_commit }})</button>
            </div>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
.eyebrow { font-size: 11px; text-transform: uppercase; letter-spacing: .08em; color: var(--text-faint); font-weight: 700; }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 14px; margin-top: 16px; }
.kbox { border: 1px solid var(--border-soft); border-radius: 12px; padding: 12px 14px; background: var(--bg-elev); }
.kbig { font-size: 26px; font-weight: 750; letter-spacing: -.02em; margin: 4px 0 2px; font-variant-numeric: tabular-nums; }
.kpi-sub { display: flex; gap: 4px; flex-wrap: wrap; margin-top: 4px; }
.filters { display: flex; gap: 20px; flex-wrap: wrap; align-items: flex-end; }
.fgroup { display: flex; flex-direction: column; gap: 6px; }
.fgroup.grow { flex: 1 1 220px; }
.pills { display: flex; gap: 6px; flex-wrap: wrap; }
.pills button { padding: 5px 13px; }
.timeline { list-style: none; margin: 10px 0 0; padding: 0; }
.entry { display: grid; grid-template-columns: 24px 1fr; gap: 10px; }
.rail { display: flex; justify-content: center; position: relative; }
.rail::before { content: ""; position: absolute; top: 0; bottom: -4px; width: 2px; background: var(--border); }
.entry:last-child .rail::before { bottom: auto; height: 20px; }
.node { position: relative; z-index: 1; width: 12px; height: 12px; border-radius: 50%; margin-top: 6px; background: var(--text-faint); box-shadow: 0 0 0 4px var(--bg); }
.node.c-algorithm { background: var(--accent); }
.node.c-language { background: var(--pass); }
.node.c-tooling { background: var(--xfail); }
.body { padding: 0 0 20px; min-width: 0; }
.head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tag { font-size: 10.5px; font-weight: 750; letter-spacing: .04em; text-transform: uppercase; padding: 2px 8px; border-radius: 6px; font-family: var(--font-mono); }
.tag.c-algorithm { background: var(--accent-soft); color: var(--accent); }
.tag.c-language { background: var(--pass-bg); color: var(--pass); }
.tag.c-tooling { background: var(--xfail-bg); color: var(--xfail); }
.title { font-size: 15px; font-weight: 650; }
.when { color: var(--text-faint); font-size: 12px; }
.sha { color: var(--text-dim); font-size: 12px; background: var(--bg-elev-2); padding: 1px 7px; border-radius: 6px; }
.summary { color: var(--text-dim); font-size: 13px; margin: 8px 0 0; max-width: 820px; }
.hl { margin: 8px 0 0; padding-left: 18px; color: var(--text-dim); font-size: 12.5px; display: flex; flex-direction: column; gap: 3px; }
.link { margin-top: 10px; font-size: 12px; padding: 4px 10px; }
</style>
