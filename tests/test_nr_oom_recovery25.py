"""Compile the actual network and geometry admission paths against a controlled allocator, budget and clock."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shlex
import sys
import tempfile

from test_lmxxf_own_submit import function

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, help="Save allocation/probe timestamps, execution output and source hashes.")
parser.add_argument("--source-ref", help="Extract production bodies and headers from this git commit.")
args = parser.parse_args()
out = args.out.resolve() if args.out else None
if out:
    out.mkdir(parents=True, exist_ok=True)

here = Path(__file__).resolve().parent
root = here.parent
runtime = root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"
fixture = here / "nr_oom_recovery25.cpp.in"
inputs = {}


def production(path):
    relative = str(path.relative_to(root))
    data = (subprocess.check_output(["git", "show", f"{args.source_ref}:{relative}"], cwd=root)
            if args.source_ref else path.read_bytes())
    inputs[relative] = hashlib.sha256(data).hexdigest()
    return data


def statement(source, marker):
    start = source.index(marker)
    return source[start:source.index(";", start) + 1]


def between(a, b, source=None):
    source = src if source is None else source
    start = source.index(a)
    return source[start:source.index(b, start)]


src = production(runtime).decode()
backend = production(root / "OptiScaler/dlssnr/backend/LmxxfBackend.cpp").decode()
present = production(root / "OptiScaler/dlssnr/amd/PresentExperimental.h").decode()
bridge = production(root / "OptiScaler/dlssnr/amd/AmdBridge.cpp").decode()
nr_menu = production(root / "OptiScaler/dlssnr/DlssNr_Menu.cpp").decode()
overlay = production(root / "OptiScaler/menu/menu_common.cpp").decode()
imgui = production(root / "OptiScaler/include/imgui/imgui.cpp").decode()

parts = {
    "@RUNTIME_ERROR@": between("thread_local char g_lastError", "std::wstring DllDirectory()"),
    "@RUNTIME_NOTE@": function(src, "    void NoteError("),
    "@RUNTIME_REMEMBER@": function(src, "    void RememberError("),
    "@NOTE_LIMIT@": statement(src, "constexpr uint32_t kErrorsLogged"),
    "@GET_STATUS@": function(src, "int32_t GetStatus("),
    "@GET_ERROR@": function(src, "int32_t GetLastError("),
    "@CLEAR_ERROR@": statement(src[src.index("job->first_pass_output = s->firstResult;"):], 'SetError("");'),
    "@PREPARE_FRAME@": between("            std::string why;\n            checkedRecoveryFrame",
                               "            // A reduced old runtime"),
    "@PREPARE_ONLY_WAIT@": between("            if (prepareOnly && !s->net.Covers(key))",
                                   "            nr::ColourFrame fastInput;"),
    "@PREPARE_ONLY_READY@": statement(src, "if (prepareOnly) return int32_t(LMXXF_NR_OK)"),
    "@PREPARE_MODEL_EXPORT@": function(src, "int32_t MochizukiNrPrepareModel(void* context,const void* frame)").replace(
        'extern "C" __declspec(dllexport) ', ''),
    "@HOST_MODEL_TASK@": function(backend, "struct LmxxfBackend::ModelPreparation {") + ";",
    "@HOST_MODEL_WORKER@": function(backend, "DWORD WINAPI LmxxfBackend::PrepareModelWorker("),
    "@HOST_PREPARE@": between("    const bool ready=LmvEvidence::Status(LmvEvidence::Site::MochiPrepareModel",
                              "\n}\n\nID3D12Resource* LmxxfBackend::FinishRecord", backend),
    "@HOST_REFRESH@": between("void LmxxfBackend::RefreshRuntimeStatus()",
                              "    if (!Lmxxf() && api->getInfo)", backend) + "}",
    "@PRESR_ACTIVE@": between("    active=nrOwner.Active();mochizuki=active==",
                                          "    if(daniel)daniel->SetActive(", bridge),
    "@HOST_UNAVAILABLE@": function(backend, "    if (frameRc == LMXXF_NR_UNAVAILABLE && !Lmxxf())"),
    "@HOST_STATUS@": "\n".join(function(backend, marker) for marker in (
        "void LmxxfBackend::SetStatus(", "std::string LmxxfBackend::Status(",
        "std::string LmxxfBackend::RuntimeStatus(", "ID3D12Resource* LmxxfBackend::RecordProducer(")),
    "@PRESENT_TARGET@": function(present, "inline bool IsTarget()"),
    "@PRESENT_STATUS@": between("inline std::mutex shownMutex;", "inline void Report(std::string message)", present),
    "@PRESENT_COMPOSE@": between(
        "                const auto memoryWarning =" if "                const auto memoryWarning =" in present else
        'status = std::string("NR without upscaling (")', "\n            } catch", present),
    "@PRESENT_DETAIL@": statement(present, "if (neural && !modified && mochizuki) observationDetail"),
    "@OBSERVE@": between("                    value.detail = detail.c_str();",
                         "                    const auto colourGate", present),
    "@BRIDGE_STATUS@": function(bridge, "std::string Status()"),
    "@BRIDGE_PRESR_WARNING@": (function(bridge, "static std::string PreSrMemoryWarning()")
                              if "static std::string PreSrMemoryWarning()" in bridge else ""),
    "@BRIDGE_WARNING@": (function(bridge, "std::string MochizukiMemoryWarning()")
                        if "std::string MochizukiMemoryWarning()" in bridge else ""),
    "@BRIDGE_GUIDES@": function(bridge, "AmdPresentExperimental::LegacyGuideSafety::Snapshot LegacyGuideStatus()"),
    "@NR_MENU@": statement(nr_menu[nr_menu.index('ScopedCollapsingHeader("Info##mzsection")'):],
                           'ImGui::TextWrapped("%s", DlssNr::AmdBridge::Status().c_str())'),
    "@FPS_OVERLAY@": between("if (overlayType == FpsOverlay_JustFPS)", "if (overlayType >= FpsOverlay_Simple",
                            overlay[overlay.index("std::vector<OverlayLine> lines;"):]),
    "@FPS_DRAW@": statement(overlay, "ImGui::TextUnformatted(line.text.c_str());"),
    "@IMGUI_DISPLAY@": between("namespace\n{\nthread_local ImGui::DisplayTextTranslator",
                               "const char* ImGui::FindRenderedTextEnd(", imgui),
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
    "@GEOFRAME@": between("            if (!(s->geometry == g))", "\n                {"),
    "@GEO@": between("    bool MakeGeometry(", "    // The blit a bucket"),
}
parts.update({
    "@MEMORY_FIELDS@": (statement(src, "    char memoryAdmissionStatus[160]")
                       if "    char memoryAdmissionStatus[160]" in src else ""),
    "@MEMORY_PUBLISH@": ("\n".join(function(src, marker) for marker in (
        "    void PublishMemoryAdmissionStatus(", "    bool ReadMemoryAdmissionStatus("))
        if "    void PublishMemoryAdmissionStatus(" in src else ""),
    "@PREPARE_FLAGS@": (statement(src, "bool memoryAdmissionRefused = false")
                       if "bool memoryAdmissionRefused = false" in src else ""),
    "@PREPARE_END@": (statement(src, "s->PublishMemoryAdmissionStatus(memoryAdmissionRefused")
                     if "s->PublishMemoryAdmissionStatus(memoryAdmissionRefused" in src else ""),
    "@PRESENT_ROUTE@": (statement(present, "if (preparingMochizuki) *preparingMochizuki =")
                       if "if (preparingMochizuki) *preparingMochizuki =" in present else ""),
})
memory_header = root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiMemoryStatus.h"
if "MochizukiMemoryStatus.h" in src:
    parts["@MEMORY_HEADER@"] = f'#include "{memory_header.relative_to(root)}"'
else:
    parts["@MEMORY_HEADER@"] = ""

ui_fixture = here / "nr_oom_recovery25_ui.cpp.in"
code = fixture.read_text().replace("@UI_FIXTURE@", ui_fixture.read_text())
# The real status-line caller now also reads the independent A2 failure flag.
if "XeFgFallback116::" in parts["@FPS_OVERLAY@"]:
    code = '#include "OptiScaler/diagnostics/XeFgFallback116.h"\n' + code
# 1.1.6 G3: and whether final-image XeFG was retired.
if "FinalImageRetire::" in parts["@FPS_OVERLAY@"]:
    code = '#include "OptiScaler/framegen/xefg/XeFGFinalImageRetire.h"\n' + code
for key, data in parts.items():
    assert code.count(key) == 1
    code = code.replace(key, data)
with tempfile.TemporaryDirectory() as output:
    temp = Path(output)
    test = temp / "recovery.cpp"
    test.write_text(code)
    binary = test.with_suffix("")
    include_dirs = (".", "OptiScaler/include", "external/vulkan/include")
    includes = lambda directory: [arg for name in include_dirs for arg in ("-I", str(directory / name))]
    options = ["g++", "-std=c++20", "-pthread"]
    dependency_command = [*options, *includes(root), "-MM", str(test)]
    dependencies = subprocess.check_output(dependency_command, text=True).partition(":")[2].replace("\\\n", "")
    for name in shlex.split(dependencies):
        path = Path(name).resolve()
        if path.is_relative_to(root):
            data = production(path)
            if args.source_ref:
                copy = temp / path.relative_to(root)
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(data)
    # Baseline compilation has only the snapshotted production include files on its include path.
    command = [*options, "-g", "-O1", "-no-pie", "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", *includes(temp if args.source_ref else root), str(test), "-o", str(binary)]
    compile_run = subprocess.run(command, capture_output=True, text=True)
    sys.stderr.write(compile_run.stdout + compile_run.stderr)
    if out:
        (out / "compile.log").write_text(compile_run.stdout + compile_run.stderr)
    compile_run.check_returncode()
    command_run = [str(binary), *([str(out / "trace.csv")] if out else [])]
    run = subprocess.run(command_run, capture_output=True, text=True, timeout=30)
    sys.stdout.write(run.stdout)
    sys.stderr.write(run.stderr)
    if out:
        (out / "run.log").write_text(run.stdout + run.stderr)
        receipt = {
            "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
            "dependency_command": dependency_command,
            "command": command,
            "run": command_run,
            "compile_exit_code": compile_run.returncode,
            "exit_code": run.returncode,
            "source_commit": args.source_ref or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "working_tree_sources": not bool(args.source_ref),
            "real_gpu": False,
            "sha256": inputs,
            "fixture_sha256": {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in (fixture, ui_fixture, Path(__file__).resolve(), here / "test_lmxxf_own_submit.py")},
            "fragment_sha256": {name: hashlib.sha256(value.encode()).hexdigest() for name, value in parts.items()},
        }
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    run.check_returncode()
    print("source SHA-256", inputs[str(runtime.relative_to(root))])
