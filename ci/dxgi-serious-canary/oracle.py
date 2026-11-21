"""Lemmylevni R5 native DXGI canary receipt oracle (independent of product)."""
import argparse
import copy
import json
import sys
from pathlib import Path

REQUIRED = {
    "schema", "scope", "producer", "syntheticOnly", "productRuntime",
    "filterError", "filterCorruption", "errorSeen", "corruptionSeen",
    "warningSeen", "storedDelta", "readableDelta", "allowedDelta",
    "deniedDelta", "discardedDelta", "passed",
}
COUNTS = ("errorSeen", "corruptionSeen", "warningSeen", "storedDelta",
          "readableDelta", "allowedDelta", "deniedDelta", "discardedDelta")


def validate(data, expected_scope):
    if not isinstance(data, dict) or set(data) != REQUIRED:
        raise ValueError("schema/fields")
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError("schema value")
    if data["scope"] != expected_scope or data["producer"] != "DXGI_DEBUG_DXGI":
        raise ValueError("scope/producer")
    for key in ("syntheticOnly", "productRuntime", "filterError",
                "filterCorruption", "passed"):
        if type(data[key]) is not bool:
            raise ValueError(key + " boolean")
    if not data["syntheticOnly"] or data["productRuntime"]:
        raise ValueError("test-only boundary")
    if not data["filterError"] or not data["filterCorruption"]:
        raise ValueError("filter readback")
    for key in COUNTS:
        if type(data[key]) is not int or data[key] < 0:
            raise ValueError(key + " count")
    if data["errorSeen"] != 1 or data["corruptionSeen"] != 1 or data["warningSeen"] != 0:
        raise ValueError("injected severity witness")
    if data["storedDelta"] != 2 or data["readableDelta"] != 2:
        raise ValueError("stored/retrieved witness")
    if data["allowedDelta"] < 2 or data["deniedDelta"] < 1:
        raise ValueError("allowed/denied witness")
    if data["discardedDelta"] != 0 or data["passed"] is not True:
        raise ValueError("lost messages or native failure")
    return {"scope": expected_scope, "passed": True,
            "evidence": "synthetic serious producer messages retained; warning denied"}


def selftest():
    good = {
        "schema": 1, "scope": "all", "producer": "DXGI_DEBUG_DXGI",
        "syntheticOnly": True, "productRuntime": False,
        "filterError": True, "filterCorruption": True,
        "errorSeen": 1, "corruptionSeen": 1, "warningSeen": 0,
        "storedDelta": 2, "readableDelta": 2, "allowedDelta": 2,
        "deniedDelta": 1, "discardedDelta": 0, "passed": True,
    }
    assert validate(good, "all")["passed"]
    # Hand-selected corrupted receipts must fail independently of native code.
    mutations = [
        ("missing", "filterError", None), ("false-filter", "filterCorruption", False),
        ("no-error", "errorSeen", 0), ("no-corruption", "corruptionSeen", 0),
        ("warning-stored", "warningSeen", 1), ("stored-loss", "storedDelta", 1),
        ("retrieval-loss", "readableDelta", 1), ("allowed-loss", "allowedDelta", 1),
        ("no-denials", "deniedDelta", 0), ("discard", "discardedDelta", 1),
        ("false-pass", "passed", False), ("wrong-scope", "scope", "producer"),
        ("false-product", "productRuntime", True), ("bool-count", "errorSeen", True),
    ]
    for name, key, value in mutations:
        bad = copy.deepcopy(good)
        if name == "missing":
            del bad[key]
        else:
            bad[key] = value
        try:
            validate(bad, "all")
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted invalid receipt: {name}")
    return {"selftest": "passed", "negativeMutationsRejected": len(mutations),
            "positiveFixtures": 1, "windowsExecuted": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--receipt", type=Path)
    p.add_argument("--scope", choices=["all", "producer"])
    a = p.parse_args()
    try:
        if a.selftest:
            print(json.dumps(selftest(), sort_keys=True))
        else:
            if not a.receipt or not a.scope:
                p.error("--receipt and --scope are required")
            data = json.loads(a.receipt.read_text(encoding="utf-8-sig"))
            print(json.dumps(validate(data, a.scope), sort_keys=True))
        return 0
    except (ValueError, AssertionError, OSError, json.JSONDecodeError) as e:
        print("FAIL: " + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
