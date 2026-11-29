#!/usr/bin/env python3
"""Execute actual PresentExperimental reset/dispatch/submission bodies on CPU.

The D3D12/FFX API boundary is doubled. Production functions are extracted
unchanged; native shaders/GPU execution are not claimed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


CASES = (
    'deferred-gap', 'same-source-keeps-allocation', 'same-source-resets-history',
    'resumed-warmup-dispatch', 'source-change', 'generation-change', 'hard-reset',
    'unsubmitted-discard', 'unconfirmed-recording', 'dispatch-arms-pending',
    'signal-proves-recording', 'failed-signal-keeps-pending',
    'unproven-guide-signal-keeps-pending', 'dispatch-failure-rebuild',
    'foreign-bypass', 'repeated-bypass-single-epoch',
)


def block(text, marker):
    start = text.index(marker)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


FIXTURE = r'''
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "dlssnr/amd/FlowContinuity.h"
#include "framegen/xefg/XeFGCutContinuity.h"
#include "telemetry/GuideStage.h"
#include <algorithm>
#include <array>
#include <climits>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
using UINT=unsigned; using UINT64=std::uint64_t;
using SIZE_T=std::size_t;
constexpr int FFX_OK=0,E_FAIL=-1;
constexpr int D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1,
    D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2,D3D12_RESOURCE_STATE_COPY_SOURCE=3;
constexpr int D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV=1;
constexpr int DXGI_FORMAT_R8G8B8A8_UNORM=28,DXGI_FORMAT_R16G16_SINT=38,
    DXGI_FORMAT_R32_FLOAT=41,DXGI_FORMAT_R16G16_FLOAT=34,DXGI_FORMAT_R32_UINT=42;
constexpr int FFX_API_RESOURCE_STATE_COMPUTE_READ=2,FFX_API_RESOURCE_STATE_COMMON=0,
    FFX_API_RESOURCE_USAGE_UAV=1,FFX_API_BACKBUFFER_TRANSFER_FUNCTION_SRGB=1;
constexpr int D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=0,D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT=1;
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define LOG_WARN(...) do{}while(false)
void Check(int value){if(value<0)throw std::runtime_error("boundary failure");}
void Require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
struct D3D12_RANGE {std::size_t Begin,End;};
struct ID3D12Resource {
    int state=D3D12_RESOURCE_STATE_COMMON;
    unsigned maps=0;std::array<UINT,64> words{};
    int Map(UINT,const D3D12_RANGE*,void** result){++maps;*result=words.data();return 0;}
    void Unmap(UINT,const D3D12_RANGE*){}
};
template<class T> struct Ptr {
    T* value=nullptr;
    Ptr(T* p=nullptr):value(p){}
    T* Get()const{return value;}
    T* operator->()const{return value;}
    explicit operator bool()const{return value!=nullptr;}
    Ptr& operator=(T* p){value=p;return *this;}
    void Reset(){value=nullptr;}
};
struct Handle {UINT64 ptr=0;};
struct Heap {Handle GetGPUDescriptorHandleForHeapStart(){return {1};}};
using ID3D12DescriptorHeap=Heap;
struct Device {UINT GetDescriptorHandleIncrementSize(int)const{return 1;}};
struct D3D12_TEXTURE_COPY_LOCATION {
    ID3D12Resource* pResource=nullptr;int Type=0;
    struct {struct {int Format=0;UINT Width=0,Height=0,Depth=0,RowPitch=0;}Footprint;}PlacedFootprint;
};
struct Command {
    void* activePipeline=nullptr;void* densePipeline=nullptr;
    unsigned dispatches=0,densifies=0,sceneCopies=0;
    void SetDescriptorHeaps(UINT,Heap**){}
    void SetComputeRootSignature(void*){}
    void SetComputeRoot32BitConstants(UINT,UINT,const UINT*,UINT){}
    void SetComputeRootDescriptorTable(UINT,Handle){}
    void SetPipelineState(void* p){activePipeline=p;}
    void Dispatch(UINT,UINT,UINT){++dispatches;if(activePipeline==densePipeline)++densifies;}
    void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION* to,UINT,UINT,UINT,D3D12_TEXTURE_COPY_LOCATION* from,void*){
        ++sceneCopies;to->pResource->words=from->pResource->words;
    }
};
void Transition(Command*,ID3D12Resource* r,int from,int to){
    Require(r&&r->state==from,"wrong resource-state transition at API boundary");r->state=to;
}
struct Fence {UINT64 completed=0,signaled=0;};
struct Queue {bool fail=false;int Signal(Fence* f,UINT64 serial){if(fail)return -1;f->signaled=serial;return 0;}};
struct FfxResource {ID3D12Resource* resource=nullptr;int state=0;};
struct FfxOpticalflowDispatchDescription {
    Command* commandList=nullptr;FfxResource color{},opticalFlowVector{},opticalFlowSCD{};
    bool reset=false;int backbufferTransferFunction=0;struct {float x,y;}minMaxLuminance{};
};
struct FfxOpticalflowContext {bool live=true;unsigned destroys=0,dispatches=0;std::vector<bool> resets;};
Command* OptiFfxGetCommandListDX12(Command* c){return c;}
int ffxGetResourceDescriptionDX12(ID3D12Resource*,int=0){return 0;}
FfxResource OptiFfxGetResourceDX12(ID3D12Resource* r,int,const wchar_t*,int state){return {r,state};}
int dispatchResult=FFX_OK;
int OptiFfxOpticalflowContextDispatch(FfxOpticalflowContext* c,const FfxOpticalflowDispatchDescription* d){
    Require(c->live&&d->commandList&&d->color.resource&&d->opticalFlowVector.resource&&d->opticalFlowSCD.resource,
            "dispatch used a destroyed context or missing resource");
    ++c->dispatches;c->resets.push_back(d->reset);return dispatchResult;
}
void OptiFfxOpticalflowContextDestroy(FfxOpticalflowContext* c){Require(c->live,"double destroy");++c->destroys;c->live=false;}
namespace NC {enum class Outcome{SubmissionFailed,SubmittedReal,SubmittedUnknown};}
namespace Lemmylevni::FrameProvenance {struct Publication {template<class... T>void Submitted(T...) {}};inline Publication Published;}
UINT64 GetTickCount64(){return 1;}
namespace AmdPresentExperimental {
using Lemmylevni::Telemetry::GuideStage;
using GuideSafetySnapshot=LegacyGuideSafety::Snapshot;
inline GuideSafetySnapshot guideSafetyReport{};
struct F5LegacyFlow {
    bool Failed()const{return false;}bool HasUnsubmittedRecording()const{return false;}
    bool ReadSceneCut(bool){return false;}void Reset(){}
    bool Submitted(Queue*,Command*,Fence*,UINT64){return true;}
};
// FFX-only fixture has no F5 request to invalidate.
struct F5Preparation {enum class State{Idle,Failed};void Invalidate(){}void RetryFailed(){}};
struct Backend {unsigned invalidations=0;void InvalidateHistory(){++invalidations;}};
struct Detail {
    unsigned invalidations=0;
    void InvalidateReference(){++invalidations;}
    bool Submitted(Queue*,Command*,UINT64,bool){return true;}
};
struct Stabilizer {unsigned invalidations=0;void Invalidate(){++invalidations;}};
struct DebugPass {unsigned retired=0;void RetireInputs(){++retired;}};
struct Lease {void FrameSignal(Fence*,UINT64,int){}};
struct Context {
    Device dev;Command command;Heap flowDescriptor;int conversionPipeline=1,densePipeline=2,signature=3;
    Queue queueObject;Fence fenceObject;
    Ptr<Device> device{&dev};Ptr<Command> cmd{&command};Ptr<Heap> flowHeap{&flowDescriptor};
    Ptr<int> root{&signature},pipeline{&conversionPipeline},flowRoot{&signature},flowDensify{&densePipeline};
    Ptr<Queue> queue{&queueObject};Ptr<Fence> fence{&fenceObject};
    ID3D12Resource inputObject,motionObject,depthObject,flowInputObject,sparseObject,scdObject,readbackObject;
    Ptr<ID3D12Resource> input{&inputObject},motion{&motionObject},depth{&depthObject};
    Ptr<ID3D12Resource> flowInput{&flowInputObject},flowSparse{&sparseObject},flowScd{&scdObject},flowScdReadback{&readbackObject};
    FfxOpticalflowContext flowContext;
    bool flowCreated=true,flowFailed=false,sceneReadbackPending=true;
    // Present even on RED so tests can express the new production contract.
    // They pass only when actual production dispatch/signal bodies manipulate it.
    bool flowRecordingPending=false;
    UINT flowFrames=17,flowSignature=0,width=16,height=16;int format=28;
    std::unique_ptr<F5LegacyFlow> f5Flow;
    F5Preparation f5Preparation;
    F5Preparation::State lastF5Preparation=F5Preparation::State::Idle;
    FlowContinuity flowContinuity;
    DlssNr::LegacyFrame::SourceStamp guideSource{71,3};
    DlssNr::LegacyFrame::SourceHistory sourceHistory;
    std::uint64_t guideEpoch=8,sourceDetailGeneration=2,serial=12;
    LegacyGuideSafety::FrameStamp previousGuideInput{},lastGuideFrame{},submittedGuideFrame{};
    FrameLifecycle::MotionEstimate motionEstimate{};
    DebugPass debugPass;int heldNative=1;bool usingNative=true;
    LegacyGuideSafety::Decision lastGuideSafety{};
    bool guideResetPending=false,lastMfgEligible=true,lastUsesF5=false,lastFlowValid=true,lastDepthReal=true;
    bool frameSubmissionUnconfirmed=false;
    unsigned residualHistory=3,danielResidualHistory=4;
    Backend backend;Backend* mochizuki=&backend;Backend* daniel=nullptr;
    std::unique_ptr<Stabilizer> stabilizer=std::make_unique<Stabilizer>();
    Detail* sourceDetail=nullptr;Detail* layers=nullptr;Detail* colourGuard=nullptr;
    int frameToken=1;
    Context(){
        motionObject.state=depthObject.state=inputObject.state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        command.densePipeline=flowDensify.Get();sourceHistory.Recorded(guideSource);
        previousGuideInput={guideSource,guideEpoch,serial,width,height};lastGuideFrame=previousGuideInput;
        motionEstimate.current={1,12,0,3,0};readbackObject.words[1]=15;
        flowContinuity.Update(0,true,false);
        guideSafetyReport.context=reinterpret_cast<std::uintptr_t>(this);guideSafetyReport.mfgEligible=true;
    }
    bool FlowReady(){return flowCreated&&!flowFailed&&flowInput&&flowSparse&&flowScd&&flowScdReadback;}
    void FlowView(UINT,ID3D12Resource* r,int,bool){Require(r!=nullptr,"missing flow view");}
// @@METHODS@@
    void SignalGuides(bool guideSubmissionProven){
        struct {GuideStage submitStage=GuideStage::Submission;}continuityGuard;
        Lease* lease=nullptr;
        struct {NC::Outcome outcome=NC::Outcome::SubmittedUnknown;std::uint64_t resultFrame=0;}observation;
        const bool useF5=false,snapshotRecorded=false,guideSignalSucceeded=false;Ptr<Fence> snapshotFence;Ptr<Command> producer;
        struct {bool guideSubmitted=false;}historyGuard;
// @@SIGNAL@@
    }
};
}
int main(int argc,char** argv){
    using namespace AmdPresentExperimental;
    try{
        Require(argc==2,"one case required");const std::string test=argv[1];Context c;
        const DlssNr::LegacyFrame::SourceStamp source{71,3};
        const auto requireDestroyed=[&]{Require(!c.flowCreated&&c.flowContext.destroys==1&&!c.flowInput&&!c.flowSparse&&!c.flowScd&&!c.flowScdReadback,"unsafe history retained its FFX allocation");};
        const auto requireKept=[&]{Require(c.flowCreated&&c.flowContext.destroys==0&&c.flowInput.Get()==&c.flowInputObject&&c.flowSparse.Get()==&c.sparseObject&&c.flowScd.Get()==&c.scdObject&&c.flowScdReadback.Get()==&c.readbackObject,"same-source completed gap destroyed FFX context/resources");};
        if(test=="deferred-gap"){
            c.fenceObject.completed=11;c.BypassSource(source);requireKept();
            Require(c.guideResetPending&&!c.lastMfgEligible&&!c.lastFlowValid,"bypass exported old guides");
            Require(c.flowFrames==17,"bypass touched GPU history before covering fence");
        }else if(test=="same-source-keeps-allocation"){
            c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);requireKept();
        }else if(test=="same-source-resets-history"){
            c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);
            Require(c.flowFrames==0&&!c.sceneReadbackPending&&!c.lastFlowValid&&!c.lastMfgEligible&&!c.lastDepthReal&&!c.guideResetPending,"same-source gap retained temporal eligibility");
            Require(!c.previousGuideInput.serial&&!c.motionEstimate.current.Valid()&&!c.lastGuideFrame.serial&&c.guideEpoch==9,"same-source gap retained a stale motion identity");
            Require(c.residualHistory==0&&c.danielResidualHistory==0&&c.backend.invalidations==1,"same-source gap retained NR/residual history");
            Require(!c.ReadSceneCut()&&c.readbackObject.maps==0,"reset mapped a previous-epoch scene cut");
        }else if(test=="resumed-warmup-dispatch"){
            c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);
            for(unsigned frame=0;frame<7;++frame){
                const bool ready=c.RecordFlow(false);c.QueueSceneCut();
                Require(ready==(frame==6),"resumed FFX must reject first six dispatches");
                Require(c.command.densifies==(frame==6?1u:0u),"warmup densified invalid flow");
                Require(c.command.sceneCopies==(frame==6?1u:0u),"warmup published a scene-cut readback");
            }
            Require(c.flowContext.resets==std::vector<bool>({true,false,false,false,false,false,false}),"resumed dispatch omitted or repeated API history reset");
        }else if(test=="source-change"){
            c.FollowGuideSource({72,1});requireDestroyed();Require(c.guideSource==DlssNr::LegacyFrame::SourceStamp{72,1},"new source not followed");
        }else if(test=="generation-change"){
            c.FollowGuideSource({71,4});requireDestroyed();
        }else if(test=="hard-reset"){
            auto* motion=c.motion.Get();auto* depth=c.depth.Get();c.ResetGuideHistory();requireDestroyed();
            Require(c.motion.Get()==motion&&c.depth.Get()==depth,"hard guide reset replaced leased motion/depth");
        }else if(test=="unsubmitted-discard"){
            c.RecordFlow(false);{Context::GuideRecordingGuard guard{c};}requireDestroyed();
        }else if(test=="unconfirmed-recording"){
            c.flowRecordingPending=true;c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);requireDestroyed();
        }else if(test=="dispatch-arms-pending"){
            c.RecordFlow(false);Require(c.flowRecordingPending,"recorded FFX state lacks unsubmitted marker");
        }else if(test=="signal-proves-recording"){
            c.flowRecordingPending=true;c.frameSubmissionUnconfirmed=true;c.SignalGuides(true);
            Require(!c.flowRecordingPending&&!c.frameSubmissionUnconfirmed&&c.fenceObject.signaled==13,"covering successful Signal did not prove FFX recording");
        }else if(test=="failed-signal-keeps-pending"){
            c.flowRecordingPending=true;c.frameSubmissionUnconfirmed=true;c.queueObject.fail=true;
            bool failed=false;try{c.SignalGuides(true);}catch(const std::runtime_error&){failed=true;}
            Require(failed&&c.flowRecordingPending&&c.frameSubmissionUnconfirmed,"failed Signal released uncertain FFX history");
        }else if(test=="unproven-guide-signal-keeps-pending"){
            c.flowRecordingPending=true;c.frameSubmissionUnconfirmed=true;c.SignalGuides(false);
            Require(c.flowRecordingPending&&!c.frameSubmissionUnconfirmed,"unproven guide recording inherited unrelated successful Signal");
            c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);requireDestroyed();
        }else if(test=="dispatch-failure-rebuild"){
            dispatchResult=-1;Require(!c.RecordFlow(false)&&c.flowFailed,"SDK dispatch error admitted flow");
            c.BypassSource(source);c.fenceObject.completed=c.serial;c.FollowGuideSource(source);requireDestroyed();
        }else if(test=="foreign-bypass"){
            c.BypassSource({99,1});Require(!c.guideResetPending&&c.lastFlowValid&&c.lastMfgEligible&&c.guideEpoch==8&&c.flowFrames==17,"foreign bypass invalidated active source");requireKept();
        }else if(test=="repeated-bypass-single-epoch"){
            c.BypassSource(source);c.BypassSource(source);c.BypassSource(source);
            Require(c.sourceDetailGeneration==3&&c.guideEpoch==8&&c.flowFrames==17,"repeated misses amplified deferred invalidation");
            c.FollowGuideSource(source);Require(c.guideEpoch==9,"repeated misses applied multiple history resets");requireKept();
        }else throw std::runtime_error("unknown case");
        std::cout<<"PASS "<<test<<"\n";return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<argv[1]<<": "<<e.what()<<"\n";return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = root / 'OptiScaler/dlssnr/amd/PresentExperimental.h'
    before = source.read_bytes()
    text = before.decode()
    markers = ('void ResetMotionData()', 'void AdvanceSourceEpoch()', 'void InvalidateNeuralHistory()',
               'void InvalidateResidualHistory()', 'void ResetGuideHistory(', 'void FollowGuideSource(',
               'void BypassSource(', 'bool RecordFlow(', 'bool ReadSceneCut(', 'void QueueSceneCut(')
    methods = [block(text, marker) for marker in markers]
    methods.append(block(text, 'struct GuideRecordingGuard') + ';')
    start = text.index('        const auto frameSignal=')
    signal = text[start:text.index('        bool currentSceneCut=false;', start)]
    unit = FIXTURE.replace('// @@METHODS@@', '\n'.join(methods)).replace('// @@SIGNAL@@', signal)
    cpp, binary = out/'ffx-gap.cpp', out/'ffx-gap'
    cpp.write_text(unit)
    command = ['c++', '-include', str(root/'tests/host_progress_boundary_stub.h'), '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I'+str(root/'OptiScaler'), str(cpp), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    records=[]
    if build.returncode == 0:
        for case in CASES:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20)
            output=run.stdout+run.stderr
            print(output,end='')
            records.append({'case':case,'exit_code':run.returncode,'output':output})
    else:
        print(build.stderr,end='')
    report={'passed':build.returncode==0 and len(records)==len(CASES) and all(r['exit_code']==0 for r in records),
            'compile_exit_code':build.returncode,'compile_command':command,'cases':records,
            'source_sha256':hashlib.sha256(before).hexdigest(),'source_unchanged':source.read_bytes()==before,
            'production_methods':list(markers)+['struct GuideRecordingGuard','frameSignal through guide registration'],
            'gpu_executed':False,'windows_executed':False,'shader_executed':False,
            'scope':'Complete production reset, bypass, dispatch, scene readback and covering-signal methods. D3D12/FFX API calls doubled; no context creation or GPU behavior claimed.'}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] and report['source_unchanged'] else 1


if __name__=='__main__':
    raise SystemExit(main())
