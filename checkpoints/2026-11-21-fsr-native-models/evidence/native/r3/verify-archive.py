#!/usr/bin/env python3
"""Verify archived R3 records with the unchanged job-log verifier in a temporary directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def load(file):
    return json.loads(file.read_bytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, help="Write the report to a new file")
    options = parser.parse_args()
    source = Path(__file__).resolve().parent
    inputs = source / "inputs"
    index = load(source / "verified-evidence-index.json")
    require(len(index["records"]) == 371 and len({r["file"] for r in index["records"]}) == 371, "Index count differs")
    records = {}
    for line in (source / "raw-records.jsonl").read_bytes().split(b"\n"):
        if not line:
            continue
        row = json.loads(line)
        require(row["file"] not in records, "Duplicate record in JSONL")
        records[row["file"]] = row["text"].encode("utf-8")
    require(len(records) == 370 and "model-results.json" not in records, "Raw archive record set differs")
    records["model-results.json"] = (source / "model-results.json").read_bytes()
    require(records.keys() == {r["file"] for r in index["records"]}, "Archive differs from original record names")

    upload = {r["path"]:r for r in load(source / "upload-manifest.json")}
    mappings = {"case-vectors.json":"case-vectors.json", "retired-config.json":"package/installer/retired-config.json"}
    meta = load(inputs / "UPLOAD-META.json")
    require(meta["source_manifest_sha256"] == sha(records["source-manifest.json"])
            == sha((source / "source-manifest.json").read_bytes()), "Source manifest checksum differs")
    require(meta["payload_sha256"] == load(source / "REMOTE-CREATION.json")["payload_sha256"], "Upload identity differs")

    with TemporaryDirectory(prefix="r3-archive-") as temporary:
        root = Path(temporary)
        evidence = root / "evidence"
        evidence.mkdir()
        frozen = root / "frozen-upload"
        production = frozen / "ci/model-prepare-native"
        for name, target in mappings.items():
            data = (inputs / name).read_bytes()
            expected = upload["ci/model-prepare-native/" + target]
            require(len(data) == expected["bytes"] and sha(data) == expected["sha256"], "Oracle input differs: " + name)
            file = production / target
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        shutil.copyfile(inputs / "UPLOAD-META.json", frozen / "UPLOAD-META.json")
        for name in ["verify.py", "run.json", "jobs.json"]:
            shutil.copyfile(source / name, evidence / name)

        # The original verifier expects timestamped Actions lines or equivalent exporter records.
        # This transport is synthesized from hash-checked bytes. The original job log hash remains in the source index.
        with (evidence / "job.log").open("wb") as stream:
            for row in index["records"]:
                data = records[row["file"]]
                require(row["bytes"] == len(data) and row["sha256"] == sha(data), "Archive bytes differ: " + row["file"])
                payload = {**row, "content": data.decode("utf-8")}
                line = "MODEL_PREPARE_NATIVE_EVIDENCE " + json.dumps(payload, ensure_ascii=True, separators=(",",":"))
                stream.write((line+"\n").encode("ascii"))
        subprocess.run([sys.executable, "-I", "-B", evidence / "verify.py"], cwd=evidence, check=True, capture_output=True)
        rebuilt_index = load(evidence / "verified-evidence-index.json")
        require(rebuilt_index["records"] == index["records"], "Replayed record index differs")
        for name in ["diagnosis.json", "case-index.json", "process-index.json"]:
            require(load(evidence / name) == load(source / name), "Replayed output differs: " + name)
        result = load(evidence / "diagnosis.json")
        require(result["unique_names"] == result["child_identity_receipts"] == 87
                and result["groups"] == {"legacy-79_passed":79,"native-boundary_passed":8}
                and not result["missing_cases"] and not result["reported_failed"] and not result["independent_failures"],
                "Original verifier found case or child identity differences")
        report = dict(passed=True,run_id=result["run_id"], job_id=result["job_id"], workflow_commit=result["head"],
                      production_source=result["production_source"], original_verifier_sha256=sha((source/"verify.py").read_bytes()),
                      archived_index_sha256=sha((source/"verified-evidence-index.json").read_bytes()),
                      original_job_log_sha256_from_original_index=index["job_log_decoded_sha256"],
                      synthesized_transport_sha256=rebuilt_index["job_log_decoded_sha256"],
                      verified_records=len(records), cases=87, groups=result["groups"], independent_failures=[],
                      child_identity_receipts=87, fixture_pe_events=result["PE_process_events"],
                      oracle_outputs_matching=["diagnosis.json","case-index.json","process-index.json"],
                      scope="Offline validation of archived record bytes with the unchanged original verifier. Only exporter lines were synthesized; the original Actions job log and Windows processes were not replayed.")
    text=json.dumps(report,ensure_ascii=False,indent=2)+"\n"
    if options.record:
        with options.record.open("x",encoding="utf-8") as stream:
            stream.write(text)
    print(text, end="")

if __name__ == "__main__":
    main()
