"""Verify complete source snapshots and extract the selected native bodies as bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
BASE = "OptiScaler/dlssnr/backend/"
REV = "6746634143d6690866a6d5a352a854d1686fe65a"
TOKEN = re.compile(rb'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[{}]', re.S)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compose(out, variant):
    manifest = json.loads((ROOT / "source-manifest.json").read_bytes())
    if manifest["commit"] != REV or manifest["tree"] != "11318b38a2c140f19cbde7fa7dc3504decd0be07":
        raise ValueError("wrong source pin")
    sources = {}
    for path, expected in manifest["files"].items():
        raw = (ROOT / "source" / path).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if expected != dict(bytes=len(raw), sha256=sha(raw), blob=blob):
            raise ValueError("snapshot mismatch: " + path)
        sources[path] = raw
    unit = (ROOT / "native.cpp.in").read_bytes()
    guard = (ROOT / "fixture_cleanup.h").read_bytes()
    unit = unit.replace(b"// @@FixtureCleanup@@", guard)
    boundary = (ROOT / "export_boundary.h").read_bytes()
    boundary_key = b"// @@ExportBoundary@@"
    if unit.count(boundary_key) != 1:
        raise ValueError("template marker mismatch ExportBoundary")
    unit = unit.replace(boundary_key, boundary)
    records = {}
    def insert(tag, path, marker, is_line=False):
        nonlocal unit
        raw = sources[BASE + path]
        match = marker.encode()
        if raw.count(match) != 1:
            raise ValueError("ambiguous source marker " + marker)
        pos = raw.index(match)
        start = raw.rfind(b"\n", 0, pos) + 1
        if is_line:
            end = raw.index(b"\n", pos)
        else:
            brace = raw.index(b"{", pos)
            depth = 0
            for token in TOKEN.finditer(raw, brace):
                if token[0] == b"{":
                    depth += 1
                elif token[0] == b"}":
                    depth -= 1
                    if depth == 0:
                        end = token.end()
                        break
            else:
                raise ValueError("unterminated " + marker)
        body = raw[start:end]
        emitted = body
        mutation = None
        if variant == "omit-host-queue" and tag == "SubmitOwnLists":
            mutation = (b"if (pendingJobInfo.job) TrackIdleQueue(q);", b"/* host queue registration omitted */")
        if variant == "skip-secondary-proof" and tag == "ReleaseIdle":
            mutation = (b"if (!q) return false;", b"if (!q) return false; if (q != s->queue) return true;")
        if mutation:
            if body.count(mutation[0]) != 1:
                raise ValueError("mutation anchor mismatch")
            emitted = body.replace(*mutation)
        key = ("// @@" + tag + "@@").encode()
        if unit.count(key) != 1:
            raise ValueError("template marker mismatch " + tag)
        unit = unit.replace(key, emitted)
        records[tag] = dict(path=BASE + path, start=start, end=end, sha256=sha(body), emitted_sha256=sha(emitted))
    for tag, marker in [("Report", "void Report(Idle::State"), ("Read", "Idle::Snapshot Read() const")]:
        insert(tag, "LmxxfBackend.cpp", marker)
    for name in ("TrackIdleQueue","ClearRuntimeStatus","SetStatus","RetainIdle","IdleTick","SubmitOwnLists"):
        insert(name, "LmxxfBackend.cpp", "LmxxfBackend::" + name + "(")
    runtime = "mochizuki_runtime/MochizukiNrRuntime.cpp"
    insert("ReleaseIdle", runtime, 'extern "C" __declspec(dllexport) int32_t MochizukiNrReleaseIdle(')
    insert("DrainWait", runtime, "constexpr uint32_t kDrainWaitMs =", True)
    unit = unit.replace(b"@VARIANT@", variant.encode()).replace(b"@REV@", REV.encode())
    out.mkdir(parents=True, exist_ok=True)
    for path, raw in sources.items():
        if path.endswith(".h") and not path.endswith("LmxxfBackend.h"):
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    (out / "native.cpp").write_bytes(unit)
    provenance = dict(**manifest, variant=variant, extracted=records, native_sha256=sha(unit))
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--variant", required=True, choices=("good", "omit-host-queue", "skip-secondary-proof"))
    args = parser.parse_args()
    compose(args.out, args.variant)
