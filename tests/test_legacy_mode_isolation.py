#!/usr/bin/env python3
"""Üretim RenderResource gövdesinde NR/rehber izolasyonu; CPU sınır doubles, GPU yok."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
p.add_argument('--out', type=Path, required=True)
a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
source = (a.repo / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
start = source.index('inline bool RenderResource(')
opening = source.index('{', source.index('FrameUse frameUse', start))
end, depth = opening + 1, 1
while depth:
    depth += (source[end] == '{') - (source[end] == '}'); end += 1
body = source[start:end]
layout_start = source.index('    bool guideLayoutKnown=')
layout_opening = source.index('{', source.index('bool ObserveGuideLayout(', layout_start))
layout_end, depth = layout_opening + 1, 1
while depth:
    depth += (source[layout_end] == '{') - (source[layout_end] == '}'); layout_end += 1
# Keep the actual state fields and helper, rather than replacing its transition
# decision with a default false result in this RenderResource boundary fixture.
layout = source[layout_start:layout_end]
confidence_start = source.index('    void ApplyF5Confidence(')
confidence_open = source.index('{', confidence_start)
confidence_end, depth = confidence_open + 1, 1
while depth:
    depth += (source[confidence_end] == '{') - (source[confidence_end] == '}'); confidence_end += 1
confidence = source[confidence_start:confidence_end]
stub = r'''
#include "OptiScaler/telemetry/FrameProvenance.h"
#include "OptiScaler/dlssnr/amd/GuideReadLease.h"
#include "OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include "OptiScaler/telemetry/GuideStage.h"
namespace LegacyGuideSafety=AmdPresentExperimental::LegacyGuideSafety;
using AmdPresentExperimental::GuideReadLease;
using Lemmylevni::Telemetry::GuideStage;
#include <cassert>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string>
struct ID3D12Resource {}; struct ID3D12Device {}; struct ID3D12CommandQueue {};
using UINT=unsigned;
constexpr int D3D12_RESOURCE_STATE_COMMON=0;
constexpr int E_FAIL=-2147467259;
#define LOG_ERROR(...) ((void)0) // Logger effects have their own actual-catch regression.
namespace AmdPreSr { struct Settings {}; }
template<class T>struct Ptr {T* value=nullptr;Ptr()=default;Ptr(T* p):value(p){}Ptr& operator=(T* p){value=p;return *this;}operator T*()const{return value;}void Reset(){value=nullptr;}};
struct Guides { template<class Owner>bool FinishExport(const Owner&,bool,const void* = nullptr){return motion && depth;}
 GuideStage stage=GuideStage::NotRequested;
 Ptr<ID3D12Resource> motion,depth,resetOnlyMotion,resetOnlyDepth;unsigned width=0,height=0,outputWidth=0,outputHeight=0;
 bool nativeGuideLayout=false,reset=false,lowConfidence=false,depthReversed=false,bridgeReset=true;
 bool f5LocalConfidence=false,preparedMotion=false,preparedDepth=false;
 LegacyGuideSafety::FrameStamp submittedFrame{};Lemmylevni::FrameProvenance::Token provenance{};
 // CONFIDENCE
};
struct Lock {};
struct SourceAttempt { DlssNr::LegacyFrame::SourceStamp source;bool entered=false; };
ID3D12Resource mv,dep;
struct Context {
 // Export validation is a boundary in this mode-isolation fixture; its separate actual-body suite verifies diagnostics.
 int lastGuideExport=0;
 static inline std::atomic_bool guidesLeased=false;
 Lemmylevni::FrameProvenance::Token frameToken{1,2,3,4,5};
 bool pipelined=false,stopped=false,lastFlowValid=false,lastReset=false,lastMfgEligible=false,lastGuideDepthReversed=false,lastBridgeReset=true;
 bool lastUsesF5=false,snapshotRecorded=false;ID3D12Resource* snapshotMotion=nullptr;ID3D12Resource* snapshotDepth=nullptr;
 LegacyGuideSafety::Decision lastGuideSafety{};
 LegacyGuideSafety::FrameStamp submittedGuideFrame{{7,9},1,1,1920,1080},lastGuideFrame=submittedGuideFrame;
 ID3D12Resource* motion=&mv;ID3D12Resource* depth=&dep;unsigned width=1920,height=1080;
 bool networkAvailable=true,flowAvailable=true,safetyAvailable=true,waitSuccess=true,throwDeviceError=false;
 bool observedNeural=false,observedGuides=false;unsigned neuralCalls=0,frames=0;
 // LAYOUT
 bool Frame(ID3D12Resource*,int,const std::filesystem::path&,AmdPreSr::Settings,void*,bool neural,bool guides,
            DlssNr::LegacyFrame::Transport,bool,DlssNr::LegacyFrame::SourceStamp source,DlssNr::LegacyFrame::FrameUse) {
  ++serial;submittedGuideFrame.serial=serial;submittedGuideFrame.source=source;lastGuideFrame=submittedGuideFrame;
  ++frames;observedNeural=neural;observedGuides=guides;
  if(throwDeviceError)throw std::runtime_error("modeled lost device");
  if(neural)++neuralCalls;
  lastFlowValid=flowAvailable;lastMfgEligible=flowAvailable&&safetyAvailable;return neural&&networkAvailable;
 }
 uint64_t serial=0;bool frameSubmissionUnconfirmed=false;
 struct Fence {uint64_t GetCompletedValue(){return 0;}};static inline Fence fenceStorage;Fence* fence=&fenceStorage;
 FrameLifecycle::FrameIdentity CurrentFrameIdentity()const{return submittedGuideFrame.identity;}
 bool WaitForFrame(unsigned){return waitSuccess;}
 void TimedOut(const char*){stopped=true;}
};
Context c;Context* context=&c;std::string status;bool follow=true;
// Source selection is the controlled boundary here; test_nr_source_ownership103
// separately executes both production Render call expressions and that selector.
bool FollowSource(ID3D12Device*,ID3D12CommandQueue*,DlssNr::LegacyFrame::SourceStamp){return follow;}
'''
main = r'''
int main(){
 ID3D12Resource resource;ID3D12Device device;ID3D12CommandQueue queue;Guides guides;
 auto render=[&](bool nr,Guides* g,bool pipe=false){return RenderResource(&resource,&device,&queue,{}, {},g,nr,pipe,DlssNr::LegacyFrame::Transport::Unknown,false,{7,9});};
 // MOD A: only NR, no requested FG guide consumer.
 assert(render(true,nullptr));assert(c.observedNeural&&!c.observedGuides&&c.neuralCalls==1);
 // MOD B: no NR model is available or called; current optical-flow data survives.
 c.networkAvailable=false;
 assert(render(false,&guides));assert(!c.observedNeural&&c.observedGuides&&c.neuralCalls==1);
 assert(guides.motion==&mv&&guides.depth==&dep&&guides.width==1920);
 assert(guides.outputWidth==1920&&guides.outputHeight==1080&&!guides.nativeGuideLayout);
 // MOD C: refused NR is not a reason to discard valid current guides.
 assert(render(true,&guides));assert(c.observedNeural&&c.observedGuides&&guides.motion==&mv&&!c.stopped);
 // Invalid/old motion must never escape just because textures are allocated.
 c.flowAvailable=false;assert(render(true,&guides));assert(!guides.motion&&!guides.depth&&!guides.width);
 // FG data failure leaves a healthy NR route usable.
 c.networkAvailable=true;assert(render(true,&guides));assert(!c.stopped&&!guides.motion);
 c.flowAvailable=true;assert(render(false,&guides));assert(guides.motion==&mv);
 // A valid NR guide is not proof that the estimated field is safe for interpolation.
 c.safetyAvailable=false;const auto callsBefore=c.neuralCalls;
 assert(render(true,&guides));assert(!c.stopped&&c.lastFlowValid&&c.neuralCalls==callsBefore+1);
 assert(guides.motion==&mv&&guides.depth==&dep&&guides.width==1920&&guides.lowConfidence&&!guides.reset);
 assert(guides.provenance==c.frameToken);
 c.safetyAvailable=true;assert(render(false,&guides));assert(guides.motion==&mv);
 assert(render(true,nullptr));assert(c.observedNeural&&!c.observedGuides);
 // Resource presenters export full extents and propagate one real layout change.
 c.lastBridgeReset=false;c.width=1280;c.height=720;
 assert(render(false,&guides));
 assert(guides.width==1280&&guides.height==720&&guides.outputWidth==1280&&guides.outputHeight==720);
 assert(guides.reset&&guides.bridgeReset);
 assert(render(false,&guides));assert(!guides.reset&&!guides.bridgeReset);
 // Actual queue failure cannot be reported as a successful bridge frame.
 c.waitSuccess=false;assert(!render(false,&guides));assert(!c.stopped&&!guides.motion);
 c={};c.waitSuccess=false;assert(render(false,&guides,true));assert(!c.stopped&&guides.motion);
 c={};c.throwDeviceError=true;assert(!render(true,&guides));assert(c.stopped&&!guides.motion);
 // The actual F5 export policy retains a proven sample and withholds a rejected one.
 c={};c.lastUsesF5=true;c.lastBridgeReset=false;c.lastGuideSafety.fgUsable=true;
 c.lastGuideSafety.sampleSerial=1;c.lastGuideSafety.currentFrame=true;c.lastGuideSafety.continuityReset=false;
 assert(render(false,&guides));assert(guides.motion==&mv&&guides.f5LocalConfidence);
 c.lastGuideSafety.fgUsable=false;assert(render(false,&guides));assert(!guides.motion&&!guides.depth);
 c={};assert(!RenderResource(nullptr,&device,&queue,{}, {},&guides,false));assert(c.frames==0&&!guides.motion);
 follow=false;assert(!render(false,&guides));assert(c.frames==0&&!guides.motion);
 std::cout<<"PASS production RenderResource: NR-only, FG-only without model, combined NR refusal, invalid motion, confidence bypass preserving NR, transitions, queue/device failure, null input, unavailable bridge; CPU only\n";
}
'''
unit = a.out / 'legacy-mode-isolation.cpp'; unit.write_text(stub.replace(' // LAYOUT',layout).replace(' // CONFIDENCE',confidence) + body + main)
exe = a.out / 'legacy-mode-isolation'; records=[]
for name, command in [('compile', ['c++', '-include', str(a.repo/'tests/host_progress_boundary_stub.h'),'-I',str(a.repo),'-std=c++20','-O1','-g','-fsanitize=undefined',str(unit),'-o',str(exe)]), ('run',[str(exe)])]:
    r=subprocess.run(command,capture_output=True,text=True)
    (a.out/(name+'.log')).write_text(r.stdout+r.stderr)
    records.append({'name':name,'exit_code':r.returncode,'command':command})
    print(name,r.returncode,r.stdout,r.stderr)
    if r.returncode: break
(a.out/'results.json').write_text(json.dumps({'commands':records,'production_body_sha256':hashlib.sha256(body.encode()).hexdigest(),
    'production_source_sha256':hashlib.sha256(source.encode()).hexdigest(),
    'production_helpers_sha256':{'ObserveGuideLayout_with_fields':hashlib.sha256(layout.encode()).hexdigest(),
        'Guides::ApplyF5Confidence':hashlib.sha256(confidence.encode()).hexdigest()},
    'production_helpers_executed':['Context::ObserveGuideLayout','Guides::ApplyF5Confidence'],
    'production_body_executed':'RenderResource','modeled_boundaries':['Context::Frame','GPU resources','queue wait'],
    'windows_executed':False,'gpu_executed':False},indent=2)+'\n')
raise SystemExit(int(any(x['exit_code'] for x in records)))
