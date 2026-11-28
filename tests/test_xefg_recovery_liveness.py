#!/usr/bin/env python3
"""Read-only XeFG recovery replay using the existing production-body harness.

The existing admission_state_fixture extracts exact SetSdkEnabled,
OpenAdmissionSlot, BindSourceFrame, SetResourceForFrame, SuppressAdmission,
RearmAdmission and the SetResourceInternal validation/recovery prefix. GPU work
after that prefix remains a successful boundary; no SDK/GPU/display claim.
This extension also executes exact Begin/SkipPresentAdmission and SetResource.
Input time is virtual: the tested production recovery policy has no time gate.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
repo, out = args.repo.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
existing = repo / "tests/xefg_frame_admission_140.py"
tree = ast.parse(existing.read_text())
tree.body = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
namespace = {"__file__": str(existing), "ROOT": repo}
exec(compile(tree, str(existing), "exec"), namespace)
captured = []
namespace["run"] = lambda source, name: captured.append(source)
namespace["admission_state_fixture"]()
source = captured[0]
source = source[:source.rfind("int main(){")]
provider = (repo / "OptiScaler/framegen/xefg/XeFG_Dx12.cpp").read_text()
added = {name: function(provider, signature) for name, signature in {
    "SetResource": "bool XeFG_Dx12::SetResource(",
    "BeginPresentAdmission": "void XeFG_Dx12::BeginPresentAdmission(",
    "SkipPresentAdmission": "void XeFG_Dx12::SkipPresentAdmission(",
}.items()}
source = source.replace("bool SetResource(Dx12Resource* r){return SetResourceInternal(r);}",
    "bool SetResource(Dx12Resource*); void BeginPresentAdmission(); void SkipPresentAdmission();")
source += "\n" + "\n".join(added.values()) + r'''
#include <iostream>
#include <string>
#include <stdexcept>
void check(bool value,const char* message){if(!value)throw std::runtime_error(message);}
void gap(XeFG_Dx12& fg,unsigned count){
    // FinalImageFrameGen calls StartNewFrame only for usable guides. A missing
    // guide source therefore exercises the real no-advance Begin/Skip policy.
    const auto serial=fg._frameCount;
    for(unsigned i=0;i<count;++i){fg.BeginPresentAdmission();fg.SkipPresentAdmission();}
    check(fg._frameCount==serial,"missing guide cannot fabricate a source frame");
}
std::pair<bool,bool> pair(XeFG_Dx12& fg,std::uint64_t serial,unsigned depthWidth=1920){
    fg._frameCount=serial; // StartNewFrame boundary; the production timing gate is absent.
    auto key=fg.BindSourceFrame(serial,static_cast<unsigned>(serial));
    check(bool(key),"fresh source should bind");
    static Resource texture;
    Dx12Resource resource;resource.resource=&texture;resource.type=FG_ResourceType::Velocity;
    bool motion=fg.SetResourceForFrame(*key,&resource);
    resource.type=FG_ResourceType::Depth;resource.width=depthWidth;
    bool depth=fg.SetResourceForFrame(*key,&resource);
    return {motion,depth};
}
int main(int argc,char** argv){try{
    check(argc==2,"case required");const std::string mode=argv[1];
    XeFG_Dx12 fg;check(fg.SuppressAdmission(),"initial confirmed Off");
    check(fg._admissionSuppressed && XeFGProxy::calls==1,"initial suppression");
    unsigned admitted=0,probes=0,missing=0;
    if(mode=="long-gaps"){
        gap(fg,4700);missing+=4700;
        check(fg._probeCompleteSerial==0 && XeFGProxy::calls==1,"no fabricated probe while absent");
        auto result=pair(fg,2);check(!result.first && !result.second,"probe is not resource admission");++probes;
        check(fg._probeCompleteSerial==2,"complete metadata probe");
        gap(fg,4700);missing+=4700;
        check(fg._probeCompleteSerial==2 && fg._suppressedThrough==1 && XeFGProxy::calls==1,
              "long missing-source gap preserves completed probe and Off");
        result=pair(fg,3);check(result.first && result.second,"next usable source rearms");++admitted;
    }else if(mode=="continuous-ready-47hz"){
        for(unsigned serial=2;serial<=4701;++serial){
            const auto result=pair(fg,serial);
            if(serial==2){check(!result.first&&!result.second,"one probe source");fg.SkipPresentAdmission();++probes;}
            else{check(result.first&&result.second,"continuous fresh sources remain admitted");++admitted;}
        }
        check(XeFGProxy::calls==2,"continuous sources need exactly Off and On");
    }else if(mode=="mismatch-then-valid"){
        for(unsigned serial=2;serial<=471;++serial){
            auto result=pair(fg,serial,1280);check(!result.first&&!result.second,"mismatched dimensions stay Off");
            fg.SkipPresentAdmission();check(!fg._probeCompleteSerial,"mismatch cannot seed recovery");
        }
        auto result=pair(fg,472);check(!result.first&&!result.second,"valid pair is probe");++probes;
        gap(fg,47);missing+=47;
        result=pair(fg,473);check(result.first&&result.second,"valid future source rearms after invalid history");++admitted;
    }else if(mode=="deferred-display-lease"){
        auto result=pair(fg,2);check(!result.first&&!result.second,"probe");++probes;
        {
            xefg::GenerationAccess::Lease lease(&fg._generationAccess,xefg::GenerationAccess::Operation::Display);
            check(bool(lease),"display owns bounded SDK access");fg._frameCount=3;
            check(!fg.BindSourceFrame(3,3),"cannot change SDK during active display");
            check(!fg._admissionFailed && !fg._interpolationFailed && fg._probeCompleteSerial==2,
                  "deferred rearm preserves retry and probe");
        }
        result=pair(fg,3);check(result.first&&result.second,"same fresh source retries after lease release");++admitted;
    }else if(mode=="isolated-ready-sources"){
        // Every third usable source follows an explicitly missing real input.
        // No display continuity claim; this only checks admission cannot latch.
        for(unsigned cycle=0;cycle<100;++cycle){
            if(cycle)check(fg.SuppressAdmission(),"resuppress on missing source");
            gap(fg,47);missing+=47;
            const auto serial=fg._frameCount+1;
            auto result=pair(fg,serial);check(!result.first&&!result.second,"isolated metadata probe");++probes;
            gap(fg,47);missing+=47;
            result=pair(fg,serial+1);check(result.first&&result.second,"following isolated source rearms");++admitted;
        }
        check(XeFGProxy::calls==200,"bounded repeat Off/On transitions");
    }else throw std::runtime_error("unknown case");
    check(!fg._admissionSuppressed&&!fg._admissionFailed&&!fg._interpolationFailed,"no recovery latch");
    check(fg._sdkGeneration==XeFG_Dx12::SdkGeneration::On,"successful rearm acknowledged On");
    std::cout<<"{\"case\":\""<<mode<<"\",\"admitted_sources\":"<<admitted<<",\"probe_sources\":"<<probes
             <<",\"missing_sources\":"<<missing<<",\"sdk_transitions\":"<<XeFGProxy::calls
             <<",\"input_cadence_hz\":47,\"virtual_time\":true,\"sdk_gpu_boundary_executed\":false}"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}}
'''
unit, binary = out / "actual_recovery.cpp", out / "actual_recovery"
unit.write_text(source)
command = ["g++", "-std=c++20", "-O1", "-g", "-pthread", "-fsanitize=address,undefined",
           "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", "-I", str(repo), str(unit), "-o", str(binary)]
build = subprocess.run(command, capture_output=True, text=True)
(out / "compile.log").write_text(build.stdout + build.stderr)
cases = []
if not build.returncode:
    for name in ["long-gaps", "continuous-ready-47hz", "mismatch-then-valid", "deferred-display-lease", "isolated-ready-sources"]:
        run = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=10,
                             env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
        result = dict(case=name, exit_code=run.returncode, stdout=run.stdout, stderr=run.stderr)
        cases.append(result)
        print(json.dumps(result), flush=True)
else:
    print(build.stderr)
report = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
              production_sha256=hashlib.sha256(provider.encode()).hexdigest(),
              existing_harness_sha256=hashlib.sha256(existing.read_bytes()).hexdigest(),
              added_production_bodies_sha256={key: hashlib.sha256(body.encode()).hexdigest() for key, body in added.items()},
              compile_command=command, compile_exit=build.returncode, cases=cases,
              limitations="Exact production recovery/validation bodies; StartNewFrame increment and post-validation GPU acceptance are controlled boundaries. Virtual 47 Hz; no physical GPU, SDK execution or display result.")
(out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
raise SystemExit(build.returncode or int(any(case["exit_code"] for case in cases)))
