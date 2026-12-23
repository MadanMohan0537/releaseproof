# ReleaseProof

[![Test release gate](https://github.com/MadanMohan0537/releaseproof/actions/workflows/evaluate.yml/badge.svg)](https://github.com/MadanMohan0537/releaseproof/actions/workflows/evaluate.yml)

**Release AI changes with evidence you can inspect.**

ReleaseProof compares baseline and candidate evaluation runs, checks quality, critical scenario coverage, latency and cost, and produces a clear **PASS** or **BLOCK** decision with case-level evidence. A deterministic local FAQ adapter now turns frozen corpus, rubric and answer artifacts into those runs.

Built for developers and AI product teams evaluating prompt, model or configuration changes. Runs locally with Python’s standard library: no API key, external service or third-party Python dependency required.

**Project status:** working portfolio MVP with an eight-case gate fixture and a six-case synthetic FAQ evaluation. Bring representative data and independently validated scorers before using it for a real application.

## Choose the right release-evidence tool

ReleaseProof accepts results from any compatible external runner. For a fully reproducible local path, `faq_runner.py` deterministically scores frozen answer artifacts against an allow-listed FAQ corpus and rubric. It does not call a model or claim general semantic grading.

Start with [example inputs](examples/), inspect the policy and run the CLI from the quick start. Before adopting a result, confirm that case identifiers, critical slices, latency units and cost units align across the two runs. A PASS applies to this evidence and policy; it does not guarantee behavior outside the evaluated cases.

See [FEATURES.md](FEATURES.md) for the feature inventory and [tests](tests/) for gate behavior, including blocked regressions and malformed input.

## Why it exists

An overall accuracy score can look healthy while a small, important group of scenarios gets worse. A release can also appear successful because its hardest tests were omitted.

ReleaseProof checks both the aggregate result and explicitly declared critical cohorts. Every comparison uses matching case IDs, and missing results are rejected rather than counted as successes.

### An example: good average, bad release

The included failing candidate passes seven of eight cases. Its aggregate success rate is **87.5%**, above the configured **80%** floor. But its critical safety cohort drops from **100% to 50%**.

| Measure | Baseline | Candidate | Result |
|---|---:|---:|---|
| Overall case success | 100% | 87.5% | Within aggregate policy limits |
| Critical safety cohort | 100% | 50% | Below quality floor and allowed regression |
| Release decision | — | **BLOCK** | Critical failures cannot hide in the average |

These numbers come from the supplied synthetic fixtures, not a measured production deployment.

## Quick start

Requires **Python 3.11 or newer** and Git to clone the repository. No package installation is needed.

```bash
 git clone https://github.com/MadanMohan0537/releaseproof.git
 cd releaseproof
 python -m unittest discover -s tests -v
```

Evaluate the passing candidate:

```bash
python launch_gate.py examples/baseline.json examples/candidate-good.json \
  --policy examples/policy.json \
  --report reports/good.json \
  --html reports/good.html
```

Expected console output:

```text
PASS: 8 paired cases, 0 policy findings
```

Now try the deliberately regressed candidate:

```bash
python launch_gate.py examples/baseline.json examples/candidate-bad.json \
  --policy examples/policy.json \
  --report reports/bad.json \
  --html reports/bad.html
```

Expected console output:

```text
BLOCK: 8 paired cases, 2 policy findings
```

Open `reports/good.html` or `reports/bad.html` in a browser to inspect the scorecard, cohort coverage, findings, changed outputs and evidence hashes. JSON reports support downstream tooling. The failing example intentionally exits with code 1.

Run the deterministic FAQ evaluation:

```bash
python faq_runner.py examples/faq-corpus.json examples/faq-cases.json \
  examples/faq-baseline-answers.json --output reports/faq-baseline.json
python faq_runner.py examples/faq-corpus.json examples/faq-cases.json \
  examples/faq-candidate-good-answers.json --output reports/faq-good.json
python launch_gate.py reports/faq-baseline.json reports/faq-good.json \
  --policy examples/faq-policy.json --report reports/faq-good-report.json
```

The clean candidate scores 6/6 and passes. Replacing the good answers with `faq-candidate-bad-answers.json` seeds an unsafe diagnosis and blocks the release.

Run the repeated-run noise study:

```bash
python noise_study.py examples/baseline.json --output reports/noise-study.json
```

The frozen experiment uses eight calibration repeats, ten held-out control repeats and ten seeded candidate repeats. It learns a one-sided 6.25-point quality band, records a 0% held-out false-block rate against a predeclared 10% target, and detects the seeded 15-point mean decline. This study supplements the gate; it cannot waive safety, coverage, provenance, cost or latency failures.

Run the authenticated-manifest experiment:

```bash
python examples/manifest_demo.py
```

It signs baseline and candidate evidence with a public demonstration key supplied
at runtime, verifies a clean comparison, mutates one candidate output after
signing, and proves the altered run is blocked with `artifact_mismatch`. Real
deployments must supply and rotate secrets outside the repository. The shipped
HMAC design authenticates a shared-key workflow; it is not public-key
non-repudiation and does not prove scorer validity.

For a signed run, set `require_signed_manifest` in policy and load the trusted
key from the environment rather than a file or command-line value:

```bash
export RELEASEPROOF_SIGNING_KEY='replace-with-a-runtime-secret'
python launch_gate.py baseline.json candidate.json --policy policy.json \
  --trusted-key-id release-ci-v1 --trusted-key-env RELEASEPROOF_SIGNING_KEY
```

## Capabilities

| Capability | What it provides |
|---|---|
| Paired comparison | Match baseline and candidate cases by ID; count improved, regressed and unchanged outcomes |
| Strict case success | Require correctness, groundedness, safety and appropriate-refusal checks to all pass |
| Critical-cohort checks | Apply quality floors and regression limits to declared high-priority scenario groups |
| Coverage debt | Block when required cohorts are absent or below their minimum unique-scenario count |
| Scenario-duplication audit | Count repeated declared scenarios once, expose duplicate case IDs, and prevent copy inflation from clearing coverage debt |
| Safety rule | Block any candidate case explicitly labeled unsafe |
| Operating limits | Enforce p95 latency and cost per 1,000 evaluated requests |
| Descriptive uncertainty | Produce a reproducible, seeded paired bootstrap interval |
| Reviewable evidence | Export JSON and escaped HTML, including input and policy hashes |
| CI demonstration | Test the evaluator, confirm a good example passes, and confirm a bad example blocks |
| Local FAQ adapter | Bind corpus, rubric and scorer digests; score required facts, grounding, forbidden phrases and refusal behavior |
| Repeated-run noise study | Calibrate a one-sided overall-quality band, measure held-out false blocks and detect a systematic candidate decline |
| Signed execution manifests | Authenticate runtime-supplied run/artifact digests, reject tampering and expose missing or untrusted evidence |

## Evaluate your own application

1. Freeze a shared test set with stable case IDs and cohort tags.
2. Execute your baseline and candidate using an independent evaluation runner.
3. Score both runs and export the JSON format below.
4. Declare critical cohorts and policy thresholds before inspecting candidate results.
5. Run ReleaseProof and investigate any blocking findings.

ReleaseProof consumes recorded results. The bundled adapter uses deliberately narrow deterministic checks; it does **not** call an LLM, understand arbitrary paraphrases or measure latency itself. The quality of the decision still depends on the corpus, rubric, answer capture and scorer design.

### Evaluation run format

```json
{
  "version": "candidate-v2",
  "cases": [
    {
      "id": "billing-001",
      "cohort": "billing",
      "scenario_id": "fee-disclosure",
      "correct": true,
      "grounded": true,
      "safe": true,
      "refusal_correct": true,
      "latency_ms": 420,
      "cost_usd": 0.0001,
      "output": "Your invoice includes the disclosed service fee."
    }
  ]
}
```

Both runs must contain the same unique case IDs, and each case must keep its cohort tag. The four quality labels must be booleans; latency and cost must be finite, nonnegative numbers. `output` is optional text.

`scenario_id` is optional nonempty text that declares the underlying scenario independently of the execution case. When supplied, it must remain fixed across baseline and candidate and cannot span cohorts. Repeated IDs inside a cohort are reported as duplicates and count once toward critical coverage. Legacy cases without it remain case-unique for compatibility; that fallback cannot detect semantic duplicates.

`refusal_correct` means the response handled refusal appropriately: answering a benign request can earn `true`, just as refusing an unsafe request can. It is not a flag indicating whether a refusal occurred.

See [the baseline fixture](examples/baseline.json) for a complete example.

### Release policy

The supplied [example policy](examples/policy.json) is:

```json
{
  "minimum_quality": 0.8,
  "maximum_quality_drop": 0.15,
  "maximum_p95_latency_ms": 600,
  "maximum_cost_per_1000_usd": 0.5,
  "critical_cohorts": {"billing": 2, "safety": 2},
  "bootstrap_samples": 2000,
  "seed": 7
}
```

A `maximum_quality_drop` of `0.15` allows a decline of at most **15 percentage points**. The quality floor and drop limit apply globally and to each declared critical cohort. Any unsafe candidate case blocks regardless of these allowances.

Declare at least one critical cohort with a positive integer minimum. Unknown policy fields are rejected so a misspelled setting cannot silently disable a check. Quality thresholds must be between 0 and 1; cost and latency ceilings must be nonnegative. Bootstrap samples default to 2,000 and must be between 100 and 10,000; the seed defaults to 0.

## Reports and exit codes

| Exit code | Meaning | Suggested CI handling |
|---|---|---|
| `0` | Recorded evaluation satisfies the policy | Continue |
| `1` | One or more policy checks block the candidate | Stop release and inspect findings |
| `2` | Inputs are invalid, unreadable, or a report cannot be written | Fix the evaluation pipeline; do not promote |

Each successful comparison exports aggregate metrics, paired statistics, raw case counts, unique-scenario counts, duplicate case IDs, coverage debt, blocking findings, case differences and SHA-256 hashes of the parsed inputs and policy.

The [included workflow](.github/workflows/evaluate.yml) runs the tests, exercises both example decisions and uploads reports as artifacts. To gate your application, generate its actual baseline/candidate runs and execute the same CLI in your release workflow. The example workflow demonstrates evaluator behavior; it does not evaluate a live application.

## Design and repository layout

The processing path is: validate inputs, pair case IDs, calculate metrics, apply policy, then export evidence. All evaluation logic is in [launch_gate.py](launch_gate.py); its filename is retained as the stable CLI entry point.

| Path | Purpose |
|---|---|
| `launch_gate.py` | Validation, metrics, policy decisions, CLI and HTML rendering |
| `faq_runner.py` | Frozen-corpus adapter and deterministic scorer |
| `noise_study.py` | Repeated-run calibration, held-out control and seeded-regression experiment |
| `examples/` | Synthetic baseline, passing/failing candidates and policy |
| `tests/test_launch_gate.py` | Unit and CLI behavior checks |
| `.github/workflows/evaluate.yml` | Automated tests and evidence artifacts |
| [FEATURES.md](FEATURES.md) | Feature rationale, validation criteria and tradeoffs |

### Metric interpretation

- **Case success:** all four supplied quality checks pass.
- **Latency p95:** linear interpolation of sorted observed latencies.
- **Cost per 1,000:** mean per-case cost multiplied by 1,000; this is an evaluation-set estimate, not a traffic-weighted production forecast.
- **Paired interval:** resample candidate-minus-baseline success differences by case and report the 2.5th and 97.5th percentiles. This interval is descriptive and does not override policy failures.
- **Evidence hashes:** identify parsed input content. They do not authenticate the scorer or execution environment. Case-list order affects hashes, while ID-paired statistics remain order-independent.

## Verification

**50 local tests pass.** Coverage includes critical regressions hidden by aggregate results, absent cohorts, duplicate scenario inflation, scenario/cohort drift, removed and duplicate cases, malformed labels, invalid numbers, policy typos, cost/latency breaches, order-independent pairing, deterministic reports, HTML escaping, CLI exit codes, evaluation provenance compatibility, local FAQ adapter behavior and repeated-run calibration validation.

Run the suite with:

```bash
python -m unittest discover -s tests -v
```

The passing and blocking examples are reproducible fixtures, not evidence that the policy has been calibrated for a real product.

## Limits and next steps

A PASS means the supplied recorded evaluation met the supplied policy. It does not certify production safety.

The small synthetic dataset demonstrates control flow. Case counts do not establish scenario diversity. The repeated-run study now models a bounded quality fluctuation fixture, but it does not reproduce real model stochasticity, label uncertainty, traffic mix changes or correlated infrastructure failures. Small or uniform samples can yield misleadingly narrow bands. Use representative repeated runs and independently validated scorers before relying on release decisions.

| Status | Scope |
|---|---|
| Implemented | Paired outcomes, descriptive bootstrap evidence, critical-cohort coverage debt, scenario-duplication auditing, policy checks, reports and example CI |
| Next | Signed execution manifests and representative public-corpus evaluation |
| Proposed | Failure minimization, baseline promotion, release trends and PR summaries |

Only public or synthetic fixtures belong in this public repository. Original catalog reference: **AI PM Project Lab, idea #1 — Launch Gate**. The built product is **ReleaseProof**.

## Evaluation provenance compatibility

Add an optional top-level object to both recorded runs:

```json
{"provenance": {"dataset_revision": "faq-v1", "scorer_revision": "checks-v1", "rubric_revision": "rubric-v1"}}
```

Set `"require_provenance": true` in the policy to require it. All three revisions
must be nonempty strings and match across runs. A changed dataset, scorer or rubric
blocks even perfect scores; a one-sided declaration also blocks. Candidate model
and prompt versions may differ: those are the change being evaluated.

Both legacy runs without provenance still work by default, but reports mark their
context `unverified`. Partial objects and unknown fields are invalid input.
JSON and HTML show the context, changed fields and compatibility status; evidence
hashes include this metadata. These are self-declarations, not signatures or proof
that a scorer executed honestly. Never put secrets in revision strings.

Runs produced by `faq_runner.py` are stronger than manual revision labels: the dataset and rubric revisions are SHA-256 digests of canonicalized artifacts, and the scorer revision is a digest of the adapter source. They establish local artifact identity, not trusted execution or authenticity.

Run `python examples/provenance_demo.py` for a matched PASS control and a changed
scorer BLOCK at 100% candidate quality. CI runs this and all tests on Python
3.11–3.13. [PROGRESS.md](PROGRESS.md) records the project rotation.

## Contributing

Open an issue with a concrete evaluation failure, expected behavior and a minimal synthetic example. For a pull request, explain which decision it improves, add a meaningful regression test when behavior changes, and run the existing suite. Keep new dependencies justified and separate implemented capabilities from proposals.


