"""Restore and verify only the fixed home-test product subset on a Windows runner."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys
import zipfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parent
    destination = Path(sys.argv[1])
    if destination.exists():
        raise RuntimeError("Fresh verification destination already exists")
    destination.mkdir(parents=True)
    transport = json.loads((root / "transport-manifest.json").read_text())
    archive = destination / "product-inputs.zip"
    with archive.open("xb") as output:
        for index, row in enumerate(transport["chunks"]):
            if row["index"] != index or row["file"] != f"product-inputs.part-{index:03d}":
                raise RuntimeError("Transport sequence differs")
            part = root / row["file"]
            if part.stat().st_size != row["bytes"] or sha(part) != row["sha256"]:
                raise RuntimeError("Transport chunk differs")
            output.write(part.read_bytes())
    if archive.stat().st_size != transport["bytes"] or sha(archive) != transport["sha256"]:
        raise RuntimeError("Restored product archive differs")
    product = json.loads((root / "product-inputs-manifest.json").read_text())
    expected = {row["path"]: row for row in product["files"]}
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist()) != len(expected) or set(z.namelist()) != set(expected):
            raise RuntimeError("Product subset archive membership differs")
        for info in z.infolist():
            row = expected[info.filename]
            if info.filename.startswith("/") or ".." in Path(info.filename).parts or "\\" in info.filename:
                raise RuntimeError("Unsafe archive path")
            data = z.read(info)
            if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise RuntimeError("Product subset member differs")
            target = destination / info.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    helpers = json.loads((root / "helper-inputs-manifest.json").read_text())
    for row in helpers["files"]:
        source = root / row["path"]
        if source.stat().st_size != row["bytes"] or sha(source) != row["sha256"]:
            raise RuntimeError("Helper input identity differs")
        shutil.copyfile(source, destination / source.name)
    evidence = destination / "evidence"
    evidence.mkdir()
    for name in ("transport-manifest.json", "product-inputs-manifest.json", "helper-inputs-manifest.json", "verify_transport.py", "collect_evidence.py", "smoke_entrypoint.py"):
        shutil.copyfile(root / name, evidence / name)
    receipt = dict(schema=1, verified=True, product_files=len(expected), helper_files=len(helpers["files"]),
                   product_source_revision=product["source_revision"], workflow_commit=os.environ.get("GITHUB_SHA"),
                   run_id=os.environ.get("GITHUB_RUN_ID"), run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
                   product_archive_sha256=sha(archive), helper_inputs=helpers)
    (evidence / "verified-inputs.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
