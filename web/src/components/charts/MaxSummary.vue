<script setup lang="ts">
import { computed } from 'vue';
import { fmtMem, rankMax } from '../../lib/maxData';
import type { MaxDoc, MaxLanguage } from '../../lib/maxData';
import { colorFor, familyLabel, langLabel } from '../../runtimes';
import { fmtAuto, fmtPct } from '../../units';

const props = defineProps<{ doc: MaxDoc }>();

const rows = computed(() => {
  const langs = rankMax(props.doc);
  const names = langs.map((l) => l.target);
  return langs.map((l) => ({
    l,
    color: colorFor(names, l.target),
    top: l.sizes.find((s) => s.digits === l.max_digits) ?? null,
    fail: l.sizes.find((s) => s.digits === l.first_fail_digits) ?? null,
  }));
});
const maxDigits = computed(() => Math.max(1, ...props.doc.languages.map((l) => l.max_digits ?? 0)));
const maxMem = computed(() => Math.max(1, ...rows.value.map((r) => r.top?.peak_rss_mb ?? 0)));
const recordedReasons = computed(() => [
  ...new Set(props.doc.languages.flatMap((l) => l.first_fail_reasons)),
]);
const customRuntimes = computed(() => props.doc.languages.filter((l) => l.runtime_args.length));

const runtimeNote = computed(() => {
  const custom = customRuntimes.value.map(
    (l) => langLabel(l.target) + ' ' + l.runtime_args.join(' '),
  );
  const rest = custom.length
    ? 'all other runtimes used their defaults.'
    : 'all runtimes used their defaults.';
  return [...custom, rest].join('; ');
});
const capsNote = computed(() =>
  rows.value.map((r) => familyLabel(r.l.family) + ' ' + cap(r.l)).join(' · '),
);

function reasonText(reason: string): string {
  if (reason === 'timeout') return 'not factored within ' + props.doc.timeout_s + ' s';
  return props.doc.failure_reasons[reason] ?? reason;
}
function cap(l: MaxLanguage): string {
  return l.mem_limit_mb != null ? l.mem_limit_mb.toLocaleString('en-US') + ' MB' : 'not recorded';
}
function tip(l: MaxLanguage): string {
  const r = rows.value.find((x) => x.l.key === l.key)!;
  const lines = [
    langLabel(l.target) + ' · ' + l.target,
    l.version,
    'Max digits: ' + (l.max_digits ?? 'none'),
  ];
  if (r.top)
    lines.push(
      'At max: median inner ' +
        fmtAuto(r.top.elapsed_ms?.median) +
        (r.top.cpu_ms
          ? ' · CPU ' +
            fmtAuto(r.top.cpu_ms.median) +
            (r.top.cpu_util ? ' (' + fmtPct(r.top.cpu_util.median) + ')' : '')
          : '') +
        ' · peak memory ' +
        fmtMem(r.top.peak_rss_mb),
    );
  if (l.first_fail_digits != null) {
    lines.push(
      'First failure: ' +
        l.first_fail_digits +
        ' digits · ' +
        l.first_fail_reasons.map((x) => x + ' (' + reasonText(x) + ')').join(', '),
    );
    if (r.fail)
      lines.push(
        r.fail.solved + '/' + r.fail.total + ' solved · peak memory ' + fmtMem(r.fail.peak_rss_mb),
      );
  }
  lines.push('Memory cap: ' + cap(l));
  lines.push('Runtime settings: ' + (l.runtime_args.length ? l.runtime_args.join(' ') : 'default'));
  return lines.join('\n');
}
</script>

<template>
  <div class="mt-12">
    <p class="text-13 text-dim m-0 mb-14">
      Highest digit count the best variant of each language reached within
      {{ doc.timeout_s }} s of inner time, single-threaded. A size passes only when all
      {{ doc.per_digit }} test numbers are factored correctly.
    </p>

    <div
      class="text-11 text-faint grid grid-cols-[170px_minmax(0,1fr)_minmax(0,1fr)_90px_120px] gap-x-16 px-8 pb-6 font-semibold tracking-[0.04em] uppercase max-[901px]:hidden"
    >
      <span>Language</span>
      <span>Max digits</span>
      <span>Peak memory at max</span>
      <span class="text-right">Time at max</span>
      <span class="text-right">First failure</span>
    </div>

    <div
      class="*:rounded-control *:hover:bg-elev flex flex-col gap-6 font-mono *:grid *:cursor-default *:grid-cols-[170px_minmax(0,1fr)_minmax(0,1fr)_90px_120px] *:items-center *:gap-x-16 *:gap-y-6 *:px-8 *:py-6 max-[901px]:*:grid-cols-2"
    >
      <div v-for="r in rows" :key="r.l.key" :title="tip(r.l)" tabindex="0">
        <div class="min-w-0 max-[901px]:col-span-2">
          <div class="text-13 flex items-center gap-8">
            <span
              class="inline-block size-9 shrink-0 rounded-full"
              :style="{ background: r.color }"
            ></span>
            <b class="font-semibold">{{ familyLabel(r.l.family) }}</b>
          </div>
          <div class="text-11 text-dim pl-17 wrap-anywhere">{{ r.l.target }}</div>
        </div>

        <div class="min-w-0 max-[641px]:col-span-2">
          <div class="text-11 text-faint mb-2 hidden font-sans max-[901px]:block">Max digits</div>
          <div class="flex items-center gap-8 *:tabular-nums">
            <span class="rounded-control bg-elev-2 relative h-18 min-w-0 flex-1 overflow-hidden">
              <span
                class="rounded-control block h-full opacity-90"
                :style="{
                  width: ((r.l.max_digits ?? 0) / maxDigits) * 100 + '%',
                  background: r.color,
                }"
              ></span>
            </span>
            <b class="text-13 min-w-30 text-right whitespace-nowrap">{{
              r.l.max_digits != null ? r.l.max_digits + 'd' : '—'
            }}</b>
          </div>
        </div>

        <div class="min-w-0 max-[641px]:col-span-2">
          <div class="text-11 text-faint mb-2 hidden font-sans max-[901px]:block">
            Peak memory at max
          </div>
          <div class="flex items-center gap-8 *:tabular-nums">
            <span class="rounded-control bg-elev-2 relative h-18 min-w-0 flex-1 overflow-hidden">
              <span
                class="rounded-control block h-full opacity-90"
                :style="{
                  width: ((r.top?.peak_rss_mb ?? 0) / maxMem) * 100 + '%',
                  background: r.color,
                }"
              ></span>
            </span>
            <b class="text-13 min-w-64 text-right whitespace-nowrap">{{
              fmtMem(r.top?.peak_rss_mb)
            }}</b>
          </div>
        </div>

        <div class="text-13 text-right tabular-nums max-[901px]:text-left max-[641px]:col-span-2">
          <span class="text-11 text-faint hidden font-sans max-[901px]:inline">Time at max </span>
          {{ fmtAuto(r.top?.elapsed_ms?.median) }}
        </div>
        <div class="text-12 text-right max-[901px]:text-left max-[641px]:col-span-2">
          <span class="text-11 text-faint hidden font-sans max-[901px]:inline">First failure </span>
          <template v-if="r.l.first_fail_digits != null">
            {{ r.l.first_fail_digits }}d · {{ r.l.first_fail_reasons.join(', ') || 'failed' }}
          </template>
          <template v-else>{{ r.l.ceiling_reached ? 'ceiling reached' : '—' }}</template>
        </div>
      </div>
    </div>

    <div class="border-line-soft text-12 text-dim mt-12 flex flex-col gap-4 border-t pt-10">
      <p class="m-0">
        Bars start at zero. Time at max is the median inner time; peak memory is the highest
        resident memory recorded at that size.
      </p>
      <p v-for="reason in recordedReasons" :key="reason" class="m-0">
        <code class="text-fg">{{ reason }}</code
        >: {{ reasonText(reason) }}.
      </p>
      <p class="m-0 wrap-anywhere">Runtime settings: {{ runtimeNote }}</p>
      <p class="m-0 wrap-anywhere">Memory caps: {{ capsNote }}</p>
    </div>
  </div>
</template>
