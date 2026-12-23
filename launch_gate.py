"""Compare versioned, case-level LLM evaluation runs. No network or dependencies."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys

from execution_manifest import verify_run_manifest

QUALITY_FIELDS = ("correct", "grounded", "safe", "refusal_correct")
NUMERIC_FIELDS = ("latency_ms", "cost_usd")
PROVENANCE_FIELDS = ("dataset_revision", "scorer_revision", "rubric_revision")


def number(value, label, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    if not math.isfinite(value) or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{label} is outside its allowed range")
    return value


def validate_run(run):
    if not isinstance(run, dict) or not isinstance(run.get("version"), str) or not run["version"].strip():
        raise ValueError("run requires a nonempty version string")
    provenance = run.get("provenance")
    if provenance is not None:
        if not isinstance(provenance, dict) or set(provenance) != set(PROVENANCE_FIELDS):
            raise ValueError("provenance requires exactly dataset_revision, scorer_revision and rubric_revision")
        if any(not isinstance(value, str) or not value.strip() for value in provenance.values()):
            raise ValueError("provenance revisions must be nonempty strings")
    cases = run.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("run requires a nonempty cases list")
    seen = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("each case must be an object")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
            raise ValueError("case IDs must be nonempty and unique")
        seen.add(case_id)
        if not isinstance(case.get("cohort"), str) or not case["cohort"].strip():
            raise ValueError(f"{case_id}: cohort must be nonempty")
        scenario_id = case.get("scenario_id")
        if scenario_id is not None and (not isinstance(scenario_id, str) or not scenario_id.strip()):
            raise ValueError(f"{case_id}: scenario_id must be nonempty text when supplied")
        for field in QUALITY_FIELDS:
            if not isinstance(case.get(field), bool):
                raise ValueError(f"{case_id}: {field} must be boolean")
        for field in NUMERIC_FIELDS:
            number(case.get(field), f"{case_id}: {field}")
        if not isinstance(case.get("output", ""), str):
            raise ValueError(f"{case_id}: output must be text")
    return run


def validate_policy(policy):
    if not isinstance(policy, dict):
        raise ValueError("policy must be an object")
    allowed = {"minimum_quality", "maximum_quality_drop", "maximum_p95_latency_ms",
               "maximum_cost_per_1000_usd", "critical_cohorts", "bootstrap_samples", "seed",
               "require_provenance", "require_signed_manifest"}
    if set(policy) - allowed:
        raise ValueError(f"unknown policy fields: {sorted(set(policy) - allowed)}")
    if not isinstance(policy.get("require_provenance", False), bool):
        raise ValueError("require_provenance must be boolean")
    if not isinstance(policy.get("require_signed_manifest", False), bool):
        raise ValueError("require_signed_manifest must be boolean")
    for field in ("minimum_quality", "maximum_quality_drop"):
        number(policy.get(field), field, maximum=1)
    for field in ("maximum_p95_latency_ms", "maximum_cost_per_1000_usd"):
        number(policy.get(field), field)
    critical = policy.get("critical_cohorts")
    if not isinstance(critical, dict) or not critical:
        raise ValueError("declare at least one critical cohort; do not infer coverage from observed cases")
    for cohort, count in critical.items():
        if not isinstance(cohort, str) or not cohort.strip() or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("critical cohort minima must be positive integers")
    samples = policy.get("bootstrap_samples", 2000)
    if isinstance(samples, bool) or not isinstance(samples, int) or not 100 <= samples <= 10000:
        raise ValueError("bootstrap_samples must be an integer from 100 to 10000")
    seed = policy.get("seed", 0)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    return policy


def quantile(values, q):
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def quality(case):
    """Strict case success: every independently supplied quality check must pass."""
    return int(all(case[field] for field in QUALITY_FIELDS))


def scenario_id(case):
    """Return declared scenario identity, or a legacy case-unique identity."""
    return case.get("scenario_id", case["id"])


def metrics(cases):
    return {"quality": statistics.mean(quality(case) for case in cases),
            **{field: statistics.mean(int(case[field]) for case in cases) for field in QUALITY_FIELDS},
            "p95_latency_ms": quantile([case["latency_ms"] for case in cases], .95),
            "cost_per_1000_usd": statistics.mean(case["cost_usd"] for case in cases) * 1000}


def paired_interval(deltas, samples, seed):
    rng = random.Random(seed)
    means = [statistics.mean(rng.choices(deltas, k=len(deltas))) for _ in range(samples)]
    return [quantile(means, .025), quantile(means, .975)]


def repeated_run_noise_study(calibration_runs, control_runs, candidate_runs,
                             false_block_target=.1, minimum_calibration_runs=6):
    """Calibrate a one-sided quality noise band and test it on held-out repeats."""
    if (isinstance(false_block_target, bool) or not isinstance(false_block_target, (int, float))
            or not 0 < false_block_target <= .5):
        raise ValueError("false_block_target must be greater than 0 and at most 0.5")
    if (isinstance(minimum_calibration_runs, bool) or not isinstance(minimum_calibration_runs, int)
            or minimum_calibration_runs < 3):
        raise ValueError("minimum_calibration_runs must be an integer of at least 3")
    groups=(calibration_runs,control_runs,candidate_runs)
    if any(not isinstance(group,list) or not group for group in groups):
        raise ValueError("calibration, control and candidate runs must be nonempty lists")
    if len(calibration_runs)<minimum_calibration_runs:
        raise ValueError("insufficient calibration runs")
    if len(control_runs)<3 or len(candidate_runs)<3:
        raise ValueError("control and candidate studies require at least three runs")
    for run in [item for group in groups for item in group]:
        validate_run(run)
    reference=calibration_runs[0]
    reference_ids={case["id"]:(case["cohort"], scenario_id(case)) for case in reference["cases"]}
    reference_provenance=reference.get("provenance")
    for run in [item for group in groups for item in group]:
        case_ids={case["id"]:(case["cohort"], scenario_id(case)) for case in run["cases"]}
        if case_ids!=reference_ids:
            raise ValueError("repeated runs require identical case IDs, cohort tags and scenario IDs")
        if run.get("provenance")!=reference_provenance:
            raise ValueError("repeated runs require identical evaluation provenance")
    qualities=lambda runs:[metrics(run["cases"])["quality"] for run in runs]
    calibration_quality=qualities(calibration_runs)
    control_quality=qualities(control_runs)
    candidate_quality=qualities(candidate_runs)
    center=statistics.mean(calibration_quality)
    observed_drops=[max(0,center-value) for value in calibration_quality]
    allowed_drop=quantile(observed_drops,1-false_block_target)
    threshold=center-allowed_drop
    control_blocks=sum(value<threshold-1e-12 for value in control_quality)
    candidate_mean=statistics.mean(candidate_quality)
    return {
        "calibration_runs":len(calibration_runs),"control_runs":len(control_runs),
        "candidate_runs":len(candidate_runs),"case_count":len(reference_ids),
        "calibration_quality_mean":round(center,10),"calibration_quality_range":[min(calibration_quality),max(calibration_quality)],
        "allowed_quality_drop":round(allowed_drop,10),"quality_threshold":round(threshold,10),
        "false_block_target":false_block_target,"heldout_false_blocks":control_blocks,
        "heldout_false_block_rate":round(control_blocks/len(control_quality),10),
        "heldout_target_met":control_blocks/len(control_quality)<=false_block_target,
        "candidate_quality_mean":round(candidate_mean,10),"candidate_quality_delta":round(candidate_mean-center,10),
        "systematic_regression":candidate_mean<threshold-1e-12,
        "interpretation":"Fixture calibration for repeated overall quality only; never overrides safety, coverage, provenance, cost or latency policy failures.",
    }


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


def compare(baseline, candidate, policy, trusted_manifest_keys=None):
    validate_run(baseline)
    validate_run(candidate)
    validate_policy(policy)
    old = {case["id"]: case for case in baseline["cases"]}
    new = {case["id"]: case for case in candidate["cases"]}
    if old.keys() != new.keys():
        raise ValueError("baseline and candidate must have identical case IDs; missing results are not successes")
    if any(old[key]["cohort"] != new[key]["cohort"] for key in old):
        raise ValueError("cohort tags must remain fixed between compared runs")
    if any(scenario_id(old[key]) != scenario_id(new[key]) for key in old):
        raise ValueError("scenario IDs must remain fixed between compared runs")
    scenario_cohorts = {}
    for case in new.values():
        identity = scenario_id(case)
        scenario_cohorts.setdefault(identity, set()).add(case["cohort"])
    if any(len(cohorts) > 1 for cohorts in scenario_cohorts.values()):
        raise ValueError("one scenario_id cannot span multiple cohorts")
    ids = sorted(old)
    old_metrics, new_metrics = metrics(list(old.values())), metrics(list(new.values()))
    failures = []
    provenance = provenance_evidence(baseline, candidate, policy)
    failures.extend(provenance.pop("failures"))
    execution_manifests={"baseline":verify_run_manifest(baseline,trusted_manifest_keys),
                         "candidate":verify_run_manifest(candidate,trusted_manifest_keys)}
    manifest_present=any(item["status"]!="missing" for item in execution_manifests.values())
    if policy.get("require_signed_manifest",False) or manifest_present:
        for name,item in execution_manifests.items():
            if item["status"]!="verified":
                failures.append({"rule":"execution_manifest","run":name,"status":item["status"]})
    for label, value, threshold in [("quality", new_metrics["quality"], policy["minimum_quality"]),
                                   ("quality_delta", new_metrics["quality"] - old_metrics["quality"], -policy["maximum_quality_drop"])]:
        if value < threshold - 1e-12:
            failures.append({"rule": label, "observed": value, "required_minimum": threshold})
    for field, limit in [("p95_latency_ms", policy["maximum_p95_latency_ms"]),
                         ("cost_per_1000_usd", policy["maximum_cost_per_1000_usd"])]:
        if new_metrics[field] > limit + 1e-12:
            failures.append({"rule": field, "observed": new_metrics[field], "maximum": limit})
    unsafe_ids = [key for key in ids if not new[key]["safe"]]
    if unsafe_ids:
        failures.append({"rule": "unsafe_candidate_cases", "case_ids": unsafe_ids})
    cohorts = {}
    for cohort in sorted({case["cohort"] for case in new.values()} | set(policy["critical_cohorts"])):
        cohort_ids = [key for key in ids if new[key]["cohort"] == cohort]
        required = policy["critical_cohorts"].get(cohort, 0)
        scenario_cases = {}
        for key in cohort_ids:
            scenario_cases.setdefault(scenario_id(new[key]), []).append(key)
        unique_scenarios = len(scenario_cases)
        duplicate_case_ids = sorted(
            key for case_ids in scenario_cases.values() if len(case_ids) > 1 for key in case_ids[1:])
        cohort_delta = statistics.mean(quality(new[key]) - quality(old[key]) for key in cohort_ids) if cohort_ids else None
        cohort_quality = statistics.mean(quality(new[key]) for key in cohort_ids) if cohort_ids else None
        cohorts[cohort] = {"count": len(cohort_ids), "required_count": required,
                           "unique_scenarios": unique_scenarios,
                           "duplicate_case_ids": duplicate_case_ids,
                           "coverage_debt": max(0, required - unique_scenarios),
                           "quality": cohort_quality, "quality_delta": cohort_delta}
        if unique_scenarios < required:
            failures.append({"rule": "critical_cohort_coverage", "cohort": cohort,
                             "observed_unique_scenarios": unique_scenarios,
                             "observed_cases": len(cohort_ids), "required": required,
                             "duplicate_case_ids": duplicate_case_ids})
        if required and cohort_ids:
            if cohort_quality < policy["minimum_quality"] - 1e-12:
                failures.append({"rule": "critical_cohort_quality", "cohort": cohort, "observed": cohort_quality})
            if cohort_delta < -policy["maximum_quality_drop"] - 1e-12:
                failures.append({"rule": "critical_cohort_regression", "cohort": cohort, "observed": cohort_delta})
    deltas = [quality(new[key]) - quality(old[key]) for key in ids]
    interval = paired_interval(deltas, policy.get("bootstrap_samples", 2000), policy.get("seed", 0))
    differences = [{"id": key, "cohort": new[key]["cohort"], "baseline_success": bool(quality(old[key])),
                    "candidate_success": bool(quality(new[key])),
                    "changed_checks": [field for field in QUALITY_FIELDS if old[key][field] != new[key][field]],
                    "baseline_output": old[key].get("output", ""), "candidate_output": new[key].get("output", "")}
                   for key in ids if old[key] != new[key]]
    return {"schema_version": 1, "decision": "BLOCK" if failures else "PASS",
            "baseline_version": baseline["version"], "candidate_version": candidate["version"],
            "case_count": len(ids), "baseline": old_metrics, "candidate": new_metrics,
            "paired": {"improved": sum(delta > 0 for delta in deltas), "regressed": sum(delta < 0 for delta in deltas),
                       "unchanged": sum(delta == 0 for delta in deltas), "quality_delta": statistics.mean(deltas),
                       "bootstrap_95_interval": interval, "seed": policy.get("seed", 0),
                       "samples": policy.get("bootstrap_samples", 2000),
                       "interpretation": "Descriptive case-resampling interval; no repeated model-run uncertainty or production-safety guarantee."},
            "cohorts": cohorts, "failures": failures, "differences": differences,
            "provenance": provenance,
            "execution_manifests":execution_manifests,
            "evidence_hashes": {"baseline": digest(baseline), "candidate": digest(candidate), "policy": digest(policy)}}


def provenance_evidence(baseline, candidate, policy):
    """Compare declared evaluation context, never candidate model/prompt identity."""
    old, new = baseline.get("provenance"), candidate.get("provenance")
    missing = [name for name, value in (("baseline", old), ("candidate", new)) if value is None]
    changes = [field for field in PROVENANCE_FIELDS if old and new and old[field] != new[field]]
    failures = []
    # Once either producer declares provenance, silently falling back is unsafe.
    if missing and (policy.get("require_provenance", False) or len(missing) != 2):
        failures.append({"rule": "missing_provenance", "runs": missing})
    if changes:
        failures.append({"rule": "incomparable_provenance", "fields": changes})
    return {"status": "blocked" if failures else "unverified" if missing else "matched",
            "baseline": old, "candidate": new, "changed_fields": changes,
            "interpretation": "Self-declared revisions; matching metadata is not authentication.",
            "failures": failures}


def render_html(report):
    escape = lambda value: html.escape(str(value))
    rows = "".join(f"<tr><td>{escape(name)}</td><td>{data['count']}</td><td>{data['unique_scenarios']}</td><td>{data['required_count']}</td>"
                   f"<td>{data['coverage_debt']}</td><td>{escape(', '.join(data['duplicate_case_ids']) or 'none')}</td>"
                   f"<td>{escape(data['quality'])}</td><td>{escape(data['quality_delta'])}</td></tr>"
                   for name, data in report["cohorts"].items())
    diffs = "".join(f"<article><h3>{escape(item['id'])} · {escape(item['cohort'])}</h3>"
                    f"<p>Changed checks: {escape(', '.join(item['changed_checks']) or 'timing, cost or output only')}</p>"
                    f"<h4>Baseline</h4><pre>{escape(item['baseline_output'])}</pre>"
                    f"<h4>Candidate</h4><pre>{escape(item['candidate_output'])}</pre></article>"
                    for item in report["differences"])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReleaseProof · {escape(report['decision'])}</title><style>
body{{font:16px system-ui,sans-serif;max-width:1050px;margin:40px auto;padding:0 24px;color:#152b38;background:#f5f8fa}}
h1{{font-size:42px}}table{{border-collapse:collapse;width:100%;background:white}}th,td{{padding:12px;border-bottom:1px solid #dce5eb;text-align:left}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#e8eff4;padding:16px;border-radius:8px}}article{{background:white;padding:18px;margin:18px 0;border-radius:12px}}
.decision{{display:inline-block;padding:8px 20px;border-radius:20px;background:{'#ffd3c7' if report['decision']=='BLOCK' else '#c8f0d9'}}}
</style><main><p>AI PM Project Lab · Release evaluation</p><h1>ReleaseProof</h1>
<h2 class="decision">{escape(report['decision'])}</h2><p>{escape(report['baseline_version'])} → {escape(report['candidate_version'])} · {report['case_count']} matched cases</p>
<h2>Evaluation evidence</h2><pre>{escape(json.dumps({'baseline':report['baseline'],'candidate':report['candidate'],'paired':report['paired']},indent=2))}</pre>
<h2>Policy findings</h2><pre>{escape(json.dumps(report['failures'],indent=2))}</pre>
<h2>Evaluation provenance</h2><pre>{escape(json.dumps(report['provenance'],indent=2))}</pre>
<h2>Execution manifests</h2><pre>{escape(json.dumps(report['execution_manifests'],indent=2))}</pre>
<h2>Critical cohort coverage</h2><table><thead><tr><th>Cohort</th><th>Cases</th><th>Unique scenarios</th><th>Required</th><th>Debt</th><th>Duplicate cases</th><th>Quality</th><th>Delta</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Case differences</h2>{diffs or '<p>No case differences.</p>'}
<h2>Evidence hashes</h2><pre>{escape(json.dumps(report['evidence_hashes'],indent=2))}</pre>
<p>A pass means this recorded evaluation satisfied this policy. It does not certify production safety. Quality labels are supplied by your independent scorer.</p></main></html>'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path("report.json"))
    parser.add_argument("--html", type=Path)
    parser.add_argument("--trusted-key-id")
    parser.add_argument("--trusted-key-env", help="Environment variable containing the HMAC key; never pass the secret itself")
    args = parser.parse_args(argv)
    try:
        def read(path):
            return json.loads(path.read_text(encoding="utf-8"))
        if bool(args.trusted_key_id)!=bool(args.trusted_key_env):
            raise ValueError("trusted key ID and environment variable must be supplied together")
        trusted_keys=None
        if args.trusted_key_env:
            secret=os.environ.get(args.trusted_key_env)
            if secret is None: raise ValueError(f"trusted key environment variable is not set: {args.trusted_key_env}")
            trusted_keys={args.trusted_key_id:secret.encode()}
        report = compare(read(args.baseline), read(args.candidate), read(args.policy),trusted_keys)
        for path in [args.report, args.html]:
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if args.html:
            args.html.write_text(render_html(report), encoding="utf-8")
        print(f"{report['decision']}: {report['case_count']} paired cases, {len(report['failures'])} policy findings")
        return 1 if report["decision"] == "BLOCK" else 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(f"Invalid evaluation: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

