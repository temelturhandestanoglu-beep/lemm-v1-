#!/usr/bin/env python3
"""Checks a Lemmylevni package tree the way installer/h024 trusts it: critical-files.txt, runtime-files.txt,
components.json (sha256, bytes, exports_sha256), payload.json == BUILD-INFO.json and its pinned files."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from exph import exports_sha256  # noqa: E402

root = Path(sys.argv[1])
bad = []
cache = {}


def sha(p):
    if p not in cache:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        cache[p] = h.hexdigest()
    return cache[p]


# critical-files.txt: every file but itself, each sha right
rows = {}
for line in (root / "installer/critical-files.txt").read_text(encoding="utf-8").splitlines():
    s, rel = line.split("\t")
    if rel in rows:
        bad.append(f"critical: {rel} twice")
    rows[rel] = s
files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
files.discard("installer/critical-files.txt")
for rel in sorted(files - rows.keys()):
    bad.append(f"critical: {rel} not listed")
for rel in sorted(rows.keys() - files):
    bad.append(f"critical: {rel} listed, not there")
for rel in sorted(rows.keys() & files):
    if sha(root / rel) != rows[rel]:
        bad.append(f"critical: {rel} sha differs")

# runtime-files.txt: dest, sha, source
n = 0
for line in (root / "installer/runtime-files.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    dest, s, src = line.split("\t")
    n += 1
    if not (root / src).is_file():
        bad.append(f"runtime: {src} missing")
    elif sha(root / src) != s:
        bad.append(f"runtime: {src} sha differs")

# components.json
comp = json.loads((root / "installer/components.json").read_text(encoding="utf-8"))
comps = comp["components"] if isinstance(comp, dict) and "components" in comp else comp
m = 0
for c in comps:
    for f in c.get("files", []):
        src = f.get("source")
        if not src:
            continue
        p = root / src
        m += 1
        if not p.is_file():
            bad.append(f"components: {src} missing")
            continue
        if f.get("sha256") != sha(p):
            bad.append(f"components: {src} sha differs")
        if f.get("bytes") != p.stat().st_size:
            bad.append(f"components: {src} bytes differ")
        if p.suffix.lower() in (".dll", ".exe", ".asi") and f.get("exports_sha256"):
            if exports_sha256(p) != f["exports_sha256"]:
                bad.append(f"components: {src} exports differ")

# payload.json == BUILD-INFO.json, and what it pins
b1 = (root / "BUILD-INFO.json").read_bytes()
b2 = (root / "installer/h024/payload.json").read_bytes()
if b1 != b2:
    bad.append("payload.json differs from BUILD-INFO.json")
info = json.loads(b1)
if sha(root / "opennr/MochizukiNrRuntime.dll") != info["mochi_runtime_sha256"]:
    bad.append("BUILD-INFO: mochi_runtime_sha256")
if info.get("runtime_rows") != n:
    bad.append(f"BUILD-INFO: runtime_rows {info.get('runtime_rows')} != {n}")
for p in info.get("source_patches", []):
    if not (root / p["path"]).is_file() or sha(root / p["path"]) != p["sha256"]:
        bad.append(f"BUILD-INFO: patch {p['path']}")
h = info.get("helper_host")
if h and sha(root / h["source"]) != h["sha256"]:
    bad.append("BUILD-INFO: helper_host")
for t in info.get("x86_transport", []):
    if sha(root / t["path"]) != t["sha256"] or (root / t["path"]).stat().st_size != t["bytes"]:
        bad.append(f"BUILD-INFO: {t['path']}")

print(f"{root.name}: files {len(files)}, critical rows {len(rows)}, runtime rows {n}, component files {m}")
print("\n".join(bad) if bad else "ALL OK")
sys.exit(1 if bad else 0)
