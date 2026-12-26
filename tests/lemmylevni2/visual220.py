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
if hashlib.sha256(records).hexdigest() != expected or git("diff", "--name-only", "--", *paths):
    raise SystemExit("Unexpected change to 2.1.19 graphics, controls, timing or model assets")
print("PASS visual220:", records.count(bytes(1)), "pinned files match 2.1.19")
