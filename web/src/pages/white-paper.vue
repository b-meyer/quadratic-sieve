<script setup lang="ts">
import { useHead } from '@unhead/vue';

useHead({
  title: 'White Paper — QSP — Quadratic Sieve Portable',
  meta: [
    {
      name: 'description',
      content:
        'Draft outline of the QSP white paper on agentic algorithm adaptation and testing: one Quadratic Sieve algorithm ported identically across 6 language families and 33 runtimes with automated parity verification.',
    },
  ],
});

const sections: { title: string; points: string[] }[] = [
  {
    title: 'Executive Summary (Abstract)',
    points: [
      'Core thesis: agentic software workflows porting SIQS faithfully across 6 language families and 33 runtimes, with automated parity verification.',
      'Headline results: 33/33 targets at 44/44 conformance, 0 counter differences, and a ~10.9× spread between the fastest and slowest language up to 48 digits.',
    ],
  },
  {
    title: 'Why This Benchmark Exists (The Problem with Language Benchmarks)',
    points: [
      'Why typical cross-language benchmarks are hard to trust: divergent algorithms, shortcuts and toy loops.',
      'Why Quadratic Sieve is a strong stress test: memory-bandwidth sieving, big-integer arithmetic, modular math and GF(2) linear algebra.',
    ],
  },
  {
    title: 'Methodology: Agentic Algorithm Adaptation',
    points: [
      'Spec-first architecture built on Spec v3.',
      'Keeping 33 runtimes across C, Rust, C#, Go, JS and Python evolving in lockstep.',
      'Separating algorithmic upgrades from runtime-specific tuning.',
    ],
  },
  {
    title: 'Verification: Agentic Testing & Exact Parity',
    points: [
      'Two-layer verification: 44/44 correctness conformance plus 7-counter parity (factor base, polynomials, sieve hits, relations, matrix work).',
      'Turning "it passes" into a deterministic contract.',
    ],
  },
  {
    title: 'Key Findings & Runtime Takeaways',
    points: [
      'Highlights from the current sweep: fastest runtimes, family spreads, within-family compiler/runtime differences and stage bottlenecks.',
      'What the results tell engineering teams about compiled vs. JIT vs. interpreted CPU/memory-bound workloads.',
      'What is intentionally out of scope: startup-only scripts, I/O and multi-threading.',
    ],
  },
  {
    title: 'Methodology Limits & Roadmap',
    points: [
      'Current scope: single-threaded Spec v3 up to 48 digits, controlled hardware and trimmed-tier timing.',
      'Next phases: multi-threaded SIQS across all 6 families with an ST/MT comparison; 2-large-prime, ECM and Block Lanczos.',
    ],
  },
];
</script>

<template>
  <div class="stack">
    <section class="card">
      <div class="eyebrow">Technical White Paper · Agentic Algorithm Adaptation &amp; Testing</div>
      <div class="title-row">
        <h1 class="h1">White Paper</h1>
        <span class="chip warn draft-pill">Draft outline</span>
      </div>
      <p class="notice" role="note">
        Working outline — sections below map out the planned white paper for IT and engineering
        leaders. Full prose, citations, and embedded figures are in progress.
      </p>
    </section>

    <section
      v-for="(s, i) in sections"
      :key="s.title"
      class="card outline"
      :aria-labelledby="'wp-' + (i + 1)"
    >
      <h2 :id="'wp-' + (i + 1)" class="sec-title">
        <span class="num">{{ i + 1 }}</span
        >{{ s.title }}
      </h2>
      <ul class="points">
        <li v-for="(p, j) in s.points" :key="j">{{ p }}</li>
      </ul>
    </section>

    <section class="card outline" aria-labelledby="wp-7">
      <h2 id="wp-7" class="sec-title">
        <span class="num">7</span>References &amp; Further Reading
      </h2>
      <ul class="points">
        <li><RouterLink to="/">Home</RouterLink> — results, leaderboard and performance charts.</li>
        <li>
          <RouterLink to="/algorithm">Algorithm</RouterLink> — the full walkthrough of the Quadratic
          Sieve.
        </li>
        <li><RouterLink to="/log">Logs</RouterLink> — the algorithm and language changelog.</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.eyebrow {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-faint);
  font-weight: 700;
}
.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 2px 0 4px;
}
.h1 {
  font-size: 20px;
  margin: 0;
}
.draft-pill {
  font-weight: 700;
  letter-spacing: 0.02em;
}
.notice {
  margin: 10px 0 0;
  padding: 10px 14px;
  border: 1px dashed var(--border);
  border-left: 3px solid var(--xfail);
  border-radius: 10px;
  background: var(--bg-elev);
  color: var(--text-dim);
  font-size: 13px;
  line-height: 1.5;
  max-width: 820px;
}
.sec-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 650;
  margin: 0 0 8px;
}
.num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  border-radius: 7px;
  background: var(--accent-soft);
  color: var(--accent);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 750;
}
.points {
  margin: 0;
  padding-left: 52px;
  color: var(--text-dim);
  font-size: 13.5px;
  line-height: 1.55;
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-width: 860px;
}
.points a {
  color: var(--accent);
  font-weight: 600;
}
@media (max-width: 600px) {
  .points {
    padding-left: 22px;
  }
}
</style>
