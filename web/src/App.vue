<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch, watchEffect } from "vue";
import { ArrowPathIcon, Bars3Icon, CalendarIcon, ChevronDownIcon, ChevronUpIcon, CircleStackIcon, CodeBracketIcon, MoonIcon, SunIcon, XMarkIcon } from "@heroicons/vue/24/outline";
import { CheckCircleIcon, ExclamationTriangleIcon, XCircleIcon } from "@heroicons/vue/20/solid";
import { CARD, CARD_PAD, PILL_BAD, PILL_OK, PILL_WARN, TAB_OFF, TAB_ON } from "./ui";
import RunSelector from "./components/RunSelector.vue";
import LeaderboardChart from "./components/LeaderboardChart.vue";
import StageBreakdownCard from "./components/StageBreakdownCard.vue";
import ConformanceMatrix from "./components/ConformanceMatrix.vue";
import VectorTable from "./components/VectorTable.vue";
import ScalingChart from "./components/charts/ScalingChart.vue";
import SpeedupRatioChart from "./components/charts/SpeedupRatioChart.vue";
import HistoryChart from "./components/charts/HistoryChart.vue";
import AlgorithmPage from "./views/AlgorithmPage.vue";
import LogPage from "./views/LogPage.vue";
import { PAGES, useRoute } from "./lib/route";
import type { Metric, Source } from "./sweepData";
import { fmtDate, langNames, shortCommit } from "./metrics";
import { countedFromRun, countedFromSweep, parity } from "./sweepData";
import { useMetrics } from "./useData";
import { useTheme } from "./useTheme";
import type { RuntimeView } from "./runtimes";
import { allFamilies, familyLabel, familyMembers, familyRepresentative, langLabel, registerMeta, runtimeView, setRuntimeView, underlyingLangs, visibleLangs } from "./runtimes";
import { geomean, samplesFor } from "./sweepData";

const { runs, loading, error, loadMetrics, sweep, sweepError, loadSweep, quickSweep, loadQuickSweep } = useMetrics();
const { theme, toggle } = useTheme();
const { route, go } = useRoute();
const mobileOpen = ref(false);

// Shared by the three sweep charts: Full sweep / Quick bench (both warm batch sweeps) vs cold Conformance run,
// in-process vs wall time. Defaults to Full sweep, falling back to Quick bench, then Conformance, when missing.
type SourcePick = "full" | "quick" | "cold";
const picked = ref<SourcePick | null>(null);
const source = computed<SourcePick>(() => {
  const p = picked.value;
  if ((p === "full" && sweep.value) || (p === "quick" && quickSweep.value) || p === "cold") return p;
  return sweep.value ? "full" : quickSweep.value ? "quick" : "cold";
});
/** The warm sweep behind every sweep widget: Quick bench file for "quick", metrics/sweep.json otherwise. */
const activeSweep = computed(() => (source.value === "quick" ? quickSweep.value : sweep.value));
/** Charts only distinguish warm sweep vs cold conformance. */
const chartSource = computed<Source>(() => (source.value === "cold" ? "cold" : "warm"));
const metric = ref<Metric>("inner");

const selectedId = ref<string | null>(null);

const current = computed(() => runs.value.find((r) => r.id === selectedId.value) ?? null);
// Every runtime target: registration order in the run, extended by sweep-only targets.
const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep.value, quickSweep.value]) for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
// family / label / runtime / headline from the recorded data (inferred for legacy "python" / "csharp" runs).
watchEffect(() => registerMeta(runs.value, sweep.value ?? quickSweep.value));

// Runtime view switch: Best / Avg / All / one pill per language family (every registered family, single-runtime ones included).
const families = computed(() => allFamilies(allLangs.value));
const view = computed<RuntimeView>(() => {
  const v = runtimeView.value;
  return v.startsWith("family:") && !families.value.includes(v.slice(7)) ? "best" : v;
});

/**
 * Best: the fastest runtime of each family on the active source (selected Inner/Wall metric), scored by the geometric
 * mean time per vector over the >= 12-digit vectors every candidate solved. Families without timings fall back to headline.
 */
const bestByFamily = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {};
  const data = samplesFor(chartSource.value, allLangs.value, current.value, activeSweep.value);
  const score = (names: string[]) => {
    const sets = names.map((n) => new Set((data[n] ?? []).filter((s) => s.digits >= 12).map((s) => s.id)));
    const common = sets.length ? sets.reduce((a, b) => new Set([...a].filter((x) => b.has(x)))) : new Set<string>();
    return names.map((n) => {
      const own = (data[n] ?? []).filter((s) => s.digits >= 12);
      const used = common.size ? own.filter((s) => common.has(s.id)) : (own.length ? own : data[n] ?? []);
      return { n, g: used.length ? geomean(used.map((s) => (metric.value === "inner" ? s.inner : s.wall))) : NaN };
    });
  };
  for (const f of families.value) {
    const members = familyMembers(allLangs.value, f);
    const scored = score(members).filter((s) => Number.isFinite(s.g)).sort((a, b) => a.g - b.g);
    const pick = scored[0]?.n ?? familyRepresentative(allLangs.value, f);
    if (pick) out[f] = pick;
  }
  return out;
});
const bestOf = (f: string) => bestByFamily.value[f] ?? null;
/** Series for the charts (Avg: one synthetic avg:<family> key per family). */
const langs = computed(() => visibleLangs(allLangs.value, view.value, bestOf));
/** Real runtime targets behind the view (Avg: every target) for Band 3 tables, conformance and health pills. */
const detailLangs = computed(() => underlyingLangs(allLangs.value, view.value, bestOf));
const viewTitle = computed(() => {
  if (view.value === "all") return "Every registered runtime target";
  if (view.value === "best") return "The fastest runtime of each language family on the active source";
  if (view.value === "avg") return "One series per language family, averaged across that family's runtimes";
  return familyLabel(view.value.slice(7)) + " runtime(s) only";
});
function familyPillTitle(f: string): string {
  const m = familyMembers(allLangs.value, f);
  return m.length > 1 ? familyLabel(f) + " only: its " + m.length + " runtimes side by side (" + m.map(langLabel).join(", ") + ")" : familyLabel(f) + " only: " + m.map(langLabel).join(", ");
}

function pickLatest() {
  selectedId.value = runs.value.length ? runs.value[runs.value.length - 1].id : null;
}

async function refresh() {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
  if (!current.value) pickLatest();
}

// --- Band 1: health & context strip -------------------------------------------------------------
const stripLangs = computed(() => detailLangs.value.filter((n) => current.value?.languages[n] || activeSweep.value?.languages[n]));
const targetsTotal = computed(() => allLangs.value.length);

/** Solved / attempted vectors of the active source, worst visible runtime first so a shortfall is visible. */
const contextPill = computed(() => {
  const ls = stripLangs.value;
  if (source.value === "cold") {
    const run = current.value;
    const tot = Math.max(0, ...ls.map((n) => run?.languages[n]?.total ?? 0));
    return { text: "Conformance run · cold, fresh process per vector · " + tot + " vectors", title: "Conformance run " + (run?.id ?? "") };
  }
  const sw = activeSweep.value;
  const quick = source.value === "quick";
  const name = quick ? "Quick bench" : "Full sweep";
  if (!sw) return { text: name + " · not recorded", title: "" };
  const per = ls.filter((n) => sw.languages[n]).map((n) => {
    const vs = sw.languages[n].vectors.filter((v) => v.status !== "skipped");
    return { ok: vs.filter((v) => v.status === "ok").length, total: vs.length, top: sw.languages[n].max_digits_solved };
  });
  if (!per.length) return { text: name, title: "" };
  const worst = [...per].sort((a, b) => a.ok / Math.max(a.total, 1) - b.ok / Math.max(b.total, 1))[0];
  const tops = per.map((p) => p.top).filter((d): d is number => d != null);
  const top = tops.length ? Math.max(...tops) : sw.max_digits;
  const allSame = per.every((p) => p.ok === worst.ok && p.total === worst.total);
  const solved = worst.ok + "/" + worst.total + (allSame ? "" : " (lowest)");
  if (quick) {
    const anchors = sw.anchor_digits?.length ? sw.anchor_digits : [...new Set(Object.values(sw.languages).flatMap((l) => l.vectors.map((v) => v.digits)))].sort((a, b) => a - b);
    const seeds = sw.seeds?.length ?? (sw.seed != null ? 1 : null);
    const span = anchors.length ? " (" + anchors[0] + "–" + anchors[anchors.length - 1] + "d" + (seeds ? " ×" + seeds + " seeds" : "") + ")" : "";
    const stamp = (sw.recorded_at ? " · " + fmtDate(sw.recorded_at) : "") + " · " + shortCommit(sw.git_commit ?? null);
    return {
      text: "Quick bench · " + solved + " solved · " + anchors.length + " anchor" + (anchors.length === 1 ? "" : "s") + span + stamp,
      title: "metrics/sweep-quick.json · anchors " + anchors.join(", ") + "d · " + (sw.timeout_s ?? "?") + " s cutoff" + (sw.seeds?.length ? " · seeds " + sw.seeds.join(", ") : ""),
    };
  }
  return {
    text: name + " · " + solved + (top != null ? " up to " + top + "d" : ""),
    title: (sw.seeds?.length ? sw.seeds.length + " seeds · " : "") + (sw.timeout_s ?? "?") + " s cutoff · " + (sw.recorded_at ? fmtDate(sw.recorded_at) : "") + " · " + shortCommit(sw.git_commit ?? null),
  };
});

const conformance = computed(() => {
  const run = current.value;
  const ls = detailLangs.value.filter((n) => run?.languages[n]);
  let pass = 0, total = 0, bad = 0;
  for (const n of ls) {
    const l = run!.languages[n];
    pass += l.pass + l.xpass; total += l.total; bad += l.fail + l.timeout + l.xfail;
  }
  const perTarget = ls.length ? Math.max(...ls.map((n) => run!.languages[n].total)) : 0;
  const perPass = ls.length ? Math.min(...ls.map((n) => { const l = run!.languages[n]; return l.pass + l.xpass; })) : 0;
  const ok = total > 0 && pass === total && bad === 0;
  return { ok, targets: ls.length, text: (ok ? perPass + "/" + perTarget : pass + "/" + total) + " Conformance", title: ok ? "every visible target passes all " + perTarget + " conformance vectors · spec v" + (run?.spec_version ?? "?") : (total - pass) + " failing vector results across " + ls.length + " targets — open the Conformance tab" };
});

const parityPill = computed(() => {
  const ls = stripLangs.value;
  const a = parity(countedFromSweep(activeSweep.value, ls), ls);
  const b = parity(countedFromRun(current.value, ls), ls);
  const diffs = a.diffs.length + b.diffs.length;
  return { diffs, compared: a.compared + b.compared, text: diffs + " Parity " + (diffs === 1 ? "Diff" : "Diffs"), title: "B, |FB|, M, deps compared on " + (a.compared + b.compared) + " vectors (" + a.compared + " sweep + " + b.compared + " conformance), visible targets vs the first" };
});

// --- Band 2: scaling toggle -----------------------------------------------------------------------
const scalingMode = ref<"scaling" | "speedup" | "timings">("scaling");

// --- Band 3: tabbed deep dive ---------------------------------------------------------------------
type DeepTab = "vectors" | "conformance" | "history";
const deepTab = ref<DeepTab>("vectors");
const deepOpen = ref(false);
const deepInit = ref(false);
const healthy = computed(() => conformance.value.ok && parityPill.value.diffs === 0);
watch([current, () => sweep.value], () => {
  if (deepInit.value || !current.value) return;
  deepInit.value = true;
  // Collapsed while everything is green; open on Conformance when a target fails.
  if (!conformance.value.ok) { deepTab.value = "conformance"; deepOpen.value = true; }
  else if (parityPill.value.diffs > 0) { deepTab.value = "vectors"; deepOpen.value = true; }
}, { immediate: true });

function openDeep(tab: DeepTab) {
  deepTab.value = tab;
  deepOpen.value = true;
  nextTick(() => document.getElementById("deep-dive")?.scrollIntoView({ behavior: "smooth", block: "start" }));
}
function pickTab(tab: DeepTab) {
  if (deepOpen.value && deepTab.value === tab) { deepOpen.value = false; return; }
  deepTab.value = tab;
  deepOpen.value = true;
}

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
  pickLatest();
});
</script>

<template>
  <div class="min-h-screen bg-canvas text-fg">
    <!-- Application shell: Tailwind Plus stacked layout, dark nav header -->
    <header class="sticky top-0 z-40 bg-gray-900 shadow-sm dark:border-b dark:border-white/10">
      <div class="mx-auto flex h-16 max-w-[1440px] items-center gap-x-3 px-4 sm:px-6 lg:px-8">
        <div class="flex shrink-0 items-center gap-x-2.5">
          <span class="flex size-8 items-center justify-center rounded-md bg-indigo-500 text-sm font-bold text-white">Q</span>
          <span class="text-base font-semibold tracking-tight text-white">QSP</span>
          <span class="hidden text-sm text-gray-400 lg:inline">Metrics Dashboard</span>
        </div>
        <nav class="ml-2 hidden items-center gap-x-1 sm:flex" aria-label="Top-level pages">
          <button
            v-for="p in PAGES"
            :key="p.id"
            :aria-current="route.page === p.id ? 'page' : undefined"
            class="rounded-md px-3 py-2 text-sm font-medium !shadow-none"
            :class="route.page === p.id ? '!bg-gray-950/60 !text-white' : '!bg-transparent !text-gray-300 hover:!bg-white/5 hover:!text-white'"
            @click="go(p.id)"
          >{{ p.label }}</button>
        </nav>
        <div class="flex-1"></div>
        <button v-if="route.page === 'metrics'" class="hidden items-center gap-x-1.5 sm:inline-flex !bg-white/10 !text-white !shadow-none hover:!bg-white/15" title="Reload metrics/runs.json, metrics/sweep.json and metrics/sweep-quick.json" @click="refresh">
          <ArrowPathIcon class="size-4" aria-hidden="true" /> Refresh
        </button>
        <button class="hidden items-center gap-x-1.5 sm:inline-flex !bg-white/10 !text-white !shadow-none hover:!bg-white/15" :title="'Switch to ' + (theme === 'dark' ? 'light' : 'dark') + ' theme'" @click="toggle">
          <SunIcon v-if="theme === 'dark'" class="size-4" aria-hidden="true" />
          <MoonIcon v-else class="size-4" aria-hidden="true" />
          {{ theme === "dark" ? "Light" : "Dark" }}
        </button>
        <!-- Mobile menu button -->
        <button class="-mr-2 inline-flex items-center justify-center rounded-md p-2 sm:hidden !bg-transparent !text-gray-400 !shadow-none hover:!bg-white/5 hover:!text-white" :aria-expanded="mobileOpen" aria-label="Open main menu" @click="mobileOpen = !mobileOpen">
          <XMarkIcon v-if="mobileOpen" class="size-6" aria-hidden="true" />
          <Bars3Icon v-else class="size-6" aria-hidden="true" />
        </button>
      </div>
      <!-- Mobile menu -->
      <div v-if="mobileOpen" class="border-t border-white/10 px-2 pt-2 pb-3 sm:hidden">
        <div class="space-y-1">
          <button
            v-for="p in PAGES"
            :key="p.id"
            :aria-current="route.page === p.id ? 'page' : undefined"
            class="block w-full rounded-md px-3 py-2 text-left text-base font-medium !shadow-none"
            :class="route.page === p.id ? '!bg-gray-950/60 !text-white' : '!bg-transparent !text-gray-300 hover:!bg-white/5 hover:!text-white'"
            @click="go(p.id); mobileOpen = false"
          >{{ p.label }}</button>
        </div>
        <div class="mt-3 flex gap-2 border-t border-white/10 px-1 pt-3">
          <button v-if="route.page === 'metrics'" class="inline-flex items-center gap-x-1.5 !bg-white/10 !text-white !shadow-none" title="Reload metrics/runs.json, metrics/sweep.json and metrics/sweep-quick.json" @click="refresh">
            <ArrowPathIcon class="size-4" aria-hidden="true" /> Refresh
          </button>
          <button class="inline-flex items-center gap-x-1.5 !bg-white/10 !text-white !shadow-none" :title="'Switch to ' + (theme === 'dark' ? 'light' : 'dark') + ' theme'" @click="toggle">
            <SunIcon v-if="theme === 'dark'" class="size-4" aria-hidden="true" />
            <MoonIcon v-else class="size-4" aria-hidden="true" />
            {{ theme === "dark" ? "Light" : "Dark" }}
          </button>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-[1440px] px-4 pt-6 pb-16 sm:px-6 lg:px-8">
    <AlgorithmPage v-if="route.page === 'algorithm'" />
    <LogPage v-else-if="route.page === 'log'" />

    <div v-else-if="loading" :class="[CARD_PAD, 'empty']">Loading metrics…</div>

    <template v-else>
      <div v-if="error" class="mb-4 rounded-lg bg-panel p-5 shadow-card ring-1 ring-fail/50">
        <div class="text-base font-semibold text-fail">Could not load metrics/runs.json</div>
        <div class="mono mt-1.5 text-sm text-dim">{{ error }}</div>
        <div class="mt-1.5 text-sm text-dim">
          Record a run first: <code>python3 core/verify.py --tier all --record</code>
        </div>
      </div>

      <div v-if="!runs.length" :class="[CARD_PAD, 'empty']">
        No runs recorded yet. Run <code>python3 core/verify.py --tier all --record --note "…"</code> to populate the dashboard.
      </div>

      <template v-else>
        <div v-if="current" class="flex flex-col gap-5">
          <!-- Page heading -->
          <div class="md:flex md:items-center md:justify-between">
            <div class="min-w-0 flex-1">
              <h1 class="text-2xl font-semibold tracking-tight text-fg sm:text-3xl">Metrics</h1>
              <div class="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-dim">
                <span class="inline-flex items-center gap-x-1.5" :title="current.git_subject ?? ''">
                  <CodeBracketIcon class="size-4 shrink-0 text-faint" aria-hidden="true" />
                  run <span class="mono">{{ shortCommit(current.git_commit) }}</span>
                </span>
                <span class="inline-flex items-center gap-x-1.5">
                  <CalendarIcon class="size-4 shrink-0 text-faint" aria-hidden="true" />
                  {{ fmtDate(current.recorded_at) }}
                </span>
                <span class="inline-flex items-center gap-x-1.5">
                  <CircleStackIcon class="size-4 shrink-0 text-faint" aria-hidden="true" />
                  Spec v{{ current.spec_version ?? "?" }} · {{ current.tier }}
                </span>
              </div>
            </div>
          </div>

          <!-- Band 1: status strip as a Tailwind Plus stats panel (divided KPI grid) -->
          <dl class="grid grid-cols-1 gap-px overflow-hidden rounded-lg bg-line shadow-card ring-1 ring-line sm:grid-cols-2 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,0.6fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,0.8fr)] dark:bg-white/10 dark:ring-white/10">
            <div class="flex flex-col gap-y-1 bg-panel px-4 py-4 sm:px-5">
              <dt class="text-xs font-medium uppercase tracking-wide text-dim">Source</dt>
              <dd class="mono text-sm font-semibold" :class="source === 'quick' ? 'text-accent' : 'text-fg'" :title="contextPill.title">{{ contextPill.text }}</dd>
            </div>
            <div class="flex flex-col gap-y-1 bg-panel px-4 py-4 sm:px-5">
              <dt class="text-xs font-medium uppercase tracking-wide text-dim">Spec</dt>
              <dd class="mono text-sm font-semibold text-fg">Spec v{{ current.spec_version ?? "?" }}</dd>
            </div>
            <div class="flex flex-col items-start gap-y-1.5 bg-panel px-4 py-4 sm:px-5">
              <dt class="text-xs font-medium uppercase tracking-wide text-dim">Conformance</dt>
              <dd>
                <button :class="conformance.ok ? PILL_OK : PILL_BAD" class="!shadow-none" :title="conformance.title" @click="openDeep('conformance')">
                  <CheckCircleIcon v-if="conformance.ok" class="size-3.5" aria-hidden="true" /><XCircleIcon v-else class="size-3.5" aria-hidden="true" />
                  {{ conformance.text }}
                </button>
              </dd>
            </div>
            <div class="flex flex-col items-start gap-y-1.5 bg-panel px-4 py-4 sm:px-5">
              <dt class="text-xs font-medium uppercase tracking-wide text-dim">Parity</dt>
              <dd>
                <button :class="parityPill.diffs ? PILL_WARN : PILL_OK" class="!shadow-none" :title="parityPill.title" @click="openDeep('vectors')">
                  <ExclamationTriangleIcon v-if="parityPill.diffs" class="size-3.5" aria-hidden="true" /><CheckCircleIcon v-else class="size-3.5" aria-hidden="true" />
                  {{ parityPill.text }}
                </button>
              </dd>
            </div>
            <div class="flex flex-col gap-y-1 bg-panel px-4 py-4 sm:col-span-2 sm:px-5 lg:col-span-1">
              <dt class="text-xs font-medium uppercase tracking-wide text-dim">Runtimes</dt>
              <dd class="mono text-sm font-semibold text-fg" :title="stripLangs.length + ' of ' + targetsTotal + ' registered runtime targets are visible in this view'"><template v-if="view === 'avg'">{{ langs.length }} famil{{ langs.length === 1 ? "y" : "ies" }} · avg of {{ detailLangs.length }} targets</template><template v-else>{{ langs.length }} target{{ langs.length === 1 ? "" : "s" }}<template v-if="langs.length !== targetsTotal"> of {{ targetsTotal }}</template></template></dd>
            </div>
          </dl>

          <!-- Filter bar: runtime view, source, metric -->
          <div class="view-bar sticky z-30 -my-1 border-b border-line bg-canvas/90 py-2.5 backdrop-blur" style="top: var(--nav-h)">
            <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
              <span class="text-xs font-medium uppercase tracking-wide text-faint">View</span>
              <div class="control-group flex-wrap" :title="viewTitle">
                <button :class="{ active: view === 'best' }" :title="'Best: the single fastest runtime of each language family on the active source (' + Object.values(bestByFamily).map(langLabel).join(', ') + ')'" @click="setRuntimeView('best')">Best</button>
                <button :class="{ active: view === 'avg' }" title="Avg: one series per language family, averaged across all runtimes of that family (single-runtime families show that runtime)" @click="setRuntimeView('avg')">Avg</button>
                <button :class="{ active: view === 'all' }" title="All: every registered runtime target" @click="setRuntimeView('all')">All</button>
                <button v-for="f in families" :key="f" :class="{ active: view === 'family:' + f }" :title="familyPillTitle(f)" @click="setRuntimeView(('family:' + f) as RuntimeView)">{{ familyLabel(f) }}</button>
              </div>
              <div class="flex-1"></div>
              <span class="text-xs font-medium uppercase tracking-wide text-faint">Source</span>
              <div class="control-group source-switch" title="Full sweep: warm 3-48d ladder (ceilings). Quick bench: 7 anchor digits x 3 seeds, ~1 minute (day-to-day performance checks). Conformance: cold run, a fresh process per vector. Both sweeps keep one warm batch process per language (no start-up / JIT in the timings).">
                <button :class="{ active: source === 'full' }" :disabled="!sweep" title="Warm 3-48d ladder with rotated seeds (metrics/sweep.json)" @click="picked = 'full'">Full sweep</button>
                <button :class="{ active: source === 'quick' }" :disabled="!quickSweep" title="Fast analog: sparse anchor digits x 3 rotated seeds, short cutoff (metrics/sweep-quick.json)" @click="picked = 'quick'">Quick bench</button>
                <button :class="{ active: source === 'cold' }" title="Conformance run: a fresh process per vector (metrics/runs.json)" @click="picked = 'cold'">Conformance</button>
              </div>
              <div class="control-group" title="Inner: timed inside the process around parse + factor. Wall: seen by the caller (batch round trip / whole process).">
                <button :class="{ active: metric === 'inner' }" @click="metric = 'inner'">Inner</button>
                <button :class="{ active: metric === 'wall' }" @click="metric = 'wall'">Wall</button>
              </div>
            </div>
          </div>

          <div v-if="(source === 'quick' && !quickSweep) || (source !== 'quick' && source !== 'cold' && !sweep)" class="mono text-sm text-dim">
            <template v-if="source === 'quick'">no quick bench recorded: <code>python3 core/sweep.py --quick --record</code></template>
            <template v-else>no sweep recorded: <code>python3 core/sweep.py --record</code> <template v-if="sweepError">({{ sweepError }})</template></template>
          </div>

          <LeaderboardChart :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" :metric="metric" />

          <!-- Band 2: one full-width card with Scaling / Performance / Timings tabs -->
          <div :class="[CARD, 'scaling-card min-w-0']">
            <div class="flex flex-wrap items-end justify-between gap-x-4 border-b border-line px-5 sm:px-6">
              <div class="py-4 text-base font-semibold text-fg">{{ scalingMode === "scaling" ? "Scaling analysis" : scalingMode === "speedup" ? "Relative speed" : "Timings · where time goes" }}</div>
              <div class="-mb-px flex gap-x-6" role="tablist" aria-label="Middle chart" title="Scaling: median time per digit count. Performance: time relative to a baseline runtime. Timings: share of stage time per runtime.">
                <button role="tab" :aria-selected="scalingMode === 'scaling'" :class="scalingMode === 'scaling' ? TAB_ON : TAB_OFF" title="Median time per digit count, with theory and best-fit reference curves" @click="scalingMode = 'scaling'">Scaling</button>
                <button role="tab" :aria-selected="scalingMode === 'speedup'" :class="scalingMode === 'speedup' ? TAB_ON : TAB_OFF" title="Time relative to a baseline runtime, per digit count" @click="scalingMode = 'speedup'">Performance</button>
                <button role="tab" :aria-selected="scalingMode === 'timings'" :class="scalingMode === 'timings' ? TAB_ON : TAB_OFF" title="Share of stage time (Guards, Factor Base, Sieve, GF(2), Extract) per runtime" @click="scalingMode = 'timings'">Timings</button>
              </div>
            </div>
            <div class="embedded px-5 py-5 sm:px-6">
              <ScalingChart v-if="scalingMode === 'scaling'" :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" :metric="metric" />
              <SpeedupRatioChart v-else-if="scalingMode === 'speedup'" :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" :metric="metric" />
              <StageBreakdownCard v-else :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" />
            </div>
          </div>

          <!-- Band 3: tabbed deep dive -->
          <div id="deep-dive" :class="[CARD, 'deep scroll-mt-32']">
            <div class="flex flex-wrap items-end gap-x-5 border-b border-line px-5 sm:px-6">
              <span class="py-3.5 text-xs font-medium uppercase tracking-wide text-faint">Deep dive</span>
              <div class="-mb-px flex gap-x-6" role="tablist">
                <button role="tab" :aria-selected="deepOpen && deepTab === 'vectors'" :class="deepOpen && deepTab === 'vectors' ? TAB_ON : TAB_OFF" @click="pickTab('vectors')">Vectors</button>
                <button role="tab" :aria-selected="deepOpen && deepTab === 'conformance'" :class="deepOpen && deepTab === 'conformance' ? TAB_ON : TAB_OFF" :style="conformance.ok ? {} : { color: 'var(--fail)' }" @click="pickTab('conformance')">Conformance <span class="mono">({{ conformance.text.split(" ")[0] }})</span></button>
                <button role="tab" :aria-selected="deepOpen && deepTab === 'history'" :class="deepOpen && deepTab === 'history' ? TAB_ON : TAB_OFF" @click="pickTab('history')">History</button>
              </div>
              <span class="flex-1"></span>
              <span v-if="!deepOpen" class="mono hidden py-3.5 text-xs text-faint md:inline">{{ healthy ? "all green · " : "" }}vectors, conformance matrix, run history</span>
              <button class="my-2 inline-flex items-center gap-x-1 px-2.5 py-1.5 text-xs" :aria-expanded="deepOpen" @click="deepOpen = !deepOpen">
                {{ deepOpen ? "Collapse" : "Expand" }}
                <ChevronUpIcon v-if="deepOpen" class="size-3.5" aria-hidden="true" /><ChevronDownIcon v-else class="size-3.5" aria-hidden="true" />
              </button>
            </div>

            <div v-if="deepOpen" class="embedded deep-body px-5 py-5 sm:px-6">
              <div v-if="deepTab === 'vectors' && view === 'avg'" class="mono text-sm text-dim">Avg view: the tables list every runtime target behind the family averages.</div>
              <VectorTable v-if="deepTab === 'vectors'" :run="current" :sweep="activeSweep" :langs="detailLangs" :initial-source="source === 'cold' ? 'conf' : 'sweep'" />
              <template v-else-if="deepTab === 'conformance'">
                <RunSelector :runs="runs" :selected-id="selectedId" @select="selectedId = $event" />
                <div v-if="view === 'avg'" class="mono text-sm text-dim">Avg view: the matrix lists every runtime target behind the family averages.</div>
                <ConformanceMatrix :run="current" :langs="detailLangs" />
              </template>
              <template v-else>
                <RunSelector :runs="runs" :selected-id="selectedId" @select="selectedId = $event" />
                <HistoryChart :runs="runs" />
              </template>
            </div>
          </div>
        </div>
      </template>
    </template>

    <footer class="foot mt-10 text-center text-xs text-faint" v-if="route.page === 'metrics'">
      Data: <code class="text-dim">metrics/runs.json</code> (<code class="text-dim">core/verify.py --record</code>) · <code class="text-dim">metrics/sweep.json</code> (<code class="text-dim">core/sweep.py --record</code>) · <code class="text-dim">metrics/sweep-quick.json</code> (<code class="text-dim">core/sweep.py --quick --record</code>) · built with Vite+ &amp; Vue 3
    </footer>
    <footer class="foot mt-10 text-center text-xs text-faint" v-else-if="route.page === 'algorithm'">
      Data: <code class="text-dim">metrics/traces.json</code> · regenerate with <code class="text-dim">core/trace.py</code> (real <code class="text-dim">langs/python</code> runs) · built with Vite+ &amp; Vue 3
    </footer>
    <footer class="foot mt-10 text-center text-xs text-faint" v-else>
      Data: <code class="text-dim">metrics/changelog.json</code> · append with <code class="text-dim">core/log_entry.py</code> · built with Vite+ &amp; Vue 3
    </footer>
    </main>
  </div>
</template>

<style scoped>
/* Nested components keep their own controls but lose the outer card chrome. */
.embedded { display: flex; flex-direction: column; gap: 14px; }
.embedded :deep(.card) { background: transparent; box-shadow: none; outline: none; padding: 0; border-radius: 0; }
.embedded :deep(.card) { --tw-ring-shadow: 0 0 #0000; }
.scaling-card .embedded :deep(.chart-svg) { max-height: 560px; }
.scaling-card .embedded :deep(.card-title) { display: none; }
/* Timings: the stage card's own title is replaced by the tab; keep its slice pills right-aligned. */
.scaling-card .embedded :deep(.st-head) { justify-content: flex-end; margin-bottom: 10px; }
.scaling-card .embedded :deep(.st-head > div:first-child) { display: none; }
.source-switch { box-shadow: inset 0 0 0 1px var(--accent), 0 0 0 2px var(--accent-soft); }
.source-switch button { padding: 6px 16px; }
</style>
