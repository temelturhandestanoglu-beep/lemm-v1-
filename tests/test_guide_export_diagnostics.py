#!/usr/bin/env python3
"""Compare real FinishExport against an optional diagnostic-only proposal.

The unchanged production body always runs as a reference. Real MotionEvidence
and FrameLifecycle validation stay compiled in. Only COM pointer/fence/clock
boundaries are doubles; getters count every call. This does not execute a GPU.
"""
import argparse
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
parser.add_argument("--proposal", type=Path)

args = parser.parse_args()
repo, out = args.repo.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
raw = (repo / "OptiScaler/dlssnr/amd/PresentExperimental.h").read_text()
baseline_path = Path(__file__).with_name("guide_export_baseline_r2.cpp.in")
original = function(baseline_path.read_text(), "    template<class Owner> bool FinishExport(")
candidate_source = args.proposal.read_text() if args.proposal else raw
candidate = function(candidate_source, "    template<class Owner> bool FinishExport(")
has_observer = "GuideExportObservation*" in candidate
reset_start = candidate_source.index("        lastMfgEligible=lastUsesF5=false;lastGuideSafety={};lastGuideFrame={};")
reset_end = candidate_source.index("        if (stopped && !Resume())", reset_start)
frame_reset = candidate_source[reset_start:reset_end]
types = r'''
enum class GuideExportResult { Unobserved, Ready, MissingTextures, MotionRejected, PostRejected, ResourceMismatch };
struct GuideExportObservation {
    LegacyGuideSafety::FrameStamp frame{};
    FrameLifecycle::FrameIdentity estimateCurrent{};
    std::uint64_t observedTick=0;
    GuideExportResult result=GuideExportResult::Unobserved;
    FrameLifecycle::Rejection receiptStatus=FrameLifecycle::Rejection::IdentityMissing;
    bool mainChecked=false,postChecked=false;
    std::uint64_t completed=0,required=0,postCompleted=0,postRequired=0;
};
'''
# Use actual production declarations when available. The contract-shaped fallback
# above allows the old body to compile and fail for the missing observation.
if 'enum class GuideExportResult' in candidate_source:
    start = candidate_source.index('enum class GuideExportResult')
    types = candidate_source[start:candidate_source.index('struct Context;', start)]
unit = r'''
#include "OptiScaler/dlssnr/amd/MotionEvidence.h"
#include "OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using UINT64=std::uint64_t;
UINT64 now=1000;
UINT64 GetTickCount64(){return now;}
template<class T> struct Ptr {
    T* ptr=nullptr; T* Get()const{return ptr;} T* operator->()const{return ptr;}
    explicit operator bool()const{return ptr!=nullptr;} void Reset(){ptr=nullptr;}
};
struct Texture{};struct Queue{};struct Command{};
struct Fence { UINT64 completed=0; mutable unsigned polls=0; UINT64 GetCompletedValue()const{++polls;return completed;} };
namespace AmdPresentExperimental {
// @TYPES@
LegacyGuideSafety::Snapshot guideSafetyReport{};
struct Owner {
    FrameLifecycle::MotionEstimate motionEstimate{};
    LegacyGuideSafety::Decision lastGuideSafety{};
    Ptr<Queue> queue;Ptr<Fence> fence,postFence;Ptr<Command> postCmd;
    UINT64 guideEpoch=2,serial=5,postSerial=9;
    bool postGuides=true,postSubmissionUnconfirmed=false;
    GuideExportObservation lastGuideExport{};
    bool lastMfgEligible=false,lastUsesF5=false;
    LegacyGuideSafety::FrameStamp lastGuideFrame{},submittedGuideFrame{};
    struct {} currentCut;
    void ResetFrameObservation(){
// @FRAME_RESET@
    }
};
struct OriginalGuides {
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    Ptr<Texture> motion,depth;
    bool preparedMotion=true,preparedDepth=true;
// @ORIGINAL@
};
struct CandidateGuides {
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    Ptr<Texture> motion,depth;
    bool preparedMotion=true,preparedDepth=true;
// @CANDIDATE@
};
}
using namespace AmdPresentExperimental;
using namespace FrameLifecycle;
void check(bool okay,const std::string& message){if(!okay)throw std::runtime_error(message);}
struct Trial {
    Texture motion,depth,foreign,converted;
    Queue queue;Command command;Fence fence{5},postFence{9};
    Owner owner;
    LegacyGuideSafety::FrameStamp frame{{1,3},2,5,1920,1080,{12,25,100,3,0}};
    bool postScaled=false;
    Texture* offeredMotion=&motion;Texture* offeredDepth=&depth;
    GuideExportResult expected=GuideExportResult::Ready;
    Rejection expectedReceipt=Rejection::None;
    unsigned expectedMainPolls=1,expectedPostPolls=0;
    Trial(){
        owner.queue={&queue};owner.fence={&fence};owner.postFence={&postFence};owner.postCmd={&command};
        auto& e=owner.motionEstimate;e.current=frame.identity;e.previous=e.current;--e.previous.renderFrameId;e.source=MotionSource::Ffx;
        auto& r=e.motion;r.identity=e.current;r.resource=reinterpret_cast<std::uintptr_t>(&motion);
        r.producerQueue=reinterpret_cast<std::uintptr_t>(&queue);r.completionFence=reinterpret_cast<std::uintptr_t>(&fence);
        r.commandList=reinterpret_cast<std::uintptr_t>(&command);r.completionValue=5;r.resourceGeneration=2;
        r.recordingGeneration=r.descriptorGeneration=5;r.stateKnown=r.submitted=true;r.lifetime=ResourceLifetime::Owned;
    }
    void Configure(const std::string& name){
        auto& e=owner.motionEstimate;auto& r=e.motion;
        if(name=="pending"){fence.completed=4;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerPending;}
        else if(name=="complete"){}
        else if(name=="device-removed"){fence.completed=UINT64_MAX;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::DeviceRemoved;}
        else if(name=="current-frame-mismatch"){++e.current.renderFrameId;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::FrameMismatch;}
        else if(name=="stale-resource"){++r.resourceGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ResourceStale;}
        else if(name=="stale-descriptor"){++r.descriptorGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::DescriptorStale;}
        else if(name=="unsubmitted"){r.submitted=false;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
        else if(name=="no-command-list"){r.commandList=0;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
        else if(name=="F5-confidence-missing"){e.source=MotionSource::F5;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::FrameMismatch;}
        else if(name=="missing-motion"){offeredMotion=nullptr;expected=GuideExportResult::MissingTextures;expectedReceipt=Rejection::ResourceMissing;expectedMainPolls=0;}
        else if(name=="missing-depth"){offeredDepth=nullptr;expected=GuideExportResult::MissingTextures;expectedReceipt=Rejection::ResourceMissing;expectedMainPolls=0;}
        else if(name=="resource-pointer-mismatch"){offeredMotion=&foreign;expected=GuideExportResult::ResourceMismatch;}
        else if(name.starts_with("post-")){
            postScaled=true;offeredMotion=&converted;expectedPostPolls=1;
            if(name=="post-complete"){}
            else if(name=="post-pending"){postFence.completed=8;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::ProducerPending;}
            else if(name=="post-unsubmitted"){owner.postSubmissionUnconfirmed=true;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
            else if(name=="post-removed"){postFence.completed=UINT64_MAX;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::DeviceRemoved;}
            else if(name=="post-main-pending"){fence.completed=4;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerPending;expectedPostPolls=0;}
            else throw std::runtime_error("unknown post case");
        }else throw std::runtime_error("unknown case");
    }
};
int main(int argc,char** argv){try{
    check(argc==2,"case required");std::string name=argv[1];Trial t;t.Configure(name);
    OriginalGuides original;original.submittedFrame=t.frame;original.motion={t.offeredMotion};original.depth={t.offeredDepth};
    CandidateGuides candidate;candidate.submittedFrame=t.frame;candidate.motion={t.offeredMotion};candidate.depth={t.offeredDepth};
    const bool before=original.FinishExport(t.owner,t.postScaled);
    const auto oldMain=t.fence.polls,oldPost=t.postFence.polls;t.fence.polls=t.postFence.polls=0;
    const bool after=// @CALL@;
    check(before==after,"acceptance changed: "+name);
    check(bool(original.motion)==bool(candidate.motion)&&bool(original.depth)==bool(candidate.depth),"texture export changed: "+name);
    check(original.preparedMotion==candidate.preparedMotion&&original.preparedDepth==candidate.preparedDepth,"prepared flags changed: "+name);
    check(original.deliveredMotion.resource==candidate.deliveredMotion.resource&&
          original.deliveredMotion.completionFence==candidate.deliveredMotion.completionFence&&
          original.deliveredMotion.completionValue==candidate.deliveredMotion.completionValue&&
          original.deliveredMotion.descriptorGeneration==candidate.deliveredMotion.descriptorGeneration,
          "delivered receipt changed: "+name);
    check(oldMain==t.fence.polls&&oldPost==t.postFence.polls,"extra fence polls: "+name);
    check(t.fence.polls==t.expectedMainPolls&&t.postFence.polls==t.expectedPostPolls,"short-circuit changed: "+name);
    check(after==(t.expected==GuideExportResult::Ready),"wrong fixture acceptance expectation: "+name);
    // Existing two-argument callers must retain the same behavior and poll count.
    const auto retainedBeforeNull=t.owner.lastGuideExport;
    CandidateGuides withoutObserver;withoutObserver.submittedFrame=t.frame;
    withoutObserver.motion={t.offeredMotion};withoutObserver.depth={t.offeredDepth};
    t.fence.polls=t.postFence.polls=0;
    check(withoutObserver.FinishExport(t.owner,t.postScaled)==before,"observerless acceptance changed: "+name);
    check(t.fence.polls==oldMain&&t.postFence.polls==oldPost,"observerless fence polls changed: "+name);
    check(t.owner.lastGuideExport.observedTick==retainedBeforeNull.observedTick&&
          t.owner.lastGuideExport.result==retainedBeforeNull.result,"observerless call replaced retained observation: "+name);
#if REQUIRE_DIAGNOSTICS
    const auto& d=t.owner.lastGuideExport;
    check(d.observedTick==now,"missing current export observation: "+name);
    check(d.result==t.expected&&d.receiptStatus==t.expectedReceipt,"wrong diagnostic outcome: "+name);
    check(LegacyGuideSafety::SameFrame(d.frame,t.frame)&&d.estimateCurrent==t.owner.motionEstimate.current,
          "observation must keep exact expected and estimated frame identities: "+name);
    check(d.mainChecked==bool(t.expectedMainPolls)&&d.postChecked==bool(t.expectedPostPolls),"invented fence observation: "+name);
    if(d.mainChecked)check(d.completed==t.fence.completed&&d.required==5,"wrong observed main fence pair: "+name);
    if(d.postChecked)check(d.postCompleted==t.postFence.completed&&d.postRequired==9,"wrong observed post fence pair: "+name);
    // The next Frame's per-frame safety reset must not erase this separately owned
    // export observation. It remains explicitly identified as the prior input.
    const auto retained=d;t.owner.ResetFrameObservation();++now;
    check(t.owner.lastGuideExport.observedTick==retained.observedTick&&
          LegacyGuideSafety::SameFrame(t.owner.lastGuideExport.frame,retained.frame),"diagnostic lifetime follows per-frame reset");
#endif
    std::cout<<"{\"case\":\""<<name<<"\",\"accepted\":"<<(after?"true":"false")
             <<",\"main_fence_polls\":"<<t.fence.polls<<",\"post_fence_polls\":"<<t.postFence.polls
             <<",\"equivalent_to_original\":true}"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}}
'''
unit = unit.replace("// @TYPES@", types).replace("// @ORIGINAL@", original).replace("// @CANDIDATE@", candidate).replace("// @FRAME_RESET@", frame_reset)
call = "candidate.FinishExport(t.owner,t.postScaled,&t.owner.lastGuideExport)" if has_observer else "candidate.FinishExport(t.owner,t.postScaled)"
unit = unit.replace("// @CALL@", call)
cpp, binary = out / "actual_finish_export.cpp", out / "actual_finish_export"
cpp.write_text(unit)
command = ["g++", '-include', str(repo/'tests/host_progress_boundary_stub.h'), "-std=c++20", "-O1", "-g", "-pthread", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
           "-fno-pie", "-no-pie", "-DREQUIRE_DIAGNOSTICS=1", "-I", str(repo), str(cpp), "-o", str(binary)]
build = subprocess.run(command, capture_output=True, text=True)
(out / "compile.log").write_text(build.stdout + build.stderr)
names = ["pending", "complete", "device-removed", "current-frame-mismatch", "stale-resource",
         "stale-descriptor", "unsubmitted", "no-command-list", "F5-confidence-missing", "missing-motion", "missing-depth",
         "resource-pointer-mismatch", "post-complete", "post-pending", "post-unsubmitted", "post-removed", "post-main-pending"]
cases = []
if build.returncode:
    print(build.stderr)
else:
    for name in names:
        run = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=10,
                             env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
        result = dict(case=name, exit_code=run.returncode, stdout=run.stdout, stderr=run.stderr)
        cases.append(result)
        print(json.dumps(result), flush=True)
        if not has_observer and run.returncode:
            break
report = dict(compile_command=command, compile_exit=build.returncode, cases=cases,
              baseline_fixture=str(baseline_path.name), baseline_ref="72e931ec1d9e614985c1aebc5025df8a12641616",
              production_body_sha256=hashlib.sha256(original.encode()).hexdigest(),
              frame_reset_body_sha256=hashlib.sha256(frame_reset.encode()).hexdigest(),
              candidate_body_sha256=hashlib.sha256(candidate.encode()).hexdigest(),
              source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
              gpu_executed=False, proposal_only=bool(args.proposal))
(out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
raise SystemExit(build.returncode or int(any(case["exit_code"] for case in cases)))
