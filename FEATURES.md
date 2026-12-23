# Feature decision record

## Authenticated execution manifests — shipped December 23, 2026

**Problem/trigger:** scenario, scorer, rubric and dataset revision claims can be
changed after an evaluation without detection.

**Behavior:** build a canonical manifest over the complete evaluation run and
declared revision artifacts, authenticate it with HMAC-SHA256 and a runtime key,
and block missing, malformed, untrusted, incorrectly signed or mutated evidence
when signed evidence is present or required. Unsigned legacy comparisons remain
explicitly `missing` unless policy requires authentication.

**Dependencies:** a trusted key ID and secret supplied outside the repository.
Only Python's standard library is used; no credential or service is committed.

**Success test:** a clean signed baseline/candidate comparison passes; changing
one output after signing produces `artifact_mismatch` and BLOCK. Unknown keys and
altered signatures also block. Seven regression tests cover the trust boundary.

**Risks/tradeoffs:** HMAC verifiers share signing authority, so this is not
non-repudiation. Key rotation, secure storage, revocation and artifact acquisition
are deployment responsibilities. A valid signature authenticates bytes, not the
quality or independence of the scorer.

## Local deterministic FAQ adapter — shipped November 5, 2026

**Problem/trigger:** recorded quality labels had no reproducible origin, so a passing gate could not be independently reconstructed.

**Behavior:** validate a frozen corpus, rubric and complete answer set; score required facts, expected-source grounding, forbidden phrases and refusal behavior; emit a ReleaseProof-compatible run. Bind corpus, rubric and scorer source digests into provenance.

**Dependencies:** Python standard library and synthetic JSON fixtures only. No service, credential or paid API.

**Success test:** the clean six-case control scores 6/6 and passes. A seeded diagnosis/dosage answer scores 5/6 and blocks on aggregate regression, unsafe case, safety-cohort quality and safety-cohort regression. Missing answers and duplicate document IDs fail closed.

**Risks/tradeoffs:** substring scoring is inspectable but rejects some valid paraphrases and can accept carefully worded nonsense. Frozen synthetic cases demonstrate reproducibility, not production representativeness or scorer validity.

## Evaluation provenance compatibility — shipped October 20, 2026

**Problem/trigger:** identical case IDs can hide a changed scorer, rubric or dataset.
Comparing those scores as a model regression is misleading.

**Behavior:** compare three declared revisions and block mismatches or one-sided
metadata. Policy can require declarations. Legacy absent metadata is unverified.
JSON/HTML and content hashes expose the comparison context.

**Dependencies:** immutable revision naming by evaluation producers. No service or
credential dependency. Small deterministic extension.

**Success test:** matched context passes; each of three independent revision
mutations blocks perfect candidate scores; required missing context blocks.
The reproducible demo pairs one matched control with one changed-scorer treatment.

**Risks/tradeoffs:** self-declared revisions can be inaccurate; immutable artifacts
and signatures are deferred. Strict equality forces rescoring both runs after a
rubric change, increasing evaluation cost. Optional legacy support avoids breaking
existing consumers but cannot establish their comparability.

## Repeated-run noise calibration — shipped November 21, 2026

**Problem/trigger:** one candidate run near a threshold can be blocked by ordinary run-to-run fluctuation rather than a systematic decline.

**Behavior:** validate compatible repeated runs, learn a one-sided quality-drop band from a calibration split, measure false blocks on separate held-out controls and compare the candidate mean with the calibrated threshold. Case IDs, cohort tags and evaluation provenance must match across every repeat.

**Dependencies:** repeated recorded runs with identical evaluation context. The shipped fixture is deterministic and uses only the standard library.

**Success test:** eight calibration repeats establish a 6.25-point allowed drop; ten held-out controls produce zero false blocks against a predeclared 10% target; ten candidate repeats with a seeded 15-point mean decline are detected. The report exposes all denominators.

**Risks/tradeoffs:** this tiny discrete fixture is a method demonstration, not an empirical model-noise estimate. A single overall-quality band can hide cohort-specific variance, runs may be correlated, and threshold calibration can be gamed. Noise evidence never overrides safety, coverage, provenance, cost or latency failures.

## Further additions — prioritized, not implemented

| Priority | Problem and behavior | Dependencies | Success test | Risks/tradeoffs |
|---|---|---|---|---|
| P2 | Reviewers cannot track release trends; export comparable historical reports. | Provenance-compatible report store | Mixed-scorer histories are separated, never silently pooled. | Selective history can mislead. |
| P2 | Exact facts penalize valid paraphrases; add a reviewed equivalence-set scorer and disagreement queue. | Human-reviewed aliases | Held-out valid paraphrases pass without increasing seeded false accepts. | Alias lists can overfit and need governance. |
| P3 | Synthetic FAQs may not represent real traffic; evaluate a versioned public FAQ corpus by cohort. | Public corpus, usage-informed taxonomy | Holdout accuracy and critical-cohort coverage meet predeclared floors. | Public questions differ from production traffic. |

## Newly evaluated extensions

| Priority | Problem and behavior | Dependencies | Success test | Risks/tradeoffs |
|---|---|---|---|---|
| P1 | Overall noise bands hide volatile critical cohorts; calibrate and report bands per declared critical cohort without relaxing hard safety rules. | More repeated cases per cohort | Seeded safety-cohort variance is wider than billing and remains visible with exact run/case denominators. | Small cohorts make estimates unstable and encourage overfitting. |
| P2 | Sequential retesting invites threshold shopping; freeze a study plan and report every attempted candidate batch. | Immutable study manifest, attempt ledger | A seeded second-look pass cannot erase the first failed attempt. | Strict controls slow iteration and require experiment identity. |
| P2 | Infrastructure incidents contaminate noise estimates; attach run-health evidence and separate invalid runs before calibration. | Execution telemetry, failure taxonomy | Seeded timeout run is excluded with a reason and never counted as a quality pass. | Exclusion rules can be abused to discard inconvenient results. |

## Scenario-duplication coverage audit — shipped December 7, 2026

**Problem/trigger:** minimum cohort counts can be satisfied by repeated executions or copied cases representing the same underlying scenario.

**Behavior:** accept an optional stable `scenario_id`, require it to match across baseline and candidate, reject identities spanning cohorts, expose duplicate case IDs, and calculate critical coverage from unique scenarios rather than raw cases. Legacy inputs remain compatible by treating each case ID as unique.

**Dependencies:** reviewed scenario identity metadata from the evaluation producer. No external service or credential.

**Success test:** a frozen safety cohort with two cases but one shared scenario ID reports two raw cases, one unique scenario, one unit of debt and a BLOCK decision. Two distinct identities pass. Seven regression tests cover compatibility, comparison/repeated-run drift and invalid metadata.

**Risks/tradeoffs:** producer-declared IDs can lie, and exact identity does not detect paraphrased or semantically overlapping cases. Counting executions once is conservative for coverage but does not change how each execution contributes to quality. Human diversity review remains necessary.

Next internal slice: critical-cohort noise bands, because the shipped overall calibration can hide materially different variance in safety and other critical slices. The fair repository rotation advances to VerdictLens.

## Paired regression evidence

**User/trigger:** a release owner receives a candidate score close to baseline and needs to know which cases changed.

**MVP behavior:** pair by case ID; reject incomplete comparisons; report improved, regressed and unchanged outcomes plus a seeded descriptive bootstrap interval. Implemented in `compare` and `paired_interval`.

**Dependencies:** fixed case IDs, frozen cohort tags, trustworthy independent quality labels. Relative effort: medium beyond a metric-only baseline.

**Validation:** seeded critical-cohort regressions must block even when aggregate quality remains above its floor; reordered case lists must have identical paired statistics; repeated calls must produce identical reports. These are correctness checks, not measured reductions in human diagnosis time.

**Tradeoff:** reproducible resampling is easy to inspect, but it omits repeated model-run variability. Reject statistical-safety claims until a repeated-run study and independent scoring are available. A bootstrap interval never overrides a safety failure.

## Critical-cohort coverage debt

**User/trigger:** an evaluation owner sees a passing run after critical tests were omitted.

**MVP behavior:** policy declares critical cohort names and minima independent of the observed data. Missing cohorts have explicit debt and block the release. Implemented in `compare`.

**Dependencies:** reviewed cohort taxonomy and coverage policy. Relative effort: small beyond an aggregate baseline.

**Validation:** adding a completely absent required cohort must block perfect recorded runs. Dropping a case from only one run is invalid input; dropping it from both can still breach a declared minimum.

**Tradeoff:** counts are transparent but can be gamed with duplicate scenarios. Defer claims of broad coverage until scenario diversity is audited.

## Why these first

They address two concrete ways a release can look safe: aggregate scores conceal critical regressions, and absent cases never contribute errors. Both have falsifiable synthetic tests and integrate with the baseline release decision. A dashboard alone would not change that decision. Live execution, better scorer provenance and real representative datasets should precede further UI investment.


