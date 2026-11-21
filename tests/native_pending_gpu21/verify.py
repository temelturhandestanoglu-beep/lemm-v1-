"""Independently verify the bounded native pending-GPU trace and source/exit receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"invalid integer {label}")
    return value


def equal(row, key, value):
    require(key in row and type(row[key]) is type(value) and row[key] == value,
            f"{row.get('case', '')}/{row.get('step', row.get('event'))}: {key} expected {value!r}")


def verify_rows(rows):
    require(isinstance(rows, list), "events must be a list")
    schedule = [("begin", "", ""), ("submission", "main", "")]
    schedule += [("state", "main", x) for x in ["ready", "wait0", "release0", "resume_pending", "timeout", "spurious"]]
    schedule += [("submission", "independent", ""), ("state", "independent", "release_done"),
                 ("readback", "independent", ""), ("gate_open", "main", "")]
    schedule += [("state", "main", x) for x in ["resume_done", "wait_done", "resume_again"]]
    schedule += [("readback", "main", ""), ("submission", "post", "")]
    schedule += [("state", "post", x) for x in ["ready", "wait_post0", "wait_frame0", "release0", "resume_pending", "timeout", "spurious"]]
    schedule += [("gate_open", "post", "")]
    schedule += [("state", "post", x) for x in ["wait_post_done", "resume_done", "wait_done", "resume_again"]]
    schedule += [("readback", "post", ""), ("diagnostics", "", ""), ("end", "", "")]
    require(len(rows) == len(schedule), "missing or extra lifecycle observation")
    previous = -1
    for index, (row, expected) in enumerate(zip(rows, schedule)):
        require(isinstance(row, dict), "event is not an object")
        equal(row, "seq", index)
        stamp = integer(row.get("qpcUs"), "qpcUs")
        require(stamp >= previous, "time moved backwards")
        if row.get("event") == "state":
            duration = integer(row.get("elapsedUs"), "method duration")
            require(previous >= 0 and duration <= stamp - previous, "method duration exceeds its trace interval")
        previous = stamp
        require((row.get("event"), row.get("case", ""), row.get("step", "")) == expected,
                f"event order mismatch at {index}")
    begin = rows[0]
    for key, value in dict(schema=1, windows=True, warp=True, debugLayer=True,
                           softwareAdapter=True, privateHost=False, actualGame=False, physicalGpu=False,
                           resetSizeMode="fail-fast-unreached", eventMode="real-win32-controlled-wake",
                           leaseMode="real-com-observed-reset").items():
        equal(begin, key, value)
    for key, size in [("revision", 40), ("sourceSha256", 64), ("manifestSha256", 64)]:
        require(isinstance(begin.get(key), str) and re.fullmatch(f"[0-9a-f]{{{size}}}", begin[key]), f"bad {key}")
    submissions = {r["case"]: r for r in rows if r["event"] == "submission"}
    queues, fences, gates = [], [], []
    for case, context in [("main", 1), ("independent", 2), ("post", 3)]:
        row = submissions[case]
        equal(row, "context", context)
        queues.append(integer(row.get("queue"), "queue identity", 1))
        fences.append(integer(row.get("mainFence"), "main fence identity", 1))
        equal(row, "copies", 4 if case == "post" else 1)
        equal(row, "target", 1)
        integer(row.get("completed"), "submission fence")
        if case != "independent":
            equal(row, "completed", 0)
            equal(row, "gateValue", 0)
            gates.append(integer(row.get("gate"), "gate identity", 1))
        else:
            equal(row, "gate", 0)
            equal(row, "gateValue", 0)
            require(row["completed"] in (0, 1), "independent fence invalid")
        if case == "post":
            fences.append(integer(row.get("postFence"), "post fence identity", 1))
        else:
            equal(row, "postFence", 0)
    require(len(set(queues)) == 3, "contexts share a queue")
    require(len(set(fences)) == 4, "contexts share a completion fence")
    require(len(set(gates)) == 2 and not set(gates).intersection(fences), "gate aliases completion fence")
    methods = {"ready": ("setup", None), "wait0": ("WaitForFrame", False),
               "wait_post0": ("WaitForPost", False), "wait_frame0": ("WaitForFrame", False),
               "release0": ("ReleaseBackBuffer", None), "resume_pending": ("Resume", False),
               "timeout": ("WaitForFrame", False), "resume_done": ("Resume", True),
               "wait_done": ("WaitForFrame", True), "resume_again": ("Resume", True),
               "wait_post_done": ("WaitForPost", True), "release_done": ("ReleaseBackBuffer", None)}
    for row in rows:
        if row["event"] == "state":
            case, step = row["case"], row["step"]
            method, result = ("WaitForPost" if case == "post" else "WaitForFrame", False) if step == "spurious" else methods[step]
            equal(row, "context", {"main": 1, "independent": 2, "post": 3}[case])
            equal(row, "method", method)
            equal(row, "result", result)
            complete = step in {"resume_done", "wait_done", "resume_again", "wait_post_done", "release_done"}
            post = case == "post"
            released = step in {"resume_done", "wait_done", "resume_again", "release_done"}
            post_released = post and complete
            stopped = step in {"release0", "resume_pending", "timeout", "spurious", "wait_post_done"}
            for key, value in dict(mainTarget=1, mainCompleted=1 if post or complete else 0,
                                   postTarget=1 if post else 0, postCompleted=1 if post and complete else 0,
                                   gateValue=1 if complete and case != "independent" else 0,
                                   held=not released, heldReleases=int(released),
                                   postHeld=0 if not post or post_released else 4,
                                   postReleases=4 if post_released else 0,
                                   stopped=stopped, timedOut=stopped, resetSizeCalls=0).items():
                equal(row, key, value)
            event_path = step in {"timeout", "spurious"}
            for key in ["created", "waited", "closed"]:
                equal(row, key, int(event_path))
            equal(row, "waitMs", 20 if event_path else 0)
            equal(row, "waitResult", 0 if step == "spurious" else 258 if step == "timeout" else -1)
            equal(row, "injected", step == "spurious")
            elapsed = integer(row.get("elapsedUs"), "method duration")
            if step == "timeout":
                require(elapsed >= 1000, "no positive-duration native event timeout")
            if case == "independent":
                for key, value in dict(otherContext=1, otherMainTarget=1, otherMainCompleted=0,
                                       otherHeld=True, otherHeldReleases=0).items():
                    equal(row, key, value)
        elif row["event"] == "gate_open":
            for key, value in dict(before=0, after=1, completedBefore=0, target=1).items():
                equal(row, key, value)
        elif row["event"] == "readback":
            words = row.get("words")
            require(isinstance(words, list) and len(words) == 64, "incomplete GPU readback")
            require(all(type(x) is int and 0 <= x <= 0xffffffff for x in words), "invalid readback word")
            # Independent known test pattern; no producer implementation is imported.
            base = {"main": 0x13570000, "independent": 0x24680000, "post": 0x35790000}[row["case"]]
            expected = [base + i for i in range(64)] if row["case"] != "post" else [base + j * 256 + i for j in range(4) for i in range(16)]
            require(words == expected, "GPU readback content mismatch")
    for key, value in dict(seriousStored=0, discarded=0, callbackSerious=0, filterVerified=True,
                           afterContextsDestroyed=True, deviceRemovedReason=0).items():
        equal(rows[-2], key, value)
    equal(rows[-1], "completedCases", 3)
    return dict(cases=["main", "independent", "post"], events=len(rows), readbackWords=192,
                nativeExecutionClaim=False, meaning="semantic trace validation only; receipt required separately")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_manifest(path):
    raw = path.read_bytes()
    manifest = json.loads(raw)
    require(manifest.get("schema") == 1, "manifest schema")
    root = path.parent.resolve()
    for name, identity in manifest["files"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "unsafe manifest path")
        file = root / relative
        require(not file.is_symlink() and file.resolve().is_relative_to(root), "manifest escaped root")
        content = file.read_bytes()
        require(len(content) == identity["bytes"] and sha(content) == identity["sha256"], f"input changed: {name}")
    source = (root / "production/PresentExperimental.h").read_bytes()
    require(sha(source) == manifest["source_sha256"], "production source SHA mismatch")
    segments = []
    for item in manifest["ranges"]:
        start, end = item["start"], item["end_exclusive"]
        require(type(start) is int and type(end) is int and 0 <= start < end <= len(source), "range bounds")
        part = source[start:end]
        require(sha(part) == item["sha256"], "production range mismatch")
        segments.append(part)
    require((root / "production_methods.inl").read_bytes() == b"\n\n".join(segments) + b"\n", "compiled methods differ from source ranges")
    return manifest, sha(raw)


def verify_receipt(receipt, manifest_hash, trace_duration_us):
    for key, value in dict(exit=0, timeout=False, realWindows=True, warp=True,
                           privateHost=False, actualGame=False, physicalGpu=False).items():
        equal(receipt, key, value)
    equal(receipt, "sourceManifestSha256", manifest_hash)
    elapsed = integer(receipt.get("elapsedMs"), "process elapsed", 1)
    limit = integer(receipt.get("limitMs"), "process limit", 1)
    require(elapsed <= limit, "process exceeded receipt limit")
    require(trace_duration_us <= elapsed * 1000 + 1000,
            "trace duration exceeds measured child process duration")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    require(not args.record.exists(), "verification record already exists")
    manifest, manifest_hash = verify_manifest(args.manifest)
    event_bytes = args.events.read_bytes()
    require(len(event_bytes) <= 1024 * 1024, "trace too large")
    rows = [json.loads(line) for line in event_bytes.decode("utf-8").splitlines() if line.strip()]
    result = verify_rows(rows)
    equal(rows[0], "manifestSha256", manifest_hash)
    equal(rows[0], "revision", manifest["revision"])
    equal(rows[0], "sourceSha256", manifest["source_sha256"])
    receipt_bytes = args.receipt.read_bytes()
    receipt = json.loads(receipt_bytes.decode("utf-8-sig"))
    verify_receipt(receipt, manifest_hash, rows[-1]["qpcUs"] - rows[0]["qpcUs"])
    result.update(passed=True, nativeExecutionClaim=True, nativeWindowsReceiptValidated=True,
                  meaning="pinned source, native child receipt and semantic trace validated; CI job supplies runtime provenance",
                  actualGame=False, physicalGpu=False,
                  privateHost=False, fullProductContext=False, resetSizeExercised=False,
                  eventsSha256=sha(event_bytes), receiptSha256=sha(receipt_bytes), manifestSha256=manifest_hash,
                  productionRevision=manifest["revision"])
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
