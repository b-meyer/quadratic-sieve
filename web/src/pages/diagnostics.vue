<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, nextTick, onMounted, ref, watch, watchEffect } from 'vue';
import HistoryChart from '@/components/charts/HistoryChart.vue';
import ScalingChart from '@/components/charts/ScalingChart.vue';
import SpeedupRatioChart from '@/components/charts/SpeedupRatioChart.vue';
import ConformanceMatrix from '@/components/ConformanceMatrix.vue';
import LeaderboardChart from '@/components/LeaderboardChart.vue';
import RunSelector from '@/components/RunSelector.vue';
import StageBreakdownCard from '@/components/StageBreakdownCard.vue';
import VectorTable from '@/components/VectorTable.vue';
import { fmtDate, langNames, shortCommit } from '@/metrics';
import type { RuntimeView } from '@/runtimes';
import {
  allFamilies,
  familyLabel,
  familyMembers,
  familyRepresentative,
  langLabel,
  registerMeta,
  runtimeView,
  setRuntimeView,
  underlyingLangs,
  visibleLangs,
} from '@/runtimes';
import { SITE } from '@/site';
import type { Metric, Source } from '@/sweepData';
import { countedFromRun, countedFromSweep, parity } from '@/sweepData';
import { geomean, samplesFor } from '@/sweepData';
import { useMetrics } from '@/useData';

const {
  runs,
  loading,
  error,
  loadMetrics,
  sweep,
  sweepError,
  loadSweep,
  quickSweep,
  loadQuickSweep,
} = useMetrics();

useHead({
  title: `Diagnostics · ${SITE.name}`,
  meta: [
    {
      name: 'description',
      content:
        'QSP operator diagnostics: conformance, parity, warm-sweep timings, scaling and run history for every language runtime.',
    },
  ],
});

// Shared by the three sweep charts: Full sweep / Quick bench (both warm batch sweeps) vs cold Conformance run,
// in-process vs wall time. Defaults to Full sweep, falling back to Quick bench, then Conformance, when missing.
type SourcePick = 'full' | 'quick' | 'cold';
const picked = ref<SourcePick | null>(null);
const source = computed<SourcePick>(() => {
  const p = picked.value;
  if ((p === 'full' && sweep.value) || (p === 'quick' && quickSweep.value) || p === 'cold')
    return p;
  return sweep.value ? 'full' : quickSweep.value ? 'quick' : 'cold';
});
/**
 * The warm sweep behind every sweep widget: Quick bench file for "quick", metrics/sweep.json
 * otherwise.
 */
const activeSweep = computed(() => (source.value === 'quick' ? quickSweep.value : sweep.value));
/**
 * Charts only distinguish warm sweep vs cold conformance.
 */
const chartSource = computed<Source>(() => (source.value === 'cold' ? 'cold' : 'warm'));
const metric = ref<Metric>('inner');

const selectedId = ref<string | null>(null);

const current = computed(() => runs.value.find((r) => r.id === selectedId.value) ?? null);
// Every runtime target: registration order in the run, extended by sweep-only targets.
const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep.value, quickSweep.value])
    for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
// family / label / runtime / headline from the recorded data (inferred for legacy "python" / "csharp" runs).
watchEffect(() => registerMeta(runs.value, sweep.value ?? quickSweep.value));

// Runtime view switch: Best / Avg / All / one pill per language family (every registered family, single-runtime ones included).
const families = computed(() => allFamilies(allLangs.value));
const view = computed<RuntimeView>(() => {
  const v = runtimeView.value;
  return v.startsWith('family:') && !families.value.includes(v.slice(7)) ? 'best' : v;
});

/**
 * Best: the fastest runtime of each family on the active source (selected Inner/Wall metric),
 * scored by the geometric mean time per vector over the >= 12-digit vectors every candidate solved.
 * Families without timings fall back to headline.
 */
const bestByFamily = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {};
  const data = samplesFor(chartSource.value, allLangs.value, current.value, activeSweep.value);
  const score = (names: string[]) => {
    const sets = names.map(
      (n) => new Set((data[n] ?? []).filter((s) => s.digits >= 12).map((s) => s.id)),
    );
    const common = sets.length
      ? sets.reduce((a, b) => new Set([...a].filter((x) => b.has(x))))
      : new Set<string>();
    return names.map((n) => {
      const own = (data[n] ?? []).filter((s) => s.digits >= 12);
      const used = common.size
        ? own.filter((s) => common.has(s.id))
        : own.length
          ? own
          : (data[n] ?? []);
      return {
        n,
        g: used.length
          ? geomean(used.map((s) => (metric.value === 'inner' ? s.inner : s.wall)))
          : NaN,
      };
    });
  };
  for (const f of families.value) {
    const members = familyMembers(allLangs.value, f);
    const scored = score(members)
      .filter((s) => Number.isFinite(s.g))
      .sort((a, b) => a.g - b.g);
    const pick = scored[0]?.n ?? familyRepresentative(allLangs.value, f);
    if (pick) out[f] = pick;
  }
  return out;
});
const bestOf = (f: string) => bestByFamily.value[f] ?? null;
/**
 * Series for the charts (Avg: one synthetic avg:<family> key per family).
 */
const langs = computed(() => visibleLangs(allLangs.value, view.value, bestOf));
/**
 * Real runtime targets behind the view (Avg: every target) for Band 3 tables, conformance and
 * health pills.
 */
const detailLangs = computed(() => underlyingLangs(allLangs.value, view.value, bestOf));
const viewTitle = computed(() => {
  if (view.value === 'all') return 'Every registered runtime target';
  if (view.value === 'best')
    return 'The fastest runtime of each language family on the active source';
  if (view.value === 'avg')
    return "One series per language family, averaged across that family's runtimes";
  return familyLabel(view.value.slice(7)) + ' runtime(s) only';
});
function familyPillTitle(f: string): string {
  const m = familyMembers(allLangs.value, f);
  return m.length > 1
    ? familyLabel(f) +
        ' only: its ' +
        m.length +
        ' runtimes side by side (' +
        m.map(langLabel).join(', ') +
        ')'
    : familyLabel(f) + ' only: ' + m.map(langLabel).join(', ');
}

function pickLatest() {
  selectedId.value = runs.value.length ? runs.value[runs.value.length - 1].id : null;
}

// The header's Refresh button reloads the shared data; keep a selection once it lands.
watch(runs, () => {
  if (!current.value) pickLatest();
});

// --- Band 1: health & context strip -------------------------------------------------------------
const stripLangs = computed(() =>
  detailLangs.value.filter((n) => current.value?.languages[n] || activeSweep.value?.languages[n]),
);
const targetsTotal = computed(() => allLangs.value.length);

/**
 * Solved / attempted vectors of the active source, worst visible runtime first so a shortfall is
 * visible.
 */
const contextPill = computed(() => {
  const ls = stripLangs.value;
  if (source.value === 'cold') {
    const run = current.value;
    const tot = Math.max(0, ...ls.map((n) => run?.languages[n]?.total ?? 0));
    return {
      text: 'Conformance run · cold, fresh process per vector · ' + tot + ' vectors',
      title: 'Conformance run ' + (run?.id ?? ''),
    };
  }
  const sw = activeSweep.value;
  const quick = source.value === 'quick';
  const name = quick ? 'Quick bench' : 'Full sweep';
  if (!sw) return { text: name + ' · not recorded', title: '' };
  const per = ls
    .filter((n) => sw.languages[n])
    .map((n) => {
      const vs = sw.languages[n].vectors.filter((v) => v.status !== 'skipped');
      return {
        ok: vs.filter((v) => v.status === 'ok').length,
        total: vs.length,
        top: sw.languages[n].max_digits_solved,
      };
    });
  if (!per.length) return { text: name, title: '' };
  const worst = [...per].sort(
    (a, b) => a.ok / Math.max(a.total, 1) - b.ok / Math.max(b.total, 1),
  )[0];
  const tops = per.map((p) => p.top).filter((d): d is number => d != null);
  const top = tops.length ? Math.max(...tops) : sw.max_digits;
  const allSame = per.every((p) => p.ok === worst.ok && p.total === worst.total);
  const solved = worst.ok + '/' + worst.total + (allSame ? '' : ' (lowest)');
  if (quick) {
    const anchors = sw.anchor_digits?.length
      ? sw.anchor_digits
      : [
          ...new Set(Object.values(sw.languages).flatMap((l) => l.vectors.map((v) => v.digits))),
        ].sort((a, b) => a - b);
    const seeds = sw.seeds?.length ?? (sw.seed != null ? 1 : null);
    const span = anchors.length
      ? ' (' +
        anchors[0] +
        '–' +
        anchors[anchors.length - 1] +
        'd' +
        (seeds ? ' ×' + seeds + ' seeds' : '') +
        ')'
      : '';
    const stamp =
      (sw.recorded_at ? ' · ' + fmtDate(sw.recorded_at) : '') +
      ' · ' +
      shortCommit(sw.git_commit ?? null);
    return {
      text:
        'Quick bench · ' +
        solved +
        ' solved · ' +
        anchors.length +
        ' anchor' +
        (anchors.length === 1 ? '' : 's') +
        span +
        stamp,
      title:
        'metrics/sweep-quick.json · anchors ' +
        anchors.join(', ') +
        'd · ' +
        (sw.timeout_s ?? '?') +
        ' s cutoff' +
        (sw.seeds?.length ? ' · seeds ' + sw.seeds.join(', ') : ''),
    };
  }
  return {
    text: name + ' · ' + solved + (top != null ? ' up to ' + top + 'd' : ''),
    title:
      (sw.seeds?.length ? sw.seeds.length + ' seeds · ' : '') +
      (sw.timeout_s ?? '?') +
      ' s cutoff · ' +
      (sw.recorded_at ? fmtDate(sw.recorded_at) : '') +
      ' · ' +
      shortCommit(sw.git_commit ?? null),
  };
});

const conformance = computed(() => {
  const run = current.value;
  const ls = detailLangs.value.filter((n) => run?.languages[n]);
  let pass = 0,
    total = 0,
    bad = 0;
  for (const n of ls) {
    const l = run!.languages[n];
    pass += l.pass + l.xpass;
    total += l.total;
    bad += l.fail + l.timeout + l.xfail;
  }
  const perTarget = ls.length ? Math.max(...ls.map((n) => run!.languages[n].total)) : 0;
  const perPass = ls.length
    ? Math.min(
        ...ls.map((n) => {
          const l = run!.languages[n];
          return l.pass + l.xpass;
        }),
      )
    : 0;
  const ok = total > 0 && pass === total && bad === 0;
  return {
    ok,
    targets: ls.length,
    text: (ok ? perPass + '/' + perTarget : pass + '/' + total) + ' Conformance',
    title: ok
      ? 'every visible target passes all ' +
        perTarget +
        ' conformance vectors · spec v' +
        (run?.spec_version ?? '?')
      : total -
        pass +
        ' failing vector results across ' +
        ls.length +
        ' targets — open the Conformance tab',
  };
});

const parityPill = computed(() => {
  const ls = stripLangs.value;
  const a = parity(countedFromSweep(activeSweep.value, ls), ls);
  const b = parity(countedFromRun(current.value, ls), ls);
  const diffs = a.diffs.length + b.diffs.length;
  return {
    diffs,
    compared: a.compared + b.compared,
    text: diffs + ' Parity ' + (diffs === 1 ? 'Diff' : 'Diffs'),
    title:
      'B, |FB|, M, deps compared on ' +
      (a.compared + b.compared) +
      ' vectors (' +
      a.compared +
      ' sweep + ' +
      b.compared +
      ' conformance), visible targets vs the first',
  };
});

// --- Band 2: scaling toggle -----------------------------------------------------------------------
const scalingMode = ref<'scaling' | 'speedup' | 'timings'>('scaling');

// --- Band 3: tabbed deep dive ---------------------------------------------------------------------
type DeepTab = 'vectors' | 'conformance' | 'history';
const deepTab = ref<DeepTab>('vectors');
const deepOpen = ref(false);
const deepInit = ref(false);
const healthy = computed(() => conformance.value.ok && parityPill.value.diffs === 0);
watch(
  [current, () => sweep.value],
  () => {
    if (deepInit.value || !current.value) return;
    deepInit.value = true;
    // Collapsed while everything is green; open on Conformance when a target fails.
    if (!conformance.value.ok) {
      deepTab.value = 'conformance';
      deepOpen.value = true;
    } else if (parityPill.value.diffs > 0) {
      deepTab.value = 'vectors';
      deepOpen.value = true;
    }
  },
  { immediate: true },
);

function openDeep(tab: DeepTab) {
  deepTab.value = tab;
  deepOpen.value = true;
  nextTick(() =>
    document.getElementById('deep-dive')?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
  );
}
function pickTab(tab: DeepTab) {
  if (deepOpen.value && deepTab.value === tab) {
    deepOpen.value = false;
    return;
  }
  deepTab.value = tab;
  deepOpen.value = true;
}

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
  pickLatest();
});
</script>

<template>
  <div v-if="loading" class="card empty">Loading metrics…</div>

  <template v-else>
    <div v-if="error" class="card" style="border-color: var(--fail); margin-bottom: 16px">
      <div class="card-title" style="color: var(--fail)">Could not load metrics/runs.json</div>
      <div class="card-sub mono" style="margin: 6px 0 0">{{ error }}</div>
      <div class="card-sub" style="margin-top: 6px">
        Record a run first: <code>python3 core/verify.py --tier all --record</code>
      </div>
    </div>

    <div v-if="!runs.length" class="card empty">
      No runs recorded yet. Run
      <code>python3 core/verify.py --tier all --record --note "…"</code> to populate the dashboard.
    </div>

    <template v-else>
      <div v-if="current" class="stack metrics">
        <!-- Band 1: status strip + controls + leaderboard -->
        <div class="status-strip card">
          <span
            class="pill mono ctx"
            :class="{ quick: source === 'quick' }"
            :title="contextPill.title"
            >{{ contextPill.text }}</span
          >
          <span class="pill mono">Spec v{{ current.spec_version ?? '?' }}</span>
          <button
            class="pill mono"
            :class="conformance.ok ? 'ok' : 'bad'"
            :title="conformance.title"
            @click="openDeep('conformance')"
          >
            {{ conformance.ok ? '✓' : '✗' }} {{ conformance.text }}
          </button>
          <button
            class="pill mono"
            :class="parityPill.diffs ? 'warn' : 'ok'"
            :title="parityPill.title"
            @click="openDeep('vectors')"
          >
            {{ parityPill.diffs ? '≠' : '✓' }} {{ parityPill.text }}
          </button>
          <span
            class="pill mono"
            :title="
              stripLangs.length +
              ' of ' +
              targetsTotal +
              ' registered runtime targets are visible in this view'
            "
            ><template v-if="view === 'avg'"
              >{{ langs.length }} famil{{ langs.length === 1 ? 'y' : 'ies' }} · avg of
              {{ detailLangs.length }} targets</template
            ><template v-else
              >{{ langs.length }} target{{ langs.length === 1 ? '' : 's'
              }}<template v-if="langs.length !== targetsTotal">
                of {{ targetsTotal }}</template
              ></template
            ></span
          >
          <span class="spacer"></span>
          <span class="mono run-meta" :title="current.git_subject ?? ''"
            >run {{ shortCommit(current.git_commit) }} · {{ fmtDate(current.recorded_at) }}</span
          >
        </div>

        <div class="view-bar">
          <div class="controls">
            <span class="label">View</span>
            <div class="control-group" :title="viewTitle">
              <button
                :class="{ active: view === 'best' }"
                :title="
                  'Best: the single fastest runtime of each language family on the active source (' +
                  Object.values(bestByFamily).map(langLabel).join(', ') +
                  ')'
                "
                @click="setRuntimeView('best')"
              >
                Best
              </button>
              <button
                :class="{ active: view === 'avg' }"
                title="Avg: one series per language family, averaged across all runtimes of that family (single-runtime families show that runtime)"
                @click="setRuntimeView('avg')"
              >
                Avg
              </button>
              <button
                :class="{ active: view === 'all' }"
                title="All: every registered runtime target"
                @click="setRuntimeView('all')"
              >
                All
              </button>
              <button
                v-for="f in families"
                :key="f"
                :class="{ active: view === 'family:' + f }"
                :title="familyPillTitle(f)"
                @click="setRuntimeView(('family:' + f) as RuntimeView)"
              >
                {{ familyLabel(f) }}
              </button>
            </div>
            <div class="spacer"></div>
            <span class="label">Source</span>
            <div
              class="control-group source-switch"
              title="Full sweep: warm 3-48d ladder (ceilings). Quick bench: 7 anchor digits x 3 seeds, ~1 minute (day-to-day performance checks). Conformance: cold run, a fresh process per vector. Both sweeps keep one warm batch process per language (no start-up / JIT in the timings)."
            >
              <button
                :class="{ active: source === 'full' }"
                :disabled="!sweep"
                title="Warm 3-48d ladder with rotated seeds (metrics/sweep.json)"
                @click="picked = 'full'"
              >
                Full sweep
              </button>
              <button
                :class="{ active: source === 'quick' }"
                :disabled="!quickSweep"
                title="Fast analog: sparse anchor digits x 3 rotated seeds, short cutoff (metrics/sweep-quick.json)"
                @click="picked = 'quick'"
              >
                Quick bench
              </button>
              <button
                :class="{ active: source === 'cold' }"
                title="Conformance run: a fresh process per vector (metrics/runs.json)"
                @click="picked = 'cold'"
              >
                Conformance
              </button>
            </div>
            <div class="spacer"></div>
            <div
              class="control-group"
              title="Inner: timed inside the process around parse + factor. Wall: seen by the caller (batch round trip / whole process)."
            >
              <button :class="{ active: metric === 'inner' }" @click="metric = 'inner'">
                Inner
              </button>
              <button :class="{ active: metric === 'wall' }" @click="metric = 'wall'">Wall</button>
            </div>
          </div>
        </div>

        <div
          v-if="
            (source === 'quick' && !quickSweep) ||
            (source !== 'quick' && source !== 'cold' && !sweep)
          "
          class="card-sub mono"
          style="margin: 0"
        >
          <template v-if="source === 'quick'"
            >no quick bench recorded: <code>python3 core/sweep.py --quick --record</code></template
          >
          <template v-else
            >no sweep recorded: <code>python3 core/sweep.py --record</code>
            <template v-if="sweepError">({{ sweepError }})</template></template
          >
        </div>

        <LeaderboardChart
          :run="current"
          :sweep="activeSweep"
          :langs="langs"
          :source="chartSource"
          :metric="metric"
        />

        <!-- Band 2: one full-width card with Scaling / Performance / Timings tabs -->
        <div class="card scaling-card">
          <div class="sc-head">
            <div class="card-title">
              {{
                scalingMode === 'scaling'
                  ? 'Scaling analysis'
                  : scalingMode === 'speedup'
                    ? 'Relative speed'
                    : 'Timings · where time goes'
              }}
            </div>
            <div class="spacer"></div>
            <div
              class="control-group"
              role="tablist"
              aria-label="Middle chart"
              title="Scaling: median time per digit count. Performance: time relative to a baseline runtime. Timings: share of stage time per runtime."
            >
              <button
                role="tab"
                :aria-selected="scalingMode === 'scaling'"
                :class="{ active: scalingMode === 'scaling' }"
                title="Median time per digit count, with theory and best-fit reference curves"
                @click="scalingMode = 'scaling'"
              >
                Scaling
              </button>
              <button
                role="tab"
                :aria-selected="scalingMode === 'speedup'"
                :class="{ active: scalingMode === 'speedup' }"
                title="Time relative to a baseline runtime, per digit count"
                @click="scalingMode = 'speedup'"
              >
                Performance
              </button>
              <button
                role="tab"
                :aria-selected="scalingMode === 'timings'"
                :class="{ active: scalingMode === 'timings' }"
                title="Share of stage time (Guards, Factor Base, Sieve, GF(2), Extract) per runtime"
                @click="scalingMode = 'timings'"
              >
                Timings
              </button>
            </div>
          </div>
          <div class="embedded">
            <ScalingChart
              v-if="scalingMode === 'scaling'"
              :run="current"
              :sweep="activeSweep"
              :langs="langs"
              :source="chartSource"
              :metric="metric"
            />
            <SpeedupRatioChart
              v-else-if="scalingMode === 'speedup'"
              :run="current"
              :sweep="activeSweep"
              :langs="langs"
              :source="chartSource"
              :metric="metric"
            />
            <StageBreakdownCard
              v-else
              :run="current"
              :sweep="activeSweep"
              :langs="langs"
              :source="chartSource"
            />
          </div>
        </div>

        <!-- Band 3: tabbed deep dive -->
        <div id="deep-dive" class="card deep">
          <div class="deep-head">
            <span class="label">Deep dive</span>
            <div class="tabs" role="tablist">
              <button
                role="tab"
                :aria-selected="deepOpen && deepTab === 'vectors'"
                :class="{ active: deepOpen && deepTab === 'vectors' }"
                @click="pickTab('vectors')"
              >
                Vectors
              </button>
              <button
                role="tab"
                :aria-selected="deepOpen && deepTab === 'conformance'"
                :class="{ active: deepOpen && deepTab === 'conformance' }"
                :style="conformance.ok ? {} : { color: 'var(--fail)' }"
                @click="pickTab('conformance')"
              >
                Conformance <span class="mono">({{ conformance.text.split(' ')[0] }})</span>
              </button>
              <button
                role="tab"
                :aria-selected="deepOpen && deepTab === 'history'"
                :class="{ active: deepOpen && deepTab === 'history' }"
                @click="pickTab('history')"
              >
                History
              </button>
            </div>
            <span class="spacer"></span>
            <span v-if="!deepOpen" class="mono deep-hint"
              >{{ healthy ? 'all green · ' : '' }}vectors, conformance matrix, run history</span
            >
            <button class="deep-toggle" :aria-expanded="deepOpen" @click="deepOpen = !deepOpen">
              {{ deepOpen ? 'Collapse ▴' : 'Expand ▾' }}
            </button>
          </div>

          <div v-if="deepOpen" class="deep-body embedded">
            <div v-if="deepTab === 'vectors' && view === 'avg'" class="card-sub mono avg-note">
              Avg view: the tables list every runtime target behind the family averages.
            </div>
            <VectorTable
              v-if="deepTab === 'vectors'"
              :run="current"
              :sweep="activeSweep"
              :langs="detailLangs"
              :initial-source="source === 'cold' ? 'conf' : 'sweep'"
            />
            <template v-else-if="deepTab === 'conformance'">
              <RunSelector :runs="runs" :selected-id="selectedId" @select="selectedId = $event" />
              <div v-if="view === 'avg'" class="card-sub mono avg-note">
                Avg view: the matrix lists every runtime target behind the family averages.
              </div>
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
</template>

<style scoped>
.view-bar {
  position: sticky;
  top: var(--nav-h, 0px);
  z-index: 30;
  padding: 8px 0;
  margin: -8px 0 -4px;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border-soft);
}
.view-bar .controls {
  justify-content: flex-start;
}
.view-bar .label {
  margin-right: 2px;
}

/* Band 1: status strip */
.status-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 10px 14px;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 11px;
  border-radius: 999px;
  font-size: 12px;
  border: 1px solid var(--border);
  background: var(--bg-elev);
  color: var(--text-dim);
}
button.pill {
  cursor: pointer;
}
.pill.ctx {
  color: var(--text);
  font-weight: 600;
}
.pill.ctx.quick {
  color: var(--accent);
  background: var(--accent-soft);
  border-color: transparent;
}
.source-switch {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-soft);
}
.source-switch button {
  padding: 6px 16px;
  font-weight: 650;
}
.pill.ok {
  color: var(--pass);
  background: var(--pass-bg);
  border-color: transparent;
}
.pill.bad {
  color: var(--fail);
  background: var(--fail-bg);
  border-color: transparent;
}
.pill.warn {
  color: var(--xfail);
  background: var(--xfail-bg);
  border-color: transparent;
}
.run-meta {
  font-size: 11.5px;
  color: var(--text-faint);
}

/* Band 2 */
.scaling-card {
  min-width: 0;
}
.sc-head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}
.scaling-card .embedded :deep(.chart-svg) {
  max-height: 560px;
}

/* Nested components keep their own controls but lose the outer card chrome. */
.embedded {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.embedded :deep(> .card),
.embedded :deep(> * > .card) {
  background: transparent;
  border: 0;
  box-shadow: none;
  padding: 0;
  border-radius: 0;
}
.scaling-card .embedded :deep(.card-title) {
  display: none;
}
/* Timings: the stage card's own title is replaced by the tab; keep its slice pills right-aligned. */
.scaling-card .embedded :deep(.st-head) {
  justify-content: flex-end;
  margin-bottom: 10px;
}
.scaling-card .embedded :deep(.st-head > div:first-child) {
  display: none;
}
@media (max-width: 640px) {
  .sc-head .control-group {
    width: 100%;
  }
  .sc-head .control-group button {
    flex: 1;
  }
}

/* Band 3 */
.deep {
  padding: 12px 16px;
  scroll-margin-top: calc(var(--nav-h, 0px) + 60px);
}
.deep-head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.tabs {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg-elev);
}
.tabs button {
  border: none;
  background: transparent;
  padding: 4px 14px;
  font-weight: 600;
}
.tabs button.active {
  background: var(--accent-soft);
  color: var(--accent);
}
.deep-hint {
  font-size: 11.5px;
  color: var(--text-faint);
}
.deep-toggle {
  padding: 4px 10px;
  font-size: 12px;
}
.deep-body {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--border-soft);
}
.deep-body :deep(h1) {
  display: none;
}
</style>
