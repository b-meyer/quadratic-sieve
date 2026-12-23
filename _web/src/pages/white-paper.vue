<template>
  <div
    class="grid grid-cols-[210px_minmax(0,1fr)] items-start justify-center gap-28 max-[960px]:grid-cols-[minmax(0,1fr)] print:block"
  >
    <aside
      class="sticky top-[calc(var(--nav-h)+20px)] min-w-0 max-[960px]:hidden print:hidden"
      aria-label="Contents"
    >
      <nav>
        <div
          class="text-faint border-line-soft mb-8 border-b px-10 pb-8 text-[11px] font-bold !tracking-[0.08em] uppercase"
        >
          Contents
        </div>
        <ol class="m-0 flex list-none flex-col gap-2 p-0">
          <li>
            <a
              href="#abstract"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >Abstract</a
            >
          </li>
          <li>
            <a
              href="#s1"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >1. Introduction &amp; Motivation</a
            >
          </li>
          <li>
            <a
              href="#s2"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >2. Methodology: Agentic Algorithm Adaptation</a
            >
          </li>
          <li>
            <a
              href="#s3"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >3. Verification: Agentic Testing &amp; Exact Parity</a
            >
          </li>
          <li>
            <a
              href="#s4"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >4. Key Findings &amp; Runtime Takeaways</a
            >
          </li>
          <li>
            <a
              href="#s5"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >5. Scope, Limitations &amp; Roadmap</a
            >
          </li>
          <li>
            <a
              href="#s6"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >6. References &amp; Companion Artifacts</a
            >
          </li>
        </ol>
        <div class="px-10 pt-12">
          <span
            class="bg-xfail-bg text-xfail rounded-pill inline-flex items-center border border-transparent px-9 py-1 font-mono text-[11.5px] leading-[1.6] font-bold !tracking-[0.02em]"
            >Draft outline</span
          >
        </div>
      </nav>
    </aside>

    <article
      class="bg-panel border-line rounded-panel text-fg min-w-0 border px-48 pt-52 pb-60 text-[15px] leading-[1.68] shadow-none max-[721px]:px-24 max-[721px]:pt-32 max-[721px]:pb-40 max-[421px]:px-16 max-[421px]:pt-26 max-[421px]:pb-32 max-[421px]:text-[14.5px] print:max-w-none print:border-0 print:p-0 print:shadow-none"
    >
      <header class="border-line border-b-2 pb-26">
        <div class="flex flex-wrap items-center gap-8">
          <span class="text-faint text-[11.5px] font-bold !tracking-[0.12em] uppercase"
            >Technical White Paper</span
          >
          <span class="text-faint" aria-hidden="true">·</span>
          <span
            class="bg-xfail-bg text-xfail rounded-pill inline-flex items-center border border-transparent px-9 py-1 font-mono text-[11.5px] leading-[1.6] font-bold !tracking-[0.02em]"
            >Draft outline</span
          >
        </div>
        <h1
          class="!mt-14 !mb-8 text-[clamp(24px,3vw,32px)] leading-[1.22] !font-[750] !tracking-[-0.015em]"
        >
          Agentic Algorithm Adaptation and Parity Testing Across 33 Runtimes
        </h1>
        <p class="text-dim mt-0 mb-22 text-[16.5px] leading-[1.5] italic">
          A Controlled Cross-Language Study Using the Self-Initializing Quadratic Sieve (QSP)
        </p>
        <dl
          class="border-line m-0 grid grid-cols-[repeat(4,minmax(0,1fr))] gap-x-18 gap-y-10 border-y py-12 max-[721px]:grid-cols-[repeat(2,minmax(0,1fr))] max-[421px]:grid-cols-1"
        >
          <div class="min-w-0">
            <dt class="text-faint text-[10.5px] font-bold !tracking-[0.08em] uppercase">Author</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Blake Meyer</dd>
          </div>
          <div class="min-w-0">
            <dt class="text-faint text-[10.5px] font-bold !tracking-[0.08em] uppercase">Project</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">
              QSP — Quadratic Sieve Portable
            </dd>
          </div>
          <div class="min-w-0">
            <dt class="text-faint text-[10.5px] font-bold !tracking-[0.08em] uppercase">
              Baseline
            </dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Spec v3 (48d sweep)</dd>
          </div>
          <div class="min-w-0">
            <dt class="text-faint text-[10.5px] font-bold !tracking-[0.08em] uppercase">Status</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">
              Working outline · Dec 2026
            </dd>
          </div>
        </dl>
        <p
          class="border-xfail bg-xfail-bg text-dim rounded-panel text-13 mt-18 mb-0 border border-dashed px-14 py-10 leading-[1.55]"
          role="note"
        >
          <strong class="text-xfail">Draft outline.</strong> Working outline — this document defines
          the structure, claims, and planned figures for the QSP white paper. Full narrative prose
          and formal citations are in progress.
        </p>
      </header>

      <details
        class="border-line-soft rounded-panel bg-elev mt-18 hidden border px-12 py-8 max-[960px]:block print:hidden"
      >
        <summary class="text-dim text-12 cursor-pointer font-bold !tracking-[0.06em] uppercase">
          Contents
        </summary>
        <ol class="m-0 mt-6 flex list-none flex-col gap-2 p-0">
          <li>
            <a
              href="#abstract"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >Abstract</a
            >
          </li>
          <li>
            <a
              href="#s1"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >1. Introduction &amp; Motivation</a
            >
          </li>
          <li>
            <a
              href="#s2"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >2. Methodology: Agentic Algorithm Adaptation</a
            >
          </li>
          <li>
            <a
              href="#s3"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >3. Verification: Agentic Testing &amp; Exact Parity</a
            >
          </li>
          <li>
            <a
              href="#s4"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >4. Key Findings &amp; Runtime Takeaways</a
            >
          </li>
          <li>
            <a
              href="#s5"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >5. Scope, Limitations &amp; Roadmap</a
            >
          </li>
          <li>
            <a
              href="#s6"
              class="!text-dim hover:!text-accent hover:border-l-accent hover:bg-accent-soft block rounded-r-[6px] border-l-2 border-l-transparent px-10 py-5 text-[12.5px] leading-[1.4] no-underline"
              >6. References &amp; Companion Artifacts</a
            >
          </li>
        </ol>
      </details>

      <section
        id="abstract"
        class="border-l-accent bg-accent-soft mt-28 scroll-mt-[calc(var(--nav-h)+24px)] rounded-r-[8px] border-l-[3px] px-20 pt-14 pb-6 print:break-inside-avoid"
        aria-labelledby="abstract-h"
      >
        <h2 id="abstract-h" class="text-13 mt-0 !mb-6 !font-[750] !tracking-[0.1em] uppercase">
          Abstract
        </h2>
        <p class="mt-0 mb-10 text-[14.5px]">
          This outline sets out a study of agentic algorithm adaptation: agentic software workflows
          port one compute-heavy algorithm, the Self-Initializing Quadratic Sieve (SIQS), faithfully
          and identically across 6 language families and 33 runtimes, with automated parity
          verification that every runtime performs the same mathematical steps. In the current
          results, all 33 runtimes pass 44/44 conformance checks with 0 counter differences, and the
          spread between the fastest and slowest language is ~10.9× on numbers of up to 48 digits,
          giving an apples-to-apples basis for comparing language and runtime performance.
        </p>
        <p class="text-dim !text-13 mt-0 mb-10">
          <span class="text-fg font-bold">Keywords:</span> Agentic software engineering ·
          Cross-language benchmarking · Self-Initializing Quadratic Sieve · Deterministic parity
          testing · Runtime performance
        </p>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s1"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s1-h"
      >
        <h2
          id="s1-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">1.</span>Introduction &amp; Motivation
        </h2>
        <h3
          id="s1-1"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">1.1</span>The Problem with Language
          Benchmarks
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Why typical cross-language benchmarks are hard to trust: divergent algorithms, shortcuts
            and toy loops.
          </li>
          <li class="my-3">What a controlled, identical-algorithm comparison requires.</li>
        </ul>
        <h3
          id="s1-2"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">1.2</span>Why Integer Factorization
          (SIQS)
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Why Quadratic Sieve is a strong stress test: memory-bandwidth sieving, big-integer
            arithmetic, modular math and GF(2) linear algebra.
          </li>
        </ul>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s2"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s2-h"
      >
        <h2
          id="s2-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">2.</span>Methodology: Agentic Algorithm
          Adaptation
        </h2>
        <h3
          id="s2-1"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">2.1</span>Spec-First Architecture (Spec
          v3)
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Spec-first architecture built on Spec v3 as the single source of truth.
          </li>
        </ul>
        <h3
          id="s2-2"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">2.2</span>Multi-Runtime Porting in
          Lockstep
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Keeping 33 runtimes across C, Rust, C#, Go, JS and Python evolving in lockstep.
          </li>
        </ul>
        <h3
          id="s2-3"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">2.3</span>Guardrails Against Drift
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">Separating algorithmic upgrades from runtime-specific tuning.</li>
        </ul>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s3"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s3-h"
      >
        <h2
          id="s3-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">3.</span>Verification: Agentic Testing
          &amp; Exact Parity
        </h2>
        <h3
          id="s3-1"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">3.1</span>Two-Layer Conformance (44/44)
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">Layer one: 44/44 correctness conformance for every runtime.</li>
        </ul>
        <h3
          id="s3-2"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">3.2</span>The 7-Counter Parity Contract
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Layer two: 7-counter parity (factor base, polynomials, sieve hits, relations, matrix
            work).
          </li>
          <li class="my-3">Turning "it passes" into a deterministic contract.</li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 mt-18 mb-4 rounded-[6px] border border-dashed px-16 py-18 text-center leading-[1.5] print:break-inside-avoid"
          role="note"
        >
          <span class="text-fg font-bold">Table 1 (planned)</span> — Seven-counter parity contract
          and verification tolerances
        </div>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s4"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s4-h"
      >
        <h2
          id="s4-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">4.</span>Key Findings &amp; Runtime
          Takeaways
        </h2>
        <h3
          id="s4-1"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">4.1</span>Cross-Family &amp;
          Within-Family Spread
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Highlights from the current sweep: fastest runtimes, family spreads and within-family
            compiler/runtime differences.
          </li>
          <li class="my-3">
            What the results tell engineering teams about compiled vs. JIT vs. interpreted
            CPU/memory-bound workloads.
          </li>
        </ul>
        <h3
          id="s4-2"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">4.2</span>Stage-Level Bottlenecks
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Stage bottlenecks: which stage of the algorithm dominates for each language.
          </li>
        </ul>
        <h3
          id="s4-3"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">4.3</span>What This Study Does — and Does
          Not — Measure
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            What is intentionally out of scope: startup-only scripts, I/O and multi-threading.
          </li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 mt-18 mb-4 rounded-[6px] border border-dashed px-16 py-18 text-center leading-[1.5] print:break-inside-avoid"
          role="note"
        >
          <span class="text-fg font-bold">Figure 1 (planned)</span> — Live runtime leaderboard,
          scaling curves, and stage breakdown (see
          <RouterLink to="/" class="text-accent font-semibold">Home</RouterLink>)
        </div>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s5"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s5-h"
      >
        <h2
          id="s5-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">5.</span>Scope, Limitations &amp; Roadmap
        </h2>
        <h3
          id="s5-1"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">5.1</span>Current Experimental Scope
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">
            Current scope: single-threaded Spec v3 up to 48 digits, controlled hardware and
            trimmed-tier timing.
          </li>
        </ul>
        <h3
          id="s5-2"
          class="text-16 !mt-18 !mb-6 flex scroll-mt-[calc(var(--nav-h)+24px)] gap-10 leading-[1.4] !font-[650]"
        >
          <span class="text-accent flex-none tabular-nums">5.2</span>Planned Phases: Multi-Threading
          &amp; Beyond 60 Digits
        </h3>
        <ul class="text-dim marker:text-faint mt-0 mb-4 pl-24">
          <li class="my-3">Multi-threaded SIQS across all 6 families with an ST/MT comparison.</li>
          <li class="my-3">2-large-prime, ECM and Block Lanczos.</li>
        </ul>
      </section>

      <hr class="border-line-soft mt-30 mb-0 border-0 border-t" />

      <section
        id="s6"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s6-h"
      >
        <h2
          id="s6-h"
          class="mt-0 !mb-12 flex gap-10 text-[21px] leading-[1.3] !font-bold !tracking-[-0.01em]"
        >
          <span class="text-accent flex-none tabular-nums">6.</span>References &amp; Companion
          Artifacts
        </h2>
        <ol class="text-dim m-0 flex list-none flex-col gap-8 p-0 text-[14.5px]">
          <li class="grid grid-cols-[34px_1fr] gap-4">
            <span class="text-faint font-mono">[1]</span>
            <span
              ><RouterLink to="/" class="text-accent font-semibold">Home</RouterLink> — results,
              leaderboard and performance charts.</span
            >
          </li>
          <li class="grid grid-cols-[34px_1fr] gap-4">
            <span class="text-faint font-mono">[2]</span>
            <span
              ><RouterLink to="/algorithm" class="text-accent font-semibold">Algorithm</RouterLink>
              — the full walkthrough of the Quadratic Sieve.</span
            >
          </li>
          <li class="grid grid-cols-[34px_1fr] gap-4">
            <span class="text-faint font-mono">[3]</span>
            <span
              ><RouterLink to="/log" class="text-accent font-semibold">Logs</RouterLink> — the
              algorithm and language changelog.</span
            >
          </li>
        </ol>
      </section>
    </article>
  </div>
</template>
