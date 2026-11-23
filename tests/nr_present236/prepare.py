#!/usr/bin/env python3
"""Stage a native Windows queue-discovery regression with exact production code.

The break caught here is losing a native swapchain's real creation queue when
Daniel NR was selected but Daniel FG was not. Both snapshots run the same native
WARP/NeuralHub experiment. No vendor address or private callback is invoked.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


BASELINE_REVISION = "e5292495b9e941674ee9d2f799bceb2d9ad8f08e"
BASELINE_PATHS = (
    "OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp",
    "OptiScaler/framegen/nvngx/DanielSwapchainInterop.h",
    "OptiScaler/hooks/DxgiFactory_Hooks.cpp",
)


def braced(data: bytes, marker: bytes) -> tuple[int, int]:
    if data.count(marker) != 1:
        raise ValueError(f"Expected one production definition: {marker!r}")
    start = data.index(marker)
    cursor = data.index(b"{", start) + 1
    depth = 1
    while depth:
        if cursor >= len(data):
            raise ValueError(f"Unclosed production definition: {marker!r}")
        depth += (data[cursor] == ord("{")) - (data[cursor] == ord("}"))
        cursor += 1
    return start, cursor


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    fixture = Path(__file__).resolve().parent
    if out.exists():
        raise ValueError(f"Refusing reused evidence directory: {out}")
    out.mkdir(parents=True)
    baseline_manifest = json.loads((fixture / "baseline/manifest.json").read_text())
    if baseline_manifest["revision"] != BASELINE_REVISION:
        raise ValueError("Unexpected regression baseline revision")
    pinned_baseline = {row["path"]: row for row in baseline_manifest["files"]}
    files: dict[str, bytes] = {}
    physical_sources: dict[str, str] = {}

    def read(relative: str) -> bytes:
        if relative not in files:
            source = fixture / "baseline" / relative if args.baseline and relative in BASELINE_PATHS else repo / relative
            data = source.read_bytes()
            if args.baseline and relative in BASELINE_PATHS:
                row = pinned_baseline[relative]
                if row["bytes"] != len(data) or row["sha256"] != digest(data):
                    raise ValueError(f"Baseline source differs: {relative}")
            files[relative] = data
            physical_sources[relative] = source.relative_to(repo).as_posix()
        return files[relative]

    generated = (fixture / "probe.cpp.in").read_bytes()
    extracts = []
    for label, relative, marker in (
        ("FACTORY_BIND", "OptiScaler/hooks/DxgiFactory_Hooks.cpp", b"static void BindDanielNativeResult("),
        ("HOST_CALLER", "OptiScaler/framegen/nvngx/DanielRuntime.cpp", b"bool IsHostCaller("),
        ("NR_READY", "OptiScaler/framegen/nvngx/DanielRuntime.cpp", b"bool NrReady()"),
        ("HOST_STARTED", "OptiScaler/framegen/nvngx/DanielRuntime.cpp", b"bool IsStarted()"),
    ):
        data = read(relative)
        begin, end = braced(data, marker)
        body = data[begin:end]
        token = ("@" + label + "@").encode()
        if generated.count(token) != 1:
            raise ValueError(f"Bad template token count: {label}")
        generated = generated.replace(token, body)
        extracts.append(dict(label=label, source=relative, byte_start=begin, byte_end=end,
                             first_line=data[:begin].count(b"\n") + 1,
                             last_line=data[:end].count(b"\n") + 1,
                             bytes=len(body), sha256=digest(body)))

    pending = [
        *BASELINE_PATHS[:2],
        "OptiScaler/framegen/nvngx/DanielRuntime.h",
        "OptiScaler/framegen/nvngx/DanielHostContract.h",
        "OptiScaler/framegen/nvngx/DanielHostScope.cpp",
        "OptiScaler/dlssnr/backend/Selector.cpp",
        "OptiScaler/dlssnr/transport/DanielNrFfxIdentity.cpp",
        "OptiScaler/dlssnr/transport/DanielNrFfxIdentity.rc.in",
    ]
    scanned: set[str] = set()
    while pending:
        relative = pending.pop()
        if relative in scanned:
            continue
        scanned.add(relative)
        data = read(relative)
        if Path(relative).suffix not in (".cpp", ".h", ".hpp", ".inl"):
            continue
        for include in re.findall(rb'^\s*#\s*include\s*[<"]([^>"\r\n]+)[>"]', data, re.M):
            name = include.decode()
            if name in ("pch.h", "Config.h", "State.h"):
                continue
            for candidate in (repo / Path(relative).parent / name, repo / "OptiScaler" / name,
                              repo / "OptiScaler/include" / name):
                if candidate.is_file() and candidate.resolve().is_relative_to(repo):
                    pending.append(candidate.resolve().relative_to(repo).as_posix())
                    break
    inputs = []
    for relative, data in sorted(files.items()):
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        inputs.append(dict(path=relative, source=physical_sources[relative], bytes=len(data), sha256=digest(data)))
    (out / "probe.cpp").write_bytes(generated)
    (out / "pch.h").write_text('''#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <intrin.h>
#include <optional>
#include <string>
#include <format>
#include <cstdio>
void NrPresentObserveLog(const std::string& line);
template<class... Args> void NrPresentLog(const char* format, const Args&... args) {
    const auto line = std::vformat(format, std::make_format_args(args...));
    NrPresentObserveLog(line);
    std::printf("PRODUCT %s\\n", line.c_str());
    std::fflush(stdout);
}
#define LOG_INFO(...) NrPresentLog(__VA_ARGS__)
#define LOG_WARN(...) NrPresentLog(__VA_ARGS__)
#define LOG_ERROR(...) NrPresentLog(__VA_ARGS__)
''')
    (out / "State.h").write_text('''#pragma once
enum class FGNvngxReplacement { Custom, Daniel };
struct State {
    FGNvngxReplacement activeFgNvngx = FGNvngxReplacement::Custom;
    static State& Instance() { static State state; return state; }
};
''')
    (out / "Config.h").write_text('''#pragma once
#include <optional>
#include <string>
struct Config {
    std::optional<std::string> NrBackend;
    static Config* Instance() { static Config config; return &config; }
};
''')
    resource = read("OptiScaler/dlssnr/transport/DanielNrFfxIdentity.rc.in").replace(
        b"@CARRIER_FILENAME@", b"amd_fidelityfx_dx12.dll")
    (out / "carrier.rc").write_bytes(resource)
    revision = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    generated_files = []
    for name in ("probe.cpp", "pch.h", "State.h", "Config.h", "carrier.rc"):
        data = (out / name).read_bytes()
        generated_files.append(dict(path=name, bytes=len(data), sha256=digest(data)))
    manifest = dict(
        schema="nr-present-native-1", revision=revision.stdout.strip(), baseline=args.baseline,
        baseline_revision=BASELINE_REVISION,
        proof_scope="Native swapchain creation queue recovered by exact host's own first-Present callback",
        production_code=["Whole DanielSwapchainInterop.cpp/h unchanged", "Whole Selector.cpp/Kind.h unchanged",
                         "Whole DanielHostScope.cpp and policy unchanged", "Exact factory helper and runtime identity/readiness bodies",
                         "Whole transparently identified production FFX copy carrier"],
        controlled_dependencies=[
            "Minimal Config.NrBackend and State.activeFgNvngx selection storage",
            "Runtime module/start/image-size storage populated only from checked DLL and successful public HostStart",
            "CheckForRealObject returns false for fixture's actual native DXGI/queue endpoints; no proxy is fabricated",
            "SC created and bound before HostStart intentionally forces a missing vendor creation-map entry",
            "Ordinary post-start D3D12CreateDevice/CreateQueue lets vendor attach graphics hooks; target SC never recreated",
            "Empty model index; WARP unsupported compute result preserved",
        ],
        not_covered=["Model inference", "Physical GPU behavior", "Intel FG wrapper", "Full game hook order", "Model availability"],
        inputs=inputs, extractions=extracts, generated=generated_files)
    (out / "input-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    dependencies = sorted({row["source"] for row in inputs} | {
        "tests/nr_present236/prepare.py", "tests/nr_present236/probe.cpp.in",
        "tests/nr_present236/run.ps1", "tests/nr_present236/baseline/manifest.json",
        "tests/nr_present236/.gitattributes", "tests/nr_present236/README.md",
        ".github/workflows/v236-nr-present.yml",
        *("tests/nr_present236/baseline/" + path for path in BASELINE_PATHS)})
    (out / "source-dependency-paths.json").write_text(json.dumps(dependencies, indent=2) + "\n")
    print(json.dumps(dict(output=str(out), baseline=args.baseline, production_files=len(inputs),
                          generated_sha256=digest(generated))))


if __name__ == "__main__":
    main()
