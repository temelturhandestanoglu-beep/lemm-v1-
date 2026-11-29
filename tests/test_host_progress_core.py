#!/usr/bin/env python3
"""Observe phases inside exact production core calls at controlled API boundaries.

The progress journal has its own implementation tests. This suite substitutes
only that journal boundary with a phase observer, then executes the unmodified
production call expressions/bodies. It verifies entry before the native call,
one invocation, unchanged results/arguments and restoration before later work.
No Windows SDK, graphics runtime, GPU or physical presentation is executed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def block(text, signature):
    start = text.index(signature)
    end = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def between(text, start, end):
    left = text.index(start)
    return text[left:text.index(end, left)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    root, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "bridge": root / "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp",
        "hooks": root / "OptiScaler/hooks/FG_Hooks.cpp",
        "provider": root / "OptiScaler/framegen/xefg/XeFG_Dx12.cpp",
        "wrapped": root / "OptiScaler/wrapped/wrapped_swapchain.cpp",
    }
    raw = {name: path.read_text() for name, path in paths.items()}
    bridge, hooks, provider = raw["bridge"], raw["hooks"], raw["provider"]
    present = block(hooks, "HRESULT FGHooks::FGPresent(")
    prepare = between(bridge[bridge.index("    _copyWaitRemaining ="):], "    if (!", "    auto dx11Index")
    # Both interop calls above retain their original early returns. The double
    # distinguishes each real preparation call by its method name.
    fragments = {
        "PREPARE": prepare,
        "GUIDES": between(bridge, "            ready = AmdPresentExperimental::Render(",
                          "            AmdPresentExperimental::LegacyFsr::PendingSource = {};")
            if "            ready = AmdPresentExperimental::Render(" in bridge else
            between(bridge, "            ready = Lemmylevni::Diagnostics::HostProgress::Call(",
                    "            AmdPresentExperimental::LegacyFsr::PendingSource = {};"),
        "EVALUATE": between(bridge, "            if (usable ||", "            if (usable &&"),
        "TAGS": between(bridge, "                const bool motionTagged =", "                anrTagsAcceptedThisFrame ="),
        "OVERLAY": block(bridge, "    if (!fgHookedPresenter)"),
        "FG_OVERLAY": between(raw["wrapped"], "        // Draw overlay",
                              "        if (State::Instance().activeFgOutput"),
        "HIDDEN": between(bridge, "        auto realPresentResult =", "\n\n        // Backpressure"),
        "VISIBLE": between(bridge, "    auto result = firstAnrCall(4u", "    if (traceEnabled)"),
        "FORWARD": block(present, "    const auto forwardOriginal = ") + ";",
        "NATIVE": block(present, "        const auto forward = ") + ";",
        "STATUS": between(present, "        const auto query = XeFGProxy::GetLastPresentStatus();",
                          "        const bool attributable ="),
        "SET": block(provider, "xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled("),
        "LOCK": block(provider, "void XeFG_Dx12::EvaluateState("),
    }
    source = Path(__file__).with_name("host_progress_core.cpp.in").read_text()
    for name, fragment in fragments.items():
        source = source.replace("// @" + name + "@", fragment)
    cpp, binary = out / "host-progress-core.cpp", out / "host-progress-core"
    cpp.write_text(source)
    command = ["g++", "-std=c++20", "-O1", "-g", "-pthread", "-I"+str(root/"OptiScaler"), "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", str(cpp), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    rows = []
    if build.returncode:
        print(build.stderr)
    else:
        for case in ("prepare", "guides", "evaluate", "tags", "overlay", "fg-overlay", "hidden", "visible",
                     "native-present", "sdk-status", "sdk-enable", "mutex-acquire"):
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                                 env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
            row = dict(case=case, exit_code=run.returncode, output=run.stdout + run.stderr)
            rows.append(row)
            print(json.dumps(row), flush=True)
    report = dict(compile_exit=build.returncode, compile_command=command, cases=rows,
                  production_sha256={key: hashlib.sha256(value.encode()).hexdigest() for key, value in raw.items()},
                  extracted_sha256={key: hashlib.sha256(value.encode()).hexdigest() for key, value in fragments.items()},
                  source_unchanged=all(path.read_text() == raw[key] for key, path in paths.items()),
                  journal_executed=False, real_sdk_executed=False, gpu_executed=False)
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    raise SystemExit(build.returncode or int(any(row["exit_code"] for row in rows)))


if __name__ == "__main__":
    main()
