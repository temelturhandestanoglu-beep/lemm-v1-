#!/usr/bin/env python3
"""Fail-closed validator for a real Windows WARP late-submission ordering witness."""
import json
import pathlib
import sys

EXPECTED = {
    "fixture": "real_d3d12_warp_late_submission",
    "retirement_fence_reached_before_late_work": True,
    "late_gpu_work_still_pending": True,
    "retirement_fence_alone_is_insufficient": True,
    "independent_queue_b_completed": True,
    "old_resource_retained": True,
    "last_use_fence_reached_after_gate": True,
    "readback_bytes_equal": True,
    "safe_release_only_after_last_use": True,
    "device_healthy": True,
    "actual_early_resource_release": False,
    "neuralhub_used": False,
    "actual_game_submission_order_observed": False,
}

def valid(value):
    return type(value) is dict and value == EXPECTED and all(
        type(value[k]) is type(v) for k, v in EXPECTED.items()
    )

def main():
    if len(sys.argv) != 2:
        print("Usage: verify-native-late-submit.py FILE|--self-test", file=sys.stderr)
        return 2
    if sys.argv[1] == "--self-test":
        assert valid(EXPECTED)
        count = 0
        for k, v in EXPECTED.items():
            wrong = dict(EXPECTED)
            wrong[k] = (not v) if type(v) is bool else v + "_wrong"
            assert not valid(wrong), k
            count += 1
            missing = dict(EXPECTED)
            del missing[k]
            assert not valid(missing), k
            count += 1
        assert not valid({**EXPECTED, "unrecognized": 1})
        count += 1
        print(json.dumps({"self_test": "pass", "mutations_rejected": count}))
        return 0
    try:
        data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as e:
        print("R4_READ_FAIL", str(e), file=sys.stderr)
        return 17
    if not valid(data):
        print("R4_FAIL_CLOSED", file=sys.stderr)
        return 17
    print(json.dumps({"R4_NATIVE": "pass", "scope": "WARP ordering witness only",
                      "actual_game_test": False, "patched_product_test": False}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
