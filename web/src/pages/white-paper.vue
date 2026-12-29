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
          class="text-faint border-line-soft text-11 mb-8 border-b px-10 pb-8 font-bold tracking-[0.08em]! uppercase"
        >
          Contents
        </div>
        <ol
          class="**:[&>a]:text-dim! **:[&>a]:hover:text-accent! **:[&>a]:hover:border-l-accent **:[&>a]:hover:bg-accent-soft m-0 flex list-none flex-col gap-2 p-0 **:[&>a]:block **:[&>a]:rounded-r-[6px] **:[&>a]:border-l-2 **:[&>a]:border-l-transparent **:[&>a]:px-10 **:[&>a]:py-5 **:[&>a]:text-[12.5px] **:[&>a]:leading-[1.4] **:[&>a]:no-underline"
        >
          <li>
            <a href="#abstract">Abstract</a>
          </li>
          <li>
            <a href="#s1">1. Introduction</a>
          </li>
          <li>
            <a href="#s2">2. Background</a>
          </li>
          <li>
            <a href="#s3">3. Sources Used</a>
          </li>
          <li>
            <a href="#s4">4. Study Design / Methodology</a>
          </li>
          <li>
            <a href="#s5">5. Results</a>
          </li>
          <li>
            <a href="#s6">6. Discussion</a>
          </li>
          <li>
            <a href="#s7">7. Threats to Validity</a>
          </li>
          <li>
            <a href="#s8">8. Conclusion and Future Work</a>
          </li>
          <li>
            <a href="#data">Data Availability</a>
          </li>
          <li>
            <a href="#ai">Disclosure of AI Use</a>
          </li>
          <li>
            <a href="#refs">References</a>
          </li>
        </ol>
        <div class="px-10 pt-12">
          <span
            class="bg-xfail-bg text-xfail rounded-pill inline-flex items-center border border-transparent px-9 py-1 font-mono text-[11.5px] leading-[1.6] font-bold tracking-[0.02em]!"
            >Draft outline</span
          >
        </div>
      </nav>
    </aside>

    <article
      class="bg-panel border-line rounded-panel text-fg text-15 **:[h3]:text-16 **:[ul]:text-dim **:[ul]:marker:text-faint **:[hr]:border-line-soft min-w-0 border px-48 pt-52 pb-60 leading-[1.68] shadow-none max-[721px]:px-24 max-[721px]:pt-32 max-[721px]:pb-40 max-[421px]:px-16 max-[421px]:pt-26 max-[421px]:pb-32 max-[421px]:text-[14.5px] print:max-w-none print:border-0 print:p-0 print:shadow-none **:[h3]:mt-18! **:[h3]:mb-6! **:[h3]:flex **:[h3]:scroll-mt-[calc(var(--nav-h)+24px)] **:[h3]:gap-10 **:[h3]:leading-[1.4] **:[h3]:font-[650]! **:[hr]:mt-30 **:[hr]:mb-0 **:[hr]:border-0 **:[hr]:border-t **:[section:not(#abstract)>h2]:mt-0 **:[section:not(#abstract)>h2]:mb-12! **:[section:not(#abstract)>h2]:flex **:[section:not(#abstract)>h2]:gap-10 **:[section:not(#abstract)>h2]:text-[21px] **:[section:not(#abstract)>h2]:leading-[1.3] **:[section:not(#abstract)>h2]:font-bold! **:[section:not(#abstract)>h2]:tracking-[-0.01em]! **:[ul]:mt-0 **:[ul]:mb-4 **:[ul]:pl-24 **:[ul]:*:my-3"
    >
      <header class="border-line border-b-2 pb-26">
        <div class="flex flex-wrap items-center gap-8">
          <span class="text-faint text-[11.5px] font-bold tracking-[0.12em]! uppercase"
            >Empirical Software Engineering Paper</span
          >
          <span class="text-faint" aria-hidden="true">·</span>
          <span
            class="bg-xfail-bg text-xfail rounded-pill inline-flex items-center border border-transparent px-9 py-1 font-mono text-[11.5px] leading-[1.6] font-bold tracking-[0.02em]!"
            >Draft outline</span
          >
        </div>
        <h1
          class="mt-14! mb-8! text-[clamp(24px,3vw,32px)] leading-[1.22] font-[750]! tracking-[-0.015em]!"
        >
          Agentic Algorithm Adaptation and Parity Testing Across 33 Runtimes
        </h1>
        <p class="text-dim mt-0 mb-22 text-[16.5px] leading-normal italic">
          A Controlled Cross-Language Study Using the Self-Initializing Quadratic Sieve (QSP)
        </p>
        <dl
          class="border-line m-0 grid grid-cols-[repeat(4,minmax(0,1fr))] gap-x-18 gap-y-10 border-y py-12 *:min-w-0 max-[721px]:grid-cols-[repeat(2,minmax(0,1fr))] max-[421px]:grid-cols-1"
        >
          <div>
            <dt class="text-faint text-[10.5px] font-bold tracking-[0.08em]! uppercase">Author</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Blake Meyer</dd>
          </div>
          <div>
            <dt class="text-faint text-[10.5px] font-bold tracking-[0.08em]! uppercase">Project</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">
              QSP — Quadratic Sieve Portable
            </dd>
          </div>
          <div>
            <dt class="text-faint text-[10.5px] font-bold tracking-[0.08em]! uppercase">
              Baseline
            </dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Spec v3 (48d sweep)</dd>
          </div>
          <div>
            <dt class="text-faint text-[10.5px] font-bold tracking-[0.08em]! uppercase">Status</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">
              Working outline · Dec 2026
            </dd>
          </div>
        </dl>
        <p
          class="border-xfail bg-xfail-bg text-dim rounded-panel text-13 mt-18 mb-0 border border-dashed px-14 py-10 leading-[1.55]"
          role="note"
        >
          <strong class="text-xfail">Draft outline.</strong> Working outline for a paper on using AI
          agents to port code across languages and runtimes. Notes on the paper are collected in
          <a
            href="https://github.com/b-meyer/quadratic-sieve/issues/40"
            class="text-accent font-semibold"
            >issue #40</a
          >. Each section states its purpose, what it will cover, and a rough target length. These
          lengths are guides only and can change as the paper is written. Items marked
          <strong class="text-xfail">TODO (pending)</strong> depend on evidence that is not yet
          recorded, and figures and tables are planned placeholders. Full narrative prose and formal
          citations are in progress.
        </p>
      </header>

      <details
        class="border-line-soft rounded-panel bg-elev mt-18 hidden border px-12 py-8 max-[960px]:block print:hidden"
      >
        <summary class="text-dim text-12 cursor-pointer font-bold tracking-[0.06em]! uppercase">
          Contents
        </summary>
        <ol
          class="**:[&>a]:text-dim! **:[&>a]:hover:text-accent! **:[&>a]:hover:border-l-accent **:[&>a]:hover:bg-accent-soft m-0 mt-6 flex list-none flex-col gap-2 p-0 **:[&>a]:block **:[&>a]:rounded-r-[6px] **:[&>a]:border-l-2 **:[&>a]:border-l-transparent **:[&>a]:px-10 **:[&>a]:py-5 **:[&>a]:text-[12.5px] **:[&>a]:leading-[1.4] **:[&>a]:no-underline"
        >
          <li>
            <a href="#abstract">Abstract</a>
          </li>
          <li>
            <a href="#s1">1. Introduction</a>
          </li>
          <li>
            <a href="#s2">2. Background</a>
          </li>
          <li>
            <a href="#s3">3. Sources Used</a>
          </li>
          <li>
            <a href="#s4">4. Study Design / Methodology</a>
          </li>
          <li>
            <a href="#s5">5. Results</a>
          </li>
          <li>
            <a href="#s6">6. Discussion</a>
          </li>
          <li>
            <a href="#s7">7. Threats to Validity</a>
          </li>
          <li>
            <a href="#s8">8. Conclusion and Future Work</a>
          </li>
          <li>
            <a href="#data">Data Availability</a>
          </li>
          <li>
            <a href="#ai">Disclosure of AI Use</a>
          </li>
          <li>
            <a href="#refs">References</a>
          </li>
        </ol>
      </details>

      <section
        id="abstract"
        class="border-l-accent bg-accent-soft mt-28 scroll-mt-[calc(var(--nav-h)+24px)] rounded-r-[8px] border-l-[3px] px-20 pt-14 pb-6 print:break-inside-avoid"
        aria-labelledby="abstract-h"
      >
        <h2 id="abstract-h" class="text-13 mt-0 mb-6! font-[750]! tracking-[0.1em]! uppercase">
          Abstract
        </h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: 150–250 words
        </p>
        <p class="mt-0 mb-10 text-[14.5px]">
          The abstract will state the context, the method, the main results, and the implication, in
          that order. The current draft text below is kept as a starting point and will be rewritten
          once the repeated-run measurements and their confidence intervals are available.
        </p>
        <p class="mt-0 mb-10 text-[14.5px]">
          This outline sets out a study of agentic algorithm adaptation: agentic software workflows
          port one compute-heavy algorithm, the Self-Initializing Quadratic Sieve (SIQS), across 6
          language families and 33 runtime targets, with automated parity verification that checks
          whether every target performs the same algorithmic work. In the current results, all 33
          targets pass 44/44 conformance checks, and the 7 counters match across all 33 targets on
          every one of the 10,560 Full sweep results. The spread between the fastest runtime of each
          language family is ~10.9× on the 230 Full sweep vectors from 12 to 48 digits (PyPy 13.403
          ms divided by C with Clang 1.233 ms, each a geometric mean of inner time), giving a
          controlled basis for comparing language and runtime performance. The study asks five
          research questions: whether the ports are correct, whether they perform the same
          algorithmic work, how their performance differs, where their runtime goes, and how much
          human steering the agents needed and what mistakes they made.
        </p>
        <ul>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Add uncertainty (confidence
            intervals) to the headline results once repeated runs exist.
          </li>
          <li>
            Avoid claims stronger than the evidence, such as “faithfully and identically” or “the
            same mathematical steps”; matching counters show equal counts, not identical operations.
          </li>
        </ul>
        <p class="text-dim text-13! mt-0 mb-10">
          <span class="text-fg font-bold">Keywords:</span> Agentic software engineering ·
          Cross-language benchmarking · Self-Initializing Quadratic Sieve · Deterministic parity
          testing · Runtime performance
        </p>
      </section>

      <hr />

      <section
        id="s1"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s1-h"
      >
        <h2 id="s1-h"><span class="text-accent flex-none tabular-nums">1.</span>Introduction</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~1,000–1,500 words
        </p>
        <p>
          The introduction describes the goal of using AI agents to port code, motivates a
          controlled cross-language comparison, states the five research questions and the
          contributions, and ends with a short outline of the paper.
        </p>
        <h3 id="s1-1">
          <span class="text-accent flex-none tabular-nums">1.1</span>The Problem with Language
          Benchmarks
        </h3>
        <ul>
          <li>
            Why typical cross-language benchmarks are hard to trust: divergent algorithms, shortcuts
            and toy loops.
          </li>
          <li>What a controlled, identical-algorithm comparison requires.</li>
          <li>The idea of holding the algorithm fixed and checking that it stays fixed.</li>
        </ul>
        <h3 id="s1-2">
          <span class="text-accent flex-none tabular-nums">1.2</span>Why Integer Factorization
          (SIQS)
        </h3>
        <ul>
          <li>
            Why Quadratic Sieve is a strong stress test: memory-bandwidth sieving, big-integer
            arithmetic, modular math and GF(2) linear algebra.
          </li>
        </ul>
        <h3 id="s1-3">
          <span class="text-accent flex-none tabular-nums">1.3</span>Research Questions
        </h3>
        <ul>
          <li>
            <strong>RQ1 (correctness and fidelity):</strong> Can AI agents port one fixed SIQS
            specification to 33 runtime targets in 6 language families so that every target passes
            the same conformance suite?
          </li>
          <li>
            <strong>RQ2 (identical work):</strong> Do the ports perform the same algorithmic work,
            measured by exact agreement on the 7 counters?
          </li>
          <li>
            <strong>RQ3 (performance):</strong> With the algorithm held fixed, how does performance
            differ across families and across variants within a family, and how do the differences
            change with input size from 3 to 48 digits?
          </li>
          <li>
            <strong>RQ4 (where time goes):</strong> Which stages dominate runtime in each family,
            and does the stage profile explain the differences in RQ3?
          </li>
          <li>
            <strong>RQ5 (human steering and agent mistakes):</strong> How much human steering did
            each port need, and what kinds of mistakes did the agents make?
          </li>
        </ul>
        <h3 id="s1-4"><span class="text-accent flex-none tabular-nums">1.4</span>Contributions</h3>
        <ul>
          <li>
            (1) A language-agnostic SIQS + 1LP specification plus a conformance and counter-parity
            harness that makes “same algorithm” checkable.
          </li>
          <li>
            (2) An artifact of 33 targets in 6 families that pass 44/44 conformance with exact
            7-counter agreement.
          </li>
          <li>
            (3) A controlled cross-language and cross-variant performance dataset on one
            compute-heavy workload.
          </li>
          <li>
            (4) A documented account of the agentic porting and maintenance process (RQ5): how much
            human steering each port needed, the mistakes the agents made, and how those mistakes
            were caught, limited to what the chat transcripts and the git and PR history support.
          </li>
        </ul>
        <h3 id="s1-5"><span class="text-accent flex-none tabular-nums">1.5</span>Paper Outline</h3>
        <ul>
          <li>
            One or two sentences per remaining section, including which section answers each of
            RQ1–RQ5.
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s2"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s2-h"
      >
        <h2 id="s2-h"><span class="text-accent flex-none tabular-nums">2.</span>Background</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~800–1,200 words
        </p>
        <p>
          The background explains the quadratic sieve and SIQS only as far as needed to understand
          the workload and the counters, and introduces agentic porting and the runtime families.
        </p>
        <h3 id="s2-1">
          <span class="text-accent flex-none tabular-nums">2.1</span>Quadratic Sieve, SIQS and the
          One Large Prime Variation
        </h3>
        <ul>
          <li>
            Spec v3: SIQS with one large prime, a byte sieve and small-prime skipping, as defined in
            <code>core/spec/algorithm.md</code>; the seven-stage pipeline and the guards.
          </li>
          <li>What changed from Spec v2 to Spec v3, briefly, if the evolution is discussed.</li>
          <li>Link to the Algorithm page as a companion walkthrough, not as a citation.</li>
        </ul>
        <h3 id="s2-2">
          <span class="text-accent flex-none tabular-nums">2.2</span>Runtime Families
        </h3>
        <ul>
          <li>
            The six families (C, Rust, C#, Go, JavaScript, Python) and the execution models they
            represent: native compilation, JIT compilation and interpretation.
          </li>
          <li>
            Variants within a family, such as compiler and runtime versions, NativeAOT,
            <code>target-cpu=native</code>, PGO, PyPy, NumPy, Bun and Deno.
          </li>
        </ul>
        <h3 id="s2-3">
          <span class="text-accent flex-none tabular-nums">2.3</span>Agentic Porting
        </h3>
        <ul>
          <li>
            What agentic coding and AI-assisted porting mean, and why fidelity is the concern.
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s3"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s3-h"
      >
        <h2 id="s3-h"><span class="text-accent flex-none tabular-nums">3.</span>Sources Used</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~300–500 words
        </p>
        <p>
          This short section describes only the sources actually used to build QSP. The paper does
          not add a literature review assembled afterward.
        </p>
        <ul>
          <li>
            The agents worked mainly from the project’s own specification,
            <code>core/spec/algorithm.md</code> and <code>core/spec/cli.md</code>, and from their
            own prior knowledge. The roadmap in <code>docs/upgrades.md</code> records how the
            specification evolved [4], [5], [6].
          </li>
          <li>
            The specification names Contini (1999) for the SIQS design, and the README links the
            Wikipedia article “Quadratic sieve” for a general description of the algorithm [1], [2].
          </li>
          <li>
            <code>docs/upgrades.md</code> mentions msieve as a point of comparison when discussing
            possible future upgrades to the linear algebra stage [3].
          </li>
          <li>
            How the ports were actually produced is recorded in the agent chat transcripts and the
            repository’s commit and pull request history, which are the primary record for this
            paper [7], [8].
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s4"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s4-h"
      >
        <h2 id="s4-h">
          <span class="text-accent flex-none tabular-nums">4.</span>Study Design / Methodology
        </h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~2,500–3,500 words
        </p>
        <p>
          The methodology describes the study in enough detail to reproduce it: the specification
          and implementations, the verification contract, the benchmark protocol, the environment,
          the agent workflow and human steering, and the statistics.
        </p>
        <h3 id="s4-1">
          <span class="text-accent flex-none tabular-nums">4.1</span>Implementations and
          Specification
        </h3>
        <ul>
          <li>
            Spec-first architecture built on Spec v3 as the single source of truth:
            <code>core/spec/algorithm.md</code> defines the algorithm and
            <code>core/spec/cli.md</code> defines the command-line contract.
          </li>
          <li>Keeping 33 runtimes across C, Rust, C#, Go, JS and Python evolving in lockstep.</li>
          <li>
            The 33 targets come from seven implementation directories; several targets in a family
            compile or run the same source with different compilers or runtimes, so they are not 33
            independent ports. NumPy Python is a separate implementation directory.
          </li>
          <li>
            Guardrails against drift: separating algorithmic upgrades from runtime-specific tuning,
            and how that separation was enforced and checked.
          </li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Table 1 (planned)</span> — The 33 targets: family,
          language or runtime, version, build flags (AOT, native, PGO), and headline targets
        </div>
        <h3 id="s4-2">
          <span class="text-accent flex-none tabular-nums">4.2</span>Conformance and 7-Counter
          Parity
        </h3>
        <ul>
          <li>Layer one: 44/44 correctness conformance for every runtime.</li>
          <li>
            The 44 conformance vectors by category: 22 semiprimes, 7 primes, 4 even composites, 4
            perfect squares and 7 invalid inputs.
          </li>
          <li>
            Layer two: 7-counter parity (factor base, polynomials, sieve hits, relations, matrix
            work).
          </li>
          <li>Turning “it passes” into a deterministic contract.</li>
          <li>
            The seven counters are <code>B</code>, <code>fb_size</code>, <code>relations</code>,
            <code>deps_tried</code>, <code>partial_relations</code>,
            <code>combined_relations</code> and <code>polys</code>, defined in section 4 of
            <code>core/spec/algorithm.md</code>; the required tolerance is exact.
          </li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Table 2 (planned)</span> — The 44 conformance vectors by
          category, with pass results per target
        </div>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Table 3 (planned)</span> — Seven-counter parity contract
          and verification tolerances
        </div>
        <h3 id="s4-3">
          <span class="text-accent flex-none tabular-nums">4.3</span>Sweep and Timing Protocol
        </h3>
        <ul>
          <li>
            Full sweep (<code>metrics/sweep.json</code>): 320 vectors from 3 to 48 digits, 5 rotated
            seeds, 10 vectors per digit for 3–20 digits and 5 per digit above that, a discarded
            warm-up plan, a 40 s timeout, and targets run one after another.
          </li>
          <li>
            Each vector is timed once; if the first inner time is under 5 ms, it is rerun twice and
            the median run is kept. Per-digit bucket statistics drop the fastest and slowest vector
            for 3–20 digits.
          </li>
          <li>
            <strong>Primary measure:</strong> inner time (<code>elapsed_ms</code>), collected over
            repeated independent runs and reported with confidence intervals. All reported
            performance comparisons, tables and figures use this measure.
          </li>
          <li>
            <strong>Sanity check only:</strong> <code>wall_ms</code>, which also includes process
            and runtime startup, is used only to check that the inner timings are plausible.
          </li>
          <li>
            The Quick bench is a separate, smaller sample and is not mixed with the Full sweep
            without saying so.
          </li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Table 4 (planned)</span> — Measurement protocol: seeds,
          vectors per digit, trimming, warm-up, median-of-3 for sub-5 ms vectors, timeout, and
          target order
        </div>
        <h3 id="s4-4"><span class="text-accent flex-none tabular-nums">4.4</span>Environment</h3>
        <ul>
          <li>
            Currently recorded: Linux 6.12.115+, x86_64, and “Intel(R) Xeon(R) Processor”, plus each
            target’s runtime or compiler version.
          </li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Complete the environment record.
            Partial record of the box, not yet saved with the benchmark results: 8 vCPU Intel Xeon
            (1 thread per core, running in a container on a VM) and 15 GB RAM. Save these details
            with the results, along with the exact CPU model, frequency governor, CPU pinning, OS
            distribution, build flags, and every runtime, compiler and library version, including
            NumPy.
          </li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Table 5 (planned)</span> — Experimental environment: CPU
          model, core count, OS and kernel, memory, and every runtime and compiler version
        </div>
        <h3 id="s4-5">
          <span class="text-accent flex-none tabular-nums">4.5</span>Agent Workflow and Human Role
        </h3>
        <ul>
          <li>
            Which agents and models produced which ports, what they were given (specification,
            tests), how their output was checked, and what the human author wrote, reviewed and
            corrected.
          </li>
          <li>
            Primary record for RQ5: the agent chat transcripts from Dec 16, 2026 onward, together
            with the repository’s 42+ commits and its pull requests.
          </li>
          <li>
            Analysis plan for RQ5: match each port to its transcripts, commits and pull requests;
            count human interventions per port; group agent mistakes into categories, separating
            those caught by the conformance and parity checks from those the human author pointed
            out; and count the iterations each port took to reach 44/44 conformance.
          </li>
          <li>
            The agents worked mainly from the specification and their own prior knowledge (see
            Section 3).
          </li>
          <li>Whether some languages received more runtime-specific tuning than others.</li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Extract agent provenance for RQ5
            from the chat transcripts and the git and PR history: which agents and models wrote each
            port, with what instructions, how much human steering each port needed, and which
            mistakes occurred.
          </li>
        </ul>
        <h3 id="s4-6">
          <span class="text-accent flex-none tabular-nums">4.6</span>Analysis and Statistics
        </h3>
        <ul>
          <li>
            Aggregates per target and family, and how ratios between targets are computed (for
            example a geometric mean of per-vector ratios).
          </li>
          <li>
            Definition of the ~10.9× spread: PyPy at 13.403 ms divided by C with Clang at 1.233 ms,
            the geometric mean of inner time over the 230 Full sweep vectors from 12 to 48 digits,
            using the fastest runtime in each language family. Across all 33 individual targets the
            same measure is 56.2×, from C with Clang to CPython 3.13.
          </li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Run repeated independent
            measurements of inner time (<code>elapsed_ms</code>) and report confidence or bootstrap
            intervals that separate run-to-run variation from variation across inputs.
          </li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Write a script that generates every
            reported statistic and all tables and figures from <code>metrics/</code>.
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s5"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s5-h"
      >
        <h2 id="s5-h"><span class="text-accent flex-none tabular-nums">5.</span>Results</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~2,500–3,500 words
        </p>
        <p>
          Results are organized by research question, report observations without interpretation,
          and end each subsection with a short answer to its question.
        </p>
        <h3 id="s5-1">
          <span class="text-accent flex-none tabular-nums">5.1</span>RQ1: Correctness and Fidelity
        </h3>
        <ul>
          <li>The latest conformance run records 44/44 passes for each of the 33 targets.</li>
          <li>Short answer to RQ1.</li>
        </ul>
        <h3 id="s5-2">
          <span class="text-accent flex-none tabular-nums">5.2</span>RQ2: Identical Work
        </h3>
        <ul>
          <li>
            All 33 targets completed all 320 Full sweep vectors, and all 7 counters match the C (GCC
            14) target on every one of the 10,560 target-vector results.
          </li>
          <li>State which target is used as the reference.</li>
          <li>Short answer to RQ2.</li>
        </ul>
        <h3 id="s5-3">
          <span class="text-accent flex-none tabular-nums">5.3</span>RQ3: Performance Across and
          Within Families
        </h3>
        <ul>
          <li>
            Highlights from the current sweep: fastest runtimes, family spreads and within-family
            compiler/runtime differences.
          </li>
          <li>How the differences change with input size from 3 to 48 digits.</li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Report spreads with confidence
            intervals once repeated runs exist; the three C targets are within 0.1% of one another,
            so small differences need uncertainty estimates.
          </li>
          <li>Short answer to RQ3.</li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Figure 1 (planned)</span> — Runtime versus digit count for
          the headline target of each family, log scale, with a spread band (min–max or confidence
          interval), generated from <code>metrics/</code>
        </div>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Figure 2 (planned)</span> — Relative speed against one
          reference target, across and within families
        </div>
        <h3 id="s5-4">
          <span class="text-accent flex-none tabular-nums">5.4</span>RQ4: Where Time Goes
        </h3>
        <ul>
          <li>Stage bottlenecks: which stage of the algorithm dominates for each language.</li>
          <li>
            Per-vector stage times (guards, factor base, sieve, GF(2), extract) and whether the
            stage profile explains the differences in RQ3.
          </li>
          <li>Short answer to RQ4.</li>
        </ul>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Figure 3 (planned)</span> — Stage breakdown per family at
          selected digit sizes
        </div>
        <div
          class="border-line bg-elev text-dim text-13 rounded-control mt-18 mb-4 border border-dashed px-16 py-18 text-center leading-normal print:break-inside-avoid"
        >
          <span class="text-fg font-bold">Optional figure (planned)</span> — History of spec
          versions v1 to v3, if the paper discusses how the algorithm evolved (see
          <RouterLink to="/variants/logs" class="text-accent font-semibold">Logs</RouterLink>)
        </div>
        <h3 id="s5-5">
          <span class="text-accent flex-none tabular-nums">5.5</span>RQ5: Human Steering and Agent
          Mistakes
        </h3>
        <ul>
          <li>
            Data source: the agent chat transcripts from Dec 16, 2026 onward, together with the git
            and pull request history.
          </li>
          <li>Number of human interventions per port, and what prompted them.</li>
          <li>
            Categories and counts of agent mistakes caught by the conformance and counter-parity
            checks, and mistakes the human author caught.
          </li>
          <li>Number of iterations each port needed to reach 44/44 conformance.</li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Extract these counts from the chat
            transcripts and the git and PR history (see Section 4.5).
          </li>
          <li>Short answer to RQ5.</li>
        </ul>
      </section>

      <hr />

      <section
        id="s6"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s6-h"
      >
        <h2 id="s6-h"><span class="text-accent flex-none tabular-nums">6.</span>Discussion</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~800–1,200 words
        </p>
        <p>
          The discussion interprets the results, says what they do not mean, and draws implications
          for agentic porting and for language choice that the data supports.
        </p>
        <ul>
          <li>
            What the results tell us about compiled vs. JIT vs. interpreted CPU/memory-bound
            workloads, limited to claims the measurements support.
          </li>
          <li>
            Implications for agentic porting: what conformance and counter parity can and cannot
            establish.
          </li>
          <li>
            What RQ5 shows about human steering: which kinds of guidance the agents needed, which
            mistakes the automated checks caught, and which still required the human author.
          </li>
          <li>
            How the process findings (RQ5) relate to correctness and identical work (RQ1 and RQ2)
            and to performance (RQ3 and RQ4).
          </li>
          <li>
            What is intentionally out of scope: startup-only scripts, I/O and multi-threading.
          </li>
          <li>
            Current scope: single-threaded Spec v3 up to 48 digits, controlled hardware and
            trimmed-tier timing.
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s7"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s7-h"
      >
        <h2 id="s7-h">
          <span class="text-accent flex-none tabular-nums">7.</span>Threats to Validity
        </h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~700–1,000 words
        </p>
        <p>
          This section discusses what could undermine the conclusions, grouped into construct,
          internal, external and conclusion validity.
        </p>
        <h3 id="s7-1">
          <span class="text-accent flex-none tabular-nums">7.1</span>Construct Validity
        </h3>
        <ul>
          <li>
            Do equal counter values prove identical algorithmic work? Counters show counts, not the
            cost of each operation.
          </li>

          <li>
            Is SIQS representative of compute-heavy workloads in general? Are inner timings the
            right measure?
          </li>
          <li>
            RQ5: what counts as a human intervention, an agent mistake, and an iteration; different
            definitions could change the counts.
          </li>
        </ul>
        <h3 id="s7-2">
          <span class="text-accent flex-none tabular-nums">7.2</span>Internal Validity
        </h3>
        <ul>
          <li>
            Measurement noise, JIT warm-up, background load, and the order in which targets ran.
          </li>
          <li>
            Implementations written by agents that may have tuned some languages more than others.
          </li>
          <li>
            The conformance and parity checks were used during development; consider a held-out
            input set.
          </li>
          <li>
            RQ5: some ports may have built on earlier ports, so their intervention and error counts
            may not be independent.
          </li>
        </ul>
        <h3 id="s7-3">
          <span class="text-accent flex-none tabular-nums">7.3</span>External Validity
        </h3>
        <ul>
          <li>
            One algorithm, one recorded machine and CPU architecture, inputs up to 48 digits,
            single-threaded only, six language families, and one development process with one set of
            agents.
          </li>
          <li>
            RQ5: one human author directing the agents; the amount of steering may differ with other
            authors or agents.
          </li>
        </ul>
        <h3 id="s7-4">
          <span class="text-accent flex-none tabular-nums">7.4</span>Conclusion Validity
        </h3>
        <ul>
          <li>
            Small samples per digit (5 vectors above 20 digits), and whether observed differences
            are larger than measurement noise.
          </li>
          <li>
            Shared source code across targets, and selecting the fastest variant on the same data.
          </li>
          <li>
            RQ5: the agent chat transcripts and the git and PR history are the primary record, but
            they may not capture every interaction, and classifying interventions and mistakes
            involves the author’s judgment.
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="s8"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="s8-h"
      >
        <h2 id="s8-h">
          <span class="text-accent flex-none tabular-nums">8.</span>Conclusion and Future Work
        </h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: ~300–500 words
        </p>
        <p>The conclusion summarizes the answers to RQ1–RQ5 and briefly lists future work.</p>
        <ul>
          <li>Summary of findings for each research question, RQ1–RQ5.</li>
          <li>Multi-threaded SIQS across all 6 families with an ST/MT comparison.</li>
          <li>2-large-prime, ECM and Block Lanczos.</li>
        </ul>
      </section>

      <hr />

      <section
        id="data"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="data-h"
      >
        <h2 id="data-h">Data Availability</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: 1 paragraph
        </p>
        <p>
          The specification, code, vectors, harness and raw metrics are available in the public
          repository at a specific commit:
          <a
            href="https://github.com/b-meyer/quadratic-sieve/tree/1006becedc92e5e84984e2a13ffcdd1dac40d6b1"
            class="text-accent font-semibold"
            >b-meyer/quadratic-sieve at 1006bec</a
          >
          (the <code>main</code> baseline). The finished paper will pin this link to the commit or
          tag that contains the data it reports.
        </p>
        <ul>
          <li>
            Companion pages on this site:
            <RouterLink to="/" class="text-accent font-semibold">Home</RouterLink> (results,
            leaderboard and performance charts),
            <RouterLink to="/algorithm" class="text-accent font-semibold">Algorithm</RouterLink>
            (the full walkthrough of the Quadratic Sieve) and
            <RouterLink to="/variants/logs" class="text-accent font-semibold">Logs</RouterLink> (the
            algorithm and language changelog).
          </li>
        </ul>
      </section>

      <hr />

      <section
        id="ai"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="ai-h"
      >
        <h2 id="ai-h">Disclosure of AI Use</h2>
        <p class="text-faint text-12 mt-0 mb-8 font-bold tracking-[0.06em]! uppercase">
          Target length: 1 paragraph
        </p>
        <p>
          The use of AI is the subject of this paper, which is why this disclosure is part of it: AI
          agents ported the algorithm across the language families under the human author’s
          direction, and the automated conformance and counter-parity checks verified their output.
          This section will be one short paragraph, summarizing that work, any AI assistance in
          writing the paper, and the human author’s role, based on the record described in Section
          4.5.
        </p>
      </section>

      <hr />

      <section
        id="refs"
        class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26 print:break-inside-avoid"
        aria-labelledby="refs-h"
      >
        <h2 id="refs-h">References</h2>
        <p>
          Only sources actually used in the work: the external sources named in the repository, the
          project’s own specifications and roadmap, and the primary record of the porting process.
        </p>
        <ul>
          <li>
            [1] Contini (1999). SIQS thesis, named in <code>core/spec/algorithm.md</code> and
            <code>docs/upgrades.md</code>.
          </li>
          <li>
            [2] Wikipedia.
            <a
              href="https://en.wikipedia.org/wiki/Quadratic_sieve"
              class="text-accent font-semibold"
              >“Quadratic sieve”</a
            >. Linked in <code>README.md</code>.
          </li>
          <li>
            [3] msieve. Mentioned in <code>docs/upgrades.md</code> as a comparison for possible
            future upgrades.
          </li>
          <li>
            [4] QSP project. <code>core/spec/algorithm.md</code>, “Quadratic Sieve — Abstracted
            Algorithm (spec_version 3)”.
            <a
              href="https://github.com/b-meyer/quadratic-sieve/blob/1006becedc92e5e84984e2a13ffcdd1dac40d6b1/core/spec/algorithm.md"
              class="text-accent font-semibold"
              >View at 1006bec</a
            >
          </li>
          <li>
            [5] QSP project. <code>core/spec/cli.md</code>, “CLI contract”.
            <a
              href="https://github.com/b-meyer/quadratic-sieve/blob/1006becedc92e5e84984e2a13ffcdd1dac40d6b1/core/spec/cli.md"
              class="text-accent font-semibold"
              >View at 1006bec</a
            >
          </li>
          <li>
            [6] QSP project. <code>docs/upgrades.md</code>, “QSP Algorithm &amp; Platform Upgrade
            Roadmap”.
            <a
              href="https://github.com/b-meyer/quadratic-sieve/blob/1006becedc92e5e84984e2a13ffcdd1dac40d6b1/docs/upgrades.md"
              class="text-accent font-semibold"
              >View at 1006bec</a
            >
          </li>
          <li>
            [7] QSP project. Agent chat transcripts, Dec 16, 2026 onward. Primary record of the
            porting process.
          </li>
          <li>
            [8] QSP project.
            <a
              href="https://github.com/b-meyer/quadratic-sieve/commits/main"
              class="text-accent font-semibold"
              >Commit history</a
            >
            and
            <a
              href="https://github.com/b-meyer/quadratic-sieve/pulls"
              class="text-accent font-semibold"
              >pull requests</a
            >
            in the public repository. Primary record of the porting process.
          </li>
          <li>
            <strong class="text-xfail">TODO (pending):</strong> Add the exact bibliographic details
            for the external sources (full author names, titles, publication details and, where
            relevant, the version consulted) after verifying them.
          </li>
        </ul>
      </section>
    </article>
  </div>
</template>
