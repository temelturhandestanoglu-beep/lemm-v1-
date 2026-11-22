#!/usr/bin/env python3
"""Offline replay of an archived Windows R5 *test fixture* log, not another GPU run."""
from __future__ import annotations
import hashlib
import json
import pathlib
import re
import sys
import traceback

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
SOURCE = ROOT / "audits/2026-11-22-depth-submit-lease-r5/native-depth-lease-warp.cpp"
ORACLE = ROOT / "audits/2026-11-22-depth-submit-lease-r5/verify-r5.py"
LOG = HERE / "R5-WINDOWS-job.log"
META = HERE / "R5-NATIVE-EVIDENCE.json"

def sha256(x: bytes) -> str:
    return hashlib.sha256(x).hexdigest()

def matches_windows_checkout_bytes(source: bytes, windows_sha256: str) -> bool:
    # Git for Windows may checkout LF Git objects as CRLF. Allow ONLY that exact EOL change.
    if sha256(source) == windows_sha256:
        return True
    if b"\r\n" not in source and b"\n" in source:
        return sha256(source.replace(b"\n", b"\r\n")) == windows_sha256
    return False

def clean(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text)

def extract(log: str, marker: str) -> dict:
    candidates = [line[line.index(marker):].strip()
                  for line in log.splitlines() if marker in line]
    if len(candidates) != 1:
        raise ValueError("expected exactly one recorded " + marker)
    return json.loads(candidates[0])

def verify(raw_log: bytes, evidence: dict, source: bytes, oracle: bytes) -> bool:
    assert evidence["status"] == "completed_success"
    assert evidence["run_id"] == 45018411698
    assert evidence["job_id"] == 137195683873
    assert evidence["workflow_head"] == "3b16f177aca48a1eb171bc6aa03c3dc1e3740f03"
    assert evidence["candidate4_product_source"] == "ed158614d479f67b24c8f9bcde73ad9cef3f46fd"
    assert evidence["log_sha256"] == sha256(raw_log)
    assert evidence["log_utf8_bytes"] == len(raw_log)
    text = clean(raw_log.decode("utf-8"))
    hashes = [s.lower() for s in re.findall(r"Hash\s*:\s*([A-Fa-f0-9]{64})", text)]
    assert len(hashes) == 4
    names = ("native_cpp_sha256", "oracle_py_sha256", "compiled_exe_sha256",
             "receipt_json_sha256")
    assert hashes == [evidence["hashes_from_windows_job"][name] for name in names]
    assert matches_windows_checkout_bytes(source, hashes[0]), "source mismatch (even CRLF-normalized)"
    assert matches_windows_checkout_bytes(oracle, hashes[1]), "oracle mismatch (even CRLF-normalized)"
    receipt = extract(text, '{"fixture":"r5_lease_guarded_late_submit_warp"')
    assert receipt == evidence["native_receipt"]
    expected_true = (
        "recording_lease_blocks_retirement", "new_lease_after_retire_denied",
        "wrong_queue_commit_denied", "duplicate_submission_denied",
        "obsolete_fence_reached_before_late_work", "independent_b_completed",
        "late_work_pending_at_obsolete_fence", "last_use_fence_retains_resource",
        "last_use_fence_completed", "readback_256_bytes_equal",
        "resource_released_after_last_use", "device_healthy",
    )
    assert all(receipt[k] is True for k in expected_true)
    assert receipt["real_game_submissions_instrumented"] is False
    assert receipt["neuralhub_used"] is False
    assert receipt["production_patch_applied"] is False
    oracle_test = extract(text, '{"self_test": "pass"')
    assert oracle_test == evidence["oracle_self_test"]
    assert oracle_test["mutations_rejected"] == 34
    accepted = extract(text, '{"native_r5": "pass"')
    assert accepted == evidence["oracle_acceptance"]
    assert accepted["game_tested"] is False and accepted["product_patched"] is False
    assert 'cl /nologo /std:c++17 /EHsc /W4 /WX' in text
    assert 'native-depth-lease.exe > native-depth-lease-result.json' in text
    return True

def main() -> int:
    try:
        raw_log = LOG.read_bytes()
        evidence = json.loads(META.read_text("utf-8"))
        source, oracle = SOURCE.read_bytes(), ORACLE.read_bytes()
        assert verify(raw_log, evidence, source, oracle)
        rejected = 0
        for name, bad in (
            ("log", lambda: raw_log[:-1]),
            ("log_middle", lambda: raw_log[:200] + b"X" + raw_log[201:]),
            ("source", lambda: source + b"\n// changed"),
            ("oracle", lambda: oracle + b"\n# changed"),
        ):
            try:
                arguments = {"log": raw_log, "source": source, "oracle": oracle}
                key = "log" if name.startswith("log") else name
                arguments[key] = bad()
                verify(arguments["log"], evidence, arguments["source"], arguments["oracle"])
            except (AssertionError, ValueError, UnicodeError):
                rejected += 1
            else:
                raise ValueError("bad " + name + " variant passed")
        for field in ("log_sha256", "workflow_head"):
            bad = json.loads(json.dumps(evidence))
            bad[field] = "0" * len(bad[field])
            try:
                verify(raw_log, bad, source, oracle)
            except (AssertionError, ValueError):
                rejected += 1
            else:
                raise ValueError("bad " + field + " variant passed")
        assert rejected == 6
        print(json.dumps({
            "replay": "pass", "frozen_source_matches_windows_sha256": True,
            "archived_log_sha256": evidence["log_sha256"],
            "native_warp_run_id": evidence["run_id"],
            "negative_variants_rejected": rejected,
            "another_windows_gpu_run": False, "real_game_acceptance": False
        }))
        return 0
    except (OSError, UnicodeError, KeyError, AssertionError, ValueError) as error:
        print("R5_OFFLINE_REPLAY_FAIL:", repr(error), file=sys.stderr)
        traceback.print_exc()
        return 17

if __name__ == "__main__":
    sys.exit(main())
