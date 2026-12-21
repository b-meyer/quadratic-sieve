<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, nextTick, onMounted, ref, watch, watchEffect } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import HistoryChart from '@/components/charts/HistoryChart.vue';
import ScalingChart from '@/components/charts/ScalingChart.vue';
import SpeedupRatioChart from '@/components/charts/SpeedupRatioChart.vue';
import ConformanceMatrix from '@/components/ConformanceMatrix.vue';
import LeaderboardChart from '@/components/LeaderboardChart.vue';
import RunSelector from '@/components/RunSelector.vue';
import StageBreakdownCard from '@/components/StageBreakdownCard.vue';
import VectorTable from '@/components/VectorTable.vue';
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
import type { Metric, Sample, Source } from '@/sweepData';
import { countedFromRun, countedFromSweep, geomean, parity, samplesFor } from '@/sweepData';
import { useMetrics } from '@/useData';
import { setDetailedMode, useDetailedMode } from '@/useDetailedMode';

const { runs, loading, error, loadMetrics, sweep, loadSweep, quickSweep, loadQuickSweep } =
  useMetrics();

const { detailed } = useDetailedMode();
const route = useRoute();
const router = useRouter();

// Benchmark source / timing metric / selected run: only changeable in Detailed mode; the simple
// preset is Full sweep (falling back to Quick bench, then Conformance), inner time, latest run.
type SourcePick = 'full' | 'quick' | 'cold';
const picked = ref<SourcePick | null>(null);
const source = computed<SourcePick>(() => {
  const p = detailed.value ? picked.value : null;
  if ((p === 'full' && sweep.value) || (p === 'quick' && quickSweep.value) || p === 'cold')
    return p;
  return sweep.value ? 'full' : quickSweep.value ? 'quick' : 'cold';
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

const latest = computed(() => (runs.value.length ? runs.value[runs.value.length - 1] : null));
const current = computed(() =>
  detailed.value && selectedId.value
    ? (runs.value.find((r) => r.id === selectedId.value) ?? latest.value)
    : latest.value,
);
/**
 * The warm sweep behind the widgets: Quick bench file for "quick", metrics/sweep.json otherwise.
 */
const activeSweep = computed(() =>
  source.value === 'quick' ? quickSweep.value : (sweep.value ?? quickSweep.value),
);

const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep.value, quickSweep.value])
    for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
watchEffect(() => registerMeta(runs.value, activeSweep.value));

const families = computed(() => allFamilies(allLangs.value));
const hasData = computed(() => allLangs.value.length > 0 && !!kpiSweep.value);

/**
 * Inner-time samples per runtime from the warm sweep (the same timings the Diagnostics leaderboard
 * ranks by).
 */
const kpiSweep = computed(() => sweep.value ?? quickSweep.value);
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
const scoreOf = (n: string) => scored.value.find((s) => s.name === n)?.g ?? NaN;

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
    const scored = members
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
    const pick = scored[0]?.n ?? familyRepresentative(allLangs.value, f);
    if (pick) out[f] = pick;
  }
  return out;
});

const bestOf = (f: string) => bestByFamily.value[f] ?? null;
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
  if (view.value === 'all') return 'Showing every runtime that was tested.';
  if (view.value === 'avg') return 'Showing one line per language, averaged across its runtimes.';
  if (view.value.startsWith('family:'))
    return 'Showing every ' + familyLabel(view.value.slice(7)) + ' runtime side by side.';
  return 'Showing the fastest runtime of each language.';
});

type ChartTab = 'scaling' | 'speedup' | 'timings';
const chartTab = ref<ChartTab>('scaling');
const chartTabs: { id: ChartTab; label: string; caption: string }[] = [
  {
    id: 'scaling',
    label: 'Scaling',
    caption:
      'How the time to factor a number grows as the number gets more digits. Lower lines are faster; a line that climbs steeply slows down quickly on bigger numbers.',
  },
  {
    id: 'speedup',
    label: 'Performance',
    caption:
      "Each runtime's time divided by the fastest runtime's time, for each number size. A flat line near 1× keeps pace with the leader at every size.",
  },
  {
    id: 'timings',
    label: 'Timings',
    caption:
      'Where each runtime spends its time inside the algorithm, split across its main stages. It shows which step dominates for each language.',
  },
];
const chartCaption = computed(() => chartTabs.find((t) => t.id === chartTab.value)?.caption ?? '');

// --- Detailed mode: status strip ------------------------------------------------------------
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
    const span = anchors.length ? ' (' + anchors[0] + '–' + anchors[anchors.length - 1] + 'd)' : '';
    return {
      text:
        'Quick bench · ' +
        solved +
        ' solved · ' +
        anchors.length +
        ' anchor' +
        (anchors.length === 1 ? '' : 's') +
        span,
      title: 'anchors ' + anchors.join(', ') + 'd · ' + (sw.timeout_s ?? '?') + ' s cutoff',
    };
  }
  return {
    text: name + ' · ' + solved + (top != null ? ' up to ' + top + 'd' : ''),
    title:
      (sw.seeds?.length ? sw.seeds.length + ' seeds · ' : '') +
      (sw.timeout_s ?? '?') +
      ' s cutoff · ' +
      (sw.recorded_at ? fmtDate(sw.recorded_at) : ''),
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
watch(detailed, (on) => {
  if (on) return;
  picked.value = null;
  metric.value = 'inner';
  homeView.value = 'best';
  selectedId.value = null;
  chartTab.value = 'scaling';
});

// Links such as /?detailed=1#run-history (Logs "view in Metrics", old #metrics / /diagnostics
// links) open Home in Detailed mode.
watch(
  () => route.query.detailed,
  (v) => {
    if (v !== '1') return;
    setDetailedMode(true);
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

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
});
</script>

<template>
  <div class="home">
    <section class="hero">
      <p class="eyebrow">Technical White Paper · Agentic Algorithm Adaptation &amp; Testing</p>
      <h1>QSP — Quadratic Sieve Portable</h1>
      <p class="lede">
        QSP shows what agentic software workflows can do with a hard, compute-heavy algorithm: the
        Quadratic Sieve, which splits large numbers into their prime factors, was adapted faithfully
        and identically across
        <template v-if="hasData"
          >{{ families.length }} programming language families and
          {{ allLangs.length }} runtimes</template
        ><template v-else>many programming language families and runtimes</template>. Automated
        conformance and parity testing verifies that every runtime carries out the exact same
        mathematical steps, so IT teams can compare real language and runtime performance
        apples-to-apples.
      </p>
      <div class="ctas">
        <RouterLink to="/algorithm" class="btn primary"
          >Read the algorithm walkthrough →</RouterLink
        >
        <button v-if="!detailed" class="btn" @click="setDetailedMode(true)">
          Enable detailed mode
        </button>
        <RouterLink v-else to="/log" class="btn">View milestone logs →</RouterLink>
      </div>
    </section>

    <div v-if="loading" class="card empty">Loading the latest results…</div>
    <div v-else-if="!hasData" class="card empty">
      Results are not available right now{{ error ? ' (' + error + ')' : '' }}.
    </div>

    <template v-else>
      <div v-if="detailed && current" class="status-strip card">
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
          @click="scrollToSection('conformance-matrix')"
        >
          {{ conformance.ok ? '✓' : '✗' }} {{ conformance.text }}
        </button>
        <button
          class="pill mono"
          :class="parityPill.diffs ? 'warn' : 'ok'"
          :title="parityPill.title"
          @click="scrollToSection('test-vectors')"
        >
          {{ parityPill.diffs ? '≠' : '✓' }} {{ parityPill.text }}
        </button>
        <span
          class="pill mono"
          :title="
            stripLangs.length +
            ' of ' +
            targetsTotal +
            ' registered runtimes are visible in this view'
          "
          ><template v-if="view === 'avg'"
            >{{ chartLangs.length }} famil{{ chartLangs.length === 1 ? 'y' : 'ies' }} · avg of
            {{ detailLangs.length }} runtimes</template
          ><template v-else
            >{{ chartLangs.length }} runtime{{ chartLangs.length === 1 ? '' : 's'
            }}<template v-if="chartLangs.length !== targetsTotal">
              of {{ targetsTotal }}</template
            ></template
          ></span
        >
        <span class="spacer"></span>
        <span class="mono run-meta" :title="current.git_subject ?? ''"
          >run {{ shortCommit(current.git_commit) }} · {{ fmtDate(current.recorded_at) }}</span
        >
      </div>

      <section class="kpis" aria-label="Headline results">
        <div class="card kpi">
          <div class="kpi-label">Languages &amp; Runtimes</div>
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
          <div class="kpi-label">Largest Numbers Factored</div>
          <div class="kpi-value">
            <template v-if="largest">Up to {{ largest.digits }} digits</template
            ><template v-else>—</template>
          </div>
          <div class="kpi-note" v-if="largest">Across {{ largest.vectors }} test numbers</div>
        </div>
        <div class="card kpi">
          <div class="kpi-label">Exact Agreement</div>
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
        <div class="charts-head">
          <h2 id="board-title" class="card-title">Leaderboard</h2>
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
        <div v-if="detailed" class="view-row detail-controls">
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
            <button :class="{ active: metric === 'inner' }" @click="metric = 'inner'">Inner</button>
            <button :class="{ active: metric === 'wall' }" @click="metric = 'wall'">Wall</button>
          </div>
        </div>
        <p class="card-sub chart-caption">
          Runtimes ranked from fastest to slowest by typical time to factor one test number (12+
          digits). 1.00× is the fastest; 2.00× means twice as long. The View choice also applies to
          the charts below.
        </p>
        <div class="embedded">
          <LeaderboardChart
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :metric="metric"
            :hide-controls="!detailed"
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
        <p class="card-sub chart-caption">{{ chartCaption }}</p>
        <div class="embedded">
          <ScalingChart
            v-if="chartTab === 'scaling'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :metric="metric"
          />
          <SpeedupRatioChart
            v-else-if="chartTab === 'speedup'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
            :metric="metric"
          />
          <StageBreakdownCard
            v-else
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            :source="chartSource"
          />
        </div>
      </section>

      <template v-if="detailed && current">
        <!-- Run history -->
        <section id="run-history" class="card detail">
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
        <section id="conformance-matrix" class="card detail">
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
        <section id="test-vectors" class="card detail">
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

    <section class="explore" aria-labelledby="explore-title">
      <h2 id="explore-title" class="card-title">Explore the rest of QSP</h2>
      <div class="explore-grid">
        <RouterLink to="/algorithm" class="card xcard">
          <span class="x-title">Algorithm →</span>
          <span class="x-text">The full white-paper walkthrough of the math and architecture.</span>
        </RouterLink>
        <RouterLink to="/log" class="card xcard">
          <span class="x-title">Logs →</span>
          <span class="x-text"
            >The complete milestone history of algorithm upgrades and language ports.</span
          >
        </RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.btn {
  cursor: pointer;
  font: inherit;
}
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
.detail-controls .source-switch {
  border-color: var(--accent);
}
.detail {
  scroll-margin-top: calc(var(--nav-h, 0px) + 80px);
}
.detail > .card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 0;
  font-size: 18px;
}
.detail > .card-sub {
  margin: 4px 0 12px;
  color: var(--text-dim);
}
.detail .embedded :deep(h1) {
  display: none;
}
.home {
  display: flex;
  flex-direction: column;
  gap: 22px;
}
.hero {
  padding: 28px 4px 6px;
  max-width: 820px;
}
.eyebrow {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--accent);
}
.hero h1 {
  margin: 0 0 12px;
  font-size: clamp(28px, 4.2vw, 42px);
  line-height: 1.1;
  letter-spacing: -0.025em;
}
.lede {
  margin: 0 0 20px;
  font-size: 17px;
  line-height: 1.55;
  color: var(--text-dim);
}
.ctas {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.btn {
  display: inline-flex;
  align-items: center;
  padding: 9px 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg-elev);
  color: var(--text);
  font-weight: 600;
  text-decoration: none;
}
.btn:hover {
  border-color: var(--accent);
}
.btn.primary {
  background: var(--accent);
  border-color: var(--accent);
  color: var(--bg);
}

.kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
.kpi {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.kpi-label {
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--text-faint);
}
.kpi-value {
  font-size: 22px;
  font-weight: 750;
  letter-spacing: -0.02em;
  line-height: 1.2;
}
.kpi-value.good {
  color: var(--pass);
}
.kpi {
  min-height: 128px;
}
.kpi-note {
  font-size: 13px;
  line-height: 1.45;
  color: var(--text-dim);
  min-height: calc(2 * 1.45em);
}

.board h2,
.explore h2 {
  margin: 0;
  font-size: 18px;
}
.board .card-sub {
  margin-top: 4px;
}
.rows {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.row-item {
  display: grid;
  grid-template-columns: 22px 12px minmax(170px, 240px) minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
}
.rank {
  font-variant-numeric: tabular-nums;
  color: var(--text-faint);
  font-size: 13px;
}
.swatch {
  width: 12px;
  height: 12px;
  border-radius: 4px;
}
.fam {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.fam-name {
  font-weight: 700;
}
.fam-sub {
  font-size: 12.5px;
  color: var(--text-dim);
}
.bar-wrap {
  height: 14px;
  border-radius: 7px;
  background: var(--bg-elev);
  overflow: hidden;
}
.bar {
  display: block;
  height: 100%;
  border-radius: 7px;
}
.nums {
  display: grid;
  grid-template-columns: 72px 52px 110px;
  gap: 8px;
  align-items: baseline;
  font-variant-numeric: tabular-nums;
  text-align: right;
}
.time {
  font-weight: 650;
}
.mult {
  color: var(--text-dim);
}
.mult.lead {
  color: var(--accent);
  font-weight: 700;
}
.typical {
  font-size: 12px;
  color: var(--text-faint);
}

.explore-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 12px;
}
.xcard {
  display: flex;
  flex-direction: column;
  gap: 6px;
  text-decoration: none;
  color: var(--text);
  transition: border-color 0.15s;
}
.xcard:hover {
  border-color: var(--accent);
}
.charts-head,
.view-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.charts h2 {
  margin: 0;
  font-size: 18px;
}
.view-row {
  margin-top: 12px;
}
.view-row .label {
  font-size: 12px;
  font-weight: 650;
  color: var(--text-dim);
}
.view-caption {
  font-size: 12.5px;
  color: var(--text-dim);
}
.chart-caption {
  margin: 10px 0 12px;
  color: var(--text-dim);
}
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

.x-title {
  font-weight: 700;
  color: var(--accent);
}
.x-text {
  font-size: 13.5px;
  line-height: 1.5;
  color: var(--text-dim);
}

@media (max-width: 900px) {
  .kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .row-item {
    grid-template-columns: 22px 12px minmax(0, 1fr) auto;
  }
  .bar-wrap {
    grid-column: 3 / -1;
  }
}
@media (max-width: 640px) {
  .kpis,
  .explore-grid {
    grid-template-columns: 1fr;
  }
  .nums {
    grid-template-columns: auto auto;
  }
  .typical {
    grid-column: 1 / -1;
  }
}
</style>
