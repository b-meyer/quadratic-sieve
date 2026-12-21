<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, onMounted, watchEffect } from 'vue';
import { fmtRatio, langNames } from '@/metrics';
import {
  allFamilies,
  colorFor,
  familyLabel,
  familyMembers,
  familyRepresentative,
  langLabel,
  registerMeta,
} from '@/runtimes';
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
        'QSP factors large numbers with one Quadratic Sieve algorithm ported identically across 6 programming languages and dozens of runtimes, so their speed can be compared apples-to-apples.',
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
 * Inner-time samples per runtime from the warm sweep (the same timings the operator leaderboard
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
 * Plain duration, always in ms / s regardless of the operator unit toggle.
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

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
});
</script>

<template>
  <div class="home">
    <section class="hero">
      <p class="eyebrow">Multi-language factoring benchmark</p>
      <h1>QSP — Quadratic Sieve Portable</h1>
      <p class="lede">
        QSP splits large numbers into the two prime numbers that multiply to make them — the same
        math that protects RSA encryption. It runs the exact same Quadratic Sieve algorithm, ported
        identically to
        <template v-if="hasData"
          >{{ families.length }} programming languages and {{ allLangs.length }} runtimes</template
        ><template v-else>many programming languages and runtimes</template>, so you can compare
        pure language and runtime speed apples-to-apples.
      </p>
      <div class="ctas">
        <RouterLink to="/algorithm" class="btn primary">See how the algorithm works →</RouterLink>
        <RouterLink to="/diagnostics" class="btn">Open operator diagnostics →</RouterLink>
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
          <div class="kpi-note">Same algorithm, zero shortcuts</div>
        </div>
        <div class="card kpi">
          <div class="kpi-label">Fastest Runtime</div>
          <div class="kpi-value">{{ fastest ? langLabel(fastest.name) : '—' }}</div>
          <div class="kpi-note" v-if="fastest">
            {{ fmtDur(fastest.g) }} typical time per number<template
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
              >{{ agreement.perPass }}/{{ agreement.perTarget }} verified tests ·
              {{ agreement.diffs }} difference{{ agreement.diffs === 1 ? '' : 's' }}<br /></template
            >Every language takes the exact same mathematical steps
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
    </template>

    <section class="explore" aria-labelledby="explore-title">
      <h2 id="explore-title" class="card-title">Explore the rest of QSP</h2>
      <div class="explore-grid">
        <RouterLink to="/algorithm" class="card xcard">
          <span class="x-title">Algorithm →</span>
          <span class="x-text"
            >An interactive visual walkthrough of how factoring without dividing works.</span
          >
        </RouterLink>
        <RouterLink to="/diagnostics" class="card xcard">
          <span class="x-title">Diagnostics →</span>
          <span class="x-text"
            >The full operator dashboard: scaling curves, stage timings, the conformance matrix and
            run history.</span
          >
        </RouterLink>
        <RouterLink to="/log" class="card xcard">
          <span class="x-title">Logs →</span>
          <span class="x-text">A milestone timeline of algorithm upgrades and language ports.</span>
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
.kpi-note {
  font-size: 13px;
  line-height: 1.45;
  color: var(--text-dim);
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
