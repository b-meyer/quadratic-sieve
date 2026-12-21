<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, onMounted, ref, watchEffect } from 'vue';
import ScalingChart from '@/components/charts/ScalingChart.vue';
import SpeedupRatioChart from '@/components/charts/SpeedupRatioChart.vue';
import LeaderboardChart from '@/components/LeaderboardChart.vue';
import StageBreakdownCard from '@/components/StageBreakdownCard.vue';
import { fmtRatio, langNames } from '@/metrics';
import {
  allFamilies,
  colorFor,
  familyLabel,
  familyMembers,
  familyRepresentative,
  langLabel,
  registerMeta,
  visibleLangs,
} from '@/runtimes';
import type { RuntimeView } from '@/runtimes';
import type { Sample } from '@/sweepData';
import { countedFromRun, countedFromSweep, geomean, parity, samplesFor } from '@/sweepData';
import { useMetrics } from '@/useData';

const { runs, loading, error, loadMetrics, sweep, loadSweep, quickSweep, loadQuickSweep } =
  useMetrics();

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

const current = computed(() => (runs.value.length ? runs.value[runs.value.length - 1] : null));
/**
 * Warm full sweep when recorded, else the quick bench.
 */
const activeSweep = computed(() => sweep.value ?? quickSweep.value);

const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep.value, quickSweep.value])
    for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
watchEffect(() => registerMeta(runs.value, activeSweep.value));

const families = computed(() => allFamilies(allLangs.value));
const hasData = computed(() => allLangs.value.length > 0 && !!activeSweep.value);

/**
 * Inner-time samples per runtime from the warm sweep (the same timings the Diagnostics leaderboard
 * ranks by).
 */
const samples = computed<Record<string, Sample[]>>(() =>
  activeSweep.value ? samplesFor('warm', allLangs.value, current.value, activeSweep.value) : {},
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
const maxFamilyMs = computed(() =>
  Math.max(0, ...familyRows.value.map((r) => (Number.isFinite(r.bestMs) ? r.bestMs : 0))),
);

/**
 * Slowest of the per-family fastest runtimes: the family-to-family spread a visitor compares.
 */
const slowestFamilyBest = computed(() => {
  const rows = familyRows.value.filter((r) => Number.isFinite(r.bestMs));
  return rows.length ? rows[rows.length - 1] : null;
});

const largest = computed(() => {
  const sw = activeSweep.value;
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
  const run = current.value;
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
  const a = parity(countedFromSweep(activeSweep.value, ls), ls);
  const b = parity(countedFromRun(run, ls), ls);
  const diffs = a.diffs.length + b.diffs.length;
  const pct = perTarget ? Math.round((perPass / perTarget) * 100) : 0;
  return { perTarget, perPass, allOk, diffs, pct, compared: a.compared + b.compared };
});

// --- Leaderboard + charts: View pills (local to Home, default Best) ---------------------------
const homeView = ref<RuntimeView>('best');
const view = computed<RuntimeView>(() => {
  const v = homeView.value;
  return v.startsWith('family:') && !families.value.includes(v.slice(7)) ? 'best' : v;
});

/**
 * Fastest runtime of each family by geometric-mean inner time (same rule as Diagnostics "Best").
 */
const bestByFamily = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {};
  for (const f of families.value) {
    const members = familyMembers(allLangs.value, f)
      .map((n) => ({ n, g: scoreOf(n) }))
      .filter((m) => Number.isFinite(m.g))
      .sort((a, b) => a.g - b.g);
    const pick = members[0]?.n ?? familyRepresentative(allLangs.value, f);
    if (pick) out[f] = pick;
  }
  return out;
});
const bestOf = (f: string) => bestByFamily.value[f] ?? null;
/**
 * Series shown in the leaderboard and the three charts for the selected view.
 */
const chartLangs = computed(() => visibleLangs(allLangs.value, view.value, bestOf));
const viewCaption = computed(() => {
  if (view.value === 'all') return 'Showing every runtime that was tested.';
  if (view.value === 'avg') return 'Showing one line per language, averaged across its runtimes.';
  if (view.value.startsWith('family:'))
    return 'Showing every ' + familyLabel(view.value.slice(7)) + ' runtime side by side.';
  return 'Showing the fastest runtime of each language.';
});

type ChartTab = 'leaderboard' | 'scaling' | 'speedup' | 'timings';
const chartTab = ref<ChartTab>('leaderboard');
const chartTabs: { id: ChartTab; label: string; caption: string }[] = [
  {
    id: 'leaderboard',
    label: 'Leaderboard',
    caption:
      'Ranks the selected runtimes from fastest to slowest by typical time to factor one test number. 1.00× is the fastest; 2.00× means twice as long.',
  },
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
        <RouterLink to="/diagnostics" class="btn">Inspect testing &amp; diagnostics →</RouterLink>
      </div>
    </section>

    <div v-if="loading" class="card empty">Loading the latest results…</div>
    <div v-else-if="!hasData" class="card empty">
      Results are not available right now{{ error ? ' (' + error + ')' : '' }}.
    </div>

    <template v-else>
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
        <h2 id="board-title" class="card-title">How the languages compare</h2>
        <p class="card-sub">
          Each language's fastest runtime, ranked by typical time to factor one test number (12+
          digits). Shorter time is faster; the bar shows time relative to the slowest language.
        </p>
        <ol class="rows">
          <li v-for="(r, i) in familyRows" :key="r.family" class="row-item">
            <span class="rank">{{ i + 1 }}</span>
            <span class="swatch" :style="{ background: r.color }"></span>
            <span class="fam">
              <span class="fam-name">{{ r.label }}</span>
              <span class="fam-sub"
                >Fastest: {{ r.bestLabel }} · {{ r.count }} runtime{{
                  r.count === 1 ? '' : 's'
                }}
                tested</span
              >
            </span>
            <span class="bar-wrap" aria-hidden="true">
              <span
                class="bar"
                :style="{
                  width:
                    (maxFamilyMs && Number.isFinite(r.bestMs)
                      ? Math.max(2, (r.bestMs / maxFamilyMs) * 100)
                      : 0) + '%',
                  background: r.color,
                }"
              ></span>
            </span>
            <span class="nums">
              <span class="time">{{ fmtDur(r.bestMs) }}</span>
              <span class="mult" :class="{ lead: i === 0 }">{{
                Number.isFinite(r.ratio) ? fmtRatio(r.ratio) : '—'
              }}</span>
              <span class="typical">typical {{ fmtDur(r.typicalMs) }}</span>
            </span>
          </li>
        </ol>
      </section>

      <section class="card charts" aria-labelledby="charts-title">
        <div class="charts-head">
          <h2 id="charts-title" class="card-title">Leaderboard &amp; performance charts</h2>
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
        <p class="card-sub chart-caption">{{ chartCaption }}</p>
        <div class="embedded">
          <LeaderboardChart
            v-if="chartTab === 'leaderboard'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            source="warm"
            metric="inner"
          />
          <ScalingChart
            v-else-if="chartTab === 'scaling'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            source="warm"
            metric="inner"
          />
          <SpeedupRatioChart
            v-else-if="chartTab === 'speedup'"
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            source="warm"
            metric="inner"
          />
          <StageBreakdownCard
            v-else
            :run="current"
            :sweep="activeSweep"
            :langs="chartLangs"
            source="warm"
          />
        </div>
      </section>
    </template>

    <section class="explore" aria-labelledby="explore-title">
      <h2 id="explore-title" class="card-title">Explore the rest of QSP</h2>
      <div class="explore-grid">
        <RouterLink to="/algorithm" class="card xcard">
          <span class="x-title">Algorithm →</span>
          <span class="x-text">The full white-paper walkthrough of the math and architecture.</span>
        </RouterLink>
        <RouterLink to="/diagnostics" class="card xcard">
          <span class="x-title">Diagnostics →</span>
          <span class="x-text"
            >Full test vectors, the conformance matrix, run history and benchmark controls.</span
          >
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
  grid-template-columns: repeat(3, minmax(0, 1fr));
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
