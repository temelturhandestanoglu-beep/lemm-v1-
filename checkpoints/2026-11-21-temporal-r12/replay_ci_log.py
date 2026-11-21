#!/usr/bin/env python3
"""Strict offline replay of original R12 Windows job log; never runs Windows/GPU/model."""
import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
EXPECTED = {
    "build.json",
    "smoke.json", "smoke.jsonl", "smoke.stderr.log", "smoke.exit", "smoke-verification.json",
    "soak.json", "soak.jsonl", "soak.stderr.log", "soak.exit", "soak-verification.json",
    "bad-age.exit", "bad-age.json", "bad-age.stderr.log",
    "bad-ghost.exit", "bad-ghost.json", "bad-ghost.stderr.log",
}

def check(ok, message):
    if not ok:
        raise ValueError(message)

def sha256(value):
    return hashlib.sha256(value).hexdigest()

def git_blob(value):
    return hashlib.sha1(b"blob " + str(len(value)).encode("ascii") + b"\x00" + value).hexdigest()

def read_frozen(meta):
    source = meta["sources"]
    check(len(source) == 11, "expected eleven complete pinned source snapshots")
    for path, expected in source.items():
        target = BASE / "sources" / path
        check(target.is_file(), "missing frozen source " + path)
        check(git_blob(target.read_bytes()) == expected, "source Git blob drift " + path)
    parts = meta["original_job_log"]["parts"]
    check(parts and len(parts) <= 40, "log parts")
    check([p["name"] for p in parts] ==
          ["part-%03d.txt" % i for i in range(1,len(parts)+1)], "parts ordered and complete")
    check([p.name for p in sorted((BASE / "job-log").glob("part-*.txt"))] ==
          [p["name"] for p in parts], "unexpected/missing log part")
    stream = []
    for info in parts:
        raw = (BASE / "job-log" / info["name"]).read_bytes()
        check(len(raw) == info["bytes"] and git_blob(raw) == info["blob"],
              "original Git log part mismatch " + info["name"])
        stream.append(raw)
    raw = b"".join(stream)
    check(len(raw) == meta["original_job_log"]["bytes"], "log byte count")
    check(sha256(raw) == meta["original_job_log"]["sha256"], "original Windows log SHA-256")
    return raw

def recover(raw):
    records, chunks, ended = {}, {}, set()
    all_verified = None
    for line in raw.decode("utf-8").splitlines():
        if " EVIDENCE_FILE " in line:
            item = json.loads(line.split(" EVIDENCE_FILE ", 1)[1])
            name = item["name"]
            check(name in EXPECTED and name not in records, "unexpected/duplicate file")
            records[name] = item
            chunks[name] = {}
        elif " EVIDENCE_CHUNK " in line:
            name, index, chunk = line.split(" EVIDENCE_CHUNK ", 1)[1].split(" ", 2)
            index = int(index)
            check(name in chunks and name not in ended and index not in chunks[name],
                  "unexpected/duplicate base64 chunk")
            chunks[name][index] = chunk
        elif " EVIDENCE_END " in line:
            name = line.split(" EVIDENCE_END ", 1)[1].strip()
            check(name in chunks and name not in ended, "unexpected/duplicate end")
            ended.add(name)
        elif " EVIDENCE_ALL_VERIFIED " in line:
            check(all_verified is None, "duplicate receipt")
            all_verified = int(line.split(" EVIDENCE_ALL_VERIFIED ", 1)[1].strip())
    check(set(records) == EXPECTED and ended == EXPECTED and
          all_verified == len(EXPECTED), "incomplete Windows export")
    output = {}
    for name in sorted(EXPECTED):
        item = records[name]
        check(set(chunks[name]) == set(range(item["chunks"])), "missing chunk " + name)
        packed = base64.b64decode("".join(chunks[name][i] for i in range(item["chunks"])),
                                  validate=True)
        check(len(packed) == item["gzipSize"] and sha256(packed) == item["gzipSha256"],
              "compressed hash " + name)
        plain = gzip.decompress(packed)
        check(len(plain) == item["size"] and sha256(plain) == item["sha256"],
              "native file SHA-256 " + name)
        output[name] = plain
    return output

def replay(out=None):
    meta = json.loads((BASE / "VALIDATION.json").read_text(encoding="utf-8"))
    check(meta["schema"] == "Lemmylevni.R12Frozen.1", "validation schema")
    check(meta["windows"]["run"] == 44952052226 and
          meta["windows"]["conclusion"] == "success", "Windows CI result")
    check(meta["scope"]["product_changed"] is False and
          meta["scope"]["private_model_used"] is False and
          meta["scope"]["physical_gpu"] is False and
          meta["scope"]["on_screen_displayed"] is False, "inappropriate scope claim")
    raw = read_frozen(meta)
    files = recover(raw)
    check(len(files) == 17, "native file count")
    for mode in ("bad-age", "bad-ghost"):
        check(files[mode + ".exit"] == b"17", "native negative failed " + mode)
        check(b"TEMPORAL_FRAME_MISMATCH" in files[mode + ".stderr.log"],
              "missing GPU pixel mismatch " + mode)
        check(files[mode + ".json"] == b"", "unexpected native success JSON " + mode)
    build = json.loads(files["build.json"].decode("utf-8-sig"))
    check(build["run"] == str(meta["windows"]["run"]), "wrong Windows run")
    check(build["sha"] == meta["windows"]["head"], "Windows source identity")
    check(build["production"] == meta["scope"]["unchanged_production"],
          "unrelated product identity")
    check(build["cppSha256"] == meta["native"]["cpp_sha256"] and
          build["exeSha256"] == meta["native"]["exe_sha256"], "native source/exe SHA-256")
    check(build["privateHost"] is False and build["physicalGpu"] is False and
          build["actualGame"] is False, "non-WARP source claimed")
    oracle_file = BASE / "sources/ci/temporal-r12/verify.py"
    spec = importlib.util.spec_from_file_location("r12_frozen_oracle", oracle_file)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    oracle.selftest()
    results = {}
    for mode in ("smoke", "soak"):
        check(files[mode + ".exit"] == b"0", "native nonzero exit " + mode)
        summary = json.loads(files[mode + ".json"].decode("utf-8-sig"))
        events = [json.loads(line) for line in files[mode + ".jsonl"].splitlines()]
        proof = oracle.validate(summary, events)
        receipt = json.loads(files[mode + "-verification.json"].decode("utf-8-sig"))
        check(receipt.get("passed") is True and
              receipt.get("events_sha256") == sha256(files[mode + ".jsonl"]),
              "original Windows oracle receipt " + mode)
        for name,value in proof.items():
            check(receipt.get(name) == value, "offline/native oracle diverged " + mode + "/" + name)
        check(proof["gpuDispatches"] == proof["presents"] and
              proof["gpuComputeVerifiedPixels"] == proof["verifiedPixels"] and
              proof["sourcePairs"] == proof["gpuDispatches"] and
              proof["twoSourceSRV"] is True,
              "native GPU compute coverage " + mode)
        tampered = dict(summary)
        tampered["gpuComputedPixels"] += 1
        try:
            oracle.validate(tampered, events)
        except ValueError:
            pass
        else:
            raise AssertionError("modified genuine trace accepted " + mode)
        results[mode] = proof
    if out is not None:
        check(not out.exists() or not any(out.iterdir()), "output directory not empty")
        out.mkdir(parents=True, exist_ok=True)
        for name,data in files.items():
            (out / name).write_bytes(data)
    return {"passed":True,"source":meta["windows"]["head"],"log_bytes":len(raw),
            "log_sha256":sha256(raw),"native_files":len(files),
            "native_bytes":sum(map(len,files.values())),
            "negative_native":["bad-age","bad-ghost"],
            "smoke":results["smoke"],"soak":results["soak"],
            "offline_replay":True,"windows_rerun":False,"private_model_accepted":False,
            "product_changed":False}

if __name__ == "__main__":
    try:
        p=argparse.ArgumentParser()
        p.add_argument("--out",type=Path)
        a=p.parse_args()
        print(json.dumps(replay(a.out),sort_keys=True))
    except Exception as error:
        print("R12_REPLAY_REJECTED",repr(error))
        raise SystemExit(17)
