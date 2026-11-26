#!/usr/bin/env python3
"""Run the production Present observer with deterministic Win32 clock/log boundaries."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
path=root/'OptiScaler/diagnostics/FrameLifecycle103.h'
source=path.read_text().replace('#pragma once','').replace('#include <windows.h>','').replace('#include <d3d12.h>','')
source=source.replace('#include "../../external/nlohmann/json.hpp"','#include "external/nlohmann/json.hpp"')
source=source.replace('#include <misc/GpuCopyRetirement103.h>','')
fixture=r'''
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
using HRESULT=std::int32_t;
struct ID3D12CommandQueue{};
// Copy-book locking/accounting is tested in test_gpu_copy_quarantine103;
// this fixture supplies its snapshot at the observer boundary only.
namespace GpuCopyRetirement103 {
struct Snapshot {std::uint64_t bytes=300,activeBytes=100,retiredBytes=200,peakBytes=500,peakRetiredBytes=250,
 resourcesObserved=8,replacementsPublished=6,refusals=2;};
Snapshot Status(){return {};}
}
struct LARGE_INTEGER {std::int64_t QuadPart=0;};
std::uint64_t fakeQpc=100;
bool QueryPerformanceCounter(LARGE_INTEGER* q){q->QuadPart=fakeQpc;return true;}
bool QueryPerformanceFrequency(LARGE_INTEGER* q){q->QuadPart=1000;return true;}
std::uint32_t GetCurrentProcessId(){return 42;}
unsigned GetEnvironmentVariableA(const char*,char* value,unsigned){value[0]='1';value[1]=0;return 1;}
std::vector<std::string> events;
#define LOG_INFO(format,value) events.push_back(value)
#define LOG_WARN(...) assert(false)
'''
driver=r'''
int main(){
 namespace F=Lemmylevni::Diagnostics::Frame103;
 using namespace FrameLifecycle;
 const auto owner=Owners().Claim(0x123,0x234,1);assert(owner);
 ID3D12CommandQueue queue;
 {
  F::Call call(0x123,false,"XeFG");
  FrameBundle bundle;bundle.identity={owner->session,10,20,owner->generation,3};bundle.presentQpc=100;
  auto wrong=bundle;wrong.identity.sessionGeneration+=1;
  F::Observe(wrong,true,true,true,true,"wrong-owner");
  assert(!F::active->exact && F::active->bundle.identity.renderFrameId==0);
  wrong=bundle;wrong.identity.swapchainGeneration+=1;
  F::Observe(wrong,true,true,true,true,"wrong-generation");assert(!F::active->exact);
  wrong=bundle;wrong.presentQpc=99;F::Observe(wrong,true,true,true,true,"old-time");assert(!F::active->exact);
  wrong=bundle;wrong.presentQpc=101;F::Observe(wrong,true,true,true,true,"future-time");assert(!F::active->exact);
  F::Observe(bundle,true,true,true,false,"producer-pending");F::Request(2,&queue);
  {F::Call nested(0x123,false,"nested");nested.Finish(0);assert(events.empty());}
  assert(F::active->bundle.identity==bundle.identity);fakeQpc=145;call.Finish(0);call.Finish(7);
 }
 assert(F::active==nullptr && events.size()==1);
 const auto sample=F::Read();assert(sample.durationUs==45000 && sample.requested==2 && sample.exact && !sample.producerCompleted);
 auto event=nlohmann::json::parse(events.back());
 assert(event["generatedRequested"]==2 && event["generatedCompleted"].is_null() && event["displayedGenerated"].is_null());
 assert(event["displayedReal"].is_null() && event["etwPresentId"].is_null() && event["stateEvidence"]=="adapter-contract");
 assert(event["copyMemory"]["scope"]=="process-owned-copies" && event["copyMemory"]["bytes"]==300 &&
        event["copyMemory"]["peakBytes"]==500 && event["copyMemory"]["replacementsPublished"]==6);
 {F::Call probe(0x123,true,"probe");probe.Finish(0);}assert(events.size()==1);
 assert(BeginImportedFrame({9,8,7,6,0}));fakeQpc=200;
 {F::Call unknown(0x123,false,"unknown");fakeQpc=210;unknown.Finish(static_cast<HRESULT>(0x887a0001u));}
 EndImportedFrame();event=nlohmann::json::parse(events.back());
 assert(event["renderFrameId"]==0 && event["exact"]==false && event["upstreamFrame"]==8);
 assert(event["presentResult"]==0x887a0001u && event["intentionalFallback"]==false);
 {F::Call cut(0x123,false,"XeFG");FrameBundle b;b.identity={owner->session,11,21,owner->generation,0};b.presentQpc=fakeQpc;
  b.resetReason=ResetReason::SceneCut;F::Observe(b,true,true,true,true,nullptr);cut.Finish(0);}
 event=nlohmann::json::parse(events.back());assert(event["intentionalFallback"]==true && event["fallbackReason"]=="scene-cut");
 std::puts("PASS actual Present observer: exact owner/time, unknown identity, probe/nesting, single finish, imported namespace, real duration and null scanout proof");
}
'''
cpp=out/'frame-trace.cpp';exe=out/'frame-trace';cpp.write_text(fixture+source+driver)
cmd=['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-pthread','-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)]
build=subprocess.run(cmd,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr)
r=build if build.returncode else subprocess.run([str(exe)],text=True,capture_output=True,timeout=30)
(out/'run.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='')
(out/'results.json').write_text(json.dumps(dict(passed=r.returncode==0,source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
 scope='Production FrameLifecycle103; deterministic Win32 clock/PID/log boundary. No game, GPU or native Windows execution.'),indent=2)+'\n')
raise SystemExit(r.returncode)
