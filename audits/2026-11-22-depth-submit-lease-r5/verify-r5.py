#!/usr/bin/env python3
"""R5 Windows WARP receipt validator, strict schema and fail-closed mutants."""
import json
import pathlib
import sys

EXPECTED = {
    "fixture": "r5_lease_guarded_late_submit_warp",
    "recording_lease_blocks_retirement": True,
    "new_lease_after_retire_denied": True,
    "wrong_queue_commit_denied": True,
    "duplicate_submission_denied": True,
    "obsolete_fence_reached_before_late_work": True,
    "independent_b_completed": True,
    "late_work_pending_at_obsolete_fence": True,
    "last_use_fence_retains_resource": True,
    "last_use_fence_completed": True,
    "readback_256_bytes_equal": True,
    "resource_released_after_last_use": True,
    "device_healthy": True,
    "real_game_submissions_instrumented": False,
    "neuralhub_used": False,
    "production_patch_applied": False,
}

def valid(obj):
    return type(obj) is dict and obj == EXPECTED and all(type(obj[k]) is type(v)
                                                           for k, v in EXPECTED.items())

def main():
    if len(sys.argv) != 2:
        print("usage: verify-r5.py RECEIPT|--self-test", file=sys.stderr)
        return 2
    if sys.argv[1] == "--self-test":
        assert valid(EXPECTED)
        rejected = 0
        for key, value in EXPECTED.items():
            mutated = dict(EXPECTED)
            mutated[key] = (not value) if type(value) is bool else value + "_wrong"
            assert not valid(mutated), key
            rejected += 1
            missing = dict(EXPECTED)
            del missing[key]
            assert not valid(missing), key
            rejected += 1
        assert not valid({**EXPECTED, "unexpected": 1})
        rejected += 1
        assert not valid({**EXPECTED, "readback_256_bytes_equal": 1})
        rejected += 1
        print(json.dumps({"self_test": "pass", "mutations_rejected": rejected}))
        return 0
    try:
        obj = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as e:
        print("R5_READ_FAIL", e, file=sys.stderr)
        return 17
    if not valid(obj):
        print("R5_FAIL_CLOSED", file=sys.stderr)
        return 17
    print(json.dumps({"native_r5": "pass", "scope": "WARP instrumented resource only",
                      "game_tested": False, "product_patched": False}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
