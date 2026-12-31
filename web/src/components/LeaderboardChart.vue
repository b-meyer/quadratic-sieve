<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { fmtMem } from '../lib/maxData';
import type { Run, SweepDoc } from '../metrics';
import { fmtRatio, langColors } from '../metrics';
import { isAvgKey, langLabel } from '../runtimes';
import type { Metric, Sample, Source } from '../sweepData';
import {
  CI_LABEL,
  attemptedFor,
  geomean,
  median,
  medianOf,
  recordedBuckets,
  reducedRepeats,
  reducedRepeatsNote,
  samplesFor,
  trimSamples,
} from '../sweepData';
import { fmtAuto, fmtCi, fmtPct } from '../units';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  source: Source;
  metric: Metric;
  /**
   * Hide the digit-slice and Log/Linear toggles (Home): the leaderboard is fixed to the geomean
   * slice and `initialScale`.
   */
  hideControls?: boolean;
  /**
   * Initial bar scale (default log).
   */
  initialScale?: 'log' | 'linear';
}>();

type Slice = 'geo' | number;
const picked = ref<Slice | null>(null);
const scale = ref<'log' | 'linear'>(props.initialScale ?? 'log');

const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const val = (s: Sample) => (props.metric === 'inner' ? s.inner : s.wall);
const tiers = computed(() => (props.source === 'warm' ? props.sweep?.tiers : undefined));

/**
 * Digit counts with at least one solved sample, ascending.
 */
const digitsPresent = computed(() => {
  const set = new Set<number>();
  for (const l of props.langs) for (const s of data.value[l] ?? []) set.add(s.digits);
  return [...set].sort((a, b) => a - b);
});

/**
 * Digit slices offered for the active source:
 *
 * - Full sweep: 39/45/48/55 when at least three are present, otherwise the three largest digit
 *   counts;
 * - Conformance: the three largest digit counts present.
 */
const anchors = computed(() => {
  const ds = digitsPresent.value;
  const pref = [39, 45, 48, 55].filter((d) => ds.includes(d));
  return pref.length >= 3 ? pref : ds.slice(-3);
});

const geoRange = computed(() => {
  const ds = digitsPresent.value.filter((d) => d >= 12);
  return ds.length ? { from: ds[0], to: ds[ds.length - 1] } : null;
});

const slices = computed<{ id: Slice; label: string; title: string }[]>(() => {
  const out: { id: Slice; label: string; title: string }[] = [];
  if (geoRange.value)
    out.push({
      id: 'geo',
      label: 'Geomean ' + geoRange.value.from + '–' + geoRange.value.to + 'd',
      title:
        'Geometric mean of ' +
        props.metric +
        ' time per vector' +
        ', ' +
        geoRange.value.from +
        '–' +
        geoRange.value.to +
        ' digits, over the vectors every visible runtime solved',
    });
  for (const d of anchors.value)
    out.push({
      id: d,
      label: d + 'd',
      title: 'Median ' + props.metric + ' time of the ' + d + '-digit vectors',
    });
  return out;
});
const slice = computed<Slice>(() => {
  if (props.hideControls && geoRange.value) return 'geo';
  const ids = slices.value.map((s) => s.id);
  if (picked.value != null && ids.includes(picked.value)) return picked.value;
  return ids.includes('geo') ? 'geo' : (ids[ids.length - 1] ?? 'geo');
});
// Simple preset (controls hidden) or an explicit reset: geomean slice + initial scale.
watch(
  () => props.hideControls,
  (hidden) => {
    if (!hidden) return;
    picked.value = null;
    scale.value = props.initialScale ?? 'log';
  },
);
// The Full sweep is "warm": also reset when the sweep document itself changes.
watch([() => props.source, () => props.sweep], () => {
  picked.value = null;
});

interface Row {
  lang: string;
  value: number | null;
  ratio: number | null;
  vectors: number;
  solved: number;
  attempted: number;
  wallTotal: number;
  innerTotal: number;
  maxDigits: number | null;
  cpu: number | null;
  rss: number | null;
  ci: { low: number; high: number } | null;
  /**
   * Repeats run for this single-digit slice when fewer than the sweep's (1 = no CI), else null.
   */
  reduced: number | null;
}

const rows = computed<Row[]>(() => {
  const sl = slice.value;
  const per: Record<string, { value: number | null; used: Sample[] }> = {};
  if (sl === 'geo') {
    const from = geoRange.value?.from ?? 12;
    const sets = props.langs
      .filter((l) => (data.value[l] ?? []).length)
      .map((l) => new Set(data.value[l].filter((s) => s.digits >= from).map((s) => s.id)));
    const common = sets.length
      ? sets.reduce((a, b) => new Set([...a].filter((x) => b.has(x))))
      : new Set<string>();
    for (const l of props.langs) {
      const own = (data.value[l] ?? []).filter((s) => s.digits >= from);
      const used = common.size ? own.filter((s) => common.has(s.id)) : own;
      const g = geomean(used.map(val));
      per[l] = { value: used.length && Number.isFinite(g) ? g : null, used };
    }
  } else {
    for (const l of props.langs) {
      const bucket = (data.value[l] ?? []).filter((s) => s.digits === sl);
      const used = trimSamples(bucket, tiers.value);
      per[l] = { value: used.length ? median(used.map(val)) : null, used };
    }
  }
  const fastest = Math.min(...Object.values(per).map((p) => p.value ?? Infinity));
  const out = props.langs.map((l) => {
    const all = data.value[l] ?? [];
    const p = per[l];
    const attempted = attemptedFor(props.source, l, props.run, props.sweep) || all.length;
    return {
      lang: l,
      value: p.value,
      ratio: p.value != null && Number.isFinite(fastest) ? p.value / fastest : null,
      vectors: p.used.length,
      solved: all.length,
      attempted,
      wallTotal: p.used.reduce((a, s) => a + s.wall, 0),
      innerTotal: p.used.reduce((a, s) => a + s.inner, 0),
      cpu: medianOf(p.used, (s) => s.cpu),
      rss: medianOf(p.used, (s) => s.rss),
      ci: ciFor(l),
      reduced: reducedFor(l),
      maxDigits: all.length ? Math.max(...all.map((s) => s.digits)) : null,
    };
  });
  return out.sort((a, b) => (a.value ?? Infinity) - (b.value ?? Infinity));
});

/**
 * The recorded 95% CI of a language's single-digit slice (schema v2 sweeps only), else null.
 */
function ciFor(l: string): { low: number; high: number } | null {
  if (slice.value === 'geo' || props.source !== 'warm' || isAvgKey(l)) return null;
  const st = recordedBuckets(props.sweep, l, props.metric).get(slice.value);
  return st ? { low: Math.max(0, st.ci95_low!), high: st.ci95_high! } : null;
}

/**
 * Repeats actually run for a language's single-digit warm slice when reduced (CPython 49-55d), else
 * null.
 */
function reducedFor(l: string): number | null {
  if (slice.value === 'geo' || props.source !== 'warm' || isAvgKey(l)) return null;
  return reducedRepeats(props.sweep, l, slice.value);
}

const colors = computed(() => langColors(props.langs));
const ranked = computed(() => rows.value.filter((r) => r.value != null));
const spread = computed(() => {
  const vs = ranked.value.map((r) => r.value!);
  return vs.length ? Math.max(...vs) / Math.min(...vs) : 1;
});

function width(v: number | null): number {
  if (v == null || v <= 0) return 0;
  const vs = ranked.value.map((r) => r.value!);
  const max = Math.max(...vs),
    min = Math.min(...vs);
  if (scale.value === 'linear' || !(max > min)) return Math.max(1.5, (v / max) * 100);
  // Log scale anchored so the fastest bar keeps a visible stub and the slowest fills the track.
  const f = (Math.log(v) - Math.log(min)) / (Math.log(max) - Math.log(min));
  return 7 + f * 93;
}

const sliceLabel = computed(() => slices.value.find((s) => s.id === slice.value)?.label ?? '');
const sourceName = computed(() => (props.source === 'cold' ? 'conformance run' : 'full sweep'));
/**
 * A real target that has no entry at all in the active source (e.g. a variant not selected for a
 * best-per-family Full sweep).
 */
function notInSource(l: string): boolean {
  if (isAvgKey(l)) return false;
  return props.source === 'warm'
    ? !!props.sweep && !props.sweep.languages[l]
    : !!props.run && !props.run.languages[l];
}
const sourceLabel = computed(() =>
  props.source === 'cold' ? 'cold conformance run' : 'full sweep',
);

function tip(r: Row): string {
  const lines = [langLabel(r.lang) + ' · ' + sliceLabel.value];
  if (r.value != null)
    lines.push(
      props.metric +
        ' ' +
        fmtAuto(r.value) +
        (r.ratio != null ? ' · ' + fmtRatio(r.ratio) + ' vs fastest' : ''),
    );
  else
    lines.push(
      notInSource(r.lang)
        ? 'not run on this ' + sourceName.value
        : 'no solved vectors in this slice',
    );
  lines.push(
    'slice: ' +
      r.vectors +
      ' vectors · Σ inner ' +
      fmtAuto(r.innerTotal) +
      ' · Σ wall ' +
      fmtAuto(r.wallTotal),
  );
  if (r.cpu != null)
    lines.push(
      'CPU time ' +
        fmtAuto(r.cpu) +
        (r.value != null && props.metric === 'wall' && r.value > 0
          ? ' · utilisation ' + fmtPct(r.cpu / r.value)
          : ''),
    );
  if (r.rss != null) lines.push('peak memory ' + fmtMem(r.rss));
  if (r.ci) lines.push(CI_LABEL + ' ' + fmtCi(r.ci.low, r.ci.high));
  if (r.reduced != null) lines.push(reducedRepeatsNote(r.reduced));
  lines.push(
    'solved ' +
      r.solved +
      '/' +
      r.attempted +
      (r.maxDigits != null ? ' · largest ' + r.maxDigits + 'd' : ''),
  );
  return lines.join('\n');
}
</script>

<template>
  <div>
    <div class="mb-14 flex flex-wrap items-center gap-12">
      <div>
        <div
          class="text-13 text-dim detail:hidden m-0 overflow-hidden text-ellipsis whitespace-nowrap max-[901px]:whitespace-normal"
        >
          Fastest to slowest<template v-if="ranked.length > 1">
            · slowest is {{ fmtRatio(spread) }} the fastest</template
          >
        </div>
        <div
          class="text-13 text-dim detail:block m-0 hidden overflow-hidden text-ellipsis whitespace-nowrap max-[901px]:whitespace-normal"
        >
          {{
            slice === 'geo'
              ? 'Geometric mean ' + metric + ' time per vector'
              : 'Median ' + metric + ' time'
          }}
          · {{ sourceLabel }} · multiplier vs the fastest visible runtime<template
            v-if="ranked.length > 1"
          >
            · slowest is {{ fmtRatio(spread) }} the fastest</template
          >
        </div>
      </div>
      <div class="flex-auto"></div>
      <div
        class="flex flex-nowrap items-center gap-8 max-[901px]:flex-wrap"
        :class="{ 'pointer-events-none invisible max-[901px]:hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
      >
        <div class="seg *:py-3 *:text-[12.5px]" title="Which slice of the active data to rank by">
          <button
            class="btn"
            v-for="s in slices"
            :key="String(s.id)"
            :class="{ 'btn-active': slice === s.id }"
            :title="s.title"
            @click="picked = s.id"
          >
            {{ s.label }}
          </button>
        </div>
        <div
          class="seg *:py-3 *:text-[12.5px]"
          title="Bar length scale. Log keeps the fastest runtime's bar visible when the spread is large."
        >
          <button class="btn" :class="{ 'btn-active': scale === 'log' }" @click="scale = 'log'">
            Log
          </button>
          <button
            class="btn"
            :class="{ 'btn-active': scale === 'linear' }"
            @click="scale = 'linear'"
          >
            Linear
          </button>
        </div>
      </div>
    </div>

    <div v-if="ranked.length" class="flex flex-col gap-6 font-mono">
      <div
        v-for="(r, i) in rows"
        :key="r.lang"
        class="rounded-control hover:bg-elev grid cursor-default grid-cols-[22px_minmax(120px,190px)_1fr_minmax(150px,auto)] grid-rows-[auto_auto] items-center gap-x-12 px-8 py-5 max-[721px]:grid-cols-[18px_1fr_auto]"
        :title="tip(r)"
      >
        <span class="text-12 text-faint row-span-2 text-right">{{
          r.value != null ? i + 1 : '–'
        }}</span>
        <span
          class="text-13 row-span-2 flex items-center gap-8 overflow-hidden text-ellipsis whitespace-nowrap max-[721px]:col-start-2 max-[721px]:row-start-1 max-[721px]:row-end-2"
        >
          <span
            class="inline-block size-9 shrink-0 rounded-full"
            :style="{ background: colors[r.lang] }"
          ></span>
          <span>{{ langLabel(r.lang) }}</span>
        </span>
        <span
          class="rounded-control bg-elev-2 relative h-18 overflow-hidden max-[721px]:col-start-2 max-[721px]:col-end-4 max-[721px]:row-start-2"
        >
          <span
            class="rounded-control block h-full opacity-90 transition-[width] duration-250 ease-in-out"
            :style="{ width: width(r.value) + '%', background: colors[r.lang] }"
          ></span>
          <span
            v-if="r.ci"
            class="bg-fg absolute top-1/2 h-2 -translate-y-1/2 opacity-70"
            :style="{
              left: width(r.ci.low) + '%',
              width: width(r.ci.high) - width(r.ci.low) + '%',
            }"
          ></span>
        </span>
        <span
          class="text-13 flex items-baseline justify-end gap-8 whitespace-nowrap tabular-nums max-[721px]:col-start-3 max-[721px]:row-start-1"
        >
          <template v-if="r.value != null">
            <b class="font-bold">{{ fmtAuto(r.value) }}</b
            ><span
              class="min-w-52 text-right"
              :class="i === 0 ? 'text-11 text-pass mr-4 font-bold' : 'text-12 text-dim'"
              >{{ fmtRatio(r.ratio!) }}</span
            >
          </template>
          <span v-else class="text-faint">{{
            notInSource(r.lang) ? 'not in this ' + sourceName : 'not solved'
          }}</span>
        </span>
        <span
          class="text-faint col-start-4 text-right text-[10.5px] whitespace-nowrap max-[721px]:col-start-2 max-[721px]:col-end-4 max-[721px]:row-start-3"
          >{{ r.solved }}/{{ r.attempted }} solved<template v-if="r.maxDigits != null">
            · {{ r.maxDigits }}d</template
          ><template v-if="r.cpu != null"> · CPU {{ fmtAuto(r.cpu) }}</template
          ><template v-if="r.rss != null"> · {{ fmtMem(r.rss) }}</template></span
        >
      </div>
    </div>
    <div v-else class="text-13 text-faint p-24 text-center">
      No timings recorded for this source.
    </div>
  </div>
</template>
