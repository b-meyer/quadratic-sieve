<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { fmtMem } from '../lib/maxData';
import type { Counters, Run, SweepDoc } from '../metrics';
import { COUNTER_KEYS, fmtMs, fmtRatio } from '../metrics';
import { langLabel } from '../runtimes';
import { counterDiffKeys, sweepAsRun } from '../sweepData';
import type { MergedRow } from '../tableData';
import { mergeVectors } from '../tableData';
import { timeUnit } from '../units';

const props = defineProps<{
  run: Run;
  sweep: SweepDoc | null;
  langs: string[];
  initialSource?: 'conf' | 'sweep';
}>();

const source = ref<'conf' | 'sweep'>(
  props.initialSource === 'sweep' && props.sweep ? 'sweep' : 'conf',
);
// Follow the page-level Full sweep / Conformance switch.
watch(
  () => props.initialSource,
  (v) => {
    source.value = v === 'sweep' && props.sweep ? 'sweep' : 'conf';
  },
);
watch(
  () => props.sweep,
  (sw) => {
    if (!sw) source.value = 'conf';
  },
);
const active = computed<Run>(() =>
  source.value === 'sweep' && props.sweep ? sweepAsRun(props.sweep) : props.run,
);
const rows = computed(() => mergeVectors(active.value, props.langs).map(decorate));

interface Decorated extends MergedRow {
  lead: string | null;
  ratio: number | null;
  parity: 'match' | 'diff' | 'none';
  parityText: string;
}

// Speedup = slowest / fastest inner time on the vector; parity compares all seven counters (older
// runs only recorded four; counters missing on either side are not compared).
function counterLine(l: string, c: Counters): string {
  return `${langLabel(l)}: ${COUNTER_KEYS.map((k) => `${k} ${c[k] ?? '—'}`).join(' · ')}`;
}
function decorate(r: MergedRow): Decorated {
  const timed = props.langs
    .filter((l) => r.cells[l].inner_ms != null && r.cells[l].inner_ms! > 0)
    .sort((a, b) => r.cells[a].inner_ms! - r.cells[b].inner_ms!);
  const lead = timed.length > 1 ? timed[0] : null;
  const ratio = lead ? r.cells[timed[timed.length - 1]].inner_ms! / r.cells[lead].inner_ms! : null;
  const withC = props.langs.filter((l) => r.cells[l].counters);
  let parity: Decorated['parity'] = 'none';
  let parityText = 'no counters recorded (guard-only or older run)';
  if (withC.length > 1) {
    const base = r.cells[withC[0]].counters!;
    const diffs = withC
      .slice(1)
      .flatMap((l) =>
        counterDiffKeys(base, r.cells[l].counters!).map(
          (k) =>
            `${k}: ${base[k]} (${langLabel(withC[0])}) vs ${r.cells[l].counters![k]} (${langLabel(l)})`,
        ),
      );
    parity = diffs.length ? 'diff' : 'match';
    const all = withC.map((l) => counterLine(l, r.cells[l].counters!)).join('\n');
    parityText =
      (diffs.length
        ? diffs.join('; ')
        : `all ${COUNTER_KEYS.length} counters identical in every language (older runs: the four they recorded)`) +
      '\n' +
      all;
  }
  return { ...r, lead, ratio, parity, parityText };
}

const search = ref('');
const tier = ref<string>('all');
const kind = ref<string>('all');
const statusFilter = ref<string>('all');

const kinds = computed(() => ['all', ...Array.from(new Set(rows.value.map((r) => r.kind)))]);
const tiers = computed(() => ['all', ...Array.from(new Set(rows.value.map((r) => r.tier)))]);

type SortKey = 'id' | 'digits' | 'kind' | 'tier' | 'ratio' | string; // or `ms:<lang>`
const sortKey = ref<SortKey>('digits');
const sortDir = ref<1 | -1>(1);

function setSort(key: SortKey) {
  if (sortKey.value === key) sortDir.value = (sortDir.value * -1) as 1 | -1;
  else {
    sortKey.value = key;
    sortDir.value = 1;
  }
}

const filtered = computed(() => {
  const q = search.value.trim().toLowerCase();
  return rows.value.filter((r) => {
    if (tier.value !== 'all' && r.tier !== tier.value) return false;
    if (kind.value !== 'all' && r.kind !== kind.value) return false;
    if (
      statusFilter.value !== 'all' &&
      !props.langs.some((l) => r.cells[l].status === statusFilter.value)
    )
      return false;
    if (q && !(r.id.toLowerCase().includes(q) || r.n.toLowerCase().includes(q))) return false;
    return true;
  });
});

const sorted = computed(() => {
  const list = [...filtered.value];
  const k = sortKey.value;
  list.sort((a, b) => {
    let av: number | string;
    let bv: number | string;
    if (k.startsWith('ms:')) {
      const lang = k.slice(3);
      av = a.cells[lang]?.inner_ms ?? Number.POSITIVE_INFINITY;
      bv = b.cells[lang]?.inner_ms ?? Number.POSITIVE_INFINITY;
    } else if (k === 'ratio') {
      av = a.ratio ?? -1;
      bv = b.ratio ?? -1;
    } else if (k === 'digits') {
      av = a.digits ?? -1;
      bv = b.digits ?? -1;
    } else if (k === 'id') {
      av = a.id;
      bv = b.id;
    } else if (k === 'kind') {
      av = a.kind;
      bv = b.kind;
    } else {
      av = a.tier;
      bv = b.tier;
    }
    if (av < bv) return -1 * sortDir.value;
    if (av > bv) return 1 * sortDir.value;
    return 0;
  });
  return list;
});

const statusClass: Record<string, string> = {
  PASS: 'bg-pass-bg text-pass',
  XPASS: 'bg-pass-bg text-pass',
  XFAIL: 'bg-xfail-bg text-xfail',
  FAIL: 'bg-fail-bg text-fail',
  TIMEOUT: 'bg-timeout-bg text-timeout',
};

function arrow(k: SortKey) {
  return sortKey.value === k ? (sortDir.value === 1 ? ' ▲' : ' ▼') : '';
}
</script>

<template>
  <div>
    <div class="mb-14 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Vector comparison</div>
        <div class="text-13 text-dim m-0">
          {{ sorted.length }} of {{ rows.length }} vectors · {{ langs.length }} language(s)
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <div class="seg">
          <button class="btn" :class="{ 'btn-active': source === 'conf' }" @click="source = 'conf'">
            Conformance
          </button>
          <button
            class="btn"
            :class="{ 'btn-active': source === 'sweep' }"
            :disabled="!sweep"
            @click="source = 'sweep'"
          >
            Full sweep
          </button>
        </div>
        <input v-model="search" type="search" placeholder="Search id / N…" class="w-180" />
        <select v-model="tier">
          <option v-for="t in tiers" :key="t" :value="t">
            {{ t === 'all' ? 'All tiers' : t }}
          </option>
        </select>
        <select v-model="kind">
          <option v-for="k in kinds" :key="k" :value="k">
            {{ k === 'all' ? 'All kinds' : k }}
          </option>
        </select>
        <select v-model="statusFilter">
          <option value="all">Any status</option>
          <option value="PASS">PASS</option>
          <option value="XFAIL">XFAIL</option>
          <option value="FAIL">FAIL</option>
          <option value="TIMEOUT">TIMEOUT</option>
        </select>
      </div>
    </div>

    <div class="rounded-panel border-line-soft max-h-560 overflow-auto border">
      <table>
        <thead
          class="text-dim **:[th]:border-line **:[th]:bg-elev **:[th]:sticky **:[th]:top-0 **:[th]:z-1 **:[th]:border-b **:[th]:px-12 **:[th]:py-9 **:[th]:text-left **:[th]:font-semibold **:[th]:whitespace-nowrap **:[th]:select-none"
        >
          <tr>
            <th class="hover:text-fg cursor-pointer" @click="setSort('id')">
              Vector{{ arrow('id') }}
            </th>
            <th>N</th>
            <th
              class="hover:text-fg cursor-pointer text-right font-mono tabular-nums"
              @click="setSort('digits')"
            >
              Digits{{ arrow('digits') }}
            </th>
            <th class="hover:text-fg cursor-pointer" @click="setSort('kind')">
              Kind{{ arrow('kind') }}
            </th>
            <th class="hover:text-fg cursor-pointer" @click="setSort('tier')">
              Tier{{ arrow('tier') }}
            </th>
            <template v-for="l in langs" :key="l">
              <th>{{ langLabel(l) }}</th>
              <th
                class="hover:text-fg cursor-pointer text-right font-mono tabular-nums"
                @click="setSort('ms:' + l)"
              >
                {{ langLabel(l) }} {{ timeUnit }}{{ arrow('ms:' + l) }}
              </th>
            </template>
            <th
              class="hover:text-fg cursor-pointer text-right font-mono tabular-nums"
              title="slowest ÷ fastest inner time"
              @click="setSort('ratio')"
            >
              Speedup{{ arrow('ratio') }}
            </th>
            <th
              title="All seven counters (B, fb_size, relations, deps_tried, partial_relations, combined_relations, polys) identical across languages?"
            >
              Parity
            </th>
          </tr>
        </thead>
        <tbody
          class="*:hover:bg-elev **:[td]:border-line-soft **:[td]:border-b **:[td]:px-12 **:[td]:py-8"
        >
          <tr v-for="r in sorted" :key="r.id">
            <td class="font-mono">{{ r.id }}</td>
            <td
              class="max-w-160 overflow-hidden font-mono text-ellipsis whitespace-nowrap"
              :title="r.n"
            >
              {{ r.n || '(empty)' }}
            </td>
            <td class="text-right font-mono tabular-nums">{{ r.digits ?? '—' }}</td>
            <td>{{ r.kind }}</td>
            <td>{{ r.tier }}</td>
            <template v-for="l in langs" :key="l">
              <td>
                <span
                  v-if="r.cells[l].status"
                  class="rounded-pill text-12 inline-flex min-w-52 items-center justify-center px-8 py-2 font-mono font-bold tracking-[0.03em]"
                  :class="statusClass[r.cells[l].status!]"
                  :title="
                    r.cells[l].factors
                      ? 'factors: ' + r.cells[l].factors!.join(' × ')
                      : (r.cells[l].error ?? '')
                  "
                  >{{ r.cells[l].status }}</span
                >
                <span
                  v-else
                  class="rounded-pill bg-elev-2 text-12 text-faint inline-flex min-w-52 items-center justify-center px-8 py-2 font-mono font-bold tracking-[0.03em]"
                  >—</span
                >
              </td>
              <td
                class="text-right font-mono whitespace-nowrap tabular-nums"
                :title="
                  r.cells[l].inner_ms != null
                    ? 'inner ' +
                      fmtMs(r.cells[l].inner_ms) +
                      ' · wall ' +
                      fmtMs(r.cells[l].wall_ms) +
                      (r.cells[l].cpu_ms != null ? ' · CPU ' + fmtMs(r.cells[l].cpu_ms) : '') +
                      (r.cells[l].peak_rss_mb != null
                        ? ' · memory ' + fmtMem(r.cells[l].peak_rss_mb)
                        : '') +
                      (r.cells[l].factors ? ' · ' + r.cells[l].factors!.join(' × ') : '')
                    : ''
                "
              >
                {{ fmtMs(r.cells[l].inner_ms) }}
                <div
                  v-if="r.cells[l].cpu_ms != null || r.cells[l].peak_rss_mb != null"
                  class="text-11 text-faint"
                >
                  <template v-if="r.cells[l].cpu_ms != null"
                    >CPU {{ fmtMs(r.cells[l].cpu_ms) }}</template
                  ><template v-if="r.cells[l].peak_rss_mb != null">
                    · {{ fmtMem(r.cells[l].peak_rss_mb) }}</template
                  >
                </div>
              </td>
            </template>
            <td
              class="text-right font-mono whitespace-nowrap tabular-nums"
              :title="r.lead ? langLabel(r.lead) + ' is fastest' : ''"
            >
              <template v-if="r.ratio != null"
                ><span class="text-11 text-dim mr-4">{{ langLabel(r.lead!) }}</span>
                {{ fmtRatio(r.ratio) }}</template
              ><template v-else>—</template>
            </td>
            <td>
              <span
                class="rounded-pill text-12 inline-flex min-w-52 items-center justify-center px-8 py-2 font-mono font-bold tracking-[0.03em]"
                :class="
                  r.parity === 'match'
                    ? 'bg-pass-bg text-pass'
                    : r.parity === 'diff'
                      ? 'bg-xfail-bg text-xfail'
                      : 'bg-elev-2 text-faint'
                "
                :title="r.parityText"
                >{{ r.parity === 'match' ? '=' : r.parity === 'diff' ? '≠ diff' : '—' }}</span
              >
            </td>
          </tr>
          <tr v-if="!sorted.length">
            <td :colspan="7 + langs.length * 2" class="text-13 text-faint p-24 text-center">
              No vectors match the filters.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
