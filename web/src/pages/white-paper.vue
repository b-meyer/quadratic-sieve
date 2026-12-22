<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { SITE } from '@/site';

useHead({
  title: `White Paper · ${SITE.name}`,
  meta: [
    {
      name: 'description',
      content:
        'Draft outline of the QSP white paper on agentic algorithm adaptation and parity testing: one Self-Initializing Quadratic Sieve ported identically across 6 language families and 33 runtimes with automated parity verification.',
    },
  ],
});

const toc = [
  { id: 'abstract', label: 'Abstract' },
  { id: 's1', label: '1. Introduction & Motivation' },
  { id: 's2', label: '2. Methodology: Agentic Algorithm Adaptation' },
  { id: 's3', label: '3. Verification: Agentic Testing & Exact Parity' },
  { id: 's4', label: '4. Key Findings & Runtime Takeaways' },
  { id: 's5', label: '5. Scope, Limitations & Roadmap' },
  { id: 's6', label: '6. References & Companion Artifacts' },
];

const meta = [
  { k: 'Author', v: 'Blake Meyer' },
  { k: 'Project', v: 'QSP — Quadratic Sieve Portable' },
  { k: 'Baseline', v: 'Spec v3 (48d sweep)' },
  { k: 'Status', v: 'Working outline · Dec 2026' },
];
</script>

<template>
  <div class="wp">
    <aside class="toc" aria-label="Contents">
      <nav class="toc-inner">
        <div class="toc-title">Contents</div>
        <ol class="toc-list">
          <li v-for="t in toc" :key="t.id">
            <a :href="'#' + t.id">{{ t.label }}</a>
          </li>
        </ol>
        <div class="toc-draft"><span class="pill">Draft outline</span></div>
      </nav>
    </aside>

    <article class="sheet">
      <header class="title-block">
        <div class="kicker-row">
          <span class="kicker">Technical White Paper</span>
          <span class="sep" aria-hidden="true">·</span>
          <span class="pill">Draft outline</span>
        </div>
        <h1 class="paper-title">
          Agentic Algorithm Adaptation and Parity Testing Across 33 Runtimes
        </h1>
        <p class="paper-sub">
          A Controlled Cross-Language Study Using the Self-Initializing Quadratic Sieve (QSP)
        </p>
        <dl class="meta">
          <div v-for="m in meta" :key="m.k" class="meta-item">
            <dt>{{ m.k }}</dt>
            <dd>{{ m.v }}</dd>
          </div>
        </dl>
        <p class="draft-notice" role="note">
          <strong>Draft outline.</strong> Working outline — this document defines the structure,
          claims, and planned figures for the QSP white paper. Full narrative prose and formal
          citations are in progress.
        </p>
      </header>

      <details class="toc-mobile">
        <summary>Contents</summary>
        <ol class="toc-list">
          <li v-for="t in toc" :key="t.id">
            <a :href="'#' + t.id">{{ t.label }}</a>
          </li>
        </ol>
      </details>

      <section id="abstract" class="abstract" aria-labelledby="abstract-h">
        <h2 id="abstract-h" class="abstract-h">Abstract</h2>
        <p>
          This outline sets out a study of agentic algorithm adaptation: agentic software workflows
          port one compute-heavy algorithm, the Self-Initializing Quadratic Sieve (SIQS), faithfully
          and identically across 6 language families and 33 runtimes, with automated parity
          verification that every runtime performs the same mathematical steps. In the current
          results, all 33 runtimes pass 44/44 conformance checks with 0 counter differences, and the
          spread between the fastest and slowest language is ~10.9× on numbers of up to 48 digits,
          giving an apples-to-apples basis for comparing language and runtime performance.
        </p>
        <p class="keywords">
          <span class="kw-label">Keywords:</span> Agentic software engineering · Cross-language
          benchmarking · Self-Initializing Quadratic Sieve · Deterministic parity testing · Runtime
          performance
        </p>
      </section>

      <hr class="rule" />

      <section id="s1" class="sec" aria-labelledby="s1-h">
        <h2 id="s1-h" class="sec-h">
          <span class="sec-num">1.</span>Introduction &amp; Motivation
        </h2>
        <h3 id="s1-1" class="sub-h">
          <span class="sec-num">1.1</span>The Problem with Language Benchmarks
        </h3>
        <ul class="wp-outline">
          <li>
            Why typical cross-language benchmarks are hard to trust: divergent algorithms, shortcuts
            and toy loops.
          </li>
          <li>What a controlled, identical-algorithm comparison requires.</li>
        </ul>
        <h3 id="s1-2" class="sub-h">
          <span class="sec-num">1.2</span>Why Integer Factorization (SIQS)
        </h3>
        <ul class="wp-outline">
          <li>
            Why Quadratic Sieve is a strong stress test: memory-bandwidth sieving, big-integer
            arithmetic, modular math and GF(2) linear algebra.
          </li>
        </ul>
      </section>

      <hr class="rule" />

      <section id="s2" class="sec" aria-labelledby="s2-h">
        <h2 id="s2-h" class="sec-h">
          <span class="sec-num">2.</span>Methodology: Agentic Algorithm Adaptation
        </h2>
        <h3 id="s2-1" class="sub-h">
          <span class="sec-num">2.1</span>Spec-First Architecture (Spec v3)
        </h3>
        <ul class="wp-outline">
          <li>Spec-first architecture built on Spec v3 as the single source of truth.</li>
        </ul>
        <h3 id="s2-2" class="sub-h">
          <span class="sec-num">2.2</span>Multi-Runtime Porting in Lockstep
        </h3>
        <ul class="wp-outline">
          <li>Keeping 33 runtimes across C, Rust, C#, Go, JS and Python evolving in lockstep.</li>
        </ul>
        <h3 id="s2-3" class="sub-h"><span class="sec-num">2.3</span>Guardrails Against Drift</h3>
        <ul class="wp-outline">
          <li>Separating algorithmic upgrades from runtime-specific tuning.</li>
        </ul>
      </section>

      <hr class="rule" />

      <section id="s3" class="sec" aria-labelledby="s3-h">
        <h2 id="s3-h" class="sec-h">
          <span class="sec-num">3.</span>Verification: Agentic Testing &amp; Exact Parity
        </h2>
        <h3 id="s3-1" class="sub-h">
          <span class="sec-num">3.1</span>Two-Layer Conformance (44/44)
        </h3>
        <ul class="wp-outline">
          <li>Layer one: 44/44 correctness conformance for every runtime.</li>
        </ul>
        <h3 id="s3-2" class="sub-h">
          <span class="sec-num">3.2</span>The 7-Counter Parity Contract
        </h3>
        <ul class="wp-outline">
          <li>
            Layer two: 7-counter parity (factor base, polynomials, sieve hits, relations, matrix
            work).
          </li>
          <li>Turning "it passes" into a deterministic contract.</li>
        </ul>
        <div class="placeholder" role="note">
          <span class="ph-label">Table 1 (planned)</span> — Seven-counter parity contract and
          verification tolerances
        </div>
      </section>

      <hr class="rule" />

      <section id="s4" class="sec" aria-labelledby="s4-h">
        <h2 id="s4-h" class="sec-h">
          <span class="sec-num">4.</span>Key Findings &amp; Runtime Takeaways
        </h2>
        <h3 id="s4-1" class="sub-h">
          <span class="sec-num">4.1</span>Cross-Family &amp; Within-Family Spread
        </h3>
        <ul class="wp-outline">
          <li>
            Highlights from the current sweep: fastest runtimes, family spreads and within-family
            compiler/runtime differences.
          </li>
          <li>
            What the results tell engineering teams about compiled vs. JIT vs. interpreted
            CPU/memory-bound workloads.
          </li>
        </ul>
        <h3 id="s4-2" class="sub-h"><span class="sec-num">4.2</span>Stage-Level Bottlenecks</h3>
        <ul class="wp-outline">
          <li>Stage bottlenecks: which stage of the algorithm dominates for each language.</li>
        </ul>
        <h3 id="s4-3" class="sub-h">
          <span class="sec-num">4.3</span>What This Study Does — and Does Not — Measure
        </h3>
        <ul class="wp-outline">
          <li>
            What is intentionally out of scope: startup-only scripts, I/O and multi-threading.
          </li>
        </ul>
        <div class="placeholder" role="note">
          <span class="ph-label">Figure 1 (planned)</span> — Live runtime leaderboard, scaling
          curves, and stage breakdown (see <RouterLink to="/">Home</RouterLink>)
        </div>
      </section>

      <hr class="rule" />

      <section id="s5" class="sec" aria-labelledby="s5-h">
        <h2 id="s5-h" class="sec-h">
          <span class="sec-num">5.</span>Scope, Limitations &amp; Roadmap
        </h2>
        <h3 id="s5-1" class="sub-h"><span class="sec-num">5.1</span>Current Experimental Scope</h3>
        <ul class="wp-outline">
          <li>
            Current scope: single-threaded Spec v3 up to 48 digits, controlled hardware and
            trimmed-tier timing.
          </li>
        </ul>
        <h3 id="s5-2" class="sub-h">
          <span class="sec-num">5.2</span>Planned Phases: Multi-Threading &amp; Beyond 60 Digits
        </h3>
        <ul class="wp-outline">
          <li>Multi-threaded SIQS across all 6 families with an ST/MT comparison.</li>
          <li>2-large-prime, ECM and Block Lanczos.</li>
        </ul>
      </section>

      <hr class="rule" />

      <section id="s6" class="sec" aria-labelledby="s6-h">
        <h2 id="s6-h" class="sec-h">
          <span class="sec-num">6.</span>References &amp; Companion Artifacts
        </h2>
        <ol class="refs">
          <li>
            <span class="ref-num">[1]</span>
            <span
              ><RouterLink to="/">Home</RouterLink> — results, leaderboard and performance
              charts.</span
            >
          </li>
          <li>
            <span class="ref-num">[2]</span>
            <span
              ><RouterLink to="/algorithm">Algorithm</RouterLink> — the full walkthrough of the
              Quadratic Sieve.</span
            >
          </li>
          <li>
            <span class="ref-num">[3]</span>
            <span
              ><RouterLink to="/log">Logs</RouterLink> — the algorithm and language changelog.</span
            >
          </li>
        </ol>
      </section>
    </article>
  </div>
</template>

<style scoped>
.wp {
  display: grid;
  grid-template-columns: 210px minmax(0, 1fr);
  gap: 28px;
  justify-content: center;
  align-items: start;
}

/* ---- Contents sidebar ---- */
.toc {
  position: sticky;
  top: calc(var(--nav-h, 56px) + 20px);
  min-width: 0;
}
.toc-title {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-faint);
  font-weight: 700;
  padding: 0 10px 8px;
  border-bottom: 1px solid var(--border-soft);
  margin-bottom: 8px;
}
.toc-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.toc-list a {
  display: block;
  padding: 5px 10px;
  border-left: 2px solid transparent;
  border-radius: 0 6px 6px 0;
  color: var(--text-dim);
  font-size: 12.5px;
  line-height: 1.4;
  text-decoration: none;
}
.toc-list a:hover {
  color: var(--accent);
  border-left-color: var(--accent);
  background: var(--accent-soft);
}
.toc-draft {
  padding: 12px 10px 0;
}
.toc-mobile {
  display: none;
  margin: 18px 0 0;
  border: 1px solid var(--border-soft);
  border-radius: var(--radius-panel);
  padding: 8px 12px;
  background: var(--bg-elev);
}
.toc-mobile summary {
  cursor: pointer;
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-dim);
}
.toc-mobile .toc-list {
  margin-top: 6px;
}

/* ---- Document sheet ---- */
.sheet {
  min-width: 0;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: var(--radius-panel);
  box-shadow: var(--shadow);
  padding: 52px 48px 60px;
  color: var(--text);
  font-size: 15px;
  line-height: 1.68;
}
.kicker-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.kicker {
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  font-weight: 700;
  color: var(--text-faint);
}
.sep {
  color: var(--text-faint);
}
.pill {
  display: inline-flex;
  align-items: center;
  padding: 1px 9px;
  border-radius: 999px;
  border: 1px solid transparent;
  background: var(--xfail-bg);
  color: var(--xfail);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  line-height: 1.6;
}
.paper-title {
  font-size: clamp(24px, 3vw, 32px);
  line-height: 1.22;
  letter-spacing: -0.015em;
  margin: 14px 0 8px;
  font-weight: 750;
}
.paper-sub {
  margin: 0 0 22px;
  font-size: 16.5px;
  font-style: italic;
  color: var(--text-dim);
  line-height: 1.5;
}
.meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 18px;
  margin: 0;
  padding: 12px 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}
.meta-item {
  min-width: 0;
}
.meta dt {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-weight: 700;
  color: var(--text-faint);
}
.meta dd {
  margin: 2px 0 0;
  font-size: 13px;
  color: var(--text);
  line-height: 1.45;
}
.draft-notice {
  margin: 18px 0 0;
  padding: 10px 14px;
  border: 1px dashed var(--xfail);
  border-radius: var(--radius-panel);
  background: var(--xfail-bg);
  color: var(--text-dim);
  font-size: 13px;
  line-height: 1.55;
}
.draft-notice strong {
  color: var(--xfail);
}
.title-block {
  padding-bottom: 26px;
  border-bottom: 2px solid var(--border);
}

/* ---- Abstract ---- */
.abstract {
  margin: 28px 0 0;
  padding: 14px 20px 6px;
  border-left: 3px solid var(--accent);
  background: var(--accent-soft);
  border-radius: 0 8px 8px 0;
}
.abstract-h {
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  margin: 0 0 6px;
  font-weight: 750;
}
.abstract p {
  margin: 0 0 10px;
  font-size: 14.5px;
}
.keywords {
  color: var(--text-dim);
  font-size: 13px !important;
}
.kw-label {
  font-weight: 700;
  color: var(--text);
}

/* ---- Body ---- */
.rule {
  border: 0;
  border-top: 1px solid var(--border-soft);
  margin: 30px 0 0;
}
.sec {
  padding-top: 26px;
}
#abstract,
.sec,
.sub-h {
  scroll-margin-top: calc(var(--nav-h, 56px) + 24px);
}
.sec-h {
  display: flex;
  gap: 10px;
  font-size: 21px;
  line-height: 1.3;
  margin: 0 0 12px;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.sub-h {
  display: flex;
  gap: 10px;
  font-size: 16px;
  line-height: 1.4;
  margin: 18px 0 6px;
  font-weight: 650;
}
.sec-num {
  flex: 0 0 auto;
  color: var(--accent);
  font-variant-numeric: tabular-nums;
}
.wp-outline {
  margin: 0 0 4px;
  padding-left: 24px;
  color: var(--text-dim);
}
.wp-outline li {
  margin: 3px 0;
}
.wp-outline li::marker {
  color: var(--text-faint);
}
.placeholder {
  margin: 18px 0 4px;
  padding: 18px 16px;
  border: 1px dashed var(--border);
  border-radius: 6px;
  background: var(--bg-elev);
  color: var(--text-dim);
  font-size: 13px;
  text-align: center;
  line-height: 1.5;
}
.ph-label {
  font-weight: 700;
  color: var(--text);
}
.placeholder a,
.refs a {
  color: var(--accent);
  font-weight: 600;
}
.refs {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: var(--text-dim);
  font-size: 14.5px;
}
.refs li {
  display: grid;
  grid-template-columns: 34px 1fr;
  gap: 4px;
}
.ref-num {
  font-family: var(--font-mono);
  color: var(--text-faint);
}

/* ---- Responsive ---- */
@media (max-width: 959px) {
  .wp {
    grid-template-columns: minmax(0, 1fr);
  }
  .toc {
    display: none;
  }
  .toc-mobile {
    display: block;
  }
}
@media (max-width: 720px) {
  .sheet {
    padding: 32px 24px 40px;
  }
  .meta {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 420px) {
  .sheet {
    padding: 26px 16px 32px;
    font-size: 14.5px;
  }
  .meta {
    grid-template-columns: 1fr;
  }
}

/* ---- Print ---- */
@media print {
  .wp {
    display: block;
  }
  .toc,
  .toc-mobile {
    display: none;
  }
  .sheet {
    border: 0;
    box-shadow: none;
    padding: 0;
    max-width: none;
  }
  .sec,
  .abstract,
  .placeholder {
    break-inside: avoid;
  }
}
</style>
