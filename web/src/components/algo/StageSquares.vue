<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { SquarePair, Trace } from "../../lib/trace";

const props = defineProps<{ trace: Trace }>();
const chosen = defineModel<number[]>("chosen", { required: true });

const N = computed(() => props.trace.n);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));
const depIndex = computed(() => chosen.value.reduce((a, j) => a + 2 ** j, 0));
const pair = computed<SquarePair | null>(() => props.trace.square_pairs.find((p) => p.dep_index === depIndex.value) ?? null);

const tested = ref(false);
const testedRows = ref<Set<number>>(new Set());
watch(pair, () => (tested.value = false));
watch(
  () => props.trace,
  () => (testedRows.value = new Set()),
);
const testRow = (i: number) => (testedRows.value = new Set(testedRows.value).add(i));
const testAll = () => (testedRows.value = new Set(props.trace.square_pairs.map((p) => p.dep_index)));
const hits = computed(() => props.trace.square_pairs.filter((p) => !p.trivial).length);
const allTested = computed(() => testedRows.value.size === props.trace.square_pairs.length);
const onlyBasis = ref(false);
const rows = computed(() => props.trace.square_pairs.filter((p) => !onlyBasis.value || p.basis.length === 1));

const ks = computed(() => {
  if (!pair.value) return "";
  const arr = pair.value.relations.map((j) => props.trace.relations[j].x);
  return arr.length > 8 ? arr.slice(0, 8).join(" · ") + " · … (" + arr.length + ")" : arr.join(" · ");
});
const yTerms = computed(() => (pair.value ? pair.value.summed_exponents.map((s, i) => ({ p: fb.value[i], h: s >> 1 })).filter((x) => x.h > 0) : []));
const names = (p: SquarePair) => p.basis.map((j) => "v" + (j + 1)).join(" ⊕ ");
const why = (p: SquarePair) => (p.gcd_minus === N.value ? "X ≡ Y (mod N)" : p.gcd_plus === N.value ? "X ≡ −Y (mod N)" : "gcds are 1 or N");
const shown = computed(() => {
  if (tested.value && pair.value?.factors) return pair.value.factors;
  const hit = props.trace.square_pairs.find((p) => testedRows.value.has(p.dep_index) && p.factors);
  return hit?.factors ?? null;
});
const prod = (f: [string, string]) => (BigInt(f[0]) * BigInt(f[1]) === BigInt(N.value) ? "✓ p · q = N" : "✗ product mismatch");
</script>

<template>
  <section class="card" id="stage-c">
    <div class="row">
      <div>
        <div class="eyebrow">Stage C · spec stages 6–7</div>
        <h2 style="font-size: 18px; margin-top: 2px"><span class="stage-no">C</span>Each null-space vector gives a square pair (X, Y)</h2>
      </div>
      <div class="spacer"></div>
      <span class="chip" :class="hits ? 'pass' : 'fail'">{{ hits }} / {{ trace.square_pairs.length }} recorded pairs split N</span>
      <span v-if="trace.first_split_dep" class="chip accent">repo stops at dependency i = {{ trace.first_split_dep }}</span>
    </div>
    <p class="card-sub" style="margin: 6px 0 12px; max-width: 880px">
      For a dependency S: <code>X = ∏ x</code> over S and <code>Y = ∏ pᵢ^(Σe/2)</code>, so <code>X² ≡ Y² (mod N)</code>. Then <code>N | (X−Y)(X+Y)</code>;
      unless <code>X ≡ ±Y</code> the gcds are proper factors. All values below come from the real run in the trace.
    </p>

    <div v-if="!pair" class="empty">Select a null-space vector in Stage B (or a row below) to see its pair.</div>
    <div v-else class="pair" :class="{ win: tested && pair.factors }">
      <div class="calc">
        <div class="label">S = {{ names(pair) }} (dependency i = {{ pair.dep_index }}) · {{ pair.relations.length }} relations</div>
        <div class="eq"><span class="k">X</span> = ∏ x mod N <span class="dim">({{ ks }})</span><div class="val mono">= {{ pair.X }}</div></div>
        <div class="eq">
          <span class="k">Y</span> = ∏ pᵢ^(Σeᵢ/2) mod N
          <span class="dim">(<template v-for="(t, i) in yTerms" :key="t.p"><template v-if="i"> · </template>{{ t.p }}<sup v-if="t.h > 1">{{ t.h }}</sup></template>)</span>
          <div class="val mono">= {{ pair.Y }}</div>
        </div>
        <div class="eq">
          <span class="k">check</span>
          <span class="chip" :class="pair.all_even && pair.congruent ? 'pass' : 'fail'">{{ pair.all_even && pair.congruent ? "✓" : "✗" }} X² mod N {{ pair.congruent ? "=" : "≠" }} Y² mod N</span>
          <div class="val mono">{{ pair.x2_mod_n }} {{ pair.congruent ? "=" : "≠" }} {{ pair.y2_mod_n }}</div>
        </div>
        <div class="eq">
          <span class="k">gcd</span>
          <div class="val mono">gcd(X − Y, N) = <b>{{ pair.gcd_minus }}</b></div>
          <div class="val mono">gcd(X + Y, N) = <b>{{ pair.gcd_plus }}</b></div>
        </div>
        <div class="controls" style="margin-top: 10px">
          <button class="primary" @click="tested = true">Test pair</button>
          <span v-if="!tested" class="dim">reveal whether this pair splits N</span>
        </div>
      </div>
      <div v-if="tested" class="result">
        <template v-if="pair.factors">
          <div class="party">🎉 non-trivial factorisation</div>
          <div class="nfac mono">{{ N }} = <b>{{ pair.factors[0] }}</b> × <b>{{ pair.factors[1] }}</b></div>
          <div class="dim">{{ prod(pair.factors) }}</div>
        </template>
        <template v-else>
          <div class="triv">trivial split</div>
          <div class="dim">{{ why(pair) }} — both gcds are 1 or N. Try another vector or combination.</div>
        </template>
      </div>
      <div v-else class="result idle"><div class="dim">verdict hidden until you test the pair</div></div>
    </div>

    <div class="row" style="margin: 14px 0 6px">
      <div class="label">Recorded dependencies → pairs ({{ trace.dependencies_total.toLocaleString() }} exist in total)</div>
      <div class="spacer"></div>
      <label class="chk"><input type="checkbox" v-model="onlyBasis" /> basis vectors only</label>
      <span v-if="allTested" class="chip" :class="hits ? 'pass' : 'fail'">{{ hits }} split N</span>
      <button class="primary" @click="testAll">Test all null-space pairs</button>
    </div>
    <div class="table-wrap" style="max-height: 320px">
      <table>
        <thead>
          <tr><th>i</th><th>vectors</th><th class="num">|S|</th><th>X</th><th>Y</th><th>X² ≡ Y²</th><th>gcd(X−Y, N)</th><th>gcd(X+Y, N)</th><th>result</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="p in rows" :key="p.dep_index" :class="{ cur: p.dep_index === depIndex }">
            <td class="mono">{{ p.dep_index }}</td>
            <td class="mono">{{ names(p) }}</td>
            <td class="num">{{ p.relations.length }}</td>
            <td class="mono wrap">{{ p.X }}</td>
            <td class="mono wrap">{{ p.Y }}</td>
            <td><span class="chip" :class="p.congruent ? 'pass' : 'fail'">{{ p.congruent ? "✓" : "✗" }}</span></td>
            <td class="mono wrap">{{ p.gcd_minus }}</td>
            <td class="mono wrap">{{ p.gcd_plus }}</td>
            <td>
              <span v-if="!testedRows.has(p.dep_index)" class="chip">untested</span>
              <span v-else-if="p.factors" class="chip pass">{{ p.factors[0] }} × {{ p.factors[1] }}</span>
              <span v-else class="chip warn">trivial</span>
            </td>
            <td style="white-space: nowrap"><button @click="testRow(p.dep_index)">Test</button> <button @click="chosen = p.basis" title="Show above and in Stage B">view</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="dim" style="margin-top: 8px">
      Trace stores every basis vector plus dependencies 1…64 in the reference's enumeration order (bit 0 = last free column).
    </div>

    <div v-if="shown" class="banner"><span>🎉 Factors found</span><b class="mono">{{ N }} = {{ shown[0] }} × {{ shown[1] }}</b></div>
  </section>
</template>

<style scoped>
.dim { color: var(--text-faint); font-size: 12px; }
.chk { font-size: 12px; color: var(--text-dim); display: inline-flex; gap: 5px; align-items: center; cursor: pointer; }
.pair { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(240px, 1fr); gap: 18px; padding: 14px; border: 1px solid var(--border-soft); border-radius: 12px; background: var(--bg-elev); transition: box-shadow .3s, border-color .3s; }
@media (max-width: 900px) { .pair { grid-template-columns: 1fr; } }
.pair.win { border-color: var(--pass); box-shadow: 0 0 0 3px var(--pass-bg), 0 0 28px var(--pass-bg); }
.eq { margin-top: 10px; font-size: 13px; }
.eq .k { display: inline-block; min-width: 42px; font-weight: 750; color: var(--accent); font-family: var(--font-mono); }
.val { font-size: 12.5px; word-break: break-all; margin-top: 2px; color: var(--text); }
.result { display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 6px; text-align: center; border-left: 1px dashed var(--border); padding-left: 18px; }
.result.idle { opacity: .7; }
.party { font-size: 18px; font-weight: 750; color: var(--pass); animation: pop .5s ease-out; }
.nfac { font-size: 14px; word-break: break-all; }
.nfac b { color: var(--pass); }
.triv { font-size: 16px; font-weight: 700; color: var(--xfail); }
@keyframes pop { 0% { transform: scale(.6); opacity: 0; } 70% { transform: scale(1.12); } 100% { transform: scale(1); opacity: 1; } }
td.wrap { word-break: break-all; max-width: 180px; font-size: 11.5px; }
tr.cur { background: var(--accent-soft); }
.banner { margin-top: 16px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 12px 16px; border-radius: 12px; background: var(--pass-bg); color: var(--pass); font-weight: 650; animation: pop .5s ease-out; }
.banner b { color: var(--text); word-break: break-all; }
</style>
