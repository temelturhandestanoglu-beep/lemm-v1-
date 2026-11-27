#!/usr/bin/env python3
"""Run actual Vulkan::Create/PrepareSession against controlled ICD and OS boundaries."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
from test_com_init104 import function

ROOT = Path(__file__).resolve().parents[1]


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    path = ROOT / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"
    source = path.read_text()
    manifest = []

    def take(signature, semicolon=False):
        body = function(source, signature)
        manifest.append({"signature": signature, "sha256": hashlib.sha256(body.encode()).hexdigest()})
        return body + (";" if semicolon else "")

    create = take("    void Create(LUID luid, const TestHooks& hooks)")
    if "struct Rdna3AcoSelection" in source:
        rdna = take("    struct Rdna3AcoSelection", True)
        rdna += take("    Rdna3AcoSelection PrepareRdna3Aco()")
        rdna += take("    void ApplyRdna3Aco(const Rdna3AcoSelection& selection)")
    else:
        rdna = take("    void Rdna3Aco()")
    prefix = take("struct NrError : std::runtime_error", True)
    prefix += take("NrError::Kind KindOf(VkResult r)") + take("void VkCheck(VkResult r, const char* what)")
    prefix += take("template <typename T, typename Call> std::vector<T> VkEnumerate(")
    if "bool RetryVulkanCandidate(VkResult result)" in source:
        prefix += take("bool RetryVulkanCandidate(VkResult result)")
    cache = take("std::string UnsupportedReason(LUID luid)") + take("void RememberUnsupported(LUID luid, const char* reason)")
    prepare = take("int32_t PrepareSession(void* context)")
    text = (ROOT / "tests/mochizuki_adapter_selection104.cpp.in").read_text()
    for key, value in (("ERRORS", prefix), ("CREATE", create), ("RDNA", rdna), ("CACHE", cache), ("PREPARE", prepare)):
        text = text.replace("// @" + key + "@", value)
    unit, exe = out / "adapters.cpp", out / "adapters"
    unit.write_text(text)
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined", "-fno-sanitize-recover=all",
               "-I" + str(ROOT), "-I" + str(ROOT / "external/vulkan/include"), str(unit), "-o", str(exe)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    results = [{"case": "compile", "exit_code": build.returncode}]
    if build.returncode:
        print(build.stderr)
    else:
        for case in ("initialization", "driver", "feature", "extension", "host-oom", "device-oom", "device-lost",
                     "no-match-retry", "capability-skip", "deferred-aco-failure", "rdna-failed-no-mode-change",
                     "concurrent-mode", "queue-reselected", "all-failed", "unsupported-cached", "selected-native", "rdna-success",
                     "rdna-binary-skip", "rdna-missing-alias"):
            result = subprocess.run([str(exe), case, str(out / "assets")], capture_output=True, text=True, timeout=20)
            (out / (case + ".log")).write_text(result.stdout + result.stderr)
            results.append({"case": case, "exit_code": result.returncode})
            print(("PASS " if result.returncode == 0 else "FAIL ") + case)
    report = {"production": manifest, "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "binary_features_sha256": hashlib.sha256((ROOT / "third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp").read_bytes()).hexdigest(),
              "cases": results, "scope": "actual Vulkan::Create, enumeration, cache and PrepareSession; ICD/OS/session-lifetime boundaries",
              "gpu_tested": False, "windows_tested": False}
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(any(item["exit_code"] for item in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    raise SystemExit(run(parser.parse_args().out.resolve()))
