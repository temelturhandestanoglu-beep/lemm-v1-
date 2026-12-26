"""All pre-existing image kernels, model manifest, FG, settings and main guide stages remain pinned."""
from pathlib import Path
import subprocess
import hashlib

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
records = git("ls-tree", "-rz", tree, "--", *paths)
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
if hashlib.sha256(records).hexdigest() != expected or git("diff", "--name-only", "--", *paths):
    raise SystemExit("Unexpected change to 2.1.19 graphics, controls, timing or model assets")
print("PASS visual220:", records.count(bytes(1)) - 1, "files match 2.1.19, 1 GPU completion header matches abefa733 with strict proof")
