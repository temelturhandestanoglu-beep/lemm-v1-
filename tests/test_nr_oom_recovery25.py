"""Compile the actual network and geometry admission paths against a controlled allocator, budget and clock."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, help="Save allocation/probe timestamps, execution output and source hashes.")
out = parser.parse_args().out
if out:
    out.mkdir(parents=True, exist_ok=True)

here = Path(__file__).resolve().parent
root = here.parent
runtime = root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"
fixture = here / "nr_oom_recovery25.cpp.in"
src = runtime.read_text()

def between(a, b):
    start = src.index(a)
    return src[start:src.index(b, start)]

parts = {
    "@ERRORS@": between("struct NrError : std::runtime_error", "void Check(HRESULT"),
    "@RECOVERY@": between("    void DiscardRecoveryEvidence(", "    // The VRAM check before"),
    "@STATE@": between("    Hold<NetworkKey> buildHold;", "    // The VRAM check's view"),
    "@INTENT@": between("            s->BeginRecoveryFrame(key,", "\n            if (!s->EnsureNetwork"),
    "@SERVES@": between("    bool Serves(", "    // A finished build"),
    "@HOLDS@": between("struct RecoveryEvidence", "\nstruct Session\n"),
    "@CONSTANTS@": between("constexpr ULONGLONG kOomRetryMs", "// The VRAM check:"),
    "@KEYS@": between("struct Geometry\n{", "// A network and, with the RenoDX"),
    "@ADMIT@": between("    bool VramAdmits(", "    // Passthrough k"),
    "@BUILDFAILED@": between("    void BuildFailed()", "    // The frames' network, taken"),
    "@NORMAL@": between("    bool AdmitNetwork(", "    // True once a network"),
    "@INSTALL@": between("    void Install()", "    // Ordinary admission"),
    "@GUARD@": between("template <class Fn> int32_t Guard(", "int32_t QueryCapabilities"),
    "@ENSURE@": between("    bool EnsureNetwork(", "    // The build for buildKey"),
    "@RETIRE@": between("    void RetireGeometry()", "    // Everything the geometry holds"),
    "@GEOFRAME@": between("            if (!(s->geometry == g))", "\n                {\n                    s->fastTelemetry.Block"),
    "@GEO@": between("    bool MakeGeometry(", "    // The blit a bucket"),
}
code = fixture.read_text()
for key, data in parts.items():
    assert code.count(key) == 1
    code = code.replace(key, data)
with tempfile.TemporaryDirectory() as output:
    test = Path(output) / "recovery.cpp"
    test.write_text(code)
    binary = test.with_suffix("")
    command = ["g++", "-std=c++20", "-g", "-O1", "-pthread", "-no-pie", "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", "-I", str(root), "-I", str(root/'external/vulkan/include'),
               str(test), "-o", str(binary)]
    subprocess.run(command, check=True)
    run = subprocess.run([str(binary), *([str(out / "trace.csv")] if out else [])], capture_output=True, text=True)
    sys.stdout.write(run.stdout)
    sys.stderr.write(run.stderr)
    if out:
        (out / "run.log").write_text(run.stdout + run.stderr)
        files = [runtime, runtime.with_name("VramPressure.h"), fixture, Path(__file__).resolve(),
                 root/'third_party/mochizuki/windows/src/core/nr_owned_build104.hpp']
        receipt = {
            "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
            "command": command,
            "exit_code": run.returncode,
            "real_gpu": False,
            "sha256": {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
        }
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    run.check_returncode()
    print("source SHA-256", hashlib.sha256(runtime.read_bytes()).hexdigest())
