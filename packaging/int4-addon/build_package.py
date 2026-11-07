#!/usr/bin/env python3
"""Assemble the INT4-only add-on from a verified existing Lemmylevni payload.

No vendor model, host DLL, user settings, or generated INT4 weights are shipped.
The Windows installer derives the pinned weights from the user's local model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile


CONVERTER_SHA = "4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580"
ALIASES_SHA = "c7b57e6f62526041a6e9f33c976e5128265b6d9513d1c3d1b741a9ba7f8a939b"
CLASSIC_SHA = "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"
INT4_SHA = "22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c"
BASE_REVISION = "561f986016e3b340f272b4ce8c12f99af66a9d25"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_parts(relative: str) -> tuple[str, ...]:
    parts = tuple(relative.split("/"))
    if not parts or any(p in ("", ".", "..") or ":" in p or "\\" in p for p in parts):
        raise ValueError(f"unsafe relative path: {relative}")
    return parts


def checked_file(root: Path, relative: str, expected: str) -> Path:
    path = root.joinpath(*safe_parts(relative))
    if path.is_symlink() or not path.is_file() or sha(path) != expected:
        raise ValueError(f"source identity mismatch: {relative}")
    return path


def manifest_rows(path: Path, columns: int) -> list[list[str]]:
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != columns:
            raise ValueError(f"invalid manifest row in {path.name}")
        rows.append(fields)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    repo, package, out = args.repo.resolve(), args.package.resolve(), args.out.resolve()
    if out.exists():
        raise ValueError("output must be a fresh directory")
    if args.archive:
        archive = args.archive.resolve()
        if archive == out or out in archive.parents:
            raise ValueError("archive must be outside the staged payload")
    critical = {rel: digest.lower() for digest, rel in manifest_rows(package / "installer/critical-files.txt", 2)}
    runtime = manifest_rows(package / "installer/runtime-files.txt", 3)
    selected = [r for r in runtime if r[0].startswith(("dlssnr-amd/int4/", "dlssnr-amd/aco/int4/"))]
    if len(selected) != 557 or len({r[0].lower() for r in selected}) != 557:
        raise ValueError("expected exactly 557 unique INT4 runtime-map files")
    payload: list[tuple[str, Path, str, str]] = []
    for target, digest, source in selected:
        if critical.get(source) != digest.lower():
            raise ValueError(f"runtime/critical manifests disagree: {source}")
        payload.append(("payload/" + target, checked_file(package, source, digest.lower()), source, digest.lower()))
    alias_source = "normal/dlssnr-amd/aco/shell-aliases.txt"
    converter_source = "compat-model-tools/dlssnr-int4-weights.exe"
    for relative, pinned in ((alias_source, ALIASES_SHA), (converter_source, CONVERTER_SHA)):
        if critical.get(relative) != pinned:
            raise ValueError(f"critical manifest does not pin {relative}")
    payload += [
        ("payload/dlssnr-amd/aco/shell-aliases.txt", checked_file(package, alias_source, ALIASES_SHA), alias_source, ALIASES_SHA),
        ("tools/dlssnr-int4-weights.exe", checked_file(package, converter_source, CONVERTER_SHA), converter_source, CONVERTER_SHA),
    ]
    expected_bytes = 53_764_784 + 3_712_405
    if len(payload) != 559 or sum(p.stat().st_size for _, p, _, _ in payload) != expected_bytes:
        raise ValueError("INT4 payload inventory size changed")
    out.mkdir(parents=True)
    records = []
    provenance = []
    for relative, source, source_relative, expected_sha in sorted(payload):
        destination = out.joinpath(*safe_parts(relative))
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        digest = sha(destination)
        if digest != expected_sha:
            raise ValueError(f"copy changed bytes: {relative}")
        records.append({"path": relative, "bytes": destination.stat().st_size, "sha256": digest})
        provenance.append({**records[-1], "source": source_relative})
    manifest = out / "manifest.json"
    manifest.write_text(json.dumps({"schema": 1, "files": records}, indent=2) + "\n", encoding="utf-8")
    manifest_sha = sha(manifest)
    source_dir = repo / "packaging/int4-addon"
    script_identities = []
    for name in ("int4-ekle.ps1", "int4-core.ps1", "INT4-Ekle.cmd", "INT4-Geri-Al.cmd", "README-TR.md"):
        data = (source_dir / name).read_bytes()
        source_sha = hashlib.sha256(data).hexdigest()
        if name == "int4-ekle.ps1":
            marker = b"__INT4_MANIFEST_SHA256__"
            if data.count(marker) != 1:
                raise ValueError("entry script must contain one manifest digest placeholder")
            data = data.replace(marker, manifest_sha.encode("ascii"))
        if name.endswith(".ps1") and not data.startswith(b"\xef\xbb\xbf"):
            data = b"\xef\xbb\xbf" + data
        if name.endswith(".cmd"):
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        (out / name).write_bytes(data)
        script_identities.append({"path": name, "source_sha256": source_sha,
                                  "packaged_sha256": sha(out / name), "bytes": len(data)})
    licenses = out / "licenses"
    licenses.mkdir()
    shutil.copyfile(repo / "third_party/mochizuki/LICENSE", licenses / "Mochizuki-MIT.txt")
    shutil.copyfile(repo / "LICENSE", licenses / "OptiScaler-LICENSE.txt")
    shutil.copyfile(repo / "third_party/mochizuki/UPSTREAM.md", licenses / "Mochizuki-UPSTREAM.md")
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": 1, "name": "Lemmylevni 1.0 INT4 Mixed 310.8 add-on",
        "source_revision": revision, "host_baseline_revision": BASE_REVISION,
        "source_status": subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain"], text=True),
        "source_critical_manifest_sha256": sha(package / "installer/critical-files.txt"),
        "source_runtime_manifest_sha256": sha(package / "installer/runtime-files.txt"),
        "builder_sha256": sha(Path(__file__).resolve()),
        "installer_scripts": script_identities,
        "manifest_sha256": manifest_sha, "files": provenance,
        "payload_files": 558, "payload_bytes": 53_764_784,
        "tool_files": 1, "tool_bytes": 3_712_405,
        "classic_model_bytes": 147_756_560, "classic_model_sha256": CLASSIC_SHA,
        "generated_model_sha256": INT4_SHA,
        "vendor_model_included": False, "host_dll_included": False,
        "gpu_tested": False,
        "aliases_note": "normal base aliases (883 B) include the experimental alias; the older runtime map uses opennr base aliases (850 B). Installer merges existing aliases without deleting custom mappings.",
    }
    (evidence / "package-assembly.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    if args.archive:
        archive = args.archive.resolve()
        archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path in sorted(out.rglob("*")):
                if path.is_file():
                    z.write(path, (Path(out.name) / path.relative_to(out)).as_posix())
        print(json.dumps({"archive": str(archive), "bytes": archive.stat().st_size, "sha256": sha(archive)}))
    print(json.dumps({"out": str(out), "payload_files": 558, "tool_files": 1, "manifest_sha256": manifest_sha}))


if __name__ == "__main__":
    main()
