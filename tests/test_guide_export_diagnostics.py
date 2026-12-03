#!/usr/bin/env python3
"""Compare real FinishExport against an optional diagnostic-only proposal.

The frozen pre-diagnostic body runs as a reference for stable timelines. Real MotionEvidence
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
parser.add_argument("--hf4", action="store_true")
parser.add_argument("--post-review", action="store_true")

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
#if !HAS_PINNED_COMPLETION
struct TestCompletion {
    FrameLifecycle::FrameIdentity identity{};
    std::uintptr_t queue=0,fence=0,list=0;
    std::uint64_t serial=0,epoch=0,value=0;std::uintptr_t depthResource=0;
};
#else
using TestCompletion=MotionEvidence::Completion;
#endif
// @TYPES@
#if !HAS_POST_PROOF
struct PostGuideSubmission {LegacyGuideSafety::FrameStamp frame{};std::uintptr_t queue=0,list=0,fence=0,motion=0,depth=0;std::uint64_t serial=0;bool native=false;};
#endif
LegacyGuideSafety::Snapshot guideSafetyReport{};
struct Owner {
    FrameLifecycle::MotionEstimate motionEstimate{};
    LegacyGuideSafety::Decision lastGuideSafety{};
    Ptr<Queue> queue;Ptr<Fence> fence,postFence;Ptr<Command> postCmd;
    PostGuideSubmission postGuideSubmission{};TestCompletion guideCompletion{};Ptr<Texture> lastExportedMotion,lastExportedDepth;
    UINT64 guideEpoch=2,serial=5,postSerial=9;
    bool postGuides=true,postSubmissionUnconfirmed=false,snapshotRecorded=false;
    GuideExportObservation lastGuideExport{};
    bool lastMfgEligible=false,lastUsesF5=false;
    LegacyGuideSafety::FrameStamp lastGuideFrame{},submittedGuideFrame{};
    struct {} currentCut;
    bool lastFlowValid=false;LegacyGuideSafety::FrameStamp previousGuideInput{};FrameLifecycle::FrameIdentity lastSubmittedIdentity{};
    void Proof(bool proven){using namespace FrameLifecycle;
        // @PROOF_REJECTION@
    }
    void ResetFrameObservation(){
// @FRAME_RESET@
    }
};
struct OriginalGuides {
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    Ptr<Texture> motion,depth,resetOnlyMotion,resetOnlyDepth;
    bool preparedMotion=true,preparedDepth=true,nativeGuideLayout=false;
// @ORIGINAL@
};
struct CandidateGuides {
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    Ptr<Texture> motion,depth,resetOnlyMotion,resetOnlyDepth;
    bool preparedMotion=true,preparedDepth=true,nativeGuideLayout=false;
// @CANDIDATE@
};
}
using namespace AmdPresentExperimental;
using namespace FrameLifecycle;
void check(bool okay,const std::string& message){if(!okay)throw std::runtime_error(message);}
struct Trial {
    Texture motion,depth,foreign,converted,convertedDepth;
    Queue queue;Command command;Fence fence{5},producerFence{5},postFence{9};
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
        else if(name=="split-completed-nr-pending"){fence.completed=4;r.completionFence=reinterpret_cast<std::uintptr_t>(&producerFence);}
        else if(name=="pending-at-cut-late-at-export"){expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerPending;}
        else if(name=="device-removed"){fence.completed=UINT64_MAX;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::DeviceRemoved;}
        else if(name=="current-frame-mismatch"){++e.current.renderFrameId;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::FrameMismatch;}
        else if(name=="session-generation"){++r.identity.sessionGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::GenerationMismatch;}
        else if(name=="swap-generation"){++r.identity.swapchainGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::GenerationMismatch;}
        else if(name=="stale-resource"){++r.resourceGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ResourceStale;}
        else if(name=="stale-descriptor"){++r.descriptorGeneration;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::DescriptorStale;}
        else if(name=="unsubmitted"){r.submitted=false;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
        else if(name=="no-command-list"){r.commandList=0;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
        else if(name=="F5-confidence-missing"){e.source=MotionSource::F5;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::FrameMismatch;}
        else if(name=="missing-motion"){offeredMotion=nullptr;expected=GuideExportResult::MissingTextures;expectedReceipt=Rejection::ResourceMissing;expectedMainPolls=0;}
        else if(name=="missing-depth"){offeredDepth=nullptr;expected=GuideExportResult::MissingTextures;expectedReceipt=Rejection::ResourceMissing;expectedMainPolls=0;}
        else if(name=="resource-pointer-mismatch"){offeredMotion=&foreign;expected=GuideExportResult::ResourceMismatch;}
        else if(name.starts_with("review-")){
            postScaled=name.starts_with("review-full-");
            if(postScaled){offeredMotion=&converted;offeredDepth=&convertedDepth;}
            owner.snapshotRecorded=name.starts_with("review-snapshot-");
            if(name.ends_with("-pending"))postFence.completed=8;
            if(name.ends_with("-removed"))postFence.completed=UINT64_MAX;
            if(name.ends_with("-foreign-motion"))offeredMotion=&motion;
            if(name.ends_with("-foreign-depth"))offeredDepth=&foreign;
        }else if(name.starts_with("post-")){
            postScaled=true;offeredMotion=&converted;offeredDepth=&convertedDepth;expectedPostPolls=1;
            if(name=="post-complete"){}
            else if(name=="post-pending"){postFence.completed=8;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::ProducerPending;}
            else if(name=="post-unsubmitted"){expectedPostPolls=0;owner.postSubmissionUnconfirmed=true;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::ProducerUnsubmitted;}
            else if(name=="post-removed"){postFence.completed=UINT64_MAX;expected=GuideExportResult::PostRejected;expectedReceipt=Rejection::DeviceRemoved;}
            else if(name=="post-main-pending"){fence.completed=4;expected=GuideExportResult::MotionRejected;expectedReceipt=Rejection::ProducerPending;expectedPostPolls=0;}
            else throw std::runtime_error("unknown post case");
        }else throw std::runtime_error("unknown case");
    }
};
int main(int argc,char** argv){try{
#if REQUIRE_DIAGNOSTICS && HF6_FAULT_EVIDENCE
    FixtureEvidence::Install();
#endif
    check(argc==2,"case required");std::string name=argv[1];Trial t;
#if HF6_FAULT_EVIDENCE
    if(name=="unsubmitted-without-history" || name=="warming-without-history"){
        t.owner.lastGuideFrame=t.frame;bool warm=name=="warming-without-history";t.owner.Proof(warm);
        FixtureEvidence::FE::Snapshot s{};check(FixtureEvidence::FE::ReadSnapshot(s),"missing proof");bool found=false;
        for(auto& x:s.history)if(x.committed && x.record.site==LmvEvidence::Site::GuideProofDecision){
            auto d=x.record.details;found=true;check(!(d.valid&d.Expected) && (d.valid&d.Observed) && d.observed==t.frame.serial,"invented previous serial");
            check(x.record.outcome==(warm?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed),"wrong producer disposition");
        }check(found && !t.fence.polls && !t.postFence.polls,"missing proof or additional read");return 0;
    }
#endif
    t.Configure(name);
    OriginalGuides original;original.submittedFrame=t.frame;original.motion={t.offeredMotion};original.depth={t.offeredDepth};
    CandidateGuides candidate;candidate.submittedFrame=t.frame;candidate.motion={t.offeredMotion};candidate.depth={t.offeredDepth};
    const bool before=original.FinishExport(t.owner,t.postScaled);
    const auto oldMain=t.fence.polls,oldPost=t.postFence.polls;t.fence.polls=t.postFence.polls=0;
    const auto& receipt=t.owner.motionEstimate.motion;
    t.owner.guideCompletion={t.frame.identity,reinterpret_cast<std::uintptr_t>(&t.queue),receipt.completionFence,
        receipt.commandList,5,2,name=="split-completed-nr-pending"?t.producerFence.completed:name=="pending-at-cut-late-at-export"?4:t.fence.completed,reinterpret_cast<std::uintptr_t>(&t.depth)};
    candidate.nativeGuideLayout=name.starts_with("review-original-") || name.starts_with("review-snapshot-");
    auto& post=t.owner.postGuideSubmission;
    post={t.frame,reinterpret_cast<std::uintptr_t>(&t.queue),reinterpret_cast<std::uintptr_t>(&t.command),
        reinterpret_cast<std::uintptr_t>(&t.postFence),reinterpret_cast<std::uintptr_t>(t.postScaled || t.owner.snapshotRecorded?&t.converted:&t.motion),
        reinterpret_cast<std::uintptr_t>(t.postScaled || t.owner.snapshotRecorded?&t.convertedDepth:&t.depth),
        9,candidate.nativeGuideLayout};
    if(name.ends_with("-wrong-frame"))++post.frame.identity.renderFrameId;
    if(name.ends_with("-wrong-epoch"))++post.frame.epoch;
    if(name.ends_with("-wrong-queue"))++post.queue;
    if(name.ends_with("-wrong-fence"))++post.fence;
    if(name.ends_with("-wrong-list"))++post.list;
    if(name.ends_with("-wrong-serial"))++post.serial;
    const bool after=// @CALL@;
#if HF6_FAULT_EVIDENCE
    if(name=="review-snapshot-removed" || name=="session-generation" || name=="swap-generation" ||
       name=="stale-resource" || name=="stale-descriptor"){
        namespace FE=FixtureEvidence::FE;FE::Snapshot s;check(FE::ReadSnapshot(s),"missing snapshot");bool found=false;
        for(auto& x:s.history)if(x.committed && x.record.site==FE::SiteId::GuideExportDecision){
            found=true;auto d=x.record.details;check((d.valid&d.Observed)!=0,"missing observed");
            if(name=="review-snapshot-removed")check(!(d.valid&d.Expected) && d.observed==UINT64_MAX,"invented independent target");
            else{
                uint64_t expected=name=="session-generation"?t.frame.identity.sessionGeneration:
                    name=="swap-generation"?t.frame.identity.swapchainGeneration:name=="stale-resource"?t.owner.guideEpoch:t.owner.serial;
                check((d.valid&d.Expected) && d.expected==expected && d.observed==expected+1,"wrong rejected generation pair");
            }
        }
        check(found,"missing rejection");
        check(t.fence.polls==0 && t.postFence.polls==(name=="review-snapshot-removed"),"new GPU reads");
    }
#endif
    if(name.starts_with("review-")){
        const bool expect=name.ends_with("-complete") || name=="review-snapshot-pending";
        check(after==expect,"wrong post producer admission: "+name);
        if(after && !t.owner.snapshotRecorded)check(candidate.deliveredMotion.completionFence==
            reinterpret_cast<std::uintptr_t>(&t.postFence),"issued old main fence as last state-restoring producer");
        if(!after)check(!candidate.motion && !candidate.depth,"wrong resources survived rejection");
        return 0;
    }
    if(name=="split-completed-nr-pending" || name=="pending-at-cut-late-at-export"){
        check(after==(t.expected==GuideExportResult::Ready),"guide snapshot export must follow its current readback observation: "+name);
        check(t.fence.polls==0,"export re-polled full frame completion");
        return 0;
    }
    check(before==after,"acceptance changed: "+name);
    check(bool(original.motion)==bool(candidate.motion)&&bool(original.depth)==bool(candidate.depth),"texture export changed: "+name);
    check(original.preparedMotion==candidate.preparedMotion&&original.preparedDepth==candidate.preparedDepth,"prepared flags changed: "+name);
    check(name=="post-unsubmitted" || (original.deliveredMotion.resource==candidate.deliveredMotion.resource&&
          original.deliveredMotion.completionFence==candidate.deliveredMotion.completionFence&&
          original.deliveredMotion.completionValue==candidate.deliveredMotion.completionValue&&
          original.deliveredMotion.descriptorGeneration==candidate.deliveredMotion.descriptorGeneration),
          "delivered receipt changed: "+name);
    check(t.fence.polls==0&&(name=="post-unsubmitted"?0:oldPost)==t.postFence.polls,"export must use the stored main completion: "+name);
    check(oldMain==t.expectedMainPolls&&t.postFence.polls==t.expectedPostPolls,"short-circuit changed: "+name);
    check(after==(t.expected==GuideExportResult::Ready),"wrong fixture acceptance expectation: "+name);
    // Existing two-argument callers must retain the same behavior and poll count.
    const auto retainedBeforeNull=t.owner.lastGuideExport;
    CandidateGuides withoutObserver;withoutObserver.submittedFrame=t.frame;
    withoutObserver.motion={t.offeredMotion};withoutObserver.depth={t.offeredDepth};
    t.fence.polls=t.postFence.polls=0;
    check(withoutObserver.FinishExport(t.owner,t.postScaled)==before,"observerless acceptance changed: "+name);
    check(t.fence.polls==0&&t.postFence.polls==(name=="post-unsubmitted"?0:oldPost),"observerless fence polls changed: "+name);
    check(t.owner.lastGuideExport.observedTick==retainedBeforeNull.observedTick&&
          t.owner.lastGuideExport.result==retainedBeforeNull.result,"observerless call replaced retained observation: "+name);
#if REQUIRE_DIAGNOSTICS
    const auto& d=t.owner.lastGuideExport;
#if HF6_FAULT_EVIDENCE
    if(name=="current-frame-mismatch" || name=="pending"){
        namespace FE=Lemmylevni::Diagnostics::FaultEvidence;
        FE::Snapshot snap{};check(FE::ReadSnapshot(snap),"missing recorder snapshot");bool found=false;
        for(const auto& slot:snap.history)if(slot.committed && slot.record.site==FE::SiteId::GuideExportDecision){
            found=true;check(slot.record.details.detail==unsigned(t.expectedReceipt),"incorrect recorder rejection");
            check(slot.record.outcome==(name=="pending"?FE::Outcome::Deferred:FE::Outcome::Failed),"incorrect pending/error classification");
        }
        check(found,"missing real rejection observation");
    }
#endif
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
proof=function(raw,"    void PublishGuideEstimate(")
unit=unit.replace("// @PROOF_REJECTION@",proof[proof.index("        if(proven)"):proof.index("        auto& e=motionEstimate")])
unit = unit.replace("// @TYPES@", types).replace("// @ORIGINAL@", original).replace("// @CANDIDATE@", candidate).replace("// @FRAME_RESET@", frame_reset)
call = "candidate.FinishExport(t.owner,t.postScaled,&t.owner.lastGuideExport)" if has_observer else "candidate.FinishExport(t.owner,t.postScaled)"
unit = unit.replace("// @CALL@", call)
cpp, binary = out / "actual_finish_export.cpp", out / "actual_finish_export"
cpp.write_text(unit)
command = ["g++", '-include', str(repo/'tests/host_progress_boundary_stub.h'), "-std=c++20", "-O1", "-g", "-pthread", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
           "-fno-pie", "-no-pie", "-DREQUIRE_DIAGNOSTICS=1", "-DHAS_POST_PROOF="+str(int("struct PostGuideSubmission" in types)), "-DHAS_PINNED_COMPLETION="+str(int("struct Completion {" in (repo/"OptiScaler/dlssnr/amd/MotionEvidence.h").read_text())), "-I", str(repo), str(cpp), "-o", str(binary)]
if "LmvEvidence::Decision(" in candidate:
    command[1:1]=["-DHF6_FAULT_EVIDENCE=1","-I"+str(repo/"OptiScaler"),"-include",str(repo/"tests/fault_evidence/boundary_observer.h")]
build = subprocess.run(command, capture_output=True, text=True)
(out / "compile.log").write_text(build.stdout + build.stderr)
names = ["session-generation","swap-generation","pending", "complete", "device-removed", "current-frame-mismatch", "stale-resource",
         "stale-descriptor", "unsubmitted", "no-command-list", "F5-confidence-missing", "missing-motion", "missing-depth",
         "resource-pointer-mismatch", "post-complete", "post-pending", "post-unsubmitted", "post-removed", "post-main-pending"]
if "LmvEvidence::Decision(" in candidate:
    names += ["unsubmitted-without-history","warming-without-history"]
hf4_cases = ["split-completed-nr-pending", "pending-at-cut-late-at-export"]
review_cases = ["review-"+layout+"-"+state for layout in ("original","snapshot") for state in ("pending","removed","complete")] + ["review-full-foreign-motion","review-full-foreign-depth","review-full-wrong-frame","review-full-wrong-epoch","review-full-wrong-queue","review-full-wrong-fence","review-full-wrong-list","review-full-wrong-serial","review-full-complete"]
names = review_cases if args.post_review else hf4_cases if args.hf4 else names + hf4_cases + review_cases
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
