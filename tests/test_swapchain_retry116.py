#!/usr/bin/env python3
"""Run the nine real DXGI fallback tails and three real outer wrapped callers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


SOURCES = (
    "OptiScaler/hooks/DxgiFactory_Hooks.cpp",
    "OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp",
    "OptiScaler/wrapped/wrapped_factory.cpp",
)
OPERATIONS = ("CreateSwapChain", "CreateSwapChainForHwnd", "CreateSwapChainForCoreWindow")
CLASSES = ("DxgiFactoryHooks", "DxgiFactoryWrappedCalls", "WrappedIDXGIFactory7")


def extract(source, name):
    """Return the unaltered signature and body of a named factory entry point."""
    start = source.rindex("\n", 0, source.index(name + "(")) + 1
    if not source[start:].startswith("HRESULT "):
        start = source.rindex("\n", 0, start - 1) + 1
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:opening].strip(), source[opening:end]


def fallback(body, index, wrapped):
    # Use the real XeFG/vsync preparation and state writes. Supply the local
    # descriptor copies at the seam before these writes, and select the plain
    # native path in lieu of invoking the external FG and interop providers.
    prep_start = body.index("    // For vsync override" if index == 2
                            else "    if (State::Instance().activeFgOutput == FGOutput::XeFG")
    prep_end = body.index(";", body.index("    State::Instance().realExclusiveFullscreen =", prep_start)) + 1
    tail_start = body.index("    State::Instance().skipDxgiLoadChecks = true;" if index == 2 and wrapped
                            else "    HRESULT result = E_FAIL;", prep_end)
    descriptor = "DXGI_SWAP_CHAIN_DESC" if index == 0 else "DXGI_SWAP_CHAIN_DESC1"
    setup = f"    {descriptor} localDesc{{}};\n    memcpy(&localDesc, pDesc, sizeof(localDesc));\n"
    if index == 1:
        setup += (
            "    DXGI_SWAP_CHAIN_FULLSCREEN_DESC localFullscreenDesc{};\n"
            "    if (pFullscreenDesc != nullptr)\n"
            "        memcpy(&localFullscreenDesc, pFullscreenDesc, sizeof(localFullscreenDesc));\n"
            "    bool firstCall = false;\n"
        )
    elif index == 0 and not wrapped:
        setup += "    bool sizeToWindow = false;\n"
    if index != 2:
        setup += "    HRESULT FGSCResult = E_NOTIMPL;\n"
    return "{\n" + setup + body[prep_start:prep_end] + "\n" + body[tail_start:]


def generate(sources):
    declarations = []
    definitions = []
    for source, klass in zip(sources, CLASSES):
        names = OPERATIONS
        if klass == "DxgiFactoryHooks":
            names += tuple("DLSSG" + name for name in OPERATIONS)
        members = []
        for name in names:
            qualified = klass + "::" + name
            signature, body = extract(source, qualified)
            member = signature.replace(qualified, name)
            if klass == "WrappedIDXGIFactory7":
                members.append(member + ";")
            else:
                members.append("static " + member + ";")
                body = fallback(body, OPERATIONS.index(name.removeprefix("DLSSG")), klass == "DxgiFactoryWrappedCalls")
            definitions.append(signature + "\n" + body)
        if klass == "WrappedIDXGIFactory7":
            members.extend(("IDXGIFactory* _real;", "IDXGIFactory2* _real2;"))
        declarations.append("struct " + klass + " {\n    " + "\n    ".join(members) + "\n};")
    return "\n\n".join(declarations + definitions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ref", help="Read production source from this pinned Git revision.")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sources = [
        subprocess.check_output(["git", "show", f"{args.ref}:{path}"], cwd=args.repo)
        if args.ref else (args.repo / path).read_bytes()
        for path in SOURCES
    ]
    unit = out / "swapchain_retry116.cpp"
    fixture = Path(__file__).with_name("swapchain_retry116.cpp.in").read_text()
    unit.write_text(fixture.replace("// @PRODUCTION@", generate([data.decode() for data in sources])))
    binary = out / "swapchain_retry116"
    compile_command = [
        "c++", "-std=c++20", "-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
        "-fno-pie", "-no-pie", str(unit), "-o", str(binary),
    ]
    build = subprocess.run(compile_command, text=True, capture_output=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    run_command = [str(binary)]
    sanitizer_options = {"ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"}
    run = subprocess.run(run_command, text=True, capture_output=True, timeout=30,
                         env={**os.environ, **sanitizer_options}) if build.returncode == 0 else None
    output = run.stdout + run.stderr if run else ""
    (out / "run.log").write_text(output)
    counts = {result: sum(line.startswith(result + " ") for line in output.splitlines()) for result in ("PASS", "FAIL")}
    (out / "results.json").write_text(json.dumps({
        "revision": args.ref or "working tree",
        "source_sha256": {path: hashlib.sha256(data).hexdigest() for path, data in zip(SOURCES, sources)},
        "compile": compile_command,
        "compile_exit": build.returncode,
        "run": run_command,
        "run_env": sanitizer_options,
        "run_exit": run.returncode if run else None,
        "cases": counts,
    }, indent=2) + "\n")
    print(f"B2 {'pinned ' + args.ref if args.ref else 'working tree'}: "
          f"compile exit={build.returncode}, PASS={counts['PASS']}, FAIL={counts['FAIL']}")
    return build.returncode or run.returncode


if __name__ == "__main__":
    raise SystemExit(main())
