<script setup lang="ts">
import { computed, ref } from "vue";
import type { Run } from "../metrics";
import { fmtMs } from "../metrics";
import { mergeVectors } from "../tableData";

const props = defineProps<{ run: Run; langs: string[] }>();

const rows = computed(() => mergeVectors(props.run, props.langs));

const search = ref("");
const tier = ref<string>("all");
const kind = ref<string>("all");
const statusFilter = ref<string>("all");

const kinds = computed(() => ["all", ...Array.from(new Set(rows.value.map((r) => r.kind)))]);
const tiers = computed(() => ["all", ...Array.from(new Set(rows.value.map((r) => r.tier)))]);

type SortKey = "id" | "digits" | "kind" | "tier" | string; // or `ms:<lang>`
const sortKey = ref<SortKey>("digits");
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
    if (tier.value !== "all" && r.tier !== tier.value) return false;
    if (kind.value !== "all" && r.kind !== kind.value) return false;
    if (statusFilter.value !== "all" && !props.langs.some((l) => r.cells[l].status === statusFilter.value)) return false;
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
    if (k.startsWith("ms:")) {
      const lang = k.slice(3);
      av = a.cells[lang]?.inner_ms ?? Number.POSITIVE_INFINITY;
      bv = b.cells[lang]?.inner_ms ?? Number.POSITIVE_INFINITY;
    } else if (k === "digits") {
      av = a.digits ?? -1; bv = b.digits ?? -1;
    } else if (k === "id") {
      av = a.id; bv = b.id;
    } else if (k === "kind") {
      av = a.kind; bv = b.kind;
    } else {
      av = a.tier; bv = b.tier;
    }
    if (av < bv) return -1 * sortDir.value;
    if (av > bv) return 1 * sortDir.value;
    return 0;
  });
  return list;
});

const statusClass: Record<string, string> = { PASS: "PASS", XPASS: "PASS", XFAIL: "XFAIL", FAIL: "FAIL", TIMEOUT: "TIMEOUT" };

function arrow(k: SortKey) {
  return sortKey.value === k ? (sortDir.value === 1 ? " ▲" : " ▼") : "";
}
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 14px">
      <div>
        <div class="card-title">Vectors</div>
        <div class="card-sub" style="margin: 0">{{ sorted.length }} of {{ rows.length }} vectors · {{ langs.length }} language(s)</div>
      </div>
      <div class="spacer"></div>
      <div class="controls">
        <input v-model="search" type="search" placeholder="Search id / N…" style="width: 180px" />
        <select v-model="tier"><option v-for="t in tiers" :key="t" :value="t">{{ t === "all" ? "All tiers" : t }}</option></select>
        <select v-model="kind"><option v-for="k in kinds" :key="k" :value="k">{{ k === "all" ? "All kinds" : k }}</option></select>
        <select v-model="statusFilter">
          <option value="all">Any status</option>
          <option value="PASS">PASS</option>
          <option value="XFAIL">XFAIL</option>
          <option value="FAIL">FAIL</option>
          <option value="TIMEOUT">TIMEOUT</option>
        </select>
      </div>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th class="sortable" @click="setSort('id')">Vector{{ arrow("id") }}</th>
            <th>N</th>
            <th class="sortable num" @click="setSort('digits')">Digits{{ arrow("digits") }}</th>
            <th class="sortable" @click="setSort('kind')">Kind{{ arrow("kind") }}</th>
            <th class="sortable" @click="setSort('tier')">Tier{{ arrow("tier") }}</th>
            <template v-for="l in langs" :key="l">
              <th>{{ l }}</th>
              <th class="sortable num" @click="setSort('ms:' + l)">{{ l }} ms{{ arrow("ms:" + l) }}</th>
            </template>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in sorted" :key="r.id">
            <td class="mono">{{ r.id }}</td>
            <td class="mono" :title="r.n" style="max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">{{ r.n || "(empty)" }}</td>
            <td class="num">{{ r.digits ?? "—" }}</td>
            <td>{{ r.kind }}</td>
            <td>{{ r.tier }}</td>
            <template v-for="l in langs" :key="l">
              <td>
                <span
                  v-if="r.cells[l].status"
                  class="badge"
                  :class="statusClass[r.cells[l].status!]"
                  :title="r.cells[l].factors ? 'factors: ' + r.cells[l].factors!.join(' × ') : (r.cells[l].error ?? '')"
                >{{ r.cells[l].status }}</span>
                <span v-else class="badge none">—</span>
              </td>
              <td class="num" :title="r.cells[l].factors ? r.cells[l].factors!.join(' × ') : ''">{{ fmtMs(r.cells[l].inner_ms) }}</td>
            </template>
          </tr>
          <tr v-if="!sorted.length"><td :colspan="5 + langs.length * 2" class="empty">No vectors match the filters.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
