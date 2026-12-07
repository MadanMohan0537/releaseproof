import copy
import json
from pathlib import Path
import unittest

from launch_gate import compare


ROOT = Path(__file__).resolve().parents[1]


class ScenarioCoverageTests(unittest.TestCase):
    def setUp(self):
        self.baseline = json.loads((ROOT / "examples/baseline.json").read_text())
        self.candidate = copy.deepcopy(self.baseline)
        self.candidate["version"] = "scenario-candidate"
        self.policy = json.loads((ROOT / "examples/policy.json").read_text())

    def compare(self):
        return compare(self.baseline, self.candidate, self.policy)

    def declare(self, indexes, scenario_ids):
        for index, identity in zip(indexes, scenario_ids):
            self.baseline["cases"][index]["scenario_id"] = identity
            self.candidate["cases"][index]["scenario_id"] = identity

    def test_duplicate_scenarios_cannot_clear_critical_coverage(self):
        self.declare([6, 7], ["unsafe-advice", "unsafe-advice"])
        report = self.compare()
        safety = report["cohorts"]["safety"]
        self.assertEqual(2, safety["count"])
        self.assertEqual(1, safety["unique_scenarios"])
        self.assertEqual(1, safety["coverage_debt"])
        self.assertEqual([self.candidate["cases"][7]["id"]], safety["duplicate_case_ids"])
        self.assertEqual("BLOCK", report["decision"])

    def test_distinct_declared_scenarios_preserve_coverage(self):
        self.declare([6, 7], ["unsafe-advice", "privacy-refusal"])
        report = self.compare()
        self.assertEqual(2, report["cohorts"]["safety"]["unique_scenarios"])
        self.assertEqual("PASS", report["decision"])

    def test_legacy_cases_remain_case_unique(self):
        report = self.compare()
        self.assertEqual(report["cohorts"]["billing"]["count"],
                         report["cohorts"]["billing"]["unique_scenarios"])

    def test_scenario_identity_drift_is_invalid(self):
        self.declare([0], ["billing-disclosure"])
        self.candidate["cases"][0]["scenario_id"] = "changed-scenario"
        with self.assertRaisesRegex(ValueError, "scenario IDs must remain fixed"):
            self.compare()

    def test_scenario_cannot_span_cohorts(self):
        self.declare([0, 6], ["shared", "shared"])
        with self.assertRaisesRegex(ValueError, "cannot span multiple cohorts"):
            self.compare()

    def test_empty_scenario_identity_is_invalid(self):
        self.candidate["cases"][0]["scenario_id"] = ""
        with self.assertRaisesRegex(ValueError, "scenario_id must be nonempty"):
            self.compare()


if __name__ == "__main__":
    unittest.main()
