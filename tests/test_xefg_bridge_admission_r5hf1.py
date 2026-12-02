#!/usr/bin/env python3
"""Execute the bridge's real missing-guide branch with real XeFG recovery code.

Regression: temporary unavailable guide exports must not retire the local XeFG
provider, bypass its confirmed-Off metadata probe, and blindly Activate on the
next source. The test compiles unchanged production bodies; only D3D/SDK/clock
boundaries are doubles. SetResourceInternal runs through its complete admission
prefix, then records entry to the unexecuted GPU-resource preparation boundary.
No SDK, shader, GPU execution or physical display result is claimed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def block(source, signature, start=0):
    begin = source.index(signature, start)
    end = source.index("{", begin) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[begin:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source_paths = {
        "provider": repo / "OptiScaler/framegen/xefg/XeFG_Dx12.cpp",
        "bridge": repo / "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp",
        "guides": repo / "OptiScaler/dlssnr/amd/PresentExperimental.h",
        "feature": repo / "OptiScaler/framegen/IFGFeature.cpp",
        "feature12": repo / "OptiScaler/framegen/IFGFeature_Dx12.cpp",
        "owned_mutex": repo / "OptiScaler/OwnedMutex.h",
    }
    raw = {name: path.read_text() for name, path in source_paths.items()}
    signatures = (
        "xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(",
        "bool XeFG_Dx12::PresentSafe(",
        "bool XeFG_Dx12::TryDeactivate(",
        "void XeFG_Dx12::Deactivate(",
        "void XeFG_Dx12::Activate(",
        "void XeFG_Dx12::EvaluateState(",
        "void XeFG_Dx12::EvaluateStateUnderLock(",
        "bool XeFG_Dx12::OpenAdmissionSlot(",
        "std::optional<xefg::FrameKey> XeFG_Dx12::BindSourceFrame(",
        "bool XeFG_Dx12::SetResourceForFrame(",
        "bool XeFG_Dx12::SetResource(",
        "bool XeFG_Dx12::SuppressAdmission(",
        "bool XeFG_Dx12::RearmAdmission(",
        "void XeFG_Dx12::BeginPresentAdmission(",
        "void XeFG_Dx12::SkipPresentAdmission(",
    )
    bodies = {signature: block(raw["provider"], signature) for signature in signatures}
    bodies["StartNewFrame"] = block(raw["feature"], "UINT64 IFGFeature::StartNewFrame(").replace(
        "IFGFeature::StartNewFrame(", "XeFG_Dx12::StartNewFrame(", 1)
    bodies["NewFrame"] = block(raw["feature12"], "void IFGFeature_Dx12::NewFrame(").replace(
        "IFGFeature_Dx12::NewFrame(", "XeFG_Dx12::NewFrame(", 1)
    prefix = raw["provider"][raw["provider"].index("bool XeFG_Dx12::SetResourceInternal("):]
    prefix = prefix[:prefix.index("    if (type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor)")]
    bodies["SetResourceInternal admission prefix"] = prefix
    prefix += "    ++resourcePreparationEntries; return true;\n}\n"
    bridge_begin = raw["bridge"].index("        const bool usable = ready ||")
    bridge_owner = block(raw["bridge"], "        if (_fg && State::Instance().activeFgInput", bridge_begin)
    bridge_end = raw["bridge"].index(bridge_owner, bridge_begin) + len(bridge_owner)
    bridge = raw["bridge"][bridge_begin:bridge_end]
    export_body = block(raw["guides"], "    template<class Owner> bool FinishExport(")
    export_begin = raw["guides"].index("enum class GuideExportResult")
    export_types = raw["guides"][export_begin:raw["guides"].index("struct Context;", export_begin)]
    fixture = Path(__file__).with_suffix(".cpp.in").read_text()
    owned_mutex = raw["owned_mutex"][raw["owned_mutex"].index("class OwnedMutex"):]
    unit = (fixture.replace("// @@PRODUCTION_OWNED_MUTEX@@", owned_mutex)
            .replace("// @@PRODUCTION_GUIDE_TYPES@@", export_types)
            .replace("// @@PRODUCTION_FINISH_EXPORT@@", export_body)
            .replace("// @@PRODUCTION_PROVIDER@@", "\n".join(
                body for name, body in bodies.items() if name != "SetResourceInternal admission prefix") + "\n" + prefix)
            .replace("// @@PRODUCTION_BRIDGE@@", bridge))
    cpp, binary = out / "bridge-admission.cpp", out / "bridge-admission"
    cpp.write_text(unit)
    command = ["g++", "-include", "chrono", "-include",
               str(repo / "OptiScaler/framegen/FgWarningLimiter.h"), "-std=c++20", "-O1", "-g", "-pthread", "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", "-I", str(repo), str(cpp), "-o", str(binary)]
    built = subprocess.run(command, text=True, capture_output=True)
    (out / "compile.log").write_text(built.stdout + built.stderr)
    cases = []
    if built.returncode:
        print(built.stderr)
    else:
        for name in ["pending-preserves-context", "pending-burst-one-off", "confirmed-pair-recovery",
                     "stale-export-stays-real", "failed-off-refuses-present", "explicit-off-remains-off",
                     "foreign-owner-defers", "same-thread-reentry-defers"]:
            try:
                result = subprocess.run([str(binary), name], text=True, capture_output=True, timeout=10,
                                        env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
                case = dict(case=name, exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
            except subprocess.TimeoutExpired:
                case = dict(case=name, exit_code=124, stdout="", stderr="test exceeded 10 seconds; possible lock lifetime/deadlock regression\n")
            cases.append(case)
            print(json.dumps(case), flush=True)
    report = dict(
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        compile_command=command, compile_exit=built.returncode, cases=cases,
        production_sha256={name: hashlib.sha256(text.encode()).hexdigest() for name, text in raw.items()},
        extracted_sha256={**{name: hashlib.sha256(body.encode()).hexdigest() for name, body in bodies.items()},
                          "bridge": hashlib.sha256(bridge.encode()).hexdigest(),
                          "OwnedMutex classes": hashlib.sha256(owned_mutex.encode()).hexdigest(),
                          "FinishExport": hashlib.sha256(export_body.encode()).hexdigest()},
        production_unchanged=all(path.read_text() == raw[name] for name, path in source_paths.items()),
        gpu_executed=False, real_sdk_executed=False,
        scope="Real bridge admission, provider state/SDK request transitions, current-frame guide export validation; D3D/SDK API boundaries doubled",
    )
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    raise SystemExit(built.returncode or int(any(case["exit_code"] for case in cases)))


if __name__ == "__main__":
    main()
