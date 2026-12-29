"""All pre-existing image kernels, model manifest, FG, settings and main guide stages remain pinned."""
from pathlib import Path
import subprocess
import hashlib
import runpy

# git ls-tree -rz 08e6440e1a0250d5216ef05683cd36f4d92cb896 -- <paths>, including file modes and names.
root = Path(__file__).resolve().parents[2]
expected = "15fa7ac1d48034db27b10ae0bb20987818945908b3b6aaf774d0cd8fdae2c457"
paths = [
    'third_party/mochizuki/windows/shaders',
    'third_party/mochizuki/windows/src/core',
    'OptiScaler/framegen',
    'OptiScaler/legacy_motion',
    'OptiScaler/low_latency',
    'OptiScaler.ini',
    'OptiScaler/Config.cpp',
    'OptiScaler/Config.h',
    'OptiScaler/proxies/XeFGPacing.h',
    'tools/rdna4_219.tsv',
    'OptiScaler/dlssnr/backend/mochizuki_runtime/Rdna4Files.inc',
    'OptiScaler/dlssnr/amd/ToneMatch.h',
    'OptiScaler/dlssnr/amd/GoruntuKoruma.h',
    'OptiScaler/dlssnr/amd/GuideRepair.h',
    'OptiScaler/dlssnr/amd/F5Flow.cpp',
    'OptiScaler/dlssnr/amd/F5Flow.h',
    'OptiScaler/dlssnr/amd/Foveation.h',
    'OptiScaler/dlssnr/amd/SceneSdr.h',
    'OptiScaler/dlssnr/amd/ResidualStabilizer.h',
    'OptiScaler/dlssnr/amd/PassiveSdr.h',
    'OptiScaler/dlssnr/amd/PresentShaders212.h',
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=root)


tree = git("write-tree", "--missing-ok").strip().decode()
ini = 'OptiScaler/PassStrengthIni.h'
if git('ls-tree', '-z', tree, '--', ini) != b"100644 blob ed0400a0cdb77c458f87c984ef34e3cd3118eabb\t" + ini.encode() + b"\0":
    raise SystemExit("Unreviewed strength codec")
records = git("ls-tree", "-rz", tree, "--", *paths)
# Verify each reviewed 2.1.21 delta, then apply the older checks to the exact parent.
review = runpy.run_path(str(Path(__file__).with_name("timing_review217.py")))
parents = {}
for version in ("223", "COMPAT222", "MENU222", "AUDIT222", "FIXES222", "222", "221"):
    for path, delta in review["REVIEW_" + version].items():
        if not any(path == part or path.startswith(part + "/") for part in paths):
            continue
        before, after, _ = delta
        entry = b"100644 blob " + after.encode() + b"\t" + path.encode() + b"\0"
        if records.count(entry) != 1:
            raise SystemExit("Unreviewed graphics change " + version + " " + path)
        data = parents[path] if path in parents else git("cat-file", "blob", after)
        parents[path] = review["undo"](path, data, delta)
        records = records.replace(entry, entry.replace(after.encode(), before.encode()))

records = review["undo_additions222"](records)

# The 0.1.2 hotfix changes only the completion header inside the pinned core.
# Verify the upstream blob after reversing just our existing strict queue-proof rule,
# then project its one entry back onto the untouched 2.1.19 tree fingerprint.
header = "third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"
blob = git("rev-parse", tree + ":" + header).strip()
raw = git("cat-file", "blob", blob.decode())
for local, upstream in (
    (b"    bool require_proof = false;\n", b""),
    (b"due = !require_proof && fallback_due();", b"due = fallback_due();"),
    (b"void submitted(Wait wait, bool proven_queue = false)", b"void submitted(Wait wait)"),
    (b"            require_proof |= proven_queue;\n", b""),
    (b"child->submitted(wait, proven_queue);", b"child->submitted(wait);"),
):
    if raw.count(local) != 1:
        raise SystemExit("Missing queue completion proof: " + local.decode())
    raw = raw.replace(local, upstream)
if hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != "3c59f38996324e42cc79e01d08eb88f7a1837939":
    raise SystemExit("Mochizuki GPU completion differs from abefa733 + reviewed queue proof")
entry = b"100644 blob " + blob + b"\t" + header.encode() + b"\0"
if records.count(entry) != 1:
    raise SystemExit("Expected one regular GPU completion header")
records = records.replace(entry, entry.replace(blob, b"e90078639c50549151a3fa796624f849615f2fee"))
# Only the host predicate for the edge rule changed. Reverse that exact expression
# and require the original complete header (including all shader strings) byte for byte.
guard = "OptiScaler/dlssnr/amd/GoruntuKoruma.h"
guard_bytes = parents[guard]
guard_id = review["oid"](guard_bytes).encode()
updated = b'        const auto variant = cfg.MochizukiRenoFastVariant.value_or_default();\n        return cfg.MochizukiRenoPassesMode.value_or_default() != 0u &&\n               !cfg.MochizukiRenoFastUseExtrapolation.value_or_default() && (variant == 0u || variant > 4u);'
original = b'        return cfg.MochizukiRenoPassesMode.value_or_default() != 0u &&\n               !cfg.MochizukiRenoFastUseExtrapolation.value_or_default();'
if guard_bytes.count(updated) != 1:
    raise SystemExit("Missing Fast variant halo gate")
restored = guard_bytes.replace(updated, original)
prior = b"1ee217c8eaae4b509e547112e98715af4c8e5148"
if hashlib.sha1(b"blob %d\0" % len(restored) + restored).hexdigest().encode() != prior:
    raise SystemExit("Unexpected change to the 2.1.19 image guard")
guard_entry = b"100644 blob " + guard_id + b"\t" + guard.encode() + b"\0"
assert records.count(guard_entry) == 1
records = records.replace(guard_entry, guard_entry.replace(guard_id, prior))
if hashlib.sha256(records).hexdigest() != expected or git("diff", "--name-only", "--", *paths):
    raise SystemExit("Unexpected change to 2.1.19 graphics, controls, timing or model assets")
print("PASS visual220:", records.count(bytes(1)) - 2, "files match 2.1.19, verified halo gate and GPU completion header")
