"""Reproducible proof that authenticated run evidence detects tampering."""
import copy,hashlib,json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from execution_manifest import sign_run_manifest
from launch_gate import compare

ROOT=Path(__file__).resolve().parents[1]
DEMO_KEY=hashlib.sha256(b"public-releaseproof-demo-key-not-a-secret").digest()


def main():
    baseline=json.loads((ROOT/"examples/baseline.json").read_text())
    candidate=copy.deepcopy(baseline)
    provenance={"dataset_revision":"fixture-v1","scorer_revision":"checks-v1","rubric_revision":"rubric-v1"}
    baseline["provenance"]=dict(provenance); candidate["provenance"]=dict(provenance)
    baseline["execution_manifest"]=sign_run_manifest(baseline,"demo",DEMO_KEY)
    candidate["execution_manifest"]=sign_run_manifest(candidate,"demo",DEMO_KEY)
    policy=json.loads((ROOT/"examples/policy.json").read_text()); policy["require_signed_manifest"]=True
    clean=compare(baseline,candidate,policy,{"demo":DEMO_KEY})
    tampered=copy.deepcopy(candidate); tampered["cases"][0]["output"]="changed after signing"
    rejected=compare(baseline,tampered,policy,{"demo":DEMO_KEY})
    evidence={"clean_decision":clean["decision"],"clean_status":clean["execution_manifests"]["candidate"]["status"],
      "tampered_decision":rejected["decision"],"tampered_status":rejected["execution_manifests"]["candidate"]["status"],
      "acceptance_passed":clean["decision"]=="PASS" and rejected["decision"]=="BLOCK" and rejected["execution_manifests"]["candidate"]["status"]=="artifact_mismatch"}
    print(json.dumps(evidence,indent=2)); return 0 if evidence["acceptance_passed"] else 1


if __name__=="__main__": raise SystemExit(main())
