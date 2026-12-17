<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { fmtInt, type SquarePair, type Trace } from "../../lib/trace";
import SectionShell from "./SectionShell.vue";
import Callout from "./Callout.vue";
import SymSplit from "./SymSplit.vue";

const props = defineProps<{ trace: Trace; symbolic?: boolean }>();
const dep = defineModel<number>("dep", { required: true });
const digits = defineModel<number>("digits", { required: true });
const qr = defineModel<boolean>("qr", { required: true });

const N = computed(() => props.trace.n);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));
const cards = computed<SquarePair[]>(() => {
  const list = props.trace.square_pairs.filter((p) => p.basis.length === 1);
  const first = props.trace.first_split_dep;
  if (first && !list.some((p) => p.dep_index === first)) {
    const extra = props.trace.square_pairs.find((p) => p.dep_index === first);
    if (extra) list.push(extra);
  }
  return list;
});
const pair = computed(() => props.trace.square_pairs.find((p) => p.dep_index === dep.value) ?? null);
const rows = computed(() => (pair.value ? pair.value.relations.map((i) => props.trace.relations[i]) : []));
const usedCols = computed(() => {
  const idx: number[] = [];
  fb.value.forEach((_, c) => {
    if (rows.value.some((r) => r.exponents[c] > 0)) idx.push(c);
  });
  return idx;
});

const tested = ref<Set<number>>(new Set());
watch(
  () => props.trace,
  () => (tested.value = new Set()),
);
const isTested = (p: SquarePair) => tested.value.has(p.dep_index);
const test = (p: SquarePair) => (tested.value = new Set(tested.value).add(p.dep_index));
const testAll = () => (tested.value = new Set(cards.value.map((p) => p.dep_index)));
const splitting = computed(() => cards.value.filter((p) => !p.trivial));
const allDone = computed(() => cards.value.every(isTested));
const found = computed(() => cards.value.find((p) => isTested(p) && !p.trivial) ?? null);

const names = (p: SquarePair) => p.basis.map((j) => "v" + (j + 1)).join(" ⊕ ");
const halves = computed(() => (pair.value ? pair.value.summed_exponents.map((s, i) => ({ p: fb.value[i], h: s >> 1 })).filter((x) => x.h > 0) : []));
const reason = (p: SquarePair) => (p.gcd_minus === N.value ? "X ≡ Y (mod N), so X − Y is a multiple of N: gcd = N" : p.gcd_plus === N.value ? "X ≡ −Y (mod N), so X + Y is a multiple of N and X − Y shares nothing with N: gcd = 1" : "both gcds are trivial");
const k = computed(() => props.trace.elimination.nullity);
</script>

<template>
  <SectionShell n="5" kicker="Step 4 · the payoff" title="The magic trick: a difference of squares" id="sec-magic">
    <p class="p">
      Each null-space recipe from step 3 is a finished puzzle. Multiply the chosen rows' <b class="mono">x</b> values to get <b class="mono">X</b>. Their Q values multiply to a perfect square, whose square root <b class="mono">Y</b> we can read straight off the exponents — just halve them.
      Since each <span class="mono">x² ≡ Q (mod N)</span>, we get <b class="mono">X² ≡ Y² (mod N)</b> — and then a single gcd may split N. Click a recipe.
    </p>

    <SymSplit v-if="symbolic" :digits="digits" :qr="qr" />
    <template v-else>
    <div class="cards">
      <button v-for="c in cards" :key="c.dep_index" class="card-r" :class="{ on: c.dep_index === dep, ok: isTested(c) && !c.trivial, no: isTested(c) && c.trivial }" @click="dep = c.dep_index">
        <b class="mono">{{ names(c) }}</b>
        <small>{{ c.relations.length }} rows</small>
        <span class="v">{{ !isTested(c) ? "?" : c.trivial ? "trivial" : "splits N" }}</span>
      </button>
      <button class="primary all" @click="testAll">Try all null-space recipes</button>
    </div>
    <div v-if="allDone" class="dim">
      {{ splitting.length }} of {{ cards.length }} recipes split N{{ splitting.length < cards.length ? "; the rest hit X ≡ ±Y" : "" }}.
    </div>

    <div v-if="pair" class="work">
      <div class="label">Recipe {{ names(pair) }}: multiply rows {{ pair.relations.map((r) => "#" + (r + 1)).join(", ") }}</div>
      <div class="tscroll">
        <table class="rel">
          <thead><tr><th>row</th><th>x</th><th>Q(x) = x² mod N</th><th>prime factors of Q</th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.index">
              <td class="mono dim">#{{ r.index + 1 }}</td>
              <td class="mono">{{ fmtInt(r.x) }}</td>
              <td class="mono">{{ fmtInt(r.q) }}</td>
              <td class="mono">
                <template v-for="(c, i) in usedCols.filter((c) => r.exponents[c] > 0)" :key="c"><template v-if="i"> · </template>{{ fb[c] }}<sup v-if="r.exponents[c] > 1">{{ r.exponents[c] }}</sup></template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="steps">
        <div class="stp">
          <div class="s1">Add up each prime's exponent — all even</div>
          <div class="chips">
            <template v-for="(s, i) in pair.summed_exponents" :key="i"><span v-if="s > 0" class="chip pass">{{ fb[i] }}<sup>{{ s }}</sup></span></template>
          </div>
          <div class="dim">so the product of the Q's is a square: <span class="mono">Y = </span>
            <span class="mono"><template v-for="(t, i) in halves" :key="t.p"><template v-if="i"> · </template>{{ t.p }}<sup v-if="t.h > 1">{{ t.h }}</sup></template></span> (half of each exponent)
          </div>
        </div>
        <div class="stp">
          <div class="s1">The pair</div>
          <div class="mono big">X = ∏ x mod N = {{ fmtInt(pair.X) }}</div>
          <div class="mono big">Y = ∏ p<sup>e/2</sup> mod N = {{ fmtInt(pair.Y) }}</div>
        </div>
        <div class="stp">
          <div class="s1">Check the congruence</div>
          <div class="mono">X² mod N = {{ fmtInt(pair.x2_mod_n) }}</div>
          <div class="mono">Y² mod N = {{ fmtInt(pair.y2_mod_n) }}</div>
          <span class="chip" :class="pair.congruent ? 'pass' : 'fail'">{{ pair.congruent ? "✓ equal — X² ≡ Y² (mod N)" : "✗ not equal" }}</span>
        </div>
      </div>

      <div class="test">
        <button class="primary" @click="test(pair)">Test gcd(X − Y, N)</button>
        <template v-if="isTested(pair)">
          <div class="mono gc">gcd(X − Y, N) = <b>{{ fmtInt(pair.gcd_minus) }}</b></div>
          <div class="mono gc">gcd(X + Y, N) = <b>{{ fmtInt(pair.gcd_plus) }}</b></div>
        </template>
      </div>
      <div v-if="isTested(pair)" class="result" :class="pair.trivial ? 'triv' : 'win'">
        <template v-if="pair.factors">
          <div class="party">🎉 Non-trivial split</div>
          <div class="mono fin">{{ fmtInt(N) }} = <b>{{ fmtInt(pair.factors[0]) }}</b> × <b>{{ fmtInt(pair.factors[1]) }}</b></div>
          <div class="dim">The gcd pulled out one prime factor; dividing N by it gives the other.</div>
        </template>
        <template v-else>
          <div class="party tr">Trivial split — no luck with this recipe</div>
          <div class="dim">{{ reason(pair) }}. Try another recipe: that is exactly what the algorithm does.</div>
        </template>
      </div>
    </div>

    <div v-if="found && !(pair && isTested(pair) && pair.factors)" class="banner mono">🎉 Recipe {{ names(found) }} found it: {{ fmtInt(N) }} = {{ fmtInt(found.factors![0]) }} × {{ fmtInt(found.factors![1]) }}</div>

    <Callout kind="why" title="Why a little extra margin pays off">
      About half of all square pairs are trivial (X ≡ ±Y). With <b>k</b> independent null-space vectors there are <b>2<sup>k</sup> − 1</b> recipes (XOR any subset of them), so the chance that <i>all</i> are trivial shrinks roughly like <b>2<sup>−k</sup></b>.
      This run has k = {{ k }} → {{ 2 ** Math.min(k, 30) - 1 > 1e6 ? "over a million" : 2 ** k - 1 }} recipes. One extra row buys at least one vector; a few more make failure vanishingly unlikely — at the price of a slightly bigger matrix.
    </Callout>
    </template>
  </SectionShell>
</template>

<style scoped>
.p { margin: 0; font-size: 15px; line-height: 1.65; color: var(--text-dim); max-width: 780px; }
.p b { color: var(--text); }
.dim { color: var(--text-faint); font-size: 12.5px; }
.cards { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.card-r { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 8px 14px; min-width: 96px; border-radius: 12px; }
.card-r small { color: var(--text-faint); font-size: 11px; }
.card-r .v { font-size: 11px; font-weight: 700; color: var(--text-faint); margin-top: 2px; }
.card-r.on { border-color: var(--accent); background: var(--accent-soft); }
.card-r.ok { border-color: var(--pass); }
.card-r.ok .v { color: var(--pass); }
.card-r.no .v { color: var(--xfail); }
.all { margin-left: 6px; }
.work { border: 1px solid var(--border-soft); border-radius: 14px; padding: 16px 18px; background: var(--bg-elev); display: flex; flex-direction: column; gap: 14px; }
.tscroll { overflow-x: auto; }
.rel { font-size: 12.5px; }
.rel th, .rel td { padding: 4px 10px; position: static; background: transparent; }
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
.stp { border: 1px solid var(--border-soft); border-radius: 12px; padding: 10px 14px; background: var(--panel); display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
.s1 { font-weight: 650; font-size: 12.5px; }
.chips { display: flex; gap: 5px; flex-wrap: wrap; }
.big { font-size: 13px; word-break: break-all; }
.test { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
.gc b { color: var(--text); }
.gc { font-size: 13px; color: var(--text-dim); }
.result { border-radius: 12px; padding: 12px 16px; display: flex; flex-direction: column; gap: 4px; }
.result.win { background: var(--pass-bg); }
.result.triv { background: var(--xfail-bg); }
.party { font-size: 17px; font-weight: 750; color: var(--pass); animation: pop .45s ease-out; }
.party.tr { color: var(--xfail); font-size: 15px; }
.fin { font-size: 15px; word-break: break-all; }
.fin b { color: var(--pass); }
.banner { padding: 10px 16px; border-radius: 12px; background: var(--pass-bg); color: var(--pass); font-weight: 650; font-size: 13px; word-break: break-all; }
@keyframes pop { 0% { transform: scale(.7); opacity: 0; } 70% { transform: scale(1.06); } 100% { transform: scale(1); opacity: 1; } }
</style>
