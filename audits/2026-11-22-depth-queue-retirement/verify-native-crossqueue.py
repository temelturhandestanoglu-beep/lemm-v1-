#!/usr/bin/env python3
"""Strict oracle for a *real* Windows WARP two-queue receipt, not game acceptance."""
import json, pathlib, sys

EXPECTED = {
    "fixture": "real_d3d12_warp_crossqueue",
    "b_fence_complete": True,
    "a_blocked_when_b_done": True,
    "unsafe_b_fence_would_retire": True,
    "a_fence_not_ready_before_gate": True,
    "a_completed_after_gate": True,
    "gpu_readback_byte_equal": True,
    "old_resource_retirement_after_a": True,
    "device_healthy": True,
    "actual_early_resource_release": False,
    "neuralhub_used": False,
}

def valid(receipt):
    return type(receipt) is dict and receipt == EXPECTED and all(
        type(receipt[key]) == type(value) for key, value in EXPECTED.items()
    )

def main():
    if len(sys.argv) != 2:
        print("Usage: verify-native-crossqueue.py FILE|--self-test", file=sys.stderr)
        return 2
    if sys.argv[1] == "--self-test":
        assert valid(EXPECTED)
        for key, value in EXPECTED.items():
            corrupted = dict(EXPECTED)
            corrupted[key] = (not value) if type(value) is bool else value + "-mutated"
            assert not valid(corrupted), key
        for key in EXPECTED:
            missing = dict(EXPECTED)
            del missing[key]
            assert not valid(missing), key
        assert not valid({**EXPECTED, "unrecognized": 1})
        print(json.dumps({"oracle_self_test": True, "negative_mutants_rejected": 2 * len(EXPECTED) + 1}))
        return 0
    try:
        content = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
        receipt = json.loads(content)
    except (OSError, UnicodeError, ValueError) as exc:
        print("RECEIPT_READ_FAIL:", str(exc), file=sys.stderr)
        return 17
    if not valid(receipt):
        print("NATIVE_CROSSQUEUE_ORACLE_FAIL", file=sys.stderr)
        return 17
    print(json.dumps({"native_crossqueue_receipt_verified": True, "fixture": receipt["fixture"],
                      "scope": "Windows WARP D3D12 queue ordering only"}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
