<script setup lang="ts">
import ratiosFigure from '../../../docs/white-paper-stats/ratios.svg?url';
import runtimeFigure from '../../../docs/white-paper-stats/runtime.svg?url';
import stagesFigure from '../../../docs/white-paper-stats/stages.svg?url';
</script>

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
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Spec v5 (55d sweep)</dd>
          </div>
          <div>
            <dt class="text-faint text-[10.5px] font-bold tracking-[0.08em]! uppercase">Status</dt>
            <dd class="text-fg text-13 mx-0 mt-2 mb-0 leading-[1.45]">Draft · Dec 2026</dd>
          </div>
        </dl>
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
        class="border-l-accent bg-accent-soft mt-28 scroll-mt-[calc(var(--nav-h)+24px)] rounded-r-[8px] border-l-[3px] px-20 pt-14 pb-6"
        aria-labelledby="abstract-h"
      >
        <h2 id="abstract-h" class="text-13 mt-0 mb-6! font-[750]! tracking-[0.1em]! uppercase">
          Abstract
        </h2>
        <p class="mt-0 mb-10 text-[14.5px]">
          This paper uses QSP (Quadratic Sieve Portable) to examine how AI agents, working under
          human direction, can implement one deterministic algorithm across many programming
          languages and runtimes. The workload is the Self-Initializing Quadratic Sieve with one
          large prime. Agents wrote seven implementations of a shared specification, which together
          provide 33 single-threaded targets in C, Rust, C#, Go, JavaScript, and Python. In the Spec
          v5 Full sweep, the targets recorded 33,586 solved results and five timeouts out of 33,591
          recorded executions. All seven counters agreed with the reference target for every solved
          result. Across 249 inputs of 12 to 55 digits that every target solved at least once, the
          geometric-mean runtime of the fastest target in the slowest language family (PyPy) was
          8.50 times that of GCC with native optimization (input bootstrap 95% interval 8.29 to
          8.71); the slowest individual target, CPython 3.13, was 54.83 times slower. Sieving
          accounted for 98.5% to 99.4% of recorded stage time for the six family representatives at
          55 digits. A review of the development record shows that the author mainly set scope,
          checked the fairness of benchmarks, and corrected the surrounding visualizations.
        </p>
        <p class="text-dim text-12 mt-0 mb-8">
          Keywords: Agentic software engineering · Cross-language benchmarking · Self-Initializing
          Quadratic Sieve · Deterministic parity testing · Runtime performance
        </p>
      </section>
      <hr />
      <section id="s1" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s1-h">
        <h2 id="s1-h"><span class="text-accent flex-none tabular-nums">1.</span>Introduction</h2>
        <h3 id="s1-1">
          <span class="text-accent flex-none tabular-nums">1.1</span>The Problem with Language
          Benchmarks
        </h3>
        <p class="mt-0 mb-14">
          Comparing programming languages by runtime is difficult when each implementation solves a
          problem differently. One port may use a different algorithm, a specialized library, or a
          shortcut for the benchmark inputs. Even if both programs return the same answer, the
          measured difference can come from the difference in the work they performed rather than
          from the language or runtime.
        </p>
        <p class="mt-0 mb-14">
          QSP addresses this problem by fixing the algorithm in a language-agnostic specification.
          Each implementation must return a correct result and must also report seven counters
          describing the work done. The counters are required to match exactly across targets. This
          makes the instruction to implement the same algorithm testable, both when a new language
          is added and when the algorithm changes.
        </p>
        <h3 id="s1-2">
          <span class="text-accent flex-none tabular-nums">1.2</span>Why Integer Factorization
          (SIQS)
        </h3>
        <p class="mt-0 mb-14">
          The Self-Initializing Quadratic Sieve (SIQS) combines several kinds of computation in one
          deterministic workload. It builds a factor base, writes repeatedly to a sieve array,
          performs arbitrary-precision modular arithmetic, and solves a linear system over the field
          of two elements. These stages stress different parts of a language runtime, including
          memory access, integer arithmetic, and allocation. The result of a factorization is also
          easy to check: the returned factors must be nontrivial and their product must equal the
          input. This project uses SIQS as a benchmark workload for small inputs, not as a
          production factoring tool.
        </p>
        <h3 id="s1-3">
          <span class="text-accent flex-none tabular-nums">1.3</span>Research Questions
        </h3>
        <ul class="mb-14! list-disc">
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
            change with input size from 3 to 55 digits?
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
        <p class="mt-0 mb-14">
          The project contributes a shared specification for SIQS with one large prime, together
          with a harness that checks both output correctness and counter parity [4], [5]. It
          provides the resulting implementations and a recorded benchmark dataset with repeated
          measurements, CPU and memory data, and stage timings. It also documents how the
          implementations were developed and where human direction entered that process, using the
          development record described in Section 4.5 [7], [8].
        </p>
        <h3 id="s1-5"><span class="text-accent flex-none tabular-nums">1.5</span>Paper Outline</h3>
        <p class="mt-0 mb-14">
          Section 2 describes the algorithm and the runtime families, and Section 3 lists the
          sources used to build the project. Section 4 gives the methodology. Section 5 answers RQ1
          through RQ5 in order. Sections 6 and 7 discuss the findings and the limits of the study,
          and Section 8 concludes.
        </p>
      </section>
      <hr />
      <section id="s2" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s2-h">
        <h2 id="s2-h"><span class="text-accent flex-none tabular-nums">2.</span>Background</h2>
        <h3 id="s2-1">
          <span class="text-accent flex-none tabular-nums">2.1</span>Quadratic Sieve, SIQS and the
          One Large Prime Variation
        </h3>
        <p class="mt-0 mb-14">
          The quadratic sieve factors an integer by searching for two numbers whose squares are
          congruent modulo that integer [1], [2]. It collects relations by factoring polynomial
          values into small primes from a factor base. Linear algebra over the exponents modulo two
          then finds a combination of relations that produces a congruence of squares, from which a
          greatest common divisor may yield a factor. In SIQS, several polynomials share a leading
          coefficient, and moving between them updates the sieve roots incrementally.
        </p>
        <p class="mt-0 mb-14">
          QSP uses seven stages after initial input checks [4]. The input checks reject invalid
          values and handle primes, even numbers, small prime factors, and perfect squares. The
          seven stages select parameters, build the factor base, sieve for relations, form parity
          vectors, perform online elimination, combine relations into a congruence, and extract a
          factor. The one large prime variation also retains values with a single remaining cofactor
          below a bound; two such partial relations with the same cofactor are combined into a
          usable relation. The sieve stores scaled logarithms in a byte array and skips some small
          primes during sieving while still checking them by trial division.
        </p>
        <p class="mt-0 mb-14">
          The specification evolved during development [6]. After the initial specification, later
          versions added the one large prime variation, SIQS, and the byte sieve. Spec v4 introduced
          a parameter table and required every implementation to store relations in a sparse form.
          Spec v5, measured here, is a hybrid. Below 50 decimal digits it uses the Spec v3 parameter
          selection, and at 50 digits and above it uses the Spec v4 parameter table. Sparse storage
          is required at every size. The hybrid was adopted because the smaller factor base of Spec
          v4 made 45 to 48 digit inputs slower, while it improved results for larger inputs [4]. The
          <RouterLink to="/algorithm/119" class="text-accent font-semibold underline"
            >Algorithm page</RouterLink
          >
          walks through the algorithm step by step; its traces replay the initial version of the
          stages.
        </p>
        <h3 id="s2-2">
          <span class="text-accent flex-none tabular-nums">2.2</span>Runtime Families
        </h3>
        <p class="mt-0 mb-14">
          The six families represent different execution models. C and Rust are compiled to native
          code. C# runs both on the just-in-time compiling .NET runtime and as NativeAOT builds. Go
          compiles native binaries with a garbage collector and includes a profile-guided
          optimization build. JavaScript runs on Node.js, Bun, and Deno. Python runs on several
          versions of CPython, on PyPy, which adds just-in-time compilation, and through a separate
          NumPy implementation. A variant is a compiler, runtime, or build configuration applied to
          one of these implementations.
        </p>
        <h3 id="s2-3">
          <span class="text-accent flex-none tabular-nums">2.3</span>Agentic Porting
        </h3>
        <p class="mt-0 mb-14">
          In this project, AI agents received instructions to implement or extend the specification,
          edited the repository, and ran the conformance and benchmark tools. The author directed
          the sequence of work and reviewed pull requests. The central concern is fidelity: an agent
          can produce code that returns correct factors while changing the underlying algorithm.
          Checking the work counters alongside the output reduces that risk.
        </p>
      </section>
      <hr />
      <section id="s3" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s3-h">
        <h2 id="s3-h"><span class="text-accent flex-none tabular-nums">3.</span>Sources Used</h2>
        <p class="mt-0 mb-14">
          The agents worked mainly from the project's own specification,
          <code class="text-[0.9em] wrap-anywhere">core/spec/algorithm.md</code> and
          <code class="text-[0.9em] wrap-anywhere">core/spec/cli.md</code>, and from their prior
          knowledge. The roadmap in
          <code class="text-[0.9em] wrap-anywhere">docs/upgrades.md</code> records how the
          specification changed [4], [5], [6]. The project attributes its SIQS design to Contini,
          and the README links to the Wikipedia article on the quadratic sieve for a general
          description [1], [2]. The specification originally gives the year of Contini's thesis as
          1999; the thesis itself is dated 1997, which is the year used here.
        </p>
        <p class="mt-0 mb-14">
          The parameter table used at 50 digits and above was derived from parameter tables in
          msieve and YAFU, as recorded in the specification and the roadmap [3], [4], [6], [9].
          msieve was initially mentioned in the roadmap as a comparison point for possible future
          upgrades.
        </p>
        <p class="mt-0 mb-14">
          The account of how the ports were produced comes from the agent chat transcripts and from
          the repository's commit and pull request history [7], [8]. The benchmark results reported
          in Section 5 come from the recorded metrics [10].
        </p>
      </section>
      <hr />
      <section id="s4" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s4-h">
        <h2 id="s4-h">
          <span class="text-accent flex-none tabular-nums">4.</span>Study Design / Methodology
        </h2>
        <h3 id="s4-1">
          <span class="text-accent flex-none tabular-nums">4.1</span>Implementations and
          Specification
        </h3>
        <p class="mt-0 mb-14">
          The algorithm specification defines the input and output contract, each stage, and the
          invariants every implementation must preserve [4]. The command-line contract defines how
          each implementation accepts an integer and returns a JSON result [5]. When the algorithm
          changes, the specification is updated first, followed by the reference implementations in
          Python and C#, and then the remaining implementations. Runtime-specific tuning, such as
          compiling for the native processor or enabling profile-guided optimization, is kept
          separate from changes to the specified algorithm and is still subject to the same parity
          checks.
        </p>
        <p class="mt-0 mb-14">
          The 33 targets come from seven implementation directories. Targets in the same family
          generally share source code, with NumPy as a separate Python implementation. The study
          therefore contains seven implementations exercised on 33 targets, not 33 independent
          ports.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 1. The 33 targets and their shared implementations."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 1. The 33 targets and their shared implementations.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Family
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Implementation
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Recorded compilers and runtimes
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/c</code> (3 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  GCC 14.2.0, GCC 14.2.0 with
                  <code class="text-[0.9em] wrap-anywhere">-march=native</code>, Clang 19.1.7
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Rust</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/rust</code> (4 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Rust 1.85.1 and 1.100.1, each with default and native CPU builds
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C#</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/csharp</code> (8 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  .NET 8.0.34, 9.0.23, 10.0.16, and 11.0.1, each just-in-time and NativeAOT
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Go</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/go</code> (7 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Go 1.22 through 1.27 (1.22.12 to 1.27.3), and Go 1.27.3 with profile-guided
                  optimization
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">JavaScript</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/js</code> (5 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Node.js 20.20.2, 22.24.0, and 24.24.0; Bun 1.4.5; Deno 2.9.9
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Python</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/python</code> (5 targets)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  CPython 3.12.16, 3.13.18, 3.14.10, and 3.15.2; PyPy 3.11.17 (8.0.1)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Python</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">langs/python-numpy</code> (1 target)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  NumPy implementation on CPython 3.13.18
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <h3 id="s4-2">
          <span class="text-accent flex-none tabular-nums">4.2</span>Conformance and 7-Counter
          Parity
        </h3>
        <p class="mt-0 mb-14">
          The first level of verification is a conformance suite of 44 inputs, run against every
          registered target by <code class="text-[0.9em] wrap-anywhere">core/verify.py</code>. Each
          result is checked against the expected outcome. Factors are compared as an unordered pair
          and must multiply back to the input.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 2. Conformance inputs by category."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 2. Conformance inputs by category.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Input category
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Inputs
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Expected outcome
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Semiprimes</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">22</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Valid nontrivial factors
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Primes</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">7</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Reported as prime</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Even composites</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Split using the factor 2
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Perfect squares</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Split into equal square roots
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Invalid inputs</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">7</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Input rejected</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          The second level compares seven counters describing the last sieving attempt. The
          comparison requires exact equality, with zero tolerance.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 3. Counters compared across targets."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 3. Counters compared across targets.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Counter
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Meaning
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Tolerance
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">B</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Bound on the primes considered for the factor base
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">fb_size</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Size of the factor base
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">relations</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Smooth relations collected
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">deps_tried</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Candidate pairs tested to extract a factor
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">partial_relations</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Partial relations with one large prime
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">combined_relations</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Relations formed by combining partial relations
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">polys</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Polynomials sieved</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">Exact</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          During the Full sweep, each solved result is compared with
          <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code> on the same input in the
          same repeat. Matching counters show that these measured quantities agree. They do not by
          themselves show that every internal operation is identical.
        </p>
        <h3 id="s4-3">
          <span class="text-accent flex-none tabular-nums">4.3</span>Sweep and Timing Protocol
        </h3>
        <p class="mt-0 mb-14">
          The Full sweep contains 341 balanced semiprimes from 3 to 55 decimal digits. Each is a
          product of two distinct odd primes, with the larger prime at most twice the smaller one.
          The inputs were generated from five recorded seeds, and every target received the same
          inputs. The recorded Full sweep ran on December 30, 2026, for about four hours.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 4. Full sweep inputs and timeouts."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 4. Full sweep inputs and timeouts.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Digits
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Inputs per digit
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Timeout per input (s)
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">3 to 20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">10</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">40</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">21 to 35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">40</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">36 to 48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">40</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">49 to 55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">120</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          Each target runs in a batch process, which avoids charging process startup to every input.
          Before timing, the process completes two passes over a separate set of 16 warm-up inputs.
          Targets run one at a time, and the order rotates between repeats. The harness planned
          three repeats. The four CPython targets ran only the first repeat for inputs of 49 to 55
          digits, giving 84 target and input pairs with fewer repeats.
        </p>
        <p class="mt-0 mb-14">
          The primary measure is inner time, recorded by a monotonic clock inside the process around
          the factorization. Short inputs are measured more than once within a repeat: if the first
          measurement is below 5 ms, the harness repeats it and keeps the median of three. The
          harness also records the round-trip time for the request, which is used only as a sanity
          check.
        </p>
        <p class="mt-0 mb-14">
          A separate Max test searches for the largest input size each family can factor within 60
          seconds per input. It tests three inputs per size, and all three must succeed. The
          recorded Max test used Spec v4 with a 12,000 MB memory limit. Spec v5 uses the same
          parameters at 50 digits and above, where that test begins, and the verification of Spec v5
          recorded matching counters on a sample of these larger inputs. The Max results are
          nevertheless reported separately from the Spec v5 Full sweep.
        </p>
        <h3 id="s4-4"><span class="text-accent flex-none tabular-nums">4.4</span>Environment</h3>
        <p class="mt-0 mb-14">
          All measurements are single-threaded and were taken on one machine. The Full sweep
          recorded the environment in Table 5. Runtime and compiler versions were recorded for each
          target and are listed in Table 1 and in the generated statistics.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 5. Environment recorded with the Spec v5 Full sweep."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 5. Environment recorded with the Spec v5 Full sweep.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Property
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Recorded value
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Processor</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Intel Xeon, x86-64, 8 cores
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Memory</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">16,002.4 MB</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Operating system</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Debian GNU/Linux 13 (trixie), Linux kernel 6.12.115+
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Load average at start</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  1.49, 1.76, 1.63 (1, 5, and 15 minutes)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Load average at end</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  2.22, 1.54, 1.41 (1, 5, and 15 minutes)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Execution</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Single-threaded, with targets run one at a time
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <h3 id="s4-5">
          <span class="text-accent flex-none tabular-nums">4.5</span>Agent Workflow and Human Role
        </h3>
        <p class="mt-0 mb-14">
          The project began on December 16, 2026, when the author imported a C# project. That
          project descended from a quadratic sieve the author wrote in Java in 2016 and later ported
          to C#. Before the import, Claude (Anthropic) restructured the C# project and added tests
          and benchmarks on June 17, 2026. The subsequent QSP implementations were written from the
          shared specification [7], [8].
        </p>
        <p class="mt-0 mb-14">
          The Chief of Staff agent and its subagents produced the initial implementations and most
          of the language ports. Claude Code was also used for the one large prime variation in
          Python and C#, and later mainly for the website. From December 18, 2026, a dedicated QSP
          agent managed the project. The record does not identify the exact model for every
          implementation.
        </p>
        <p class="mt-0 mb-14">
          The analysis for RQ5 is qualitative. It matches the addition of each port to the available
          transcripts and the pull request history, and groups documented human corrections and
          agent problems by type [7], [8]. The transcripts collected for this analysis cover
          December 16 through December 29, 2026; later changes through the Spec v5 sweep are taken
          from pull requests. The record omits some subagent traces and any work done outside the
          shared development machine. For that reason, this paper does not report exact counts of
          interventions, mistakes, or iterations to conformance for each port.
        </p>
        <h3 id="s4-6">
          <span class="text-accent flex-none tabular-nums">4.6</span>Analysis and Statistics
        </h3>
        <p class="mt-0 mb-14">
          For each target and input, the analysis takes the median of the successful inner timings.
          It then computes the geometric mean across inputs, weighting every input equally and
          without trimming. Each comparison uses only the inputs that every target solved at least
          once, so all targets are compared on the same set. The analysis reports three ranges: 12
          to 55 digits, 12 to 48 digits, and 49 to 55 digits. Inputs below 12 digits are included in
          the raw data and the runtime figure but are excluded from these aggregate comparisons,
          where fixed overheads make up a larger share of runtime.
        </p>
        <p class="mt-0 mb-14">
          The 95% intervals come from 1,000 bootstrap resamples of input vectors within each digit
          count, using seed 20261229. Every target receives the same resampled inputs, and the
          reference target is fixed. These intervals describe variation across inputs conditional on
          the recorded timings. Variation between repeats is examined separately by comparing the
          ratios obtained in each repeat.
        </p>
        <p class="mt-0 mb-14">
          All reported benchmark statistics, benchmark tables, and figures are generated by
          <code class="text-[0.9em] wrap-anywhere">core/paper_stats.py</code> from the recorded
          metrics [10]. The dashboard selects family representatives with its own scoring rules, so
          its selections can differ from those here.
        </p>
      </section>
      <hr />
      <section id="s5" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s5-h">
        <h2 id="s5-h"><span class="text-accent flex-none tabular-nums">5.</span>Results</h2>
        <h3 id="s5-1">
          <span class="text-accent flex-none tabular-nums">5.1</span>RQ1: Correctness and Fidelity
        </h3>
        <p class="mt-0 mb-14">
          On December 31, 2026, the full conformance suite was run against the Spec v5
          implementations. Each of the 33 targets passed all 44 inputs, for 1,452 passing checks and
          no failures. The recorded Spec v5 implementation change reported the same conformance
          result, as well as matching counters across the conformance inputs.
        </p>
        <p class="mt-0 mb-14">
          For RQ1, the agents implemented the specification so that every registered target passes
          the same conformance suite.
        </p>
        <h3 id="s5-2">
          <span class="text-accent flex-none tabular-nums">5.2</span>RQ2: Identical Work
        </h3>
        <p class="mt-0 mb-14">
          The Full sweep recorded 33,591 executions: 33,586 succeeded and five timed out. No records
          expected under the repeat plan were missing, and all 33,586 solved results, including
          those of the reference itself, were compared with
          <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>. There were no counter
          mismatches.
        </p>
        <p class="mt-0 mb-14">
          All five timeouts occurred in the first repeat and only in CPython. CPython 3.12, 3.13,
          3.14, and 3.15 each timed out on the first input of 54 digits, and CPython 3.13 also timed
          out on the second input of 55 digits. A timed-out execution provides no counters to
          compare.
        </p>
        <p class="mt-0 mb-14">
          For RQ2, every solved execution agreed on all seven counters, while the five timeouts
          leave those executions unverified.
        </p>
        <h3 id="s5-3">
          <span class="text-accent flex-none tabular-nums">5.3</span>RQ3: Performance Across and
          Within Families
        </h3>
        <p class="mt-0 mb-14">
          Two of the 251 inputs from 12 to 55 digits were excluded from the combined comparison
          because at least one target solved them in no repeat, leaving 249 inputs. On these inputs,
          <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code> had the lowest geometric
          mean, 1.959 ms. Table 6 shows the fastest target in each family for each size range.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 6. Fastest target in each family: geometric mean, ratio to native GCC, and input bootstrap 95% interval."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 6. Fastest target in each family: geometric mean, ratio to native GCC, and input
              bootstrap 95% interval.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Family
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  12 to 55 digits (249 inputs)
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  12 to 48 digits (230 inputs)
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  49 to 55 digits (19 inputs)
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>: 1.959 ms;
                  reference
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>: 1.207 ms;
                  reference
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>: 688.379 ms;
                  reference
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Rust</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>: 3.990 ms; 2.04× (1.97
                  to 2.11)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>: 2.538 ms; 2.10× (2.03
                  to 2.18)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>: 952.957 ms; 1.38× (1.37
                  to 1.40)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C#</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>: 5.206 ms; 2.66×
                  (2.63 to 2.68)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>: 3.264 ms; 2.70×
                  (2.68 to 2.73)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net9</code>: 1,277.984 ms; 1.86×
                  (1.83 to 1.88)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Go</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>: 10.042 ms; 5.13×
                  (5.07 to 5.19)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>: 6.522 ms; 5.40× (5.34
                  to 5.47)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.23</code>: 1,809.697 ms; 2.63× (2.59
                  to 2.67)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">JavaScript</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>: 12.769 ms; 6.52× (6.44 to
                  6.60)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>: 8.254 ms; 6.84× (6.76 to
                  6.93)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-bun</code>: 2,334.699 ms; 3.39× (3.34
                  to 3.45)
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Python</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>: 16.644 ms; 8.50×
                  (8.29 to 8.71)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>: 10.855 ms; 8.99×
                  (8.77 to 9.24)
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>: 2,939.947 ms; 4.27×
                  (4.22 to 4.33)
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          The combined spread between the fastest target of each family was 8.50 times, from
          <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code> to
          <code class="text-[0.9em] wrap-anywhere">python-pypy3</code> (input bootstrap 95% interval
          8.29 to 8.71). Across all 33 targets, the spread was 54.83 times (53.58 to 56.11). At 12
          to 48 digits, the family spread was 8.99 times (8.77 to 9.24) and the spread across all
          targets was 53.81 times (52.63 to 55.02). At 49 to 55 digits, the family spread narrowed
          to 4.27 times (4.22 to 4.33), while the spread across all targets widened to 68.75 times
          (68.07 to 69.48). Rust, C#, Go, JavaScript, and PyPy therefore came closer to C on the
          larger inputs, whereas CPython fell further behind. C# and Go also had different fastest
          variants in the two ranges.
        </p>
        <figure class="mx-0 my-24 print:break-inside-avoid">
          <div
            class="border-line overflow-x-auto rounded-[8px] border bg-white p-8"
            tabindex="0"
            role="region"
            aria-label="Figure 1"
          >
            <img
              :src="runtimeFigure"
              alt="Figure 1. Median runtime by input size for the fastest overall target in each family, on a logarithmic vertical scale."
              class="block h-auto w-full max-[721px]:min-w-[640px]"
              loading="lazy"
            />
          </div>
          <figcaption class="text-dim text-13 mt-8">
            Figure 1. Median runtime by input size for the fastest overall target in each family, on
            a logarithmic vertical scale.
            <a :href="runtimeFigure" class="text-accent underline print:hidden"
              >Open full-size figure</a
            >
          </figcaption>
        </figure>
        <p class="mt-0 mb-14">
          Within families, the choice of compiler or runtime also mattered (Figure 2). Across all
          common inputs from 12 to 55 digits, Clang took 1.027 times as long as native GCC and
          default GCC took 1.052 times as long. In Rust, Rust 1.85 without native optimization was
          faster than both native Rust builds: its ratio was 2.037, compared with 2.221 to 2.279 for
          the other three Rust targets. In C#, the fastest target was .NET 10 NativeAOT at 2.658
          times the reference, while the fastest just-in-time .NET target, .NET 10, was at 3.836.
          PyPy was about 6.5 times faster than CPython 3.13, and the separate NumPy implementation
          lay between them. Newer runtime versions were not consistently faster: for example, .NET
          11 was the slowest of the four just-in-time .NET versions.
        </p>
        <figure class="mx-0 my-24 print:break-inside-avoid">
          <div
            class="border-line overflow-x-auto rounded-[8px] border bg-white p-8"
            tabindex="0"
            role="region"
            aria-label="Figure 2"
          >
            <img
              :src="ratiosFigure"
              alt="Figure 2. Runtime of every target relative to native GCC over the common inputs from 12 to 55 digits."
              class="block h-auto w-full max-[721px]:min-w-[640px]"
              loading="lazy"
            />
          </div>
          <figcaption class="text-dim text-13 mt-8">
            Figure 2. Runtime of every target relative to native GCC over the common inputs from 12
            to 55 digits.
            <a :href="ratiosFigure" class="text-accent underline print:hidden"
              >Open full-size figure</a
            >
          </figcaption>
        </figure>
        <p class="mt-0 mb-14">
          The broad ordering between families was stable across repeats. On the 230 inputs of 12
          digits and above that every target solved in every planned repeat, the PyPy to C ratio
          ranged from 8.88 to 9.48 across the three repeats. Closer pairs changed order: default GCC
          was slower than Clang in the first two repeats (1.105 against 1.023, and 1.045 against
          1.022) but faster in the third (1.063 against 1.099), with each ratio measured against
          native GCC.
        </p>
        <p class="mt-0 mb-14">
          Memory use differed substantially even among fast targets. On the common inputs, the
          highest recorded process memory was 10.6 MB for Rust 1.85 and 19.5 MB for native GCC. The
          corresponding values were 183.5 MB for .NET 10 NativeAOT, 24.8 MB for Go 1.27 with
          profile-guided optimization, 239.5 MB for Deno, and 921.1 MB for PyPy. These are
          process-level peaks, so they include memory associated with the runtime. Per-input CPU
          measurements were recorded in 10 ms clock ticks and read as zero for many short inputs,
          which limits their use for comparing the faster targets.
        </p>
        <p class="mt-0 mb-14">
          In the separate Max test (Table 7), native C reached the largest size, 69 digits, and PyPy
          reached 63 digits. Every family first failed the following size because of a timeout. The
          Rust, Go, and JavaScript targets in this test were not the ones that were fastest in each
          family on the later Full sweep, a difference that follows from the separate run and from
          the dashboard's selection rules.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 7. Separate Max test on Spec v4. Time and memory are for the highest passed size."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 7. Separate Max test on Spec v4. Time and memory are for the highest passed
              size.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Target
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Highest passed digits
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  First failed digits
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Median time (s)
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Peak memory (MB)
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">69</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">70</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">41.7</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">46.6</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.100</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">68</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">69</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">39.5</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">34.1</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">66</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">67</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">45.5</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">187.2</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.24</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">66</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">67</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">40.7</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">53.1</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-bun</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">66</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">67</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">56.0</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">136.9</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">63</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">64</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">44.1</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">430.4</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          As a timing check, the harness round-trip time exceeded inner time for every solved
          execution, by between 0.024 ms and 33.242 ms.
        </p>
        <p class="mt-0 mb-14">
          For RQ3, native C was fastest overall, the gap between C and the fastest runtime in each
          other family narrowed on larger inputs, and variants within a family differed enough that
          compiler and runtime choice affected the result.
        </p>
        <h3 id="s5-4">
          <span class="text-accent flex-none tabular-nums">5.4</span>RQ4: Where Time Goes
        </h3>
        <p class="mt-0 mb-14">
          Each implementation records time in five groups of stages: input guards, factor base
          construction, sieving, elimination over GF(2), and extraction. Table 8 reports each
          group's share for the family representatives selected over all common inputs.
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 8. Share of recorded stage time at selected input sizes."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 8. Share of recorded stage time at selected input sizes.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Digits
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Target
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Guards
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Factor base
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Sieve
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  GF(2)
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Extract
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">13.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">71.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">7.9%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">6.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">45.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">45.6%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.7%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">8.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">72.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">10.4%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">13.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">77.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.1%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">16.7%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">65.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">12.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.3%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">20</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">60.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">11.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">20.1%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">86.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4.4%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">68.6%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">26.3%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">83.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">7.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.9%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.6%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">91.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.4%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">84.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">9.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.3%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">35</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">82.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">11.1%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.6%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">91.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">6.6%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.8%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">89.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">5.4%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">88.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">9.8%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.0%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">96.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.5%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">2.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">82.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">14.9%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.3%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">48</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.7%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">93.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">4.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.7%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">c-gcc14-native</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">99.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">rust-1.85</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">99.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.4%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.2%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">csharp-net10-aot</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">98.5%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">1.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">go-1.27-pgo</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">99.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.7%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">js-deno</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.3%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">96.6%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">3.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">55</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  <code class="text-[0.9em] wrap-anywhere">python-pypy3</code>
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.0%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">99.2%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.7%</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">0.1%</td>
              </tr>
            </tbody>
          </table>
        </div>
        <figure class="mx-0 my-24 print:break-inside-avoid">
          <div
            class="border-line overflow-x-auto rounded-[8px] border bg-white p-8"
            tabindex="0"
            role="region"
            aria-label="Figure 3"
          >
            <img
              :src="stagesFigure"
              alt="Figure 3. Distribution of recorded stage time across the six language families."
              class="block h-auto w-full max-[721px]:min-w-[640px]"
              loading="lazy"
            />
          </div>
          <figcaption class="text-dim text-13 mt-8">
            Figure 3. Distribution of recorded stage time across the six language families.
            <a :href="stagesFigure" class="text-accent underline print:hidden"
              >Open full-size figure</a
            >
          </figcaption>
        </figure>
        <p class="mt-0 mb-14">
          At 20 digits, the profiles differed markedly. Sieving took 45.4% of stage time in Rust and
          77.0% in Go. Rust spent 45.6% of its stage time on extraction at that size, far more than
          any other representative, and PyPy spent 20.1%. At 48 digits, sieving dominated every
          family, from 82.4% in Deno to 96.0% in Go. Deno spent 14.9% on elimination at 48 digits,
          the highest share for that stage. At 55 digits, sieving accounted for 98.5% to 99.4% in
          all six families; only two inputs at that size were common to every target.
        </p>
        <p class="mt-0 mb-14">
          For RQ4, sieving becomes the dominant stage in every family as input size grows. Similar
          shares at the largest sizes mean that the overall performance differences there are
          concentrated in the cost of sieving itself. The profiles show where time is spent, but
          they do not isolate which features of a language or runtime cause that cost. The stage
          values for smaller inputs, particularly Rust's extraction time, also show that
          implementations with matching counters can distribute time differently.
        </p>
        <h3 id="s5-5">
          <span class="text-accent flex-none tabular-nums">5.5</span>RQ5: Human Steering and Agent
          Mistakes
        </h3>
        <p class="mt-0 mb-14">
          The author's recorded directions applied mostly to the project as a whole rather than to
          individual language ports. The author asked for a tidy Git repository that would track
          both the implementations and the abstracted algorithm, selected the sequence of upgrades
          and ports, and set rules for separating algorithm changes from other changes. Table 9
          summarizes when each implementation was added [7], [8].
        </p>
        <div
          class="my-18 max-w-full min-w-0 overflow-x-auto print:overflow-visible"
          tabindex="0"
          role="region"
          aria-label="Table 9. Addition of the seven implementations. Runtime variants were added mainly on December 18, 2026."
        >
          <table class="text-13 w-full border-collapse text-left tabular-nums">
            <caption class="text-dim mb-8 text-left font-semibold">
              Table 9. Addition of the seven implementations. Runtime variants were added mainly on
              December 18, 2026.
            </caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Implementation
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Added in
                </th>
                <th
                  scope="col"
                  class="border-line bg-elev border-b px-8 py-8 align-bottom font-semibold"
                >
                  Documented agent involvement
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C# and Python</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Initial development, PR #1; SIQS in PRs #2 to #4
                </td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Chief of Staff and subagents; Claude Code for the one large prime variation
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Rust</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">PR #5</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Chief of Staff and subagents
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">C</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">PR #6</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Chief of Staff and subagents
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">NumPy</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">PR #7</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Chief of Staff and subagents
                </td>
              </tr>
              <tr>
                <td class="border-line-soft border-b px-8 py-8 align-top">Go and JavaScript</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">PR #12</td>
                <td class="border-line-soft border-b px-8 py-8 align-top">
                  Chief of Staff and subagents
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="mt-0 mb-14">
          Several later ports were developed after earlier ones already passed the same tests. Rust
          and C, for example, were checked against the existing Python and C# implementations. This
          shared process means the effort required for a later port is not independent of earlier
          work.
        </p>
        <p class="mt-0 mb-14">The documented human corrections fall into three groups:</p>
        <ul class="mb-14! list-disc">
          <li>
            <strong>Benchmark fairness.</strong> The author asked whether C# was running in Debug or
            Release mode and which .NET version was in use, and shaped the sampling and seed
            rotation used by the benchmark.
          </li>
          <li>
            <strong>Visualization and presentation.</strong> While reviewing the algorithm
            walkthrough, the author noticed that it continued past a valid factorization and ended
            with a trivial result. The author also pointed out a redundant transpose in that
            walkthrough. Both corrections concerned the visualization rather than the measured
            solver.
          </li>
          <li>
            <strong>Scope and resources.</strong> The author kept the comparison single-threaded to
            avoid branching the implementations. During earlier Max tests, the author raised the
            memory limit so that memory use could be measured rather than recorded only as a
            failure.
          </li>
        </ul>
        <p class="mt-0 mb-14">
          Other problems were exposed by running the benchmarks. Under earlier specifications, C#
          and other implementations stored relations densely and used much more memory than C and
          Rust on large inputs. Spec v4 addressed this by requiring sparse storage everywhere. Spec
          v4 then slowed mid-sized inputs, which led to the hybrid parameter selection in Spec v5.
          An earlier Max test also showed that Deno's default heap limit could stop it before the
          overall memory limit was reached, and a large Go run caused the operating system to stop
          other processes. Some runtime variants, including musl builds and free-threaded Python,
          were added and then removed to keep the comparison consistent [6], [7], [8].
        </p>
        <p class="mt-0 mb-14">
          These performance and memory problems are not all agent mistakes. In several cases the
          implementations followed the specification and still behaved worse than intended. The
          available records do not consistently classify every correction, or tie each one to a
          single port.
        </p>
        <p class="mt-0 mb-14">
          For RQ5, the record supports a qualitative conclusion: the author set direction and
          verified the conditions of the experiment, while agents carried out the ports and ran
          automated checks. It does not support precise per-port counts of human interventions,
          agent mistakes, or iterations to conformance.
        </p>
      </section>
      <hr />
      <section id="s6" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s6-h">
        <h2 id="s6-h"><span class="text-accent flex-none tabular-nums">6.</span>Discussion</h2>
        <p class="mt-0 mb-14">
          Among the tested targets, the compiled languages were generally faster and, for C and
          Rust, used less memory. The managed runtimes showed that execution model alone does not
          determine the result. PyPy, a just-in-time Python runtime, was much faster than CPython,
          but it recorded the highest memory use among the family representatives. A team choosing a
          language for a similar workload would need to consider memory alongside runtime, and would
          need to test the input sizes it actually uses, because the relative differences changed
          with input size.
        </p>
        <p class="mt-0 mb-14">
          The two levels of verification answer different questions. Conformance tests establish
          that a port handles representative valid and invalid inputs. Counter parity establishes
          that the port performs comparable amounts of the specified work. Neither proves that the
          specification itself is optimal: Spec v4 implementations agreed with one another even
          though the new parameters slowed mid-sized inputs. Human review also caught presentation
          errors that neither automated check was designed to measure.
        </p>
        <p class="mt-0 mb-14">
          The process findings help explain why the final ports agree. The project introduced each
          algorithm change through a shared specification, and the same checks were rerun across
          existing targets. Later ports could be compared with several existing ones. This approach
          made repeated maintenance across many runtimes practical, but the sharing of source code
          within families also reduced the number of independent ports required.
        </p>
        <p class="mt-0 mb-14">
          The measurements exclude the costs of starting a process or runtime for a single request,
          because the harness measures inner time in warmed batch processes. They therefore should
          not be used directly to choose a language for short-lived command-line scripts.
          Multi-threaded execution is also outside the scope of this study.
        </p>
      </section>
      <hr />
      <section id="s7" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s7-h">
        <h2 id="s7-h">
          <span class="text-accent flex-none tabular-nums">7.</span>Threats to Validity
        </h2>
        <h3 id="s7-1">
          <span class="text-accent flex-none tabular-nums">7.1</span>Construct Validity
        </h3>
        <p class="mt-0 mb-14">
          Equal counters do not prove identical operations. Two implementations can perform
          different internal work while arriving at the same counts, and differences in the amount
          of work are not the only source of runtime differences. SIQS is one workload and may not
          represent other compute-heavy programs. Process memory includes runtime overhead, and
          sampled CPU time is coarse for short executions.
        </p>
        <p class="mt-0 mb-14">
          The RQ5 account depends on how interventions and mistakes are defined. This paper
          separates documented corrections, visualization issues, and performance problems, but
          another classification could group the same events differently.
        </p>
        <h3 id="s7-2">
          <span class="text-accent flex-none tabular-nums">7.2</span>Internal Validity
        </h3>
        <p class="mt-0 mb-14">
          All timings come from one run of the Full sweep, consisting of repeated passes. Background
          load varied during that run, and CPU affinity was not recorded. Rotating the target order
          and warming each process reduce, but do not eliminate, effects of order and just-in-time
          compilation. The four CPython targets had only one repeat at 49 to 55 digits.
        </p>
        <p class="mt-0 mb-14">
          Some languages received implementation-specific optimizations, such as fast paths for
          smaller integers in C and Rust. The amount of tuning was not controlled across families.
          Later ports may also have built on earlier ports. The conformance suite was used during
          development, and the study did not withhold a separate test set for final evaluation.
        </p>
        <h3 id="s7-3">
          <span class="text-accent flex-none tabular-nums">7.3</span>External Validity
        </h3>
        <p class="mt-0 mb-14">
          The study covers one algorithm on one x86-64 machine, using single-threaded
          implementations and generated balanced semiprimes. Results may differ on other processors,
          operating systems, input distributions, or larger inputs. The development process involved
          one author and a particular set of agents, so the amount and kind of human steering may
          differ in other projects.
        </p>
        <h3 id="s7-4">
          <span class="text-accent flex-none tabular-nums">7.4</span>Conclusion Validity
        </h3>
        <p class="mt-0 mb-14">
          There are few inputs at each larger size, with five per digit from 21 to 48 digits and
          three from 49 to 55 digits. The combined comparison excludes two inputs that some CPython
          targets did not solve, which slightly favors those targets in the aggregated timing. The
          bootstrap intervals reflect variation across inputs only and do not capture all variation
          between runs. With three repeats at most, small differences between close variants should
          be interpreted cautiously.
        </p>
        <p class="mt-0 mb-14">
          The fastest variant in each family was selected using the same data on which that family
          is reported, which can make the selected result slightly optimistic. The 33 targets are
          not independent observations because most share source code within a family. Finally, the
          RQ5 record is incomplete, and the initial development history was collapsed in the
          repository, although the related pull request retains its commits.
        </p>
      </section>
      <hr />
      <section id="s8" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="s8-h">
        <h2 id="s8-h">
          <span class="text-accent flex-none tabular-nums">8.</span>Conclusion and Future Work
        </h2>
        <p class="mt-0 mb-14">
          AI agents working from a shared specification produced seven implementations of SIQS that
          run on 33 targets. Every target passed all 44 conformance checks, and every solved
          execution in the repeated Full sweep matched the reference on seven counters. Native C was
          the fastest target overall. The difference between families narrowed on larger inputs
          among the fastest family representatives, while CPython became relatively slower, and
          sieving dominated runtime in every family at the largest sizes. Human direction remained
          important for setting the scope, checking the benchmark design, and responding to memory
          and performance problems that correctness tests did not reveal.
        </p>
        <p class="mt-0 mb-14">
          Future work could repeat the measurements on other machines, add a held-out conformance
          set, and record agent activity in a structured form so that human interventions can be
          counted per port. The project roadmap also defers multi-threaded SIQS across all six
          families, a two large prime variation, elliptic curve factorization, and Block Lanczos
          linear algebra [6].
        </p>
      </section>
      <hr />
      <section id="data" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="data-h">
        <h2 id="data-h">Data Availability</h2>
        <p class="mt-0 mb-14">
          The specification, source code, test inputs, harness, and recorded metrics are available
          in the public repository
          <a
            href="https://github.com/b-meyer/quadratic-sieve/tree/9eaf9e6"
            class="text-accent font-semibold underline"
            >b-meyer/quadratic-sieve at 9eaf9e6</a
          >. The Full sweep is stored in
          <code class="text-[0.9em] wrap-anywhere">metrics/sweep.json</code> under run
          <code class="text-[0.9em] wrap-anywhere">20261230T142331-b048c1</code>, and the Max test
          in <code class="text-[0.9em] wrap-anywhere">metrics/sweep-max.json</code> under run
          <code class="text-[0.9em] wrap-anywhere">20261230T065847-f7d316</code>. Running
          <code class="text-[0.9em] wrap-anywhere"
            >python3 core/paper_stats.py --output docs/white-paper-stats</code
          >
          regenerates the benchmark statistics and figures. The agent chat transcripts discussed in
          RQ5 are not part of the public repository. The
          <RouterLink to="/" class="text-accent font-semibold underline">Home</RouterLink>,
          <RouterLink to="/variants" class="text-accent font-semibold underline"
            >Variants</RouterLink
          >, and
          <RouterLink to="/variants/logs" class="text-accent font-semibold underline"
            >Logs</RouterLink
          >
          provide interactive views of the project.
        </p>
      </section>
      <hr />
      <section id="ai" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="ai-h">
        <h2 id="ai-h">Disclosure of AI Use</h2>
        <p class="mt-0 mb-14">
          Before this project began, Claude restructured the author's earlier C# quadratic sieve
          project. From December 16, 2026, AI agents then implemented and maintained QSP across
          languages and runtimes under the author's direction, and AI agents prepared this paper and
          its statistical analysis from the project records. The author directed the project.
        </p>
      </section>
      <section id="refs" class="scroll-mt-[calc(var(--nav-h)+24px)] pt-26" aria-labelledby="refs-h">
        <h2 id="refs-h">References</h2>
        <ul class="list-none pl-0!">
          <li id="ref-1" class="mb-10">
            [1] S. P. Contini.
            <em>Factoring Integers with the Self-Initializing Quadratic Sieve</em>. M.A. thesis,
            University of Georgia, 1997. Named as Contini (1999) in
            <code class="text-[0.9em] wrap-anywhere">core/spec/algorithm.md</code>.
          </li>
          <li id="ref-2" class="mb-10">
            [2] Wikipedia contributors.
            <a
              href="https://en.wikipedia.org/w/index.php?title=Quadratic_sieve&amp;oldid=1392051572"
              class="text-accent font-semibold underline"
              >“Quadratic sieve”</a
            >. <em>Wikipedia, The Free Encyclopedia</em>. Revision 1392051572, December 17, 2026.
            Accessed December 29, 2026.
          </li>
          <li id="ref-3" class="mb-10">
            [3] J. Papadopoulos.
            <a href="https://github.com/radii/msieve" class="text-accent font-semibold underline"
              >msieve</a
            >. Source for the large-input parameter table:
            <code class="text-[0.9em] wrap-anywhere">mpqs/mpqs.c</code>. Accessed December 29, 2026.
          </li>
          <li id="ref-4" class="mb-10">
            [4] QSP project.
            <a
              href="https://github.com/b-meyer/quadratic-sieve/blob/9eaf9e66bed77533f5e9186250b56693acdc0a81/core/spec/algorithm.md"
              class="text-accent font-semibold underline"
            ></a>
          </li>
        </ul>
      </section>
    </article>
  </div>
</template>
