# Preparing the QSP paper for peer review

This document records what the repository supports and what remains to be done before writing a peer-reviewed QSP paper and before submitting or presenting it. The figures below were checked against the data on `main` at commit `281e9b6`. The existing draft on the website is [`web/src/pages/white-paper.vue`](../web/src/pages/white-paper.vue); this document does not change that page.

The target shape comes from the [research comment on issue #40](https://github.com/b-meyer/quadratic-sieve/issues/40#issuecomment-8189920670). Venue details below are taken from that research. Deadlines, length limits, and policies can change, so check the venue's current author instructions before relying on them.

## Target shape

The recommended target is a journal paper for Empirical Software Engineering (EMSE) or ACM Transactions on Software Engineering and Methodology (TOSEM). The website can keep a shorter version for practitioners and link to the paper.

| Venue | Format and length | Review and notes |
|---|---|---|
| EMSE (first choice) | Springer journal template; no fixed conference page limit | The earlier research proposed this as the most natural fit. Springer's official submission-guidelines page could not be loaded during that research, so exact length and data-statement rules are unverified. Whether review is anonymous is also unverified. EMSE offers open-science review of replication packages after acceptance. |
| ACM TOSEM | ACM `acmart`; archived guidelines state no page limit | Appendices longer than one page are published online only. Open-access publication may involve an article processing charge. |
| ASE 2027 | IEEE two-column; 10 pages plus up to 2 for references and data availability | Double-anonymous. Abstract due 4 Mar 2027; paper due 10 Mar 2027. Artifact evaluation after acceptance. |
| ICSE 2028 | ACM two-column; 10 pages plus 2 for references | Double-anonymous. Abstract due 23 Jun 2027; paper due 30 Jun 2027. Sharing an artifact is expected. |
| OOPSLA 2027, round 2 | ACM single-column; up to 23 pages excluding statements and references | Double-anonymous. Due 7 Apr 2027. Fits only if the paper focuses mainly on language performance. |

Aim for 12,000 to 16,000 words including tables and captions, excluding references, and about 45 to 70 references. The ranges below are approximate section budgets from the research comment. Adjust them to the chosen venue. A 10-page conference version would need to cut each section to about half and move detail into supplementary material.

| Section | Approximate length |
|---|---|
| Abstract | 150–250 words |
| Introduction: problem, gap, research questions, numbered contributions | 1,000–1,500 words |
| Background | 800–1,200 words |
| Related work | 1,200–1,800 words |
| Study design and methodology | 2,500–3,500 words |
| Results, one subsection per research question | 2,500–3,500 words |
| Discussion | 800–1,200 words |
| Threats to validity | 700–1,000 words |
| Conclusion and future work | 300–500 words |
| Data availability, AI-use disclosure, references | As required by the venue |

## Existing evidence

### Implementations and specification

The current algorithm is Spec v3 (SIQS with one large prime, a byte sieve, and small-prime skipping), defined in [`core/spec/algorithm.md`](../core/spec/algorithm.md). The registry [`core/langs.json`](../core/langs.json) lists 33 targets in seven implementation directories and six language families: C# 8, Go 7, Python 6, JavaScript 5, Rust 4, and C 3. Several targets in a family compile or run the same source with different compilers or runtimes, so the 33 targets are not 33 independent ports. NumPy Python is a separate implementation directory within the Python family. The appendix lists every target.

### Conformance

The latest conformance run in [`metrics/runs.json`](../metrics/runs.json) is `20261218T122656-d85759`, recorded on 18 Dec 2026 at 12:26 PM CST from commit `90f4d37`, under Spec v3. All 33 targets passed all 44 checks, for 1,452 passing checks and no failures, timeouts, expected failures, or unexpected passes. The 44 vectors in [`core/vectors/semiprimes.json`](../core/vectors/semiprimes.json) are 22 semiprimes, 7 primes, 7 invalid inputs, 4 even composites, and 4 perfect squares. Of these, 39 are in the fast tier and 5 in the standard tier.

In that run, the seven counters of 1,221 results match the C (GCC 14) reference. The other 231 results are the seven invalid inputs on each of the 33 targets; none of those records counters for any target. The conformance runner starts a fresh process for each vector.

### Full sweep

The Full sweep in [`metrics/sweep.json`](../metrics/sweep.json) is `20261218T132357-83abb7`, recorded on 18 Dec 2026 at 1:23 PM CST from commit `281ef0f`, under Spec v3. Its note says the sweep ran across 37 runtime variants and that the musl and free-threaded variants were removed afterwards. The 33 retained targets are exactly those in the current registry.

- There are 320 distinct balanced semiprimes from 3 to 48 digits, generated from five seeds. Each digit count from 3 to 20 has 10 vectors, and each from 21 to 48 has 5. The inputs match [`core/vectors/sweep.json`](../core/vectors/sweep.json).
- All 33 × 320 = 10,560 results have status `ok`. Every result has all seven counters: `B`, `fb_size`, `relations`, `deps_tried`, `partial_relations`, `combined_relations`, and `polys`. For every vector, all seven are exactly equal across targets, using `c-gcc14` as the reference.
- On the 20 vectors with 3 or 4 digits, the counters of the reference are all zero, meaning the input was answered without sieving. Equal zero counters on those vectors are weaker evidence of identical sieving work than the other 300 vectors.
- Every result also records five stage times: `guards`, `factor_base`, `sieve`, `gf2`, and `extract`.
- The timeout was 40 seconds per vector. Each target ran in one warm batch process after two discarded warm-up passes of 16 vectors each, and targets ran one after another. The recorded total wall time was 2,566.1 seconds, about 42.8 minutes, for the original 37 variants.
- The runner [`core/sweep.py`](../core/sweep.py) times each vector once. If the first inner time is under 5 ms, it reruns the vector twice and keeps the median run; the individual repetitions are not stored. In the retained data, 6,766 of the 10,560 recorded results are under 5 ms.
- Per-digit bucket statistics drop the fastest and slowest vector for 3 to 20 digits and keep all vectors above 20 digits. All raw per-vector results remain in the file.

The Quick bench [`metrics/sweep-quick.json`](../metrics/sweep-quick.json), recorded on 18 Dec 2026 at 12:28 PM CST, has 21 vectors for each of the 33 targets at digit counts 12, 18, 24, 28, 32, 36, and 39. All 693 results are `ok`. It is a separate, smaller sample and should not be mixed with the Full sweep without saying so.

### Recorded environment

Both sweeps and all 14 conformance runs record the same machine description: Linux 6.12.115+, x86_64, and "Intel(R) Xeon(R) Processor". Each target records its runtime or compiler version, and some version strings include a build option such as `-march=native` or NativeAOT. The versions are the same in the Full sweep and the latest conformance run. The NumPy target records only its CPython version, not the NumPy version.

### Other records

`metrics/runs.json` contains 14 conformance runs covering Spec v1, v2, and v3. Some later runs merged new targets into earlier results, as their notes describe. [`metrics/traces.json`](../metrics/traces.json) contains five traces from Spec v1. They can illustrate the earlier algorithm but should not be described as Spec v3 traces. The repository is under the MIT license ([LICENSE](../LICENSE)).

## Definition of the ~10.9× spread

The abstract of the website draft says that "the spread between the fastest and slowest language is ~10.9× on numbers of up to 48 digits." The draft itself stores this as fixed text. The same rounded value appears on the Home dashboard, calculated in [`web/src/pages/index.vue`](../web/src/pages/index.vue), and the calculation can be reproduced from the Full sweep as follows.

1. Use the Full sweep, `metrics/sweep.json` (`kpiSweep`, which falls back to the Quick bench only if the Full sweep is missing).
2. Select every vector with 12 to 48 digits that every timed runtime solved with status `ok` and with both timings recorded. In the current data this is 90 vectors from 12 to 20 digits plus 140 from 21 to 48 digits, or 230 vectors.
3. For each runtime `r`, compute the geometric mean of its inner times, `G(r) = exp((1 / |V|) × Σ log(elapsed_ms(r, v)))`, over that set `V`. Inner time is measured inside the process around parsing and factoring and excludes runtime start-up (`core/spec/cli.md`).
4. In each language family, select the runtime with the smallest `G(r)`.
5. Divide the largest of these six family bests by the smallest. The dashboard rounds ratios from 10 up to, but not including, 100 to one decimal place (`fmtRatio` in `web/src/metrics.ts`).

The implementation is in `scored`, `familyRows`, and `slowestFamilyBest` in `web/src/pages/index.vue`, with `samplesFor` and `geomean` in [`web/src/sweepData.ts`](../web/src/sweepData.ts). `geomean` ignores values that are zero, negative, or not finite; the Full sweep contains no such inner or wall times. This calculation uses the per-vector results directly and does **not** apply the per-digit trimming used by the scaling charts.

| Family | Fastest target in the family | Geometric-mean inner time (ms) | Ratio to C |
|---|---|---:|---:|
| C | `c-clang` (Clang 19.1.7) | 1.233 | 1.00× |
| Rust | `rust-1.100-native` | 2.511 | 2.04× |
| C# | `csharp-net10-aot` | 3.481 | 2.82× |
| Go | `go-1.27-pgo` | 8.511 | 6.90× |
| JavaScript | `js-deno` | 8.890 | 7.21× |
| Python | `python-pypy3` (PyPy) | 13.403 | 10.87× |

The spread is `13.40345 / 1.23267 = 10.8735`, which rounds to 10.9×.

This is a spread between the fastest runtime of each family. It is not the spread between the fastest and slowest individual runtimes, and it does not use the 3- to 11-digit vectors. The representatives are selected as the fastest on the same data. Other reasonable definitions give different values on the same Full sweep:

| Alternative definition | Fastest | Slowest | Ratio |
|---|---|---|---:|
| Between family bests, inner time, 12–48 digits (230 vectors) | `c-clang` | `python-pypy3` | 10.9× |
| Between all 33 individual targets, inner time, 12–48 digits | `c-clang` | `python-3.13` (CPython 3.13) | 56.2× |
| Between family bests, wall time, 12–48 digits | `c-gcc14` | `python-pypy3` | 10.4× |
| Between family bests, inner time, 3–48 digits (320 vectors) | `c-gcc14-native` | `python-pypy3` | 13.1× |
| Between family bests, inner time, 12–48 digits, with per-target trimming as in the bucket statistics | `c-gcc14` | `python-pypy3` | 10.8× |
| Between family bests, inner time, 36–48 digits (65 vectors) | `c-gcc14` | `python-pypy3` | 11.0× |

Here, wall time (`wall_ms`) is the runner's round-trip time for sending a vector to the warm batch process and receiving its answer. The Quick bench gives a family-best spread of 16.9× under the same inner-time definition, so the dataset must always be named.

The three C targets are within 0.1% of one another on the main measure. Without repeated runs, it is unknown whether Clang is reliably faster than GCC.

## 1. Before writing the paper

These items should be settled before drafting, because the questions, methods, and results depend on them. Each tick box should be checked only when the described work is complete.

### 1.1 Venue and audience

- [ ] **Missing:** A decision on the venue and a revision of [issue #40](https://github.com/b-meyer/quadratic-sieve/issues/40), which asks for a white paper "for business and IT readers".
- **Why:** Reviewers judge a paper by whether it answers research questions and adds to existing knowledge. A practitioner white paper has different goals, and the venue determines length, template, anonymity, and disclosure rules.
- **Work:** Choose a primary venue and a fallback. Rewrite issue #40 and its acceptance criteria for an academic paper, and decide whether `web/src/pages/white-paper.vue` becomes the full paper or a shorter practitioner summary. Check the unresolved EMSE guidelines directly.
- **Where:** Issue #40, `web/src/pages/white-paper.vue`, and this document. A separate manuscript directory under `docs/paper/` is a suitable place for the submission source.

### 1.2 Research questions and contributions

- [ ] **Missing:** Fixed research questions and a numbered list of contributions.
- **Why:** Reviewers use the research questions to judge whether the method and results answer the stated problem, and they assess novelty against the claimed contributions.
- **Work:** Confirm or revise the four candidate questions from the research comment: RQ1, whether agents can port one specification to 33 targets that pass conformance; RQ2, whether the ports perform the same algorithmic work as measured by the seven counters; RQ3, how performance differs across and within families and with input size; RQ4, which stages account for the time and whether they explain those differences. Candidate contributions are the specification and parity harness, the conforming implementations, the performance dataset, and an account of the agentic porting process. Limit the last of these to what the provenance record supports. Note that the 33 targets share implementations within families.
- **Where:** `web/src/pages/white-paper.vue` for the current outline; write the agreed questions into the manuscript directory under `docs/paper/`.

### 1.3 Agent provenance

- [ ] **Missing:** A record of which agents and models produced the implementations, when, with what instructions, how many revisions were needed, and what the human author wrote, reviewed, and changed.
- **Why:** The paper's title and abstract describe agentic algorithm adaptation. Reviewers cannot evaluate that claim without evidence of the process. The ACM authorship policy, as summarized in the research comment (updated 14 May 2026), requires AI used to conduct research, including coding and testing, to be described in the methods section.
- **Work:** Fill in [`docs/paper/provenance.md`](paper/provenance.md) from saved sessions, prompts, pull requests, and the author's own records. Store redacted prompts in `docs/paper/prompts/` and remove secrets and personal information. Mark anything that cannot be recovered as unknown rather than reconstructing it as fact. Git history is only partial evidence: at `281e9b6`, four commits on `main` carry Claude co-author trailers. Three are web changes (#35, #41, #42), and one is the 1LP change (#2). Record how algorithmic changes were separated from runtime-specific tuning, and whether some languages received more tuning than others.
- **Where:** `docs/paper/provenance.md`, Git history, GitHub pull requests, [`metrics/changelog.json`](../metrics/changelog.json) (algorithm and language milestones only), and the porting checklist in `core/spec/algorithm.md`.

### 1.4 Repeated timing measurements and statistics

- [ ] **Missing:** Independent repeated measurements for every vector, stored raw repetitions, and confidence intervals.
- **Why:** Most vectors were timed once. The median, mean, minimum, and maximum stored per digit describe variation between different inputs together with measurement noise. Reviewers need to know whether the differences between targets are larger than that noise.
- **Work:** Extend `core/sweep.py` to run several independent processes per target on fixed seeds and to save each repetition to a separate file. The current `--record` option replaces the single `metrics/sweep.json`, so add an output option or another storage location. Randomize or rotate the order of targets between repetitions. Decide in advance on the number of repetitions, the aggregates, the treatment of timeouts and failures, and whether to trim. Compute bootstrap confidence intervals that distinguish variation across repeated runs from variation across inputs, and report paired ratios between targets on the same vectors. If the cost is high, the recorded Full sweep took about 42.8 minutes; run a pilot to estimate the cost of repetitions. Validate checking of warm-up by comparing successive runs. Repeat at least part of the experiment on another day, and preferably on a second machine.
- **Where:** `core/sweep.py`, `core/test_sweep.py`, `metrics/sweep.json`, and a new analysis script under `scripts/` or `docs/paper/`.

### 1.5 Full environment capture

- [ ] **Missing:** The exact CPU model, core and thread counts, memory, frequency governor and turbo settings, CPU pinning, virtualization, operating system distribution, and complete build flags and dependency versions for the recorded runs.
- **Why:** Performance depends on hardware and software configuration. The recorded CPU string, "Intel(R) Xeon(R) Processor", does not identify the processor, so another researcher cannot judge or reproduce the measurements.
- **Work:** Extend `_machine_info()` in `core/verify.py`, which both `core/verify.py` and `core/sweep.py` use, to record the fields in [`docs/paper/environment.md`](paper/environment.md). Record the actual build flags per target, the NumPy version, the order of targets, system load, and whether the working tree had uncommitted changes. Capture this during the new repeated runs. Do not fill the historical fields from the current machine unless it is known to be the same; mark anything that remains unknown. Keep per-target metadata if `--merge` is used, because a merge currently updates the file's top-level machine and commit while retaining earlier targets' results.
- **Where:** `core/verify.py`, `core/sweep.py`, `core/langs.json`, `scripts/setup-runtimes.sh`, `scripts/build-all.sh`, `langs/*/build.sh`, and `docs/paper/environment.md`.

### 1.6 Agreed definitions for timing and reported statistics

- [ ] **Missing:** A decision on which timing measure and which aggregates the paper will report as primary.
- **Why:** As shown above, the spread ranges from 10.4× to 56.2× depending on the definition. Reviewers need each reported number to be unambiguous.
- **Work:** Choose inner or wall time as the primary measure and use the other as a sensitivity check. Choose the digit range and decide whether representatives are the best runtime per family or the fixed headline runtime. Write the definitions into the manuscript and generate every reported statistic with a script. If the website draft still quotes the spread, reword its abstract so it no longer implies that 10.9× covers all runtimes or every size up to 48 digits.
- **Where:** This document, `web/src/pages/white-paper.vue`, `web/src/pages/index.vue`, `web/src/sweepData.ts`, and `core/spec/cli.md`.

### 1.7 Related work and reference list

- [ ] **Missing:** A related-work survey and a bibliography. The website draft lists only three internal site pages.
- **Why:** Reviewers need to see how the study differs from previous work and will reject unsupported claims of novelty.
- **Work:** Collect about 45 to 70 sources, starting from the sources in the research comment. Cover the quadratic sieve, SIQS, and large-prime variations; cross-language performance studies and their critiques, including the Benchmarks Game; benchmarking methodology; LLM and agent-based code translation and porting; and specification-based, differential, and conformance testing. Write down where the gap is and how QSP addresses it. Check every entry against the actual publication, since some venues reject papers with fabricated or unverifiable references.
- **Where:** Create `docs/paper/references.bib`. The current internal references are in section 6 of `web/src/pages/white-paper.vue`.

### 1.8 Threats to validity

- [ ] **Missing:** A planned threats-to-validity section. Section 5 of the website draft covers scope and the roadmap only.
- **Why:** Reviewers look for an honest account of what could make the conclusions wrong.
- **Work:** Collect evidence for the following threats while preparing the experiments. Construct: equal counters do not prove identical operations or costs, and SIQS may not represent other workloads. Internal: measurement noise, JIT warm-up, background load, fixed target order, and unequal tuning effort across languages. External: one algorithm, one recorded machine, one CPU architecture, balanced semiprimes up to 48 digits, single-threaded execution, six language families, and one development process. Conclusion: only five vectors per digit above 20 digits, correlated results from targets that share source code, and selecting the fastest variant on the same data used for reporting. Process: any gaps in the agent provenance record. The conformance and parity checks were used during development, so they are not held-out tests; consider running a set of held-out inputs for the paper.
- **Where:** `core/spec/algorithm.md`, `core/vectors/`, `core/verify.py`, `core/sweep.py`, `metrics/`, and `docs/paper/provenance.md`.

### 1.9 Accuracy of claims and documentation

- [ ] **Missing:** A review of strong or outdated statements that could be carried into the paper.
- **Why:** Reviewers check that claims match the evidence. Wording such as the abstract's claim that agents port the algorithm "faithfully and identically" and that every runtime performs "the same mathematical steps" is stronger than what matching counters show.
- **Work:** Recheck every claim against `metrics/` and the specification. Keep `core/spec/cli.md` from being misread as the full counter contract: its header refers to Spec v2 and it lists only four counters, while the seven-counter invariant is in section 4 of `core/spec/algorithm.md`. Do not present Spec v1 traces in `metrics/traces.json` as Spec v3. The recorded sweeps and conformance results are the source for performance and parity figures.
- **Where:** `web/src/pages/white-paper.vue`, `core/spec/cli.md`, `core/README.md`, `core/vectors/README.md`, `langs/*/README.md`, and `docs/upgrades.md`.

### 1.10 Plan for data availability

- [ ] **Missing:** A decision on what code, data, prompts, and analysis will be released, and under what licenses.
- **Why:** The paper must include a data availability statement, and reviewers need to know whether the results can be reproduced. The decision also affects how much method detail belongs in the paper itself.
- **Work:** Choose the contents of the replication package: specification, implementations, vectors, harness, raw repeated measurements, environment records, provenance, and analysis and figure scripts. The repository has an MIT license for the code. Decide whether the same license covers the recorded data or whether to add a data license. Plan to archive the package with a DOI, for example on Zenodo, and to add a `CITATION.cff`. The GitHub repository was public when checked on 29 Dec 2026; confirm its visibility again before submission.
- **Where:** [LICENSE](../LICENSE), `core/`, `langs/`, `metrics/`, `scripts/`, and the planned `docs/paper/` files.

## 2. Before presenting or submitting the paper

These items apply once the draft exists. Some items for the talk or camera-ready version happen only after acceptance, as noted.

### 2.1 LLM-use disclosure

- [ ] **Missing:** Final disclosure text covering both the development of QSP and any AI assistance in analyzing data, making figures, or writing the paper.
- **Why:** Venues require disclosure of AI use. The earlier research found that ACM requires research uses, including coding, to be described in the methods, and that IEEE requires AI-generated text, figures, images, and code to be disclosed in the acknowledgments, naming the system, the sections, and the level of use. The ACM policy does not allow generative AI to be listed as an author.
- **Work:** Update `docs/paper/provenance.md` with any AI used during the writing and analysis. Check the chosen venue's current policy, including Springer's policy for EMSE, which was not verified in the earlier research, and put the disclosure where that policy requires. Have the human author review and take responsibility for the whole manuscript.
- **Where:** `docs/paper/provenance.md` and the manuscript.

### 2.2 Publication figures and tables

- [ ] **Missing:** Static figures and tables generated reproducibly from the data. The website draft has only planned placeholders.
- **Why:** Reviewers need readable, self-contained exhibits. Dashboard screenshots depend on screen size and color theme and are hard to reproduce.
- **Work:** Add a script that regenerates all figures as vector graphics and all tables from the frozen data. Prepare the target table, the conformance table by category, the seven-counter table, the environment table, and the measurement protocol. Plot runtime against digit count on a logarithmic time axis with confidence intervals, relative performance across and within families, and stage breakdowns. Use labels, markers, or line styles so figures remain readable in grayscale and for color-blind readers. Write captions that state the dataset, timing measure, and sample size.
- **Where:** `metrics/`, `core/langs.json`, and a new script under `scripts/` or `docs/paper/`. Existing dashboard charts are in `web/src/components/charts/` and `web/src/components/LeaderboardChart.vue`.

### 2.3 Manuscript consistency and reference check

- [ ] **Missing:** A final audit of the completed manuscript.
- **Why:** A mismatch between the text, tables, and data undermines confidence in the whole study. The same applies to incorrect citations.
- **Work:** Check every number against the frozen dataset and the output of the analysis scripts. Remove outline markers, practitioner advice that the data do not support, and claims that go beyond the evidence. Verify every reference again against its source. Separate results from discussion. Check word or page limits, abstract requirements, and template compliance for the chosen venue.
- **Where:** The manuscript under `docs/paper/`, `docs/paper/references.bib`, and `metrics/`.

### 2.4 Artifact packaging and evaluation

- [ ] **Missing:** A packaged replication artifact that another person can run.
- **Why:** Journals and conferences may review the artifact, and some award badges for available, reusable, or reproduced artifacts. Many current setup details refer to the project's own machine.
- **Work:** Freeze a commit and tag it for the submission, with the author's agreement. Write an artifact README with steps to install runtimes, build targets, run conformance, regenerate every table and figure from stored data, and rerun the benchmarks. Include a short smoke test and estimated running times for the full experiment. Pin dependency versions and consider a container or lock files; `scripts/setup-runtimes.sh` refers to a base image and to paths under the user's home directory, and `scripts/build-all.sh` skips missing compilers. Add conformance and parity checks to CI or document how evaluators run them, since `.github/workflows/deploy.yml` currently checks and builds only the dashboard. Test the package from a clean environment. Scan the package and any shared prompts or metadata for secrets and personal paths.
- **Where:** `core/`, `langs/`, `metrics/`, `scripts/setup-runtimes.sh`, `scripts/build-all.sh`, `.github/workflows/deploy.yml`, and `docs/paper/`.

### 2.5 Anonymization for double-blind review

- [ ] **Missing:** An anonymized manuscript and artifact, if the chosen venue uses double-anonymous review.
- **Why:** ASE 2027, ICSE 2028, and OOPSLA 2027 use double-anonymous review according to the earlier research. A submission that identifies the author can be rejected.
- **Work:** Remove author names, affiliations, acknowledgments that identify the author, repository and website links, and identifying text from the manuscript, figures, PDF metadata, and artifact. Provide reviewers with an anonymized copy, for example through anonymous.4open.science; a public DOI archive normally identifies its authors, so check the venue's rules before linking one. Check the venue's policy on preprints and existing public projects. The public repository, the GitHub Pages site, the license, and the root `AGENTS.md` identify the author or project. Whether EMSE and TOSEM require anonymization still needs to be checked. EMSE was believed in the earlier research not to be double-anonymous, but this was not confirmed.
- **Where:** The manuscript, the review copy of the artifact, [LICENSE](../LICENSE), [AGENTS.md](../AGENTS.md), and `metrics/`. Prepare a separate review copy rather than rewriting the main repository.

### 2.6 Submission materials

- [ ] **Missing:** The administrative parts of the submission.
- **Why:** Missing declarations can delay or invalidate a submission.
- **Work:** Confirm authorship and order, affiliations, conflicts of interest, funding, and any required cover letter or preprint disclosure. Check fees, particularly for open-access journals. Register the abstract before the earlier abstract deadline if submitting to a conference. Do not submit the same paper to two venues at once unless both explicitly allow it. Keep a copy of exactly what was submitted and link it to the archived commit.
- **Where:** The manuscript and `docs/paper/`; the submission itself is made through the venue's system.

### 2.7 Review responses and camera-ready version

- [ ] **Missing:** A procedure for handling revisions and preparing the final version after review.
- **Why:** Reviewers may ask for new experiments or corrections, and the published paper must match the published artifact.
- **Work:** Record each reviewer comment and the response in `docs/paper/`. Run any additional experiments with the same protocol and keep the new data separate from earlier data. After acceptance, restore author information, apply the venue's camera-ready template, address all reviewer requests, and publish the final artifact with a permanent DOI. Cite that DOI in the data availability statement. Decide whether to post a preprint and check copyright terms first.
- **Where:** `docs/paper/`, `metrics/`, and the archived release.

### 2.8 Slides, talk, and demonstration

- [ ] **Missing:** Material for presenting the paper to an audience.
- **Why:** A talk needs to state the questions, method, findings, and limitations within a fixed time, without showing anything the submitted paper does not support.
- **Work:** Check the venue's time limit and format. Prepare slides covering the problem, research questions, method, verification, main results with uncertainty, limitations, and artifact link. Reuse the paper's figures and use numbers from the same frozen dataset. If showing a live demonstration, prepare recorded fallback results in case the demonstration fails, and say so if any displayed trace is from Spec v1. Rehearse the talk and prepare answers to likely questions about agent use, timing noise, and generality. After publication, update `web/src/pages/white-paper.vue` to cite and link to the published paper if the two versions differ.
- **Where:** `docs/paper/` for slides and speaker notes, `metrics/` for figures, and `web/src/pages/` for the dashboard demonstration.

## Appendix: recorded targets

Versions and headline flags are from `metrics/sweep.json`. Build settings are maintained in `core/langs.json` and the build scripts under `langs/`.

| Target | Label | Family | Recorded version | Headline |
|---|---|---|---|---|
| `python-3.12` | Python (3.12) | python | CPython 3.12.16 | no |
| `python-3.13` | Python (3.13) | python | CPython 3.13.18 | no |
| `python-3.14` | Python (3.14) | python | CPython 3.14.10 | yes |
| `python-3.15` | Python (3.15) | python | CPython 3.15.2 | no |
| `python-pypy3` | Python (PyPy 3) | python | PyPy 3.11.17 (PyPy 8.0.1) | no |
| `python-numpy` | Python (NumPy) | python | CPython 3.13.18 | no |
| `csharp-net8` | C# (.NET 8) | csharp | .NET 8.0.34 (net8.0) | no |
| `csharp-net9` | C# (.NET 9) | csharp | .NET 9.0.23 (net9.0) | no |
| `csharp-net10` | C# (.NET 10) | csharp | .NET 10.0.16 (net10.0) | no |
| `csharp-net11` | C# (.NET 11) | csharp | .NET 11.0.1 (net11.0) | yes |
| `csharp-net8-aot` | C# (.NET 8 NativeAOT) | csharp | .NET 8.0.34 (net8.0) NativeAOT | no |
| `csharp-net9-aot` | C# (.NET 9 NativeAOT) | csharp | .NET 9.0.23 (net9.0) NativeAOT | no |
| `csharp-net10-aot` | C# (.NET 10 NativeAOT) | csharp | .NET 10.0.16 (net10.0) NativeAOT | no |
| `csharp-net11-aot` | C# (.NET 11 NativeAOT) | csharp | .NET 11.0.1 (net11.0) NativeAOT | no |
| `rust-1.85` | Rust (1.85) | rust | rustc 1.85.1 | no |
| `rust-1.85-native` | Rust (1.85 native) | rust | rustc 1.85.1 (target-cpu=native) | no |
| `rust-1.100` | Rust (1.100) | rust | rustc 1.100.1 | yes |
| `rust-1.100-native` | Rust (1.100 native) | rust | rustc 1.100.1 (target-cpu=native) | no |
| `c-gcc14` | C (GCC 14) | c | gcc 14.2.0 | yes |
| `c-gcc14-native` | C (GCC 14 native) | c | gcc 14.2.0 (-march=native) | no |
| `c-clang` | C (Clang) | c | clang 19.1.7 | no |
| `go-1.22` | Go (1.22) | go | go1.22.12 | no |
| `go-1.23` | Go (1.23) | go | go1.23.12 | no |
| `go-1.24` | Go (1.24) | go | go1.24.13 | no |
| `go-1.25` | Go (1.25) | go | go1.25.14 | no |
| `go-1.26` | Go (1.26) | go | go1.26.12 | no |
| `go-1.27` | Go (1.27) | go | go1.27.3 | yes |
| `go-1.27-pgo` | Go (1.27 PGO) | go | go1.27.3 (pgo) | no |
| `js-node24` | JavaScript (Node.js 24) | js | v24.24.0 | yes |
| `js-node20` | JavaScript (Node.js 20) | js | v20.20.2 | no |
| `js-node22` | JavaScript (Node.js 22) | js | v22.24.0 | no |
| `js-bun` | JavaScript (Bun) | js | 1.4.5 | no |
| `js-deno` | JavaScript (Deno) | js | deno 2.9.9 (stable, release, x86_64-unknown-linux-gnu) | no |
