#!/usr/bin/env python3
"""Independent semantic oracle for *native* DXGI queue canary outputs.

Does not generate a simulated Windows pass. --self-test only attacks this
verifier with owned JSON fixtures and is explicitly not a DXGI run.
"""
import argparse
import json
from pathlib import Path

FIELDS = ("mode", "filterError", "filterCorruption", "sawWarning", "sawError",
          "sawCorruption", "stored", "retrieval", "allowedDelta", "deniedDelta",
          "discardedDelta", "pass")
MODES = ("pass", "deny-serious", "overflow")


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def check_one(mode, payload, exitcode):
    require(type(payload) is dict and set(payload) ==
            set(FIELDS) | {"schema"}, "unknown/missing fields")
    require(payload["schema"] == "Lemmylevni.DxgiCanary.1", "schema mismatch")
    require(payload["mode"] == mode, "mode mismatch")
    for key in FIELDS[1:6] + ("pass",):
        require(type(payload[key]) is bool, f"not boolean: {key}")
    for key in FIELDS[6:11]:
        require(type(payload[key]) is int and payload[key] >= 0, f"bad counter: {key}")
    require(type(exitcode) is int, "missing process exit code")
    if mode == "pass":
        require(exitcode == 0 and payload["pass"], "positive filter did not pass")
        require(payload["filterError"] and payload["filterCorruption"],
                "severe filter not installed")
        require(not payload["sawWarning"] and payload["sawError"] and
                payload["sawCorruption"], "positive severity messages not captured")
        require(payload["stored"] == 2 and payload["retrieval"] == 2,
                "unexpected or missing stored messages")
        require(payload["allowedDelta"] == 2 and payload["deniedDelta"] == 1,
                "wrong accepted/rejected message counts")
        require(payload["discardedDelta"] == 0, "positive case lost a message")
    elif mode == "deny-serious":
        require(exitcode == 17 and not payload["pass"], "deny-serious mutant passed")
        require(not payload["filterError"] and not payload["filterCorruption"],
                "deny-serious filter did not change")
        require(payload["sawWarning"] and not payload["sawError"] and
                not payload["sawCorruption"], "serious denial not reproduced")
        require(payload["stored"] == 1 and payload["retrieval"] == 1 and
                payload["allowedDelta"] == 1 and payload["deniedDelta"] == 2 and
                payload["discardedDelta"] == 0, "deny-serious counters incorrect")
    elif mode == "overflow":
        require(exitcode == 17 and not payload["pass"], "overflow mutant passed")
        require(payload["filterError"] and payload["filterCorruption"],
                "overflow filter wrong")
        # Native DXGI limit=1 retains the newest severe record and discards
        # the earlier ERROR once the later CORRUPTION arrives. An accepted
        # message count of two must never be mistaken for two stored messages.
        require(not payload["sawWarning"] and not payload["sawError"] and
                payload["sawCorruption"], "overflow storage behavior wrong")
        require(payload["stored"] == 1 and payload["retrieval"] == 1 and
                payload["allowedDelta"] == 2 and payload["deniedDelta"] == 1 and
                payload["discardedDelta"] == 1, "overflow not detected")
    else:
        raise ValueError("unexpected test name")


def check_evidence(root):
    for mode in MODES:
        data = root / (mode + ".json")
        meta = root / (mode + ".exit")
        raw = data.read_bytes()
        require(raw.endswith(b"\n") and raw.count(b"\n") == 1,
                f"{mode}: JSON output must be exactly one newline-terminated record")
        obj = json.loads(raw)
        check_one(mode, obj, int(meta.read_text().strip()))
    return True


def self_test():
    pass_case = dict(schema="Lemmylevni.DxgiCanary.1", mode="pass",
                     filterError=True, filterCorruption=True, sawWarning=False,
                     sawError=True, sawCorruption=True, stored=2, retrieval=2,
                     allowedDelta=2, deniedDelta=1, discardedDelta=0, **{"pass": True})
    check_one("pass", pass_case, 0)
    overflow_case = dict(pass_case, mode="overflow", stored=1, retrieval=1,
                         sawError=False, allowedDelta=2, deniedDelta=1,
                         discardedDelta=1, **{"pass": False})
    check_one("overflow", overflow_case, 17)
    for changed in (dict(overflow_case, sawError=True),
                    dict(overflow_case, discardedDelta=0)):
        try:
            check_one("overflow", changed, 17)
        except ValueError:
            pass
        else:
            raise ValueError("overflow mutation not rejected")
    cases = [
        (dict(pass_case, sawError=False), 0),
        (dict(pass_case, discardedDelta=1), 0),
        (dict(pass_case, deniedDelta=0), 0),
        (dict(pass_case, filterCorruption=False), 0),
        (dict(pass_case, sawWarning=True), 0),
        (dict(pass_case, stored=1), 0),
        (dict(pass_case, mode="overflow"), 0),
        (dict(pass_case, allowedDelta=True), 0),
        (dict(pass_case, **{"pass": False}), 0),
        (dict(pass_case), 17),
    ]
    rejected = 0
    for mutated, code in cases:
        try:
            check_one("pass", mutated, code)
        except ValueError:
            rejected += 1
    require(rejected == len(cases), "mutation oracle accepted a corrupted record")
    print(f"ORACLE_SELFTEST_PASS rejected={rejected}/{len(cases)} (no Windows execution)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        if not args.root:
            parser.error("--root required")
        check_evidence(args.root)
        print("NATIVE_CANARY_ORACLE_PASS 3/3 (DXGI API result and expected failures)")
