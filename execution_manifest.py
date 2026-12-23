"""Authenticate ReleaseProof run manifests with runtime-supplied HMAC keys."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json


def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def manifest_artifacts(run):
    """Bind the full run and its declared evaluation revisions."""
    unsigned=copy.deepcopy(run); unsigned.pop("execution_manifest",None)
    artifacts={"evaluation_run":_digest(unsigned)}
    for name,value in sorted((unsigned.get("provenance") or {}).items()):
        artifacts[name]=_digest(value)
    return artifacts


def sign_run_manifest(run,key_id,key):
    if not isinstance(key_id,str) or not key_id.strip(): raise ValueError("key_id is required")
    if not isinstance(key,(bytes,bytearray)) or len(key)<16: raise ValueError("signing key must contain at least 16 bytes")
    payload={"schema_version":1,"algorithm":"hmac-sha256","key_id":key_id,"artifacts":manifest_artifacts(run)}
    return {**payload,"signature":hmac.new(bytes(key),_canonical(payload),hashlib.sha256).hexdigest()}


def verify_run_manifest(run,trusted_keys):
    manifest=run.get("execution_manifest")
    if manifest is None: return {"status":"missing","key_id":None,"artifact_count":0}
    required={"schema_version","algorithm","key_id","artifacts","signature"}
    if not isinstance(manifest,dict) or set(manifest)!=required: return {"status":"malformed","key_id":None,"artifact_count":0}
    key_id=manifest.get("key_id"); artifacts=manifest.get("artifacts")
    if manifest.get("schema_version")!=1 or manifest.get("algorithm")!="hmac-sha256" or not isinstance(key_id,str):
        return {"status":"malformed","key_id":key_id,"artifact_count":0}
    if not isinstance(artifacts,dict) or not artifacts or any(not isinstance(k,str) or not isinstance(v,str) for k,v in artifacts.items()):
        return {"status":"malformed","key_id":key_id,"artifact_count":0}
    if not isinstance(manifest.get("signature"),str):
        return {"status":"malformed","key_id":key_id,"artifact_count":len(artifacts)}
    key=(trusted_keys or {}).get(key_id)
    if key is None: return {"status":"untrusted_key","key_id":key_id,"artifact_count":len(artifacts)}
    if not isinstance(key,(bytes,bytearray)) or len(key)<16:
        return {"status":"invalid_trusted_key","key_id":key_id,"artifact_count":len(artifacts)}
    payload={name:manifest[name] for name in ("schema_version","algorithm","key_id","artifacts")}
    expected=hmac.new(bytes(key),_canonical(payload),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,manifest["signature"]):
        return {"status":"invalid_signature","key_id":key_id,"artifact_count":len(artifacts)}
    actual=manifest_artifacts(run)
    if artifacts!=actual:
        changed=sorted((set(artifacts)|set(actual))-{name for name in artifacts if artifacts.get(name)==actual.get(name)})
        return {"status":"artifact_mismatch","key_id":key_id,"artifact_count":len(artifacts),"changed_artifacts":changed}
    return {"status":"verified","key_id":key_id,"artifact_count":len(artifacts)}
