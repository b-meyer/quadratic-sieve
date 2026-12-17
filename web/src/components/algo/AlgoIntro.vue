<script setup lang="ts">
defineProps<{ specVersion: number | null }>();

function jump(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

interface S { n: number; title: string; math: string; desc: string; where: string }
const stages: S[] = [
  { n: 1, title: "Smoothness bound", math: "B = trunc(1.25 · L(N)^(√2/4)),  L(N) = e^√(ln N · ln ln N)", desc: "B grows sub-exponentially with N; M = B + 1 relations are enough to guarantee a dependency.", where: "scaling" },
  { n: 2, title: "Factor base", math: "FB = first B primes", desc: "The B columns of the exponent matrix. No quadratic-residue filtering in v1.", where: "scaling" },
  { n: 3, title: "Sieve for smooth relations", math: "x = ⌊√N⌋ + t,   Q = x² mod N,   Q = ∏ pᵢ^eᵢ", desc: "Keep x when Q factors completely over FB; its Gödel vector e is the next matrix row.", where: "A" },
  { n: 4, title: "Parity matrix", math: "A[i][j] = eⱼ[i] mod 2", desc: "Only the parity of each exponent matters — even exponents already look like squares.", where: "A" },
  { n: 5, title: "GF(2) null space", math: "RREF(A);  nullity = M − rank;  Σ_{j∈S} eⱼ ≡ 0 (mod 2)", desc: "Gauss–Jordan over GF(2); each free column spawns one dependency, enumerated as i = 1 … 2^nullity − 1.", where: "B" },
  { n: 6, title: "Congruence of squares", math: "X = ∏ xⱼ,   Y = ∏ pᵢ^(Σeⱼ[i]/2),   X² ≡ Y² (mod N)", desc: "The product of the selected Q values is a perfect square, so Y is an exact integer.", where: "C" },
  { n: 7, title: "Extract a factor", math: "P = gcd(|X − Y|, N),   Q = gcd(X + Y, N)", desc: "N | (X−Y)(X+Y); unless X ≡ ±Y the gcds split N. Otherwise try the next dependency.", where: "C" },
];
const versions = [
  { v: "v1", state: "current", cls: "pass", items: ["B = trunc(1.25·L(N)^(√2/4)), M = B + 1", "factor base = first B primes (no filtering)", "smooth relations by trial division / gcd", "dependencies tried in enumeration order"] },
  { v: "v2 preview", state: "tuning", cls: "warn", items: ["stage 2: keep only primes with (N/p) ≠ −1", "stage 3: logarithmic sieve instead of per-x trial division", "stage 1: re-tune α, c and the relation margin"] },
];
</script>

<template>
  <section class="card">
    <div class="row">
      <div>
        <div class="eyebrow">core/spec/algorithm.md</div>
        <h1 style="font-size: 20px; margin: 2px 0 6px">The Quadratic Sieve, laid out</h1>
      </div>
      <div class="spacer"></div>
      <span class="chip accent">spec_version {{ specVersion ?? 1 }}</span>
      <span class="chip">read-only · replays real runs of langs/python</span>
    </div>
    <p class="card-sub" style="max-width: 880px">
      Find two different square roots of the same number modulo N and a factor falls out of a gcd. The sieve manufactures them: it collects values <code>x² mod N</code> built only from small primes,
      then linear algebra mod 2 multiplies some of them into a perfect square. Below: the seven stages, how B and M are derived from N, and a replay of recorded runs.
    </p>
    <div class="ribbon">
      <div v-for="s in stages" :key="s.n" class="st" :class="'w-' + s.where">
        <div class="st-head"><span class="stage-no">{{ s.n }}</span><b>{{ s.title }}</b></div>
        <div class="st-math mono">{{ s.math }}</div>
        <div class="st-desc">{{ s.desc }}</div>
        <div class="st-where">
          <a v-if="s.where === 'scaling'" href="#algorithm" @click.prevent="jump('scaling')">↓ scaling explorer</a>
          <a v-else href="#algorithm" @click.prevent="jump('stage-' + s.where.toLowerCase())">↓ Stage {{ s.where }} in the walkthrough</a>
        </div>
      </div>
    </div>
    <div class="vers">
      <div v-for="x in versions" :key="x.v" class="ver">
        <div class="row" style="margin-bottom: 4px"><b>{{ x.v }}</b><span class="chip" :class="x.cls">{{ x.state }}</span></div>
        <ul><li v-for="i in x.items" :key="i">{{ i }}</li></ul>
      </div>
      <div class="ver note">
        <b>Reading B correctly</b>
        <p>In spec v1, B is the <i>number</i> of primes in the factor base (the first B primes), not an upper bound on their size. A matrix therefore has M ≈ B rows and B columns.</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.ribbon { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 10px; margin-top: 8px; }
.st { border: 1px solid var(--border-soft); background: var(--bg-elev); border-radius: 12px; padding: 12px 14px; display: flex; flex-direction: column; gap: 6px; }
.st.w-A { border-top: 3px solid var(--c1); }
.st.w-B { border-top: 3px solid var(--c5); }
.st.w-C { border-top: 3px solid var(--c2); }
.st.w-scaling { border-top: 3px solid var(--c3); }
.st-head { display: flex; align-items: center; }
.st-head .stage-no { width: 22px; height: 22px; font-size: 12px; margin-right: 8px; }
.st-math { font-size: 11.5px; color: var(--accent); line-height: 1.45; }
.st-desc { font-size: 12.5px; color: var(--text-dim); flex: 1; }
.st-where { font-size: 11.5px; }
.vers { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; margin-top: 14px; }
.ver { border: 1px dashed var(--border); border-radius: 12px; padding: 10px 14px; font-size: 12.5px; color: var(--text-dim); }
.ver .row { gap: 8px; }
.ver b { color: var(--text); }
.ver ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 2px; }
.ver p { margin: 4px 0 0; }
</style>
