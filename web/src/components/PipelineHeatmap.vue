<script setup lang="ts">
import { computed, ref } from 'vue';
import type { Counters, Run, SweepDoc } from '../metrics';
import { COUNTER_KEYS, COUNTER_LABELS, STAGES, STAGE_LABELS, fmtMs, langColors } from '../metrics';
import { langLabel } from '../runtimes';
import type { Scope } from '../sweepData';
import { HEAT_STOPS, heatColor, heatRows } from '../sweepData';

const props = defineProps<{ run: Run; sweep: SweepDoc | null; langs: string[] }>();

const scope = ref<Scope>(props.sweep ? 'ge12' : 'conf');
const colors = computed(() => langColors(props.langs));

const ceilings = computed(() =>
  Object.entries(props.sweep?.languages ?? {})
    .filter(([name, l]) => props.langs.includes(name) && l.max_digits_solved != null)
    .map(([name, l]) => ({ name, top: l.max_digits_solved as number })),
);

// Exactly three semantic pills. Digits on Max common / Max are gone — Max shows each language at its own ceiling.
const shownPresets = computed<{ id: Scope; label: string; title: string }[]>(() => {
  const out: { id: Scope; label: string; title: string }[] = [];
  if (props.sweep) {
    const who =
      ceilings.value.map((c) => `${langLabel(c.name)} ${c.top}d`).join(' · ') ||
      "each language's ceiling";
    out.push({
      id: 'ge12',
      label: 'Sweep ≥ 12d',
      title: `every solved vector from 12 digits up to each language's ceiling (${who})`,
    });
    out.push({
      id: 'max',
      label: 'Max',
      title: `each language at its own max digits solved under ${props.sweep.timeout_s ?? 20} s: ${who}`,
    });
  }
  out.push({
    id: 'conf',
    label: 'Validation',
    title: `${confCount.value} timed conformance vectors, one cold process each`,
  });
  return out;
});

const confCount = computed(() =>
  Math.max(
    0,
    ...props.langs.map(
      (l) => props.run.languages[l]?.vectors.filter((v) => v.stage_ms).length ?? 0,
    ),
  ),
);
const rows = computed(() => heatRows(scope.value, props.langs, props.run, props.sweep));
const ref0 = computed(() => props.langs[0]);
const atOwnCeiling = computed(() => scope.value === 'max');
const showMaxDigits = computed(() => scope.value === 'ge12' || scope.value === 'max');
const metaHeader = computed(() => (showMaxDigits.value ? 'Max digits' : 'Conformance'));
const maxDigit = computed(() => {
  const vals = rows.value.map((r) => r.to).filter((v): v is number => v != null);
  return vals.length ? Math.max(...vals) : 0;
});
// Continuous scale anchored at 0d = red (0 deg) -> max = emerald green (142 deg).
// Cubic curve keeps small gaps near max (e.g. max - 2) slightly tinted yellow-green rather than red.
function digitBadgeStyle(d: number): Record<string, string> {
  const max = maxDigit.value;
  const ratio = max > 0 ? Math.max(0, Math.min(1, d / max)) : 0;
  const hue = Math.round(Math.pow(ratio, 3) * 142);
  return { '--digit-hue': String(hue) };
}
function digitRankTitle(lang: string, d: number): string {
  const base = `${langLabel(lang)} max digits solved under ${props.sweep?.timeout_s ?? 20} s`;
  const max = maxDigit.value;
  if (max <= 0 || d === max) return `${base} (highest visible)`;
  return `${base} (−${max - d}d behind highest ${max}d)`;
}
function passRatio(lang: string): { pass: number; total: number; ok: boolean } {
  const l = props.run.languages[lang];
  if (!l) return { pass: 0, total: 0, ok: false };
  const pass = l.pass + l.xpass;
  return { pass, total: l.total, ok: pass === l.total && l.fail === 0 && l.timeout === 0 };
}

const scopeText = computed(() => {
  if (scope.value === 'conf')
    return `Validation: the ${confCount.value} timed conformance vectors, one cold process each (includes start-up / JIT)`;
  if (scope.value === 'max') {
    const who = ceilings.value.map((c) => `${langLabel(c.name)} ${c.top}d`).join(' · ');
    return `Each language at its own max digits solved under ${props.sweep?.timeout_s ?? 20} s (${who}) · all solved vectors, no trimming · counters are per-ceiling, not compared across languages`;
  }
  const who = ceilings.value.map((c) => `${langLabel(c.name)} ${c.top}d`).join(' · ');
  return `12d → each language's max solved digit (${who}) · stage time summed over solved vectors · 12–20d buckets drop their fastest + slowest vector (middle 8 of 10)`;
});

function pct(p: number): string {
  return p >= 10 ? p.toFixed(0) + '%' : p >= 0.1 ? p.toFixed(1) + '%' : p > 0 ? '<0.1%' : '0%';
}
function bottleneck(r: (typeof rows.value)[number]) {
  return STAGES.reduce((a, s) => (r.stages[s].pct > r.stages[a].pct ? s : a), STAGES[0]);
}
function cval(r: (typeof rows.value)[number], k: keyof Counters): string {
  const v = r.counters?.[k];
  return v == null ? '—' : Number.isInteger(v) ? v.toLocaleString() : v.toFixed(1);
}
function rangeLabel(r: (typeof rows.value)[number]): string {
  if (!r.vectors || r.from == null || r.to == null) return 'no data';
  if (scope.value === 'max')
    return `${r.raw} vector${r.raw === 1 ? '' : 's'} · ${fmtMs(r.totalMs)} total`;
  if (scope.value === 'ge12') {
    const span = r.from === r.to ? `${r.from}d` : `${r.from}d–${r.to}d`;
    return `${span} · ${r.raw} vec${r.raw === 1 ? '' : 's'} · ${fmtMs(r.totalMs)} total`;
  }
  return r.raw !== r.vectors ? `${r.raw} runs (trimmed ${r.vectors})` : `${r.vectors} vectors`;
}
const legendGradient = computed(
  () =>
    'linear-gradient(90deg, ' +
    Array.from({ length: 21 }, (_, i) => heatColor(i * 5).bg + ' ' + i * 5 + '%').join(', ') +
    ')',
);
function legendPos(p: number): string {
  return Math.sqrt(p / 100) * 100 + '%';
}
</script>

<template>
  <div class="card">
    <div class="row" style="align-items: flex-start">
      <div>
        <div class="card-title">Pipeline bottlenecks, per language</div>
        <div class="card-sub" style="margin: 0 0 4px">
          Share of runtime in each Spec v2 stage — one row per language on one shared heat scale.
        </div>
      </div>
      <div class="spacer"></div>
      <div class="controls scope">
        <span class="label">Scope</span>
        <div class="control-group">
          <button
            v-for="p in shownPresets"
            :key="p.id"
            :class="{ active: scope === p.id }"
            :title="p.title"
            @click="scope = p.id"
          >
            {{ p.label }}
          </button>
        </div>
      </div>
    </div>
    <div class="scope-text mono">{{ scopeText }}</div>

    <div class="heat-scroll">
      <div class="heat">
        <div class="h-head h-lang">language</div>
        <div v-for="(s, i) in STAGES" :key="s" class="h-head">
          <span class="stage-n">{{ i + 1 }}</span
          >{{ STAGE_LABELS[s] }}<span v-if="i < STAGES.length - 1" class="arrow">→</span>
        </div>
        <div class="h-head h-sep">Σ stages</div>
        <div class="h-head h-meta">{{ metaHeader }}</div>
        <div v-for="k in COUNTER_KEYS" :key="k" class="h-head h-ctr">{{ COUNTER_LABELS[k] }}</div>

        <template v-for="r in rows" :key="r.lang">
          <div class="h-lang">
            <span class="dot" :style="{ background: colors[r.lang] }"></span>
            <div>
              <div class="mono lname">{{ langLabel(r.lang) }}</div>
              <div class="lsub mono">{{ rangeLabel(r) }}</div>
            </div>
          </div>
          <template v-if="r.vectors">
            <div
              v-for="s in STAGES"
              :key="s"
              class="h-cell"
              :class="{ top: bottleneck(r) === s }"
              :style="{
                background: heatColor(r.stages[s].pct).bg,
                color: heatColor(r.stages[s].pct).fg,
              }"
              :title="`${langLabel(r.lang)} · ${STAGE_LABELS[s]}: ${fmtMs(r.stages[s].ms)} = ${r.stages[s].pct.toFixed(2)} % of ${fmtMs(r.totalMs)}`"
            >
              <span class="c-pct">{{ pct(r.stages[s].pct) }}</span>
              <span class="c-ms">{{ fmtMs(r.stages[s].ms) }}</span>
              <span class="c-bar"
                ><i
                  :style="{ width: Math.max(r.stages[s].pct, r.stages[s].pct > 0 ? 1.5 : 0) + '%' }"
                ></i
              ></span>
              <span v-if="bottleneck(r) === s" class="c-flag">bottleneck</span>
            </div>
            <div class="h-sum h-sep mono">{{ fmtMs(r.totalMs) }}</div>
            <div class="h-meta mono">
              <template v-if="showMaxDigits">
                <span
                  v-if="r.to != null"
                  class="digit-badge scaled"
                  :style="digitBadgeStyle(r.to)"
                  :title="digitRankTitle(r.lang, r.to)"
                  >{{ r.to }}d</span
                >
                <span v-else class="lsub">—</span>
              </template>
              <template v-else>
                <span
                  class="conf-badge"
                  :class="passRatio(r.lang).ok ? 'ok' : 'bad'"
                  :title="langLabel(r.lang) + ' conformance on the active run'"
                  >{{ passRatio(r.lang).pass }}/{{ passRatio(r.lang).total }}</span
                >
              </template>
            </div>
            <div
              v-for="k in COUNTER_KEYS"
              :key="k"
              class="h-ctr mono"
              :class="{ diff: !atOwnCeiling && r.divergent[k] }"
              :title="
                atOwnCeiling
                  ? `median at ${langLabel(r.lang)}'s own ${r.to}d ceiling`
                  : r.divergent[k]
                    ? `${r.divergent[k]} vector(s) differ from ${langLabel(ref0)} on ${COUNTER_LABELS[k]}`
                    : r.lang === ref0
                      ? 'reference language'
                      : 'identical to ' + langLabel(ref0)
              "
            >
              {{ cval(r, k) }}
              <span v-if="!atOwnCeiling && r.divergent[k]" class="ne">≠{{ r.divergent[k] }}</span>
            </div>
          </template>
          <div v-else class="h-none">
            No timed vectors in this scope: {{ langLabel(r.lang) }} timed out (&gt;
            {{ sweep?.timeout_s ?? 20 }} s per vector) at a lower digit count, so this bucket was
            skipped.
          </div>
        </template>
      </div>
    </div>

    <div class="foot-row">
      <div class="parity">
        <span class="label">{{ atOwnCeiling ? 'Counters' : 'Parity vs ' + langLabel(ref0) }}</span>
        <template v-if="atOwnCeiling">
          <span class="badge none wide"
            >each row is at its own ceiling — counters not compared across languages</span
          >
        </template>
        <template v-else>
          <template v-for="r in rows.filter((x) => x.lang !== ref0)" :key="r.lang">
            <span v-if="!r.vectors" class="badge none">{{ langLabel(r.lang) }} · n/a</span>
            <span v-else-if="r.divergentVectors" class="badge XFAIL wide"
              >{{ langLabel(r.lang) }} · diverges on {{ r.divergentVectors }} vector{{
                r.divergentVectors > 1 ? 's' : ''
              }}:
              {{
                Object.keys(r.divergent)
                  .map((k) => COUNTER_LABELS[k as keyof Counters])
                  .join(', ')
              }}</span
            >
            <span v-else class="badge PASS wide">{{ langLabel(r.lang) }} · exact match</span>
          </template>
          <span class="lsub mono">counters = median over vectors that reached the sieve</span>
        </template>
      </div>
      <div class="scale">
        <span class="label">Share of runtime</span>
        <div class="scale-bar" :style="{ background: legendGradient }">
          <span v-for="p in HEAT_STOPS" :key="p" class="tick" :style="{ left: legendPos(p) }"
            ><i></i>{{ p }}%</span
          >
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.scope {
  gap: 8px;
}
.scope-text {
  font-size: 11.5px;
  color: var(--text-faint);
  margin: 2px 0 14px;
}
.heat-scroll {
  overflow-x: auto;
  padding-bottom: 4px;
}
.heat {
  display: grid;
  gap: 6px;
  align-items: stretch;
}
.h-head {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-dim);
  font-weight: 650;
  padding: 0 2px 4px;
  display: flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}
.h-head .arrow {
  color: var(--text-faint);
  margin-left: auto;
  font-size: 14px;
}
.stage-n {
  display: inline-flex;
  width: 18px;
  height: 18px;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
  align-items: center;
  justify-content: center;
  font-size: 11px;
}
.h-head.h-ctr {
  justify-content: flex-end;
}
.h-sep {
  margin-left: 8px;
}
.h-lang {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-right: 8px;
}
.lname {
  font-size: 14px;
  font-weight: 650;
}
.h-meta {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 0 4px;
  width: 88px;
  box-sizing: border-box;
}
.h-head.h-meta {
  justify-content: flex-end;
}
.digit-badge,
.conf-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 48px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid;
  font-size: 12px;
  font-weight: 700;
  font-family: var(--font-mono);
  background: var(--bg-elev-2);
}
.digit-badge.scaled {
  color: hsl(var(--digit-hue, 142) 78% 64%);
  border-color: hsl(var(--digit-hue, 142) 72% 48% / 0.65);
  background: hsl(var(--digit-hue, 142) 75% 46% / 0.14);
}
[data-theme='light'] .digit-badge.scaled {
  color: hsl(var(--digit-hue, 142) 76% 32%);
  border-color: hsl(var(--digit-hue, 142) 68% 38% / 0.55);
  background: hsl(var(--digit-hue, 142) 72% 44% / 0.13);
}
.conf-badge.ok {
  color: var(--pass);
  border-color: var(--pass);
  background: var(--pass-bg);
}
.conf-badge.bad {
  color: var(--fail);
  border-color: var(--fail);
  background: var(--fail-bg);
}
.lsub {
  font-size: 11px;
  color: var(--text-faint);
}
.heat {
  grid-template-columns: 170px repeat(5, minmax(112px, 1fr)) 92px 88px repeat(4, 68px);
  min-width: 1000px;
}
.h-none {
  grid-column: span 11;
  display: flex;
  align-items: center;
  color: var(--text-faint);
  font-size: 12.5px;
  padding: 0 12px;
  border: 1px dashed var(--border);
  border-radius: 10px;
  min-height: 74px;
}
.h-cell {
  position: relative;
  border-radius: 10px;
  padding: 9px 10px 14px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 1px;
  min-height: 74px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.06);
}
.h-cell.top {
  outline: 2px solid var(--text);
  outline-offset: -2px;
}
.c-pct {
  font-size: 22px;
  font-weight: 750;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}
.c-ms {
  font-size: 11.5px;
  font-family: var(--font-mono);
  opacity: 0.92;
}
.c-bar {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 5px;
  background: rgba(0, 0, 0, 0.28);
}
.c-bar i {
  display: block;
  height: 100%;
  background: currentColor;
  opacity: 0.85;
}
.c-flag {
  position: absolute;
  top: 6px;
  right: 8px;
  font-size: 9.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-weight: 700;
  opacity: 0.9;
}
.h-sum {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  font-size: 13px;
  font-weight: 650;
  padding-right: 2px;
}
.h-ctr {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  font-size: 12.5px;
  padding: 0 6px;
  border-radius: 8px;
  border: 1px solid transparent;
  font-variant-numeric: tabular-nums;
}
.h-ctr.diff {
  color: var(--xfail);
  background: var(--xfail-bg);
  border-color: var(--xfail);
  font-weight: 700;
}
.h-ctr .ne {
  font-size: 10px;
}
.foot-row {
  display: flex;
  gap: 24px;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  margin-top: 16px;
}
.parity {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.badge.wide {
  padding: 3px 10px;
}
.scale {
  min-width: 320px;
  flex: 0 1 420px;
}
.scale-bar {
  position: relative;
  height: 12px;
  border-radius: 6px;
  margin: 6px 0 22px;
}
.tick {
  position: absolute;
  top: 14px;
  transform: translateX(-50%);
  font-size: 10px;
  color: var(--text-faint);
  font-family: var(--font-mono);
  white-space: nowrap;
}
.tick i {
  position: absolute;
  left: 50%;
  top: -6px;
  width: 1px;
  height: 5px;
  background: var(--text-faint);
}
</style>
