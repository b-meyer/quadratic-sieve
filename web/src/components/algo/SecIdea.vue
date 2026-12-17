<script setup lang="ts">
import { computed } from "vue";
import { fmtInt, type Trace } from "../../lib/trace";
import SectionShell from "./SectionShell.vue";

const props = defineProps<{ trace: Trace }>();
const spoiler = computed(() => props.trace.square_pairs.find((p) => !p.trivial) ?? null);
const steps = [
  { n: 2, id: "sec-fb", t: "Pick a small toolkit of primes", d: "the factor base, B primes" },
  { n: 3, id: "sec-sieve", t: "Hunt for smooth squares", d: "slide a window of M values, fill a matrix" },
  { n: 4, id: "sec-gf2", t: "Find the dependencies", d: "linear algebra over GF(2)" },
  { n: 5, id: "sec-magic", t: "Cash in the square pair", d: "difference of squares, then a gcd" },
];
const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
</script>

<template>
  <SectionShell n="1" kicker="The idea" title="Turn factoring into a square puzzle" id="sec-idea">
    <p class="lede">
      Our running example is <b class="mono nn">N = {{ fmtInt(trace.n) }}</b> ({{ trace.digits }} digits, ⌈√N⌉ = {{ trace.sqrt_n_ceil }}). It is the product of two primes, and we want to find them.
    </p>
    <p>
      The obvious way — divide by 2, 3, 5, 7, … — needs about √N tries. That is a few hundred for this N, but <b>10<sup>25</sup></b> for a 50-digit number: hopeless.
      The Quadratic Sieve avoids dividing N at all. It looks for two numbers <b class="mono">X</b> and <b class="mono">Y</b> whose squares are equal modulo N:
    </p>
    <div class="eq mono">X² ≡ Y² (mod N)  &nbsp;⇒&nbsp;  N divides (X − Y)(X + Y)</div>
    <p>
      So N divides the product, but — unless X ≡ ±Y — it divides <i>neither</i> factor. That forces N's two prime factors to be split between them, and
      <span class="mono">gcd(X − Y, N)</span> hands one of them to us. For a product of two primes, a random such pair works about <b>half the time</b>: the other half have X ≡ ±Y and teach us nothing, so we simply try another pair.
    </p>

    <div v-if="spoiler" class="spoil">
      <div class="label">A taste of the ending (real values from our trace)</div>
      <div class="mono sp">
        <span>X = {{ fmtInt(spoiler.X) }}</span><span>Y = {{ fmtInt(spoiler.Y) }}</span>
        <span>X² mod N = {{ fmtInt(spoiler.x2_mod_n) }}</span><span>Y² mod N = {{ fmtInt(spoiler.y2_mod_n) }}</span>
      </div>
      <div class="mono sp">gcd(X − Y, N) = <b>{{ fmtInt(spoiler.gcd_minus) }}</b> &nbsp;→&nbsp; a factor of N.</div>
    </div>

    <p class="hard">
      The whole difficulty is <b>finding</b> such an X and Y without already knowing the factors. The rest of this page shows how, in four steps — traced on this one N,
      then scaled up to 50 digits.
    </p>
    <ol class="roadmap">
      <li v-for="s in steps" :key="s.n" @click="jump(s.id)">
        <span class="b">{{ s.n }}</span><div><b>{{ s.t }}</b><small>{{ s.d }}</small></div>
      </li>
    </ol>
  </SectionShell>
</template>

<style scoped>
p { margin: 0; font-size: 15px; line-height: 1.65; color: var(--text-dim); max-width: 760px; }
p b, p i { color: var(--text); }
.lede { font-size: 16.5px; color: var(--text); }
.nn { color: var(--accent); }
.eq { font-size: 17px; text-align: center; padding: 14px 12px; border-radius: 12px; background: var(--bg-elev); border: 1px solid var(--border-soft); color: var(--text); }
.spoil { border: 1px dashed var(--border); border-radius: 12px; padding: 12px 16px; background: var(--bg-elev); display: flex; flex-direction: column; gap: 6px; }
.sp { font-size: 13px; display: flex; gap: 18px; flex-wrap: wrap; color: var(--text-dim); }
.sp b { color: var(--pass); font-size: 15px; }
.roadmap { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 10px; }
.roadmap li { display: flex; gap: 10px; align-items: flex-start; border: 1px solid var(--border-soft); border-radius: 12px; padding: 12px 14px; cursor: pointer; background: var(--bg-elev); transition: border-color .12s; }
.roadmap li:hover { border-color: var(--accent); }
.roadmap .b { flex: none; width: 22px; height: 22px; border-radius: 7px; background: var(--accent-soft); color: var(--accent); font-weight: 700; font-size: 12px; display: inline-flex; align-items: center; justify-content: center; }
.roadmap b { display: block; font-size: 13px; }
.roadmap small { color: var(--text-faint); font-size: 12px; }
</style>
