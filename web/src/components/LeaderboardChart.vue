<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { Run, SweepDoc } from '../metrics';
import { fmtRatio, langColors } from '../metrics';
import { isAvgKey, langLabel } from '../runtimes';
import type { Metric, Sample, Source } from '../sweepData';
import { attemptedFor, geomean, median, samplesFor, trimSamples } from '../sweepData';
import { fmtAuto } from '../units';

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
 * - Quick bench: every recorded anchor digit (sweep-quick.json anchor_digits), so each anchor can be
 *   ranked directly;
 * - Full sweep: 39/45/48 when present, otherwise the three largest digit counts;
 * - Conformance: the three largest digit counts present.
 */
const anchors = computed(() => {
  const ds = digitsPresent.value;
  const qa = props.source === 'warm' ? (props.sweep?.anchor_digits ?? []) : [];
  if (props.sweep?.mode === 'quick' && props.source === 'warm') {
    const list = (qa.length ? qa : ds).filter((d) => ds.includes(d));
    return [...new Set(list)].sort((a, b) => a - b);
  }
  const pref = [39, 45, 48].filter((d) => ds.includes(d));
  return pref.length === 3 ? pref : ds.slice(-3);
});
const isQuick = computed(() => props.source === 'warm' && props.sweep?.mode === 'quick');

const geoRange = computed(() => {
  const ds = digitsPresent.value.filter((d) => d >= 12);
  return ds.length ? { from: ds[0], to: ds[ds.length - 1] } : null;
});

const slices = computed<{ id: Slice; label: string; title: string }[]>(() => {
  const out: { id: Slice; label: string; title: string }[] = [];
  if (geoRange.value)
    out.push({
      id: 'geo',
      label:
        (isQuick.value ? 'Geomean anchors ' : 'Geomean ') +
        geoRange.value.from +
        '–' +
        geoRange.value.to +
        'd',
      title:
        'Geometric mean of ' +
        props.metric +
        ' time per vector' +
        (isQuick.value ? ' across the Quick bench anchors' : '') +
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
// Full sweep and Quick bench are both "warm": also reset when the sweep document itself changes.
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
      maxDigits: all.length ? Math.max(...all.map((s) => s.digits)) : null,
    };
  });
  return out.sort((a, b) => (a.value ?? Infinity) - (b.value ?? Infinity));
});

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
const sourceName = computed(() =>
  props.source === 'cold'
    ? 'conformance run'
    : props.sweep?.mode === 'quick'
      ? 'quick bench'
      : 'full sweep',
);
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
  props.source === 'cold'
    ? 'cold conformance run'
    : props.sweep?.mode === 'quick'
      ? 'quick bench'
      : 'full sweep',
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
        <div class="truncate text-13 text-dim max-[900px]:whitespace-normal detail:hidden">
          Fastest to slowest<template v-if="ranked.length > 1">
            · slowest is {{ fmtRatio(spread) }} the fastest</template
          >
        </div>
        <div class="hidden truncate text-13 text-dim max-[900px]:whitespace-normal detail:block">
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
        class="flex items-center gap-8 max-[900px]:flex-wrap"
        :class="hideControls ? 'invisible pointer-events-none max-[900px]:hidden' : ''"
        :aria-hidden="hideControls || undefined"
      >
        <div class="seg" title="Which slice of the active data to rank by">
          <button
            v-for="s in slices"
            :key="String(s.id)"
            class="seg-btn py-3 text-12.5"
            :class="slice === s.id ? 'text-accent' : 'text-fg'"
            :title="s.title"
            @click="picked = s.id"
          >
            {{ s.label }}
          </button>
        </div>
        <div
          class="seg"
          title="Bar length scale. Log keeps the fastest runtime's bar visible when the spread is large."
        >
          <button
            class="seg-btn py-3 text-12.5"
            :class="scale === 'log' ? 'text-accent' : 'text-fg'"
            @click="scale = 'log'"
          >
            Log
          </button>
          <button
            class="seg-btn py-3 text-12.5"
            :class="scale === 'linear' ? 'text-accent' : 'text-fg'"
            @click="scale = 'linear'"
          >
            Linear
          </button>
        </div>
      </div>
    </div>

    <div v-if="ranked.length" class="flex flex-col gap-6">
      <div
        v-for="(r, i) in rows"
        :key="r.lang"
        class="grid grid-cols-[22px_minmax(120px,190px)_1fr_minmax(150px,auto)] grid-rows-[auto_auto] cursor-default items-center gap-x-12 rounded-control px-8 py-5 hover:bg-elev max-[720px]:grid-cols-[18px_1fr_auto]"
        :title="tip(r)"
      >
        <span class="[grid-row:1/3] text-right font-mono text-12 text-faint">{{
          r.value != null ? i + 1 : '–'
        }}</span>
        <span
          class="flex items-center gap-8 truncate text-13 [grid-row:1/3] max-[720px]:[grid-column:2] max-[720px]:[grid-row:1]"
        >
          <span class="dot" :style="{ background: colors[r.lang] }"></span>
          <span class="font-mono">{{ langLabel(r.lang) }}</span>
        </span>
        <span
          class="relative h-18 overflow-hidden rounded-[6px] bg-elev-2 max-[720px]:[grid-column:2/4] max-[720px]:[grid-row:2]"
        >
          <span
            class="block h-full rounded-[6px] opacity-90 [transition:width_.25s_ease]"
            :style="{ width: width(r.value) + '%', background: colors[r.lang] }"
          ></span>
        </span>
        <span
          class="flex items-baseline justify-end gap-8 whitespace-nowrap font-mono text-13 tabular-nums max-[720px]:[grid-column:3] max-[720px]:[grid-row:1]"
        >
          <template v-if="r.value != null">
            <b>{{ fmtAuto(r.value) }}</b
            ><span
              class="min-w-52 text-right"
              :class="i === 0 ? 'mr-4 text-11 font-bold text-pass' : 'text-12 text-dim'"
              >{{ fmtRatio(r.ratio!) }}</span
            >
          </template>
          <span v-else class="text-faint">{{
            notInSource(r.lang) ? 'not in this ' + sourceName : 'not solved'
          }}</span>
        </span>
        <span
          class="[grid-column:4] text-right font-mono text-10.5 text-faint whitespace-nowrap max-[720px]:[grid-column:2/4] max-[720px]:[grid-row:3]"
          >{{ r.solved }}/{{ r.attempted }} solved<template v-if="r.maxDigits != null">
            · {{ r.maxDigits }}d</template
          ></span
        >
      </div>
    </div>
    <div v-else class="empty">No timings recorded for this source.</div>
  </div>
</template>
