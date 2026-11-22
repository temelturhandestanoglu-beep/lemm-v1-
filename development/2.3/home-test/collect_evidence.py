"""Bind Windows results to immutable inputs; export a small evidence-only archive."""
from pathlib import Path
import base64
import hashlib
import json
import os
import sys
import zipfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


root = Path(sys.argv[1])
evidence = root / "evidence"
evidence.mkdir(parents=True, exist_ok=True)
inputs = json.loads((evidence / "product-inputs-manifest.json").read_text())
helpers = json.loads((evidence / "helper-inputs-manifest.json").read_text())
product_mismatches = [row["path"] for row in inputs["files"]
                      if not (root / row["path"]).is_file() or
                      (root / row["path"]).stat().st_size != row["bytes"] or sha(root / row["path"]) != row["sha256"]]
helper_mismatches = [row["path"] for row in helpers["files"]
                     if not (root / Path(row["path"]).name).is_file() or
                     sha(root / Path(row["path"]).name) != row["sha256"]]
for row in helpers["files"]:
    source = root / Path(row["path"]).name
    if source.is_file():
        (evidence / source.name).write_bytes(source.read_bytes())
check = dict(schema=1, inputs_unchanged=not product_mismatches and not helper_mismatches,
             product_mismatches=product_mismatches, helper_mismatches=helper_mismatches,
             workflow_commit=os.environ.get("GITHUB_SHA"), run_id=os.environ.get("GITHUB_RUN_ID"),
             run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"), physical_gpu_executed=False,
             game_or_dll_executed=False, synthetic_executables_executed=False)
(evidence / "after-input-check.json").write_text(json.dumps(check, indent=2) + "\n")
files = sorted(p for p in evidence.iterdir() if p.is_file())
manifest = {p.name: dict(bytes=p.stat().st_size, sha256=sha(p)) for p in files}
archive = root / "windows-home-test-evidence.zip"
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in files:
        z.write(p, p.name)
    z.writestr("windows-evidence-manifest.json", json.dumps(dict(check, files=manifest), indent=2) + "\n")
data = archive.read_bytes()
encoded = base64.b64encode(data).decode("ascii")
chunks = [encoded[i:i+4096] for i in range(0, len(encoded), 4096)]
print("HOME23_EVIDENCE_BEGIN " + json.dumps(dict(check, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), chunks=len(chunks), files=len(files)+1)), flush=True)
for i, chunk in enumerate(chunks):
    print(f"HOME23_EVIDENCE_CHUNK {i:05d} {chunk}", flush=True)
print("HOME23_EVIDENCE_END", flush=True)
if not check["inputs_unchanged"]:
    raise RuntimeError("Windows verification modified its product/helper inputs")
