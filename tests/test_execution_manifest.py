import copy,json
from pathlib import Path
import unittest

from execution_manifest import sign_run_manifest,verify_run_manifest
from launch_gate import compare

ROOT=Path(__file__).resolve().parents[1]
TEST_KEY=b"releaseproof-test-key-32-bytes!!"


class ExecutionManifestTests(unittest.TestCase):
    def setUp(self):
        self.baseline=json.loads((ROOT/"examples/baseline.json").read_text())
        self.candidate=copy.deepcopy(self.baseline)
        self.policy=json.loads((ROOT/"examples/policy.json").read_text())
        provenance={"dataset_revision":"fixture-v1","scorer_revision":"checks-v1","rubric_revision":"rubric-v1"}
        self.baseline["provenance"]=dict(provenance); self.candidate["provenance"]=dict(provenance)

    def sign(self,run): run["execution_manifest"]=sign_run_manifest(run,"ci-test",TEST_KEY)

    def test_verified_manifests_allow_release(self):
        self.sign(self.baseline); self.sign(self.candidate); self.policy["require_signed_manifest"]=True
        report=compare(self.baseline,self.candidate,self.policy,{"ci-test":TEST_KEY})
        self.assertEqual("PASS",report["decision"])
        self.assertEqual("verified",report["execution_manifests"]["candidate"]["status"])

    def test_tampered_run_is_blocked(self):
        self.sign(self.baseline); self.sign(self.candidate); self.candidate["cases"][0]["output"]="tampered"
        report=compare(self.baseline,self.candidate,self.policy,{"ci-test":TEST_KEY})
        self.assertEqual("BLOCK",report["decision"])
        self.assertEqual("artifact_mismatch",report["execution_manifests"]["candidate"]["status"])

    def test_tampered_signature_is_blocked(self):
        self.sign(self.baseline); self.sign(self.candidate); self.candidate["execution_manifest"]["signature"]="0"*64
        self.assertEqual("invalid_signature",compare(self.baseline,self.candidate,self.policy,{"ci-test":TEST_KEY})["execution_manifests"]["candidate"]["status"])

        self.candidate["execution_manifest"]["signature"]=7
        self.assertEqual("malformed",compare(self.baseline,self.candidate,self.policy,{"ci-test":TEST_KEY})["execution_manifests"]["candidate"]["status"])

    def test_unknown_key_is_blocked(self):
        self.sign(self.baseline); self.sign(self.candidate)
        self.assertEqual("untrusted_key",compare(self.baseline,self.candidate,self.policy,{})["execution_manifests"]["baseline"]["status"])

    def test_required_missing_manifest_blocks(self):
        self.policy["require_signed_manifest"]=True
        report=compare(self.baseline,self.candidate,self.policy,{"ci-test":TEST_KEY})
        self.assertEqual("BLOCK",report["decision"])
        self.assertTrue(any(item["rule"]=="execution_manifest" for item in report["failures"]))

    def test_legacy_unsigned_run_remains_explicit(self):
        report=compare(self.baseline,self.candidate,self.policy)
        self.assertEqual("PASS",report["decision"]); self.assertEqual("missing",report["execution_manifests"]["candidate"]["status"])

    def test_signer_validates_identity_and_key(self):
        with self.assertRaises(ValueError): sign_run_manifest(self.baseline,"",TEST_KEY)
        with self.assertRaises(ValueError): sign_run_manifest(self.baseline,"ci",b"short")


if __name__=="__main__": unittest.main()
