#!/usr/bin/env python3
"""Verify a completed add-on ZIP independently of its assembly routine."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inventory = []
    with zipfile.ZipFile(args.archive) as archive:
        names = archive.namelist()
        if not names or len(names) != len(set(n.casefold() for n in names)):
            raise ValueError("empty archive or duplicate/case-colliding names")
        roots = {PurePosixPath(n).parts[0] for n in names}
        if len(roots) != 1:
            raise ValueError("archive must have one package directory")
        root = next(iter(roots)) + "/"
        for name in names:
            parts = PurePosixPath(name).parts
            if name.startswith("/") or "\\" in name or ":" in name or any(p in (".", "..") for p in parts):
                raise ValueError("unsafe archive path: " + name)
            if archive.getinfo(name).is_dir():
                continue
            data = archive.read(name)
            inventory.append({"path": name, "bytes": len(data), "sha256": digest(data)})
            suffix = name.lower()
            if suffix.endswith((".dll", "/dlssnr.bin", "/dlssnr-small.bin", "/dlssnr-int4.bin")):
                raise ValueError("host/provider/model weights must not be included: " + name)
            if suffix.endswith(".exe") and name != root + "tools/dlssnr-int4-weights.exe":
                raise ValueError("unexpected executable: " + name)
        manifest_bytes = archive.read(root + "manifest.json")
        manifest = json.loads(manifest_bytes)
        if manifest["schema"] != 1 or len(manifest["files"]) != 559:
            raise ValueError("expected 559 pinned data/tool files")
        entries = {r["path"]: r for r in manifest["files"]}
        actual_payload = {n[len(root):] for n in names if n.startswith((root + "payload/", root + "tools/")) and not n.endswith("/")}
        if len(entries) != 559 or set(entries) != actual_payload:
            raise ValueError("manifest does not exactly cover the payload/tool files")
        for relative, record in entries.items():
            content = archive.read(root + relative)
            if len(content) != record["bytes"] or digest(content) != record["sha256"]:
                raise ValueError("payload digest or length mismatch: " + relative)
        if sum(r["bytes"] for k, r in entries.items() if k.startswith("payload/")) != 53_764_784:
            raise ValueError("unexpected payload byte count")
        tool = archive.read(root + "tools/dlssnr-int4-weights.exe")
        if len(tool) != 3_712_405 or digest(tool) != "4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580":
            raise ValueError("wrong pinned converter")
        pe = struct.unpack_from("<I", tool, 0x3C)[0]
        if tool[:2] != b"MZ" or tool[pe:pe + 4] != b"PE\0\0" or struct.unpack_from("<H", tool, pe + 4)[0] != 0x8664:
            raise ValueError("converter is not a Windows AMD64 PE")
        entry = archive.read(root + "int4-ekle.ps1")
        core = archive.read(root + "int4-core.ps1")
        if not entry.startswith(b"\xef\xbb\xbf") or not core.startswith(b"\xef\xbb\xbf"):
            raise ValueError("PowerShell scripts must contain their UTF-8 BOM")
        if b"__INT4_MANIFEST_SHA256__" in entry or digest(manifest_bytes).encode("ascii") not in entry:
            raise ValueError("entry is not bound to the packaged payload manifest")
        for command in ("INT4-Ekle.cmd", "INT4-Geri-Al.cmd"):
            data = archive.read(root + command)
            if b"\n" in data.replace(b"\r\n", b""):
                raise ValueError("CMD launcher must use CRLF: " + command)
        # ZIP decoding validates each member CRC while the explicit checks above
        # bind its uncompressed bytes to the selected dependency identities.
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC verification failed")
    result = {
        "schema": 1, "archive": str(args.archive.resolve()),
        "archive_bytes": args.archive.stat().st_size,
        "archive_sha256": digest(args.archive.read_bytes()),
        "payload_and_tool_files": 559, "verified_members": len(inventory),
        "manifest_sha256": digest(manifest_bytes), "passed": True,
        "native_converter_executed": False, "game_or_gpu_executed": False,
        "files": inventory,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}))


if __name__ == "__main__":
    main()
