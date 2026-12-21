<script setup lang="ts">
import { computed } from 'vue';
import type { Run, SweepDoc } from '../metrics';
import { fmtMs, fmtRatio, langColors } from '../metrics';
import { langLabel } from '../runtimes';
import {
  countedFromRun,
  countedFromSweep,
  fmtDiff,
  geomean,
  parity,
  samplesFor,
} from '../sweepData';

const props = defineProps<{ run: Run; sweep: SweepDoc | null; langs: string[] }>();

// Targets of the active runtime view (Latest per language / All runtimes / one family) present in the run or sweep.
const names = computed(() =>
  props.langs.filter((n) => props.run.languages[n] || props.sweep?.languages[n]),
);
const colors = computed(() => langColors(names.value));

// 1. Conformance per language.
const conformance = computed(() =>
  names.value
    .filter((n) => props.run.languages[n])
    .map((n) => {
      const l = props.run.languages[n];
      return {
        name: n,
        pass: l.pass + l.xpass,
        total: l.total,
        bad: l.fail + l.timeout + l.xfail,
        version: l.version,
      };
    }),
);
const allPass = computed(() => conformance.value.every((c) => c.pass === c.total));

// 2. Warm sweep speed: geometric mean of inner time over >= 12-digit vectors every language solved.
const speed = computed(() => {
  const sw = props.sweep;
  if (!sw) return null;
  const langs = names.value.filter((n) => sw.languages[n]);
  if (langs.length < 2) return null;
  const data = samplesFor('warm', langs, null, sw);
  const common = langs
    .map((l) => new Set(data[l].filter((s) => s.digits >= 12).map((s) => s.id)))
    .reduce((a, b) => new Set([...a].filter((x) => b.has(x))));
  if (!common.size) return null;
  const gm = langs
    .map((l) => ({
      name: l,
      gm: geomean(data[l].filter((s) => common.has(s.id)).map((s) => s.inner)),
    }))
    .sort((a, b) => a.gm - b.gm);
  const lead = gm[0];
  const digits = data[langs[0]].filter((s) => common.has(s.id)).map((s) => s.digits);
  return {
    lead: lead.name,
    vectors: common.size,
    from: Math.min(...digits),
    to: Math.max(...digits),
    others: gm.slice(1).map((g) => ({ name: g.name, ratio: g.gm / lead.gm, gm: g.gm })),
    leadGm: lead.gm,
  };
});

const largest = computed(() =>
  names.value
    .filter((n) => props.sweep?.languages[n])
    .map((n) => {
      const l = props.sweep!.languages[n];
      const ok = l.vectors.filter((v) => v.status === 'ok');
      const top = ok.reduce<(typeof ok)[number] | null>(
        (a, v) => (!a || v.digits > a.digits ? v : a),
        null,
      );
      return { name: n, digits: l.max_digits_solved, cutoff: l.cutoff_digits, n: top?.n ?? null };
    }),
);

// 3. Algorithmic parity on sweep + conformance vectors.
const parityInfo = computed(() => {
  const sweepP = parity(countedFromSweep(props.sweep, names.value), names.value);
  const runP = parity(countedFromRun(props.run, names.value), names.value);
  const diffs = [...sweepP.diffs, ...runP.diffs];
  return {
    sweep: sweepP.compared,
    conf: runP.compared,
    diffs,
    compared: sweepP.compared + runP.compared,
  };
});
</script>

<template>
  <div class="kpi-grid">
    <div class="card kpi">
      <div class="label">Conformance · spec v{{ run.spec_version ?? '?' }}</div>
      <div class="kpi-lines">
        <div v-for="c in conformance" :key="c.name" class="kpi-line">
          <span class="dot" :style="{ background: colors[c.name] }"></span>
          <span class="mono lname">{{ langLabel(c.name) }}</span>
          <span
            class="kpi-num"
            :style="{ color: c.pass === c.total ? 'var(--pass)' : 'var(--fail)' }"
            >{{ c.pass }}/{{ c.total }}</span
          >
          <span class="badge" :class="c.pass === c.total ? 'PASS' : 'FAIL'">{{
            c.pass === c.total ? 'PASS' : c.bad + ' BAD'
          }}</span>
        </div>
      </div>
      <div class="kpi-sub mono">
        {{ allPass ? 'all vectors real PASS · 0 xfail · 0 timeout' : 'see Conformance below' }}
      </div>
    </div>

    <div class="card kpi">
      <div class="label">
        {{ sweep?.mode === 'quick' ? 'Quick bench' : 'Warm sweep' }} · geometric mean, ≥ 12 d
      </div>
      <template v-if="speed">
        <div class="kpi-big" :style="{ color: colors[speed.lead] }">
          {{ fmtRatio(speed.others[0].ratio) }}
        </div>
        <div class="kpi-sub">
          <b class="mono" :style="{ color: colors[speed.lead] }">{{ langLabel(speed.lead) }}</b> is
          faster than
          <template v-for="(o, i) in speed.others" :key="o.name"
            ><span v-if="i">,&nbsp;</span><span class="mono">{{ langLabel(o.name) }}</span
            >&nbsp;({{ fmtRatio(o.ratio) }})</template
          >
        </div>
        <div class="kpi-sub mono">
          geomean per vector: {{ langLabel(speed.lead) }} {{ fmtMs(speed.leadGm)
          }}<template v-for="o in speed.others" :key="o.name">
            · {{ langLabel(o.name) }} {{ fmtMs(o.gm) }}</template
          >
        </div>
        <div class="kpi-sub mono">
          {{ speed.vectors }} vectors · {{ speed.from }}–{{ speed.to }} digits · inner time · all
          vectors, untrimmed
        </div>
      </template>
      <div v-else class="kpi-big" style="color: var(--text-faint)">—</div>
      <div v-if="largest.length" class="kpi-lines small">
        <div class="label" style="margin-top: 10px">
          Largest N solved ≤ {{ sweep?.timeout_s ?? 20 }} s
        </div>
        <div v-for="l in largest" :key="l.name" class="kpi-line" :title="l.n ?? ''">
          <span class="dot" :style="{ background: colors[l.name] }"></span>
          <span class="mono lname">{{ langLabel(l.name) }}</span>
          <span class="kpi-num sm">{{ l.digits ?? '—' }} digits</span>
          <span v-if="l.cutoff" class="badge TIMEOUT wide">timed out at {{ l.cutoff }}d</span>
          <span v-else class="badge PASS wide">no cutoff</span>
        </div>
      </div>
    </div>

    <div class="card kpi">
      <div class="label">Algorithmic parity · B, |FB|, M, deps</div>
      <div
        v-if="parityInfo.compared"
        class="kpi-big"
        :style="{ color: parityInfo.diffs.length ? 'var(--xfail)' : 'var(--pass)' }"
      >
        {{
          parityInfo.diffs.length
            ? parityInfo.diffs.length + (parityInfo.diffs.length === 1 ? ' diff' : ' diffs')
            : 'Exact match'
        }}
      </div>
      <div v-else class="kpi-big" style="color: var(--text-faint)">—</div>
      <div class="kpi-sub mono">
        {{ parityInfo.compared }} vectors compared ({{ parityInfo.sweep }} sweep +
        {{ parityInfo.conf }} conformance)
      </div>
      <div class="kpi-sub" v-if="!parityInfo.diffs.length && parityInfo.compared">
        every language ran the same algorithm: identical bound, factor base, relations and
        dependency tests
      </div>
      <div v-for="d in parityInfo.diffs.slice(0, 3)" :key="d.id + d.lang" class="diff mono">
        <span class="badge XFAIL">≠</span> {{ d.id }} · {{ langLabel(d.lang) }} vs
        {{ langLabel(d.ref) }}: {{ fmtDiff(d) }}
      </div>
      <div v-if="parityInfo.diffs.length > 3" class="kpi-sub mono">
        + {{ parityInfo.diffs.length - 3 }} more
      </div>
    </div>
  </div>
</template>

<style scoped>
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px;
}
.kpi {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.kpi-big {
  font-size: 34px;
  font-weight: 750;
  letter-spacing: -0.02em;
  margin: 4px 0 2px;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}
.kpi-sub {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
  color: var(--text-dim);
  font-size: 12px;
}
.kpi-lines {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 8px 0 6px;
}
.kpi-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.lname {
  min-width: 64px;
  font-size: 13px;
  white-space: nowrap;
}
.kpi-num {
  font-size: 26px;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  flex: 1;
}
.kpi-num.sm {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: 0;
}
.kpi-lines.small {
  margin-top: 0;
  gap: 4px;
}
.diff {
  font-size: 11.5px;
  color: var(--text-dim);
  margin-top: 4px;
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: wrap;
}
.diff .badge {
  min-width: 0;
  padding: 1px 7px;
}
.badge.wide {
  padding: 2px 10px;
}
</style>
