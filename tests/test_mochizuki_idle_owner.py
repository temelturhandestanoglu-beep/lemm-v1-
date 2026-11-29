"""Exercise the actual host lease transfer, cache reset and teardown against a blocked release export."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from test_mochizuki_storage_roots20 import compose
from test_lmxxf_own_submit import function

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, required=True)
out = parser.parse_args().out.resolve()
out.mkdir(parents=True, exist_ok=True)
source = (root / "OptiScaler/dlssnr/backend/LmxxfBackend.cpp").read_text()
methods = ("TrackIdleQueue", "ClearIdleQueues", "StopIdle", "RetainIdle", "IdleTick", "ClearRuntimeStatus", "SetStatus", "Status", "RuntimeStatus", "Shutdown", "~LmxxfBackend")
implementation = "\n".join(function(source, "LmxxfBackend::" + name + "(") for name in methods)
unit = out / "idle-owner.cpp"
unit.write_text((root / "tests/mochizuki_idle_owner.cpp.in").read_text()
                .replace("// PRODUCTION", implementation)
                .replace("// SNAPSHOT_REPORT",function(source,"void Report(Idle::State"))
                .replace("// SNAPSHOT_READ",function(source,"Idle::Snapshot Read() const"))
                .replace("// POLICY_WORD",function(source,"uint64_t PolicyWord()const"))
                .replace("// PUBLISH",function(source,"void Publish(bool enabled, bool release)")))
runtime = (root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
export = function(runtime, 'extern "C" __declspec(dllexport) int32_t MochizukiNrReleaseIdle(')
export_unit = out / "idle-export.cpp"
export_unit.write_text((root / "tests/mochizuki_idle_export.cpp.in").read_text()
                       .replace("// PRODUCTION", export)
                       .replace("// IN_FLIGHT", function(runtime,"VkResult WaitInFlight("))
                       .replace("// VK_IDLE", function(runtime,"VkResult VulkanIdle(")))
for name, path in (("idle-export", export_unit), ("idle-owner", unit), ("idle-release", root / "tests/mochizuki_idle_release.cpp")):
    exe = out / name
    subprocess.run(["g++", "-std=c++20", "-pthread", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-I" + str(root),
                    str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], timeout=20, check=True)
    print(name, "passed")
    if name=="idle-owner":
        for case in ("publish-nonblocking","scoped-policy","oom-released","oom-retained","oom-shutdown","oom-shutdown-released","oom-destructor"):
            subprocess.run([str(exe),case],timeout=20,check=True)
            print(case, "passed")

# Reuse the existing host Create/Prepare fixture and run both real callers.
resume = out / "idle-resume.cpp"
resume.write_text(compose())
resume_exe = out / "idle-resume"
subprocess.run(["g++", "-std=c++20", "-pthread", "-O1", "-g", "-fsanitize=address,undefined",
                "-fno-omit-frame-pointer", "-DTEST_IDLE_RESUME", "-I" + str(root), "-I" + str(root / "OptiScaler"),
                "-I" + str(root / "OptiScaler/dlssnr/backend"),
                "-I" + str(root / "external/nlohmann"), str(resume), "-o", str(resume_exe)], check=True)
with tempfile.TemporaryDirectory(dir=out) as scratch:
    subprocess.run([str(resume_exe), str(Path(scratch) / "game-root"), "idle-resume"], timeout=20, check=True)
