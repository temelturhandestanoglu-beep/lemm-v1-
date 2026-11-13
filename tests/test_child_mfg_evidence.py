#!/usr/bin/env python3
"""Execute the production child-presenter settings against controlled SDK results.
CPU only: SDK calls are test doubles; no Windows, GPU or game was executed.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1]
source=(root/'OptiScaler/dlssnr/amd/ChildFgSettings.h').read_text()
body=re.sub(r'^#(?:include|pragma)[^\n]*\n','',source,flags=re.M)
stub=r'''
#include <algorithm>
#include <atomic>
#include <climits>
#include <cstring>
#include <cassert>
#include <iostream>
#include "telemetry/MfgTelemetry.h"
#define LOG_INFO(...)
#define LOG_WARN(...)
using xefg_swapchain_handle_t=void*;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
constexpr int XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES=1,XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION=2;
struct xefg_swapchain_d3d12_init_params_t{unsigned maxInterpolatedFrames=1;};
template<class T>struct Value{T value{};T value_or(T)const{return value;}T value_or_default()const{return value;}};
struct Config{Value<int> FGXeFGInterpolationCount{5};Value<bool> FGXeFGDebugView{};static Config* Instance(){static Config c;return &c;}};
struct State{bool fgOnlyGenerated=false;static State& Instance(){static State s;return s;}};
namespace Util {double MillisecondsNow(){return 100;}}
namespace XeFGProxy {
bool setter=true,query=true,queryFails=false,refuseMany=false,refuseAll=false;unsigned allocation=5;int calls=0;unsigned lastCount=0;
int Count(void*,unsigned n){++calls;lastCount=n;return refuseAll||(refuseMany&&n>1)?-1:0;}
auto SetNumInterpolatedFrames()->int(*)(void*,unsigned){return setter?Count:nullptr;}
int Query(void*,xefg_swapchain_d3d12_init_params_t* p){p->maxInterpolatedFrames=allocation;return queryFails?-1:0;}
auto D3D12GetInitializationParameters()->int(*)(void*,xefg_swapchain_d3d12_init_params_t*){return query?Query:nullptr;}
auto EnableDebugFeature()->int(*)(void*,int,bool,void*){return nullptr;}
}
'''
main=r'''
int main(){using namespace AmdPresentExperimental;using namespace Lemmylevni::Telemetry;
 SetEnabled(true);ChildFgSettings s;void* c=(void*)1;auto& t=For(Route::Child);
 assert(s.Apply(c,5,"OpenGL"));auto v=t.Read(0);assert(v.requested==6&&v.accepted==6&&v.capacity==6);
 assert(!v.appliedMultiplier.known&&!v.generatedFrames.known);
 auto calls=XeFGProxy::calls;assert(s.Apply(c,5,"OpenGL"));assert(XeFGProxy::calls==calls);
 assert(s.Apply((void*)2,5,"OpenGL"));assert(XeFGProxy::calls==calls+1);
 // A missing setter must not mark the user's requested count as sent. When
 // the SDK setter becomes available, the same request still has to reach it.
 for (const char* api : {"OpenGL", "Vulkan"}) {
  s.Reset();XeFGProxy::setter=false;Config::Instance()->FGXeFGInterpolationCount.value=2;
  const auto before=XeFGProxy::calls;void* delayed=(void*)7;
  assert(s.Apply(delayed,5,api));assert(XeFGProxy::calls==before);
  XeFGProxy::setter=true;
  assert(s.Apply(delayed,5,api));
  assert(XeFGProxy::calls==before+1&&XeFGProxy::lastCount==2&&"unchanged request must reach newly available SDK setter");
  assert(s.Apply(delayed,5,api));assert(XeFGProxy::calls==before+1);
 }
 Config::Instance()->FGXeFGInterpolationCount.value=5;
 s.Reset();XeFGProxy::setter=false;XeFGProxy::allocation=1;
 assert(s.Apply((void*)3,5,"OpenGL"));v=t.Read(0);assert(v.requested==6&&v.accepted==2&&v.capacity==2);
 assert(childFgInterpolated==1&&v.issue==Issue::MultiplierLimited);
 s.Reset();XeFGProxy::queryFails=true;
 assert(s.Apply((void*)4,5,"OpenGL"));v=t.Read(0);assert(v.accepted==0&&v.capacity==0&&childFgInterpolated==0);
 s.Reset();XeFGProxy::queryFails=false;XeFGProxy::setter=true;XeFGProxy::allocation=5;XeFGProxy::refuseMany=true;
 assert(s.Apply((void*)5,5,"OpenGL"));v=t.Read(0);assert(v.requested==6&&v.accepted==2&&v.capacity==6);
 s.Reset();XeFGProxy::refuseAll=true;assert(!s.Apply((void*)6,5,"OpenGL"));v=t.Read(0);
 assert(v.accepted==0&&v.issue==Issue::SdkRejected);
 std::cout<<"PASS production child MFG evidence: requested/accepted/allocation, static/missing API, fallback/rejection, context change; CPU only\n";
}
'''
unit=a.out/'child.cpp';binary=a.out/'child';unit.write_text(stub+body+main)
records=[]
for label,cmd in [('compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-I'+str(root/'OptiScaler'),str(unit),'-o',str(binary)]),('run',[str(binary)])]:
 r=subprocess.run(cmd,capture_output=True,text=True);(a.out/(label+'.log')).write_text(r.stdout+r.stderr)
 records.append({'name':label,'exit_code':r.returncode});print(label,r.returncode)
 if r.returncode:print((r.stdout+r.stderr)[-3000:]);break
(a.out/'results.json').write_text(json.dumps({'production_sha256':hashlib.sha256(source.encode()).hexdigest(),'commands':records,'windows_gpu_tested':False},indent=2))
raise SystemExit(any(x['exit_code'] for x in records))
