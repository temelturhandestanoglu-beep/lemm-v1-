"""Freeze exact production lifetime bodies and native probe inputs from one Git revision."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

SOURCE = "OptiScaler/dlssnr/amd/PresentExperimental.h"
PROVENANCE = "OptiScaler/telemetry/FrameProvenance.h"
MARKERS = [b"bool WaitForPost(", b"bool WaitForFrame(", b"void TimedOut(",
           b"bool Resume(", b"void ReleaseBackBuffer("]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def extract(raw, marker):
    """Return byte bounds of one function; ignore braces in comments and literals."""
    if raw.count(marker) != 1:
        raise ValueError(f"missing or ambiguous function marker {marker!r}")
    start = raw.index(marker)
    pos, depth, opened = start, 0, False
    while pos < len(raw):
        if raw[pos:pos + 2] == b"//":
            end = raw.find(b"\n", pos + 2)
            pos = len(raw) if end < 0 else end + 1
            continue
        if raw[pos:pos + 2] == b"/*":
            end = raw.find(b"*/", pos + 2)
            if end < 0:
                raise ValueError("unterminated block comment")
            pos = end + 2
            continue
        if raw[pos:pos + 2] == b'R"':
            begin = raw.find(b"(", pos + 2)
            if begin < 0 or begin - pos - 2 > 16:
                raise ValueError("malformed raw string delimiter")
            delimiter = raw[pos + 2:begin]
            ending = b")" + delimiter + b'"'
            end = raw.find(ending, begin + 1)
            if end < 0:
                raise ValueError("unterminated raw string")
            pos = end + len(ending)
            continue
        if raw[pos] in (34, 39):
            quote = raw[pos]
            pos += 1
            while pos < len(raw) and raw[pos] != quote:
                pos += 2 if raw[pos] == 92 else 1
            if pos >= len(raw):
                raise ValueError("unterminated quoted literal")
            pos += 1
            continue
        if raw[pos] == 123:
            depth += 1
            opened = True
        elif raw[pos] == 125:
            if not opened:
                raise ValueError("closing brace before function body")
            depth -= 1
            if depth == 0:
                return start, pos + 1
        pos += 1
    raise ValueError("unterminated function body")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        raise ValueError("an explicit full lowercase commit SHA is required")
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError("output must be absent or empty")

    def git(*argv):
        return subprocess.check_output(["git", "-C", str(args.repo), *argv])

    revision = git("rev-parse", "--verify", args.revision + "^{commit}").decode().strip()
    if revision != args.revision:
        raise ValueError("revision identity mismatch")
    tree = git("rev-parse", revision + "^{tree}").decode().strip()
    sources = {}
    for path in [SOURCE, PROVENANCE]:
        blob = git("rev-parse", revision + ":" + path).decode().strip()
        raw = git("cat-file", "blob", blob)
        if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != blob:
            raise ValueError("Git blob identity mismatch")
        if (args.repo / path).read_bytes() != raw:
            raise ValueError(f"working source differs from pinned commit: {path}")
        sources[path] = dict(blob=blob, raw=raw, sha256=digest(raw), bytes=len(raw))
    source = sources[SOURCE]["raw"]
    ranges, selected = [], []
    for marker in MARKERS:
        start, end = extract(source, marker)
        part = source[start:end]
        selected.append(part)
        ranges.append(dict(name=marker.decode().split("(")[0].split()[-1], source=SOURCE,
                           marker=marker.decode(), start=start, end_exclusive=end,
                           first_line=source[:start].count(b"\n") + 1,
                           last_line=source[:end].count(b"\n") + 1, sha256=digest(part)))
    here = Path(__file__).resolve().parent
    fixtures = ["probe.cpp", "verify.py", "test_oracle.py", "prepare.py", "README.md"]
    for name in fixtures:
        if not (here / name).is_file():
            raise ValueError(f"missing probe fixture: {name}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "production").mkdir()
    (out / "production/PresentExperimental.h").write_bytes(source)
    (out / "production/FrameProvenance.h").write_bytes(sources[PROVENANCE]["raw"])
    (out / "production_methods.inl").write_bytes(b"\n\n".join(selected) + b"\n")
    identity = (f'// Generated source identity, not a claim of native execution.\n'
                f'inline constexpr char kProductionRevision[] = "{revision}";\n'
                f'inline constexpr char kProductionSourceSha256[] = "{digest(source)}";\n')
    (out / "build_identity.h").write_bytes(identity.encode())
    for name in fixtures:
        shutil.copyfile(here / name, out / name)
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            files[path.relative_to(out).as_posix()] = dict(bytes=len(raw), sha256=digest(raw))
    manifest = dict(schema=1, revision=revision, tree=tree, source_sha256=digest(source),
                    source=SOURCE, sources={path: {k: v for k, v in value.items() if k != "raw"}
                                            for path, value in sources.items()},
                    ranges=ranges, files=files, selfExcluded=True,
                    boundaries=dict(real=["production lifetime function bodies", "D3D12 WARP resources and fences",
                                          "Win32 event creation/wait/close", "COM resource references", "FrameProvenance header"],
                                    fixture=["Context shell", "ResetSize fail-fast unused", "real ComPtr lease observer",
                                             "controlled early SetEvent", "queue-gate and copy workload", "log macros"],
                                    fullProductContext=False, privateHost=False, actualGame=False, physicalGpu=False))
    (out / "source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(generated=True, revision=revision, tree=tree, ranges=len(ranges),
                          files=len(files), sourceSha256=digest(source), nativeExecuted=False)))


if __name__ == "__main__":
    main()
