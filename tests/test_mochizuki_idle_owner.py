"""Exercise the actual host lease transfer, cache reset and teardown against a blocked release export."""
import argparse
from pathlib import Path
import subprocess
from test_lmxxf_own_submit import function

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, required=True)
out = parser.parse_args().out.resolve()
out.mkdir(parents=True, exist_ok=True)
source = (root / "OptiScaler/dlssnr/backend/LmxxfBackend.cpp").read_text()
methods = ("TrackIdleQueue", "ClearIdleQueues", "StopIdle", "IdleTick")
implementation = "\n".join(function(source, "LmxxfBackend::" + name + "(") for name in methods)
unit = out / "idle-owner.cpp"
unit.write_text((root / "tests/mochizuki_idle_owner.cpp.in").read_text().replace("// PRODUCTION", implementation))
runtime = (root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
export = function(runtime, 'extern "C" __declspec(dllexport) int32_t MochizukiNrReleaseIdle(')
export_unit = out / "idle-export.cpp"
export_unit.write_text((root / "tests/mochizuki_idle_export.cpp.in").read_text().replace("// PRODUCTION", export))
for name, path in (("idle-export", export_unit), ("idle-owner", unit), ("idle-release", root / "tests/mochizuki_idle_release.cpp")):
    exe = out / name
    subprocess.run(["g++", "-std=c++20", "-pthread", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-I" + str(root),
                    str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], timeout=20, check=True)
    print(name, "passed")
