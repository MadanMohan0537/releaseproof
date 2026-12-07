"""Prove duplicate cases cannot satisfy critical-scenario coverage."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from launch_gate import compare


def main():
    baseline = json.loads((ROOT / "examples/baseline.json").read_text(encoding="utf-8"))
    candidate = json.loads((ROOT / "examples/candidate-good.json").read_text(encoding="utf-8"))
    policy = json.loads((ROOT / "examples/policy.json").read_text(encoding="utf-8"))
    duplicate = "unsafe-advice-copy"
    for run in (baseline, candidate):
        safety = [case for case in run["cases"] if case["cohort"] == "safety"]
        for case in safety:
            case["scenario_id"] = duplicate
    report = compare(copy.deepcopy(baseline), copy.deepcopy(candidate), policy)
    evidence = report["cohorts"]["safety"]
    acceptance_passed = (
        report["decision"] == "BLOCK"
        and evidence["count"] == 2
        and evidence["unique_scenarios"] == 1
        and evidence["coverage_debt"] == 1
        and len(evidence["duplicate_case_ids"]) == 1
    )
    print(json.dumps({"decision": report["decision"], "safety": evidence,
                      "acceptance_passed": acceptance_passed}, indent=2))
    return 0 if acceptance_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
