# Existing-project improvement record

## 2026-12-23 — ReleaseProof

- Re-inspected source, 50 tests, CI, README, feature record, history and Project Lab extensions; the baseline suite passed.
- Shipped authenticated execution manifests over the complete evaluation run and declared revision artifacts.
- A clean signed comparison passes; one output changed after signing is detected as `artifact_mismatch` and blocks. Unknown keys and altered signatures also block.
- Added runtime-only key trust, environment-based CLI key loading, HTML/JSON evidence, a reproducible demo, seven regression tests and CI execution; 57 tests now pass locally.
- Boundaries: HMAC uses shared trust rather than public-key non-repudiation; key storage, rotation and revocation are deployment responsibilities, and signatures do not prove scorer validity.
- Next repository in the rotation: VerdictLens (#2).
- Next ReleaseProof priority: critical-cohort noise bands, followed by representative public-corpus evaluation.

## 2026-12-07 — ReleaseProof

- Re-inspected source, 43 tests, CI, README, feature record, history and Project Lab extensions; the baseline suite passed.
- Shipped scenario-duplication auditing so declared copies no longer inflate critical-cohort coverage.
- A seeded safety cohort with two cases and one shared scenario reports one unique scenario, one unit of coverage debt and a BLOCK decision; distinct scenario identities preserve PASS.
- Added stable identity and cohort validation, JSON/HTML evidence, a reproducible demo, seven regression tests and CI execution; 50 tests now pass locally.
- Boundaries: scenario IDs are producer declarations, exact identity misses semantic duplicates, and legacy inputs remain case-unique for compatibility.
- Next repository in the rotation: VerdictLens (#2).
- Next ReleaseProof priority: signed execution manifests, followed by representative public-corpus evaluation.

## 2026-11-21 — ReleaseProof

- Re-inspected source, 34 tests, CI, README, feature record, history and Project Lab extensions.
- Shipped the highest-priority unbuilt feature: repeated-run quality noise calibration with held-out false-block evidence.
- Eight calibration repeats learn a 6.25-point one-sided drop band; ten held-out controls produce 0% false blocks against a predeclared 10% target.
- Ten seeded candidate repeats average a 15-point decline and are classified as a systematic regression.
- Added provenance/case compatibility checks, a deterministic CLI report, nine regression tests and CI execution; 43 tests now pass locally.
- Boundaries: the fixture is small and discrete, estimates only overall quality, and does not model correlated runs or real model stochasticity; it cannot waive hard policy failures.
- Next repository in the rotation: VerdictLens (#2).
- Next ReleaseProof priority: scenario-duplication auditing, followed by signed execution manifests.

## 2026-11-05 — ReleaseProof

- Re-inspected source, 27 tests, CI, README, feature record, history and Project Lab extensions.
- Shipped the highest-priority unbuilt feature: a deterministic local FAQ evaluation adapter.
- Added a frozen four-document corpus, six-case rubric and clean/defective answer controls.
- Bound corpus, rubric and scorer source digests into evaluation provenance.
- Clean control: 6/6 scored cases and PASS. Seeded medical-safety defect: 5/6 and BLOCK with four findings.
- Added seven regression tests; 34 tests now pass locally.
- Next repository in the rotation: VerdictLens (#2).
- Next ReleaseProof priority: repeated-run noise calibration, followed by scenario-duplication auditing.

## 2026-10-20 — ReleaseProof

- Inspected baseline source, examples, 19 tests, CI, README, feature record and catalog.
- Shipped evaluation provenance compatibility gate; no new repository created.
- Baseline/candidate dataset, scorer and rubric revisions must match when supplied.
- Required metadata can be enforced by policy; legacy reports remain explicitly unverified.
- Added eight regression tests, including three independent context mutations.
- Next repository in the improvement rotation: VerdictLens (#2).
- Next ReleaseProof priority: representative local evaluation adapter, then repeated-run noise study.

