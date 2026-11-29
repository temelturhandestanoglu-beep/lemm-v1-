"""Run actual extracted Present, F5, wait and receipt boundaries against the shared recorder."""
import argparse
import json
import subprocess
from pathlib import Path
from test_present_guide_safety import block
from test_f5_preparation_hf6 import source as preparation_fixture

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
names = ("present", "disabled", "f5", "wait", "receipt", "report", "branches", "unattached",
         "daniel-stale", "mochi-stale", "daniel-pool", "mochi-pool", "present-record", "present-submit",
         "presr-record", "presr-submit", "submission-reason", "result-reason", "prep-deferred", "prep-status-throws", "denied",
         "collision", "deadline", "registered", "sample", *(f"prepared{i}" for i in range(4)))
parser = argparse.ArgumentParser()
parser.add_argument("--out", required=True, type=Path)
parser.add_argument("--case",action="append",choices=(*names,"stale_worker","historical_dictionary"))
args=parser.parse_args()
selected=args.case or (*names,"stale_worker","historical_dictionary")
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
source = (TESTS / "fault_evidence/integration.cpp.in").read_text()
fg = (ROOT / "OptiScaler/hooks/FG_Hooks.cpp").read_text()
start = fg.index("    const auto forwardOriginal =")
source = source.replace("// @FORWARD@", fg[start:fg.index("    if (lifecyclePresent", start)])
for marker,name in [("HRESULT FGHooks::hkFGPresent(","NESTED"),("HRESULT FGHooks::hkFGPresent1(","NESTED1")]:
    hook=block(fg,marker)
    branch=hook[hook.index("return ForwardNestedPresent("):hook.index("    const auto& state")].strip()
    source=source.replace("// @"+name+"@",branch)
normal=fg.index("namespace HP=Lemmylevni::Diagnostics::HostProgress;",fg.index("const auto forward = [&] {",fg.index("HRESULT FGHooks::FGPresent(")))
source=source.replace("// @NORMAL@",fg[normal:fg.index("        };",normal)])
operations = (ROOT / "OptiScaler/dlssnr/amd/F5LegacyFlow.cpp").read_text()
start = operations.index("    if (!device ||", operations.index("bool F5LegacyFlow::Init("))
source = source.replace("// @F5@", operations[start:operations.index("    D3D12_DESCRIPTOR_HEAP_DESC", start)])
present = (ROOT / "OptiScaler/dlssnr/amd/PresentExperimental.h").read_text()
source = source.replace("// @SNAPSHOT_WAIT@", block(present, "    UINT64 ObserveSnapshotCompletion("))
source = source.replace("// @PREPARED@",block(present,"        if(preparedInfoValid){"))
file_test=(TESTS/"fault_evidence/file_boundary.inc.in").read_text().replace("// @WRITE@",
    block((ROOT/"OptiScaler/framegen/nvngx/DanielRuntime.cpp").read_text(),"bool WriteAtomic("))
source=source.replace('#include "fault_evidence/file_boundary.inc"',file_test)
bridge=(ROOT/"OptiScaler/dlssnr/amd/AmdBridge.cpp").read_text()
def statement(body,anchor):
    start=body.index(anchor)
    return body[start:body.index(";",start)+1]
for marker,body,anchor in [
    ("PRESENT_RECORD",present,"publicOutputRecorded = result"),
    ("PRESENT_SUBMIT",present,"publicOutputAdmitted=publicOutputAdmitted &&"),
    ("PRESR_RECORD",bridge,"accepted=result&&"),("PRESR_SUBMIT",bridge,"accepted=accepted && ")]:
    source=source.replace("// @"+marker+"@",statement(body,anchor))
a=bridge.index("        if(",bridge.index("observed.phase=NrDiag::Phase::Submit;observed.reason=NrDiag::Reason::SubmissionUnavailable;"))
source=source.replace("// @DANIEL_ALLOW@",bridge[a:bridge.index("        auto* producer=",a)])
gate=bridge.index("bool allow=false,accepted=false;")
source=source.replace("// @MOCHI_ALLOW@",statement(bridge[gate:],"            allow="))
diag=block(bridge,"void PublishFrameDiagnostic(")
source=source.replace("// @PUBLISH@",diag[diag.index("    using R="):diag.index("    try")])
source=source.replace("// @FRAME_DIAGNOSTIC_SCOPE@",block(bridge,"struct FrameDiagnosticScope")+";")
begin=bridge.index("            const auto preparation=runtime->PrepareAsync(input,input.nrEpoch);")
source=source.replace("// @PREPARATION_DECISION@",bridge[begin:bridge.index("            input.danielEncodedSdr",begin)])
begin=bridge.index("        } catch(const std::exception& e)",bridge.index("            Fov::PublishedReport.Publish(report);",begin))
source=source.replace("// @SUBMISSION_CATCH@",bridge[begin:bridge.index("        if(!accepted || !executed)",begin)])
cpp = out / "integration.cpp"
cpp.write_text(source)
run = [str(out / "integration")]
compile_cmd = ["c++", "-std=c++20", "-O1", "-g", "-pthread", "-I"+str(ROOT/"OptiScaler"), str(cpp), "-o", run[0]]
commands = []
def attempt(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    commands.append({"argv": cmd, "exit": p.returncode, "output": p.stdout+p.stderr})
    return p.returncode == 0
compiled = attempt(compile_cmd)
cases = {name: compiled and attempt(run+[name]) for name in names if name in selected}
if "stale_worker" in selected:
    worker_source, allocator = preparation_fixture().split("// @ALLOCATION_HOOK@")
    worker = out / "stale-worker.cpp"
    worker.write_text(worker_source)
    hook = out / "allocator.cpp"
    hook.write_text(allocator)
    worker_bin = out / "stale-worker"
    cases["stale_worker"] = attempt(["c++","-std=c++20","-O1","-pthread","-DHF6_OBSERVE_STALE","-include",
        str(TESTS/"fault_evidence/boundary_observer.h"),"-I"+str(ROOT/"OptiScaler"),str(worker),str(hook),"-o",str(worker_bin)]) and attempt([str(worker_bin),"evidence_stale_worker"])
if "historical_dictionary" in selected:
    cases["historical_dictionary"] = attempt(["python3","-B",str(TESTS/"fault_evidence/historical_sites.py")])
receipt = {"passed": all(cases.values()), "cases": cases, "commands": commands}
(out/"results.json").write_text(json.dumps(receipt, indent=2)+"\n")
if not receipt["passed"]:
    for cmd in commands:
        if cmd["exit"]: print(cmd["output"])
print(cases)
raise SystemExit(int(not receipt["passed"]))
