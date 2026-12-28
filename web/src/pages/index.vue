<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, nextTick, onUnmounted, ref, watch, watchEffect } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import HistoryChart from '@/components/charts/HistoryChart.vue';
import ScalingChart from '@/components/charts/ScalingChart.vue';
import SpeedupRatioChart from '@/components/charts/SpeedupRatioChart.vue';
import ConformanceMatrix from '@/components/ConformanceMatrix.vue';
import LeaderboardChart from '@/components/LeaderboardChart.vue';
import RunSelector from '@/components/RunSelector.vue';
import StageBreakdownCard from '@/components/StageBreakdownCard.vue';
import VectorTable from '@/components/VectorTable.vue';
import { homeQuickSweep, homeRuns, homeSweep } from '@/lib/homeData';
import { fmtDate, fmtRatio, langNames, shortCommit } from '@/metrics';
import {
  allFamilies,
  colorFor,
  familyLabel,
  familyMembers,
  familyRepresentative,
  langLabel,
  registerMeta,
  underlyingLangs,
  visibleLangs,
} from '@/runtimes';
import type { RuntimeView } from '@/runtimes';
import '@/styles/home-page.css';
import type { Metric, Sample, Source } from '@/sweepData';
import { countedFromRun, countedFromSweep, geomean, parity, samplesFor } from '@/sweepData';
import { onModeHook, useMode } from '@/useModes';

// Named so App.vue's KeepAlive can keep only this page alive.
defineOptions({ name: 'HomePage' });

const runs = homeRuns;
const sweep = homeSweep;
const quickSweep = homeQuickSweep;

const detailed = useMode('detailed');
const route = useRoute();
const router = useRouter();

// Benchmark source / timing metric / selected run: only changeable in Detailed mode; the simple
// preset is Full sweep (falling back to Quick bench, then Conformance), inner time, latest run.
type SourcePick = 'full' | 'quick' | 'cold';
const picked = ref<SourcePick | null>(null);
const source = computed<SourcePick>(() => {
  const p = detailed.active ? picked.value : null;
  if ((p === 'full' && sweep) || (p === 'quick' && quickSweep) || p === 'cold') return p;
  return sweep ? 'full' : quickSweep ? 'quick' : 'cold';
});
const chartSource = computed<Source>(() => (source.value === 'cold' ? 'cold' : 'warm'));
const metric = ref<Metric>('inner');
const selectedId = ref<string | null>(null);

useHead({
  title: 'QSP — Quadratic Sieve Portable',
  meta: [
    {
      name: 'description',
      content:
        'QSP is a technical white paper on agentic algorithm adaptation and testing: one compute-heavy factoring algorithm ported faithfully across 6 language families and 33 runtimes, with automated testing that proves every runtime does the exact same work.',
    },
  ],
});

const latest = computed(() => (runs.length ? runs[runs.length - 1] : null));
const current = computed(() =>
  detailed.active && selectedId.value
    ? (runs.find((r) => r.id === selectedId.value) ?? latest.value)
    : latest.value,
);
/**
 * The warm sweep behind the widgets: Quick bench file for "quick", metrics/sweep.json otherwise.
 */
const activeSweep = computed(() => (source.value === 'quick' ? quickSweep : (sweep ?? quickSweep)));

const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep, quickSweep])
    for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
watchEffect(() => registerMeta(runs, activeSweep.value));

const families = computed(() => allFamilies(allLangs.value));
const kpiSweep = computed(() => sweep ?? quickSweep);
const hasData = computed(() => allLangs.value.length > 0 && !!kpiSweep.value);

/**
 * Inner-time samples per runtime from the warm sweep (the same timings the Diagnostics leaderboard
 * ranks by).
 */
const samples = computed<Record<string, Sample[]>>(() =>
  kpiSweep.value ? samplesFor('warm', allLangs.value, latest.value, kpiSweep.value) : {},
);

interface Scored {
  name: string;
  g: number;
}

/**
 * Geometric-mean inner time per runtime over the 12-digit-and-up test numbers that every timed
 * runtime solved, so every runtime is scored on exactly the same numbers.
 */
const scored = computed<Scored[]>(() => {
  const data = samples.value;
  const timed = allLangs.value.filter((n) => (data[n] ?? []).some((s) => s.digits >= 12));
  const sets = timed.map((n) => new Set(data[n].filter((s) => s.digits >= 12).map((s) => s.id)));
  const common = sets.length
    ? sets.reduce((a, b) => new Set([...a].filter((x) => b.has(x))))
    : new Set<string>();
  return timed
    .map((n) => {
      const own = data[n].filter((s) => s.digits >= 12);
      const used = common.size ? own.filter((s) => common.has(s.id)) : own;
      return { name: n, g: geomean(used.map((s) => s.inner)) };
    })
    .filter((s) => Number.isFinite(s.g))
    .sort((a, b) => a.g - b.g);
});
function scoreOf(n: string): number {
  return scored.value.find((s) => s.name === n)?.g ?? NaN;
}

/**
 * Plain duration, always in ms / s regardless of the Diagnostics unit toggle.
 */
function fmtDur(ms: number): string {
  if (!Number.isFinite(ms)) return '—';
  if (ms >= 1000) return (ms / 1000).toFixed(2) + ' s';
  if (ms >= 100) return ms.toFixed(0) + ' ms';
  if (ms >= 10) return ms.toFixed(1) + ' ms';
  return ms.toFixed(2) + ' ms';
}

const fastest = computed(() => scored.value[0] ?? null);

interface FamilyRow {
  family: string;
  label: string;
  color: string;
  count: number;
  best: string | null;
  bestLabel: string;
  bestMs: number;
  typicalMs: number;
  ratio: number;
}

/**
 * One row per language family: its fastest runtime, typical runtime, and speed vs the overall
 * fastest.
 */
const familyRows = computed<FamilyRow[]>(() => {
  const base = fastest.value?.g ?? NaN;
  const rows = families.value.map((f) => {
    const members = familyMembers(allLangs.value, f);
    const ranked = members
      .map((n) => ({ n, g: scoreOf(n) }))
      .filter((m) => Number.isFinite(m.g))
      .sort((a, b) => a.g - b.g);
    const best = ranked[0]?.n ?? null;
    const bestMs = ranked[0]?.g ?? NaN;
    const rep = best ?? familyRepresentative(allLangs.value, f);
    return {
      family: f,
      label: familyLabel(f),
      color: rep ? colorFor(allLangs.value, rep) : 'var(--accent)',
      count: members.length,
      best,
      bestLabel: best ? langLabel(best) : '—',
      bestMs,
      typicalMs: ranked.length ? geomean(ranked.map((m) => m.g)) : NaN,
      ratio: Number.isFinite(bestMs) && Number.isFinite(base) ? bestMs / base : NaN,
    };
  });
  return rows.sort((a, b) => (a.bestMs || Infinity) - (b.bestMs || Infinity));
});

/**
 * Slowest of the per-family fastest runtimes: the family-to-family spread a visitor compares.
 */
const slowestFamilyBest = computed(() => {
  const rows = familyRows.value.filter((r) => Number.isFinite(r.bestMs));
  return rows.length ? rows[rows.length - 1] : null;
});

const largest = computed(() => {
  const sw = kpiSweep.value;
  if (!sw) return null;
  const tops = Object.values(sw.languages)
    .map((l) => l.max_digits_solved)
    .filter((d): d is number => d != null);
  const digits = tops.length ? Math.max(...tops) : sw.max_digits;
  return {
    digits,
    vectors: Math.max(0, ...Object.values(sw.languages).map((l) => l.vectors.length)),
  };
});

const agreement = computed(() => {
  const run = latest.value;
  const ls = allLangs.value;
  let perTarget = 0,
    perPass = 0,
    allOk = false;
  if (run) {
    const present = ls.filter((n) => run.languages[n]);
    perTarget = present.length ? Math.max(...present.map((n) => run.languages[n].total)) : 0;
    perPass = present.length
      ? Math.min(...present.map((n) => run.languages[n].pass + run.languages[n].xpass))
      : 0;
    allOk =
      present.length > 0 &&
      present.every((n) => {
        const l = run.languages[n];
        return l.pass + l.xpass === l.total && l.fail + l.timeout + l.xfail === 0;
      });
  }
  const pa = parity(countedFromSweep(kpiSweep.value, ls), ls);
  const pb = parity(countedFromRun(run, ls), ls);
  const diffs = pa.diffs.length + pb.diffs.length;
  const pct = perTarget ? Math.round((perPass / perTarget) * 100) : 0;
  return { perTarget, perPass, allOk, diffs, pct, compared: pa.compared + pb.compared };
});

// --- Leaderboard + charts: View pills (local to Home, default Best) ---------------------------
const homeView = ref<RuntimeView>('best');
const view = computed<RuntimeView>(() => {
  const v = homeView.value;
  return v.startsWith('family:') && !families.value.includes(v.slice(7)) ? 'best' : v;
});

/**
 * Best: the fastest runtime of each family on the active source and Inner/Wall metric, scored by
 * the geometric mean time per vector over the >= 12-digit vectors every candidate solved.
 */
const bestByFamily = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {};
  const data = samplesFor(chartSource.value, allLangs.value, current.value, activeSweep.value);
  for (const f of families.value) {
    const members = familyMembers(allLangs.value, f);
    const sets = members.map(
      (n) => new Set((data[n] ?? []).filter((x) => x.digits >= 12).map((x) => x.id)),
    );
    const common = sets.length
      ? sets.reduce((x, y) => new Set([...x].filter((z) => y.has(z))))
      : new Set<string>();
    const scoredMembers = members
      .map((n) => {
        const own = (data[n] ?? []).filter((x) => x.digits >= 12);
        const used = common.size
          ? own.filter((x) => common.has(x.id))
          : own.length
            ? own
            : (data[n] ?? []);
        return {
          n,
          g: used.length
            ? geomean(used.map((x) => (metric.value === 'inner' ? x.inner : x.wall)))
            : NaN,
        };
      })
      .filter((x) => Number.isFinite(x.g))
      .sort((x, y) => x.g - y.g);
    const pick = scoredMembers[0]?.n ?? familyRepresentative(allLangs.value, f);
    if (pick) out[f] = pick;
  }
  return out;
});

function bestOf(f: string): string | null {
  return bestByFamily.value[f] ?? null;
}

/**
 * Series shown in the leaderboard and the three charts for the selected view.
 */
const chartLangs = computed(() => visibleLangs(allLangs.value, view.value, bestOf));

/**
 * Real runtime targets behind the view (Avg: every target), for the conformance matrix, test
 * vectors and status pills.
 */
const detailLangs = computed(() => underlyingLangs(allLangs.value, view.value, bestOf));
const viewCaption = computed(() => {
  if (view.value === 'all') return 'All tested runtimes';
  if (view.value === 'avg') return 'Average per language';
  if (view.value.startsWith('family:'))
    return 'All ' + familyLabel(view.value.slice(7)) + ' runtimes';
  return 'Fastest runtime per language';
});

type ChartTab = 'scaling' | 'speedup' | 'timings';
const chartTab = ref<ChartTab>('scaling');
const chartTabs: { id: ChartTab; label: string }[] = [
  { id: 'scaling', label: 'Scaling' },
  { id: 'speedup', label: 'Performance' },
  { id: 'timings', label: 'Timings' },
];

// --- Detailed mode: status strip ------------------------------------------------------------
const stripLangs = computed(() =>
  detailLangs.value.filter((n) => current.value?.languages[n] || activeSweep.value?.languages[n]),
);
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
    ? Math.min(...ls.map((n) => run!.languages[n].pass + run!.languages[n].xpass))
    : 0;
  const ok = total > 0 && pass === total && bad === 0;
  return {
    ok,
    text: (ok ? perPass + '/' + perTarget : pass + '/' + total) + ' Conformance',
    title: ok
      ? 'every visible runtime passes all ' + perTarget + ' conformance test cases'
      : total - pass + ' failing results across ' + ls.length + ' runtimes',
  };
});

const parityPill = computed(() => {
  const ls = stripLangs.value;
  const a = parity(countedFromSweep(activeSweep.value, ls), ls);
  const b = parity(countedFromRun(current.value, ls), ls);
  const diffs = a.diffs.length + b.diffs.length;
  return {
    diffs,
    text: diffs + ' Parity ' + (diffs === 1 ? 'Diff' : 'Diffs'),
    title:
      'Internal step counts compared on ' +
      (a.compared + b.compared) +
      ' test numbers, visible runtimes vs the first',
  };
});

function scrollToSection(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// Snap back to the simple preset whenever Detailed mode is switched off.
const stopResetHook = onModeHook('detailed', 'off', () => {
  picked.value = null;
  metric.value = 'inner';
  homeView.value = 'best';
  selectedId.value = null;
});
onUnmounted(stopResetHook);

// Links such as /?detailed=1#run-history (Logs "view in Metrics", old #metrics / /diagnostics
// links) open Home in Detailed mode.
// While Home is kept alive it stays mounted on other pages, so only act while Home is shown.
const onHome = computed(() => route.name === '/');
watch(
  () => (onHome.value ? route.query.detailed : undefined),
  (v) => {
    if (v !== '1') return;
    detailed.set(true);
    const hash = route.hash;
    const query = { ...route.query };
    delete query.detailed;
    void router.replace({ path: '/', query, hash });
    if (hash && typeof document !== 'undefined')
      nextTick(() =>
        requestAnimationFrame(() =>
          document.querySelector(hash)?.scrollIntoView({ block: 'start' }),
        ),
      );
  },
  { immediate: true },
);
</script>

<template>
  <div class="home">
    <section class="hero">
      <h1>QSP — Quadratic Sieve Portable</h1>
      <p class="lede">
        Agentic algorithm adaptation &amp; testing: one compute-heavy factoring algorithm ported
        identically across
        <template v-if="hasData"
          >{{ families.length }} language families and {{ allLangs.length }} runtimes</template
        ><template v-else>many language families and runtimes</template> to compare performance.
      </p>
    </section>

    <div v-if="!hasData" class="card empty">Results are not available right now.</div>

    <template v-else>
      <section class="kpis" aria-label="Headline results">
        <div class="card kpi">
          <div class="kpi-label">
            Languages &amp; Runtimes
            <span v-if="current" class="kpi-meta mono detail:inline hidden"
              >Spec v{{ current.spec_version ?? '?' }}</span
            >
          </div>
          <div class="kpi-value">
            {{ families.length }} families · {{ allLangs.length }} runtimes
          </div>
          <div class="kpi-note">One identical algorithm, faithfully ported</div>
        </div>
        <div class="card kpi">
          <div class="kpi-label">Fastest Runtime</div>
          <div class="kpi-value">{{ fastest ? langLabel(fastest.name) : '—' }}</div>
          <div class="kpi-note" v-if="fastest">
            {{ fmtDur(fastest.g) }} per number<template
              v-if="slowestFamilyBest && slowestFamilyBest.best !== fastest.name"
            >
              · {{ fmtRatio(slowestFamilyBest.bestMs / fastest.g) }} faster than
              {{ slowestFamilyBest.bestLabel }}</template
            >
          </div>
        </div>
        <div class="card kpi">
          <div class="kpi-label">
            Largest Numbers Factored
            <span
              v-if="current"
              class="kpi-meta mono detail:inline hidden"
              :title="(current.git_subject ?? '') + ' · ' + fmtDate(current.recorded_at)"
              >run {{ shortCommit(current.git_commit) }}</span
            >
          </div>
          <div class="kpi-value">
            <template v-if="largest">Up to {{ largest.digits }} digits</template
            ><template v-else>—</template>
          </div>
          <div class="kpi-note" v-if="largest">Across {{ largest.vectors }} test numbers</div>
        </div>
        <div
          class="card kpi"
          :class="{ linked: detailed.active }"
          :role="detailed.active ? 'link' : undefined"
          :tabindex="detailed.active ? 0 : undefined"
          :title="
            detailed.active ? 'Open the conformance matrix and test vectors below' : undefined
          "
          @click="detailed.active && scrollToSection('conformance-matrix')"
          @keydown.enter="detailed.active && scrollToSection('conformance-matrix')"
        >
          <div class="kpi-label">
            Exact Agreement
            <span class="kpi-meta detail:inline hidden">matrix &amp; vectors ↓</span>
          </div>
          <div class="kpi-value" :class="{ good: agreement.allOk && agreement.diffs === 0 }">
            {{ agreement.perTarget ? agreement.pct + '%' : '—' }}
          </div>
          <div class="kpi-note">
            <template v-if="agreement.perTarget"
              >{{ agreement.perPass }}/{{ agreement.perTarget }} tests passed ·
              {{ agreement.diffs }} difference{{ agreement.diffs === 1 ? '' : 's' }} across
              runtimes</template
            ><template v-else>Every runtime takes the exact same steps</template>
          </div>
        </div>
      </section>

      <section class="card board" aria-labelledby="board-title">
        <div class="charts-head title-row">
          <h2 id="board-title" class="card-title">Leaderboard</h2>
          <div class="spacer"></div>
          <div class="inline-controls detail:inline-flex hidden">
            <span class="label">Source</span>
            <div
              class="control-group source-switch"
              title="Full sweep: warm ladder of test numbers. Quick bench: a few anchor sizes, about a minute. Conformance: a fresh process per test case."
            >
              <button
                :class="{ active: source === 'full' }"
                :disabled="!sweep"
                @click="picked = 'full'"
              >
                Full sweep
              </button>
              <button
                :class="{ active: source === 'quick' }"
                :disabled="!quickSweep"
                @click="picked = 'quick'"
              >
                Quick bench
              </button>
              <button :class="{ active: source === 'cold' }" @click="picked = 'cold'">
                Conformance
              </button>
            </div>
            <span class="label">Timing</span>
            <div
              class="control-group"
              title="Inner: timed inside the process around parsing and factoring. Wall: the time seen by the caller, including process start-up."
            >
              <button :class="{ active: metric === 'inner' }" @click="metric = 'inner'">
                Inner
              </button>
              <button :class="{ active: metric === 'wall' }" @click="metric = 'wall'">Wall</button>
            </div>
          </div>
        </div>
        <div class="view-row">
          <span class="label">View</span>
          <div class="control-group" aria-label="Which runtimes to show">
            <button :class="{ active: view === 'best' }" @click="homeView = 'best'">Best</button>
            <button :class="{ active: view === 'avg' }" @click="homeView = 'avg'">Avg</button>
            <button :class="{ active: view === 'all' }" @click="homeView = 'all'">All</button>
            <button
              v-for="f in families"
              :key="f"
              :class="{ active: view === 'family:' + f }"
              @click="homeView = ('family:' + f) as RuntimeView"
            >
              {{ familyLabel(f) }}
            </button>
          </div>
          <span class="view-caption">{{ viewCaption }}</span>
        </div>
        <div class="embedded">
          <LeaderboardChart
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :metric="metric"
            :hide-controls="!detailed.active"
            initial-scale="linear"
          />
        </div>
      </section>

      <section class="card charts" aria-labelledby="charts-title">
        <div class="charts-head">
          <h2 id="charts-title" class="card-title">Performance charts</h2>
          <div class="spacer"></div>
          <div class="control-group" role="tablist" aria-label="Chart">
            <button
              v-for="t in chartTabs"
              :key="t.id"
              role="tab"
              :aria-selected="chartTab === t.id"
              :class="{ active: chartTab === t.id }"
              @click="chartTab = t.id"
            >
              {{ t.label }}
            </button>
          </div>
        </div>
        <div class="embedded">
          <ScalingChart
            v-if="chartTab === 'scaling'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :hide-controls="!detailed.active"
            :metric="metric"
          />
          <SpeedupRatioChart
            v-else-if="chartTab === 'speedup'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :hide-controls="!detailed.active"
            :metric="metric"
          />
          <StageBreakdownCard
            v-else
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :hide-controls="!detailed.active"
          />
        </div>
      </section>

      <template v-if="current">
        <!-- Run history -->
        <section id="run-history" class="card detail-section detail:block hidden">
          <h2 class="card-title">Run history</h2>
          <p class="card-sub">
            How each language's speed changed from one recorded run to the next, as the algorithm
            and its ports were improved. Pick a recorded run to inspect it in the sections below.
          </p>
          <div class="embedded">
            <RunSelector :runs="runs" :selected-id="selectedId" @select="selectedId = $event" />
            <HistoryChart :runs="runs" />
          </div>
        </section>

        <!-- Conformance matrix -->
        <section id="conformance-matrix" class="card detail-section detail:block hidden">
          <h2 class="card-title">
            Conformance matrix
            <span class="pill mono" :class="conformance.ok ? 'ok' : 'bad'">
              {{ conformance.ok ? '✓' : '✗' }} {{ conformance.text }}
            </span>
          </h2>
          <p class="card-sub">
            One row per test case, one column per runtime. Every runtime must return the correct
            factors for every test case; a green cell is a pass, and any other colour is flagged for
            review.
          </p>
          <div class="embedded">
            <div v-if="view === 'avg'" class="card-sub avg-note">
              Avg view: the matrix lists every runtime behind the family averages.
            </div>
            <ConformanceMatrix :run="current" :langs="detailLangs" />
          </div>
        </section>

        <!-- Test vectors -->
        <section id="test-vectors" class="card detail-section detail:block hidden">
          <h2 class="card-title">
            Test vectors
            <span class="pill mono" :class="parityPill.diffs ? 'warn' : 'ok'">
              {{ parityPill.diffs ? '≠' : '✓' }} {{ parityPill.text }}
            </span>
          </h2>
          <p class="card-sub">
            Every test number with its timings and the internal step counts each runtime recorded.
            If two runtimes ever disagreed on those counts, the difference would be highlighted here
            — this is the parity check behind "exact agreement".
          </p>
          <div class="embedded">
            <div v-if="view === 'avg'" class="card-sub avg-note">
              Avg view: the tables list every runtime behind the family averages.
            </div>
            <VectorTable
              :run="current"
              :sweep="activeSweep"
              :langs="detailLangs"
              :initial-source="source === 'cold' ? 'conf' : 'sweep'"
            />
          </div>
        </section>
      </template>
    </template>
  </div>
</template>
