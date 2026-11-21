#!/usr/bin/env python3
"""Run real DX12 and Vulkan hook probes and the menu's upscaler list on a CPU fixture."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from textwrap import dedent, indent


HERE = Path(__file__).resolve().parent
SCENARIOS = (
    "fsr2-without-discovery",
    "fsr3-without-discovery",
    "fsr2-before-empty-fsr3",
    "fsr3-before-empty-fsr2",
    "fsr3-repeat-empty",
    "fsr2-late-dispatch-failure",
    "fsr3-late-dispatch-failure",
    "vulkan-first-commit-fails",
    "vulkan-success-after-commit",
    "vulkan-preserves-dx12-discovery",
    "vulkan-dispatch-only",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def function(source, signature):
    # Top-level definitions end with a closing brace at column zero.
    start = source.index(f"\n{signature}\n{{") + 1
    return source[start:source.index("\n}", start) + 2]


def fsr_fragments(read):
    state = read("OptiScaler/State.h")
    probes = "\n\n".join(
        function(read(f"OptiScaler/inputs/FSR{version}_Dx12.cpp"), f"void HookFSR{version}Inputs(HMODULE module)")
        for version in (2, 3)
    )
    vulkan_probe = function(read("OptiScaler/inputs/FSR2_Vk.cpp"), "void HookFSR2VkExeInputs()")
    menu = function(read("OptiScaler/menu/menu_common.cpp"),
                    "void MenuCommon::RenderUpscalerStateMessage(RenderMenuContext& ctx)")
    menu_start = menu.index("std::vector<std::string> upscalers;")
    menu_start = menu.rindex("\n", 0, menu_start) + 1
    menu_end = menu.rindex("\n", menu_start, menu.index("auto joined =", menu_start))
    return {
        "STATE_FIELD": re.search(r"^[ \t]*(bool fsrHooks\s*=\s*[^;\n]+;)", state, re.MULTILINE)[1],
        "HOOK_PROBES": probes + "\n\n" + vulkan_probe,
        "MENU_CHOICES": indent(dedent(menu[menu_start:menu_end]).strip(), "    "),
    }


def run(scenarios, name, make_fragments, fixture, caller):
    parser = argparse.ArgumentParser(description=f"Run {name} CPU hook scenarios.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-ref", help="Use production sources from a Git ref for comparison.")
    args = parser.parse_args()
    repo, out = HERE.parents[1], args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def git(*arguments):
        return subprocess.check_output(["git", *arguments], cwd=repo)

    commit = git("rev-parse", "--verify", "--end-of-options", f"{args.source_ref or 'HEAD'}^{{commit}}").decode().strip()
    source_hashes = {}

    def read(path):
        data = git("show", f"{commit}:{path}") if args.source_ref else (repo / path).read_bytes()
        source_hashes[path] = sha256(data)
        return data.decode()

    fragments = make_fragments(read)
    code = fixture.decode()
    for marker, fragment in fragments.items():
        code = code.replace(f"// @{marker}@", fragment)
    cpp, binary = out / f"{name}.cpp", out / f"{name}-test"
    cpp.write_text(code)
    command = [
        "g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
        "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
        "-fno-pie", "-no-pie", str(cpp), "-o", str(binary),
    ]
    built = subprocess.run(command, capture_output=True, text=True, timeout=120)
    (out / "compile.log").write_text(built.stdout + built.stderr)
    # LeakSanitizer cannot inspect processes in the project CPU runner's ptrace environment.
    sanitizer_options = {"LSAN_OPTIONS": "detect_leaks=0"}
    results = []
    if built.returncode:
        print(built.stdout + built.stderr)
    else:
        for scenario in scenarios:
            run_command = [str(binary), scenario]
            result = subprocess.run(run_command, capture_output=True, text=True, timeout=15,
                                    env={**os.environ, **sanitizer_options})
            output = result.stdout + result.stderr
            (out / f"{scenario}.log").write_text(output)
            results.append({"case": scenario, "command": run_command, "exit_code": result.returncode})
            print(f"{'FAIL' if result.returncode else 'PASS'} {scenario}")
            if output:
                print(output, end="")

    passed = sum(result["exit_code"] == 0 for result in results)
    report = {
        "source_commit": commit,
        "source_mode": "git-object" if args.source_ref else "working-tree",
        "production_sha256": source_hashes,
        "extracted_sha256": {name: sha256(fragment.encode()) for name, fragment in fragments.items()},
        "runner_sha256": sha256(Path(caller).read_bytes()),
        "shared_runner_sha256": sha256(Path(__file__).read_bytes()),
        "fixture_sha256": sha256(fixture),
        "generated_sha256": sha256(cpp.read_bytes()),
        "compile_command": command,
        "compile_exit": built.returncode,
        "sanitizer_options": sanitizer_options,
        "cases": results,
        "passed": passed,
        "total": len(scenarios),
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{passed}/{len(scenarios)} scenarios passed, compile exit {built.returncode}")
    return int(passed != len(scenarios))


def main():
    fixture = (HERE / "fsr_hook_status.cpp.in").read_bytes()
    return run(SCENARIOS, "fsr-hook-status", fsr_fragments, fixture, __file__)


if __name__ == "__main__":
    raise SystemExit(main())
