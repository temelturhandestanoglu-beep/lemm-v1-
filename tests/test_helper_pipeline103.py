#!/usr/bin/env python3
"""Actual caller lambdas, forward loop and legacy entry; native boundaries only are simulated."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
p.add_argument('--source-ref')
a=p.parse_args();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
paths=['OptiScaler/upscalers/IFeature_Dx12.cpp','OptiScaler/dlssnr/amd/ExplicitStage.h',
       'OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp','OptiScaler/upscalers/ffx/FFXFeature_Dx12.cpp']
def read(path):
    return (subprocess.check_output(['git','show',a.source_ref+':'+path],cwd=ROOT,text=True)
            if a.source_ref else (ROOT/path).read_text())
sources={path:read(path) for path in paths}
pipeline=sources[paths[0]];legacy=sources[paths[2]]
def block(text,start):
    lo=text.index(start);b=text.index('{',lo);i=b+1;depth=1
    while depth:
        depth+=(text[i]=='{')-(text[i]=='}');i+=1
    return text[lo:i]
at=pipeline.index('LOG_DEBUG("Scaling output...");')
os_lambda=block(pipeline[pipeline.rfind('[&]',0,at):],'[&]')
os_setup=block(block(pipeline,'if (useOutputScaling)'),'[&]')
geometry_guard=(block(pipeline,'if (!enlargementReady && (TargetWidth()')
                if 'if (!enlargementReady && (TargetWidth()' in pipeline else '')
rcas_failure=block(pipeline,'if (!RCAS->Dispatch(InCommandList, input, paramMotion, rcasConstants, output, paramDepth))')
forward=pipeline[pipeline.index('    // Iterate FORWARDS'):pipeline.index('    // imgui')]
legacy_fn=block(legacy,'void DlssNr_Dx12::Dispatch(')
legacy_prefix=legacy_fn[:legacy_fn.index('    ID3D12Resource* target = output;')]
stage='\n'.join(x for x in sources[paths[1]].splitlines() if not x.startswith('#include') and x!='#pragma once')
copy_sig='static bool CopyCurrentShaderFrame103('
copy=block(pipeline,copy_sig) if copy_sig in pipeline else ''
ffx=sources[paths[3]]
ae=block(ffx,'if (_customAutoExposure)')
restore=(block(ffx,'const auto restoreResourceStates103 =')+';'
         if 'const auto restoreResourceStates103 =' in ffx else
         'const auto restoreResourceStates103 = [&]{'+ffx[ffx.index('    // restore resource states'):ffx.index('    _frameCount++;')]+'};')
unit=r'''
#include <array>
#include <atomic>
#include <cassert>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <initializer_list>
#include <mutex>
#include <optional>
#include <string>
#include <vector>
#define LOG_DEBUG(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define IID_PPV_ARGS(x) x
#define SUCCEEDED(x) ((x)>=0)
using UINT=unsigned;using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2,
 D3D12_RESOURCE_STATE_COPY_SOURCE=4,D3D12_RESOURCE_STATE_COPY_DEST=8,
 D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=-1,
 D3D12_RESOURCE_DIMENSION_TEXTURE2D=2,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=0;
enum {DXGI_FORMAT_R8G8B8A8_UNORM=10,DXGI_FORMAT_R8G8B8A8_UNORM_SRGB,DXGI_FORMAT_R8G8B8A8_TYPELESS,
 DXGI_FORMAT_B8G8R8A8_UNORM,DXGI_FORMAT_B8G8R8A8_UNORM_SRGB,DXGI_FORMAT_B8G8R8A8_TYPELESS,
 DXGI_FORMAT_B8G8R8X8_UNORM,DXGI_FORMAT_B8G8R8X8_UNORM_SRGB,DXGI_FORMAT_B8G8R8X8_TYPELESS,
 DXGI_FORMAT_R10G10B10A2_UNORM,DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_R16G16B16A16_UNORM,
 DXGI_FORMAT_R16G16B16A16_TYPELESS,DXGI_FORMAT_R32G32B32A32_FLOAT};
struct ID3D12Device {void Release(){}};
struct Desc {std::uint64_t Width=64;UINT Height=32;int Dimension=2,DepthOrArraySize=1,MipLevels=1,Format=10;
 struct{UINT Count=1,Quality=0;}SampleDesc;};
struct ID3D12Resource {ID3D12Device* device=nullptr;Desc desc{};int state=1,pixels=7;
 Desc GetDesc(){return desc;}int GetDevice(ID3D12Device** out){*out=device;return device?0:-1;}};
struct D3D12_RESOURCE_BARRIER {int Type=0;struct{ID3D12Resource* pResource=nullptr;int Subresource=0,StateBefore=0,StateAfter=0;}Transition;};
struct D3D12_TEXTURE_COPY_LOCATION {ID3D12Resource* pResource=nullptr;int Type=0;int SubresourceIndex=0;};
struct ID3D12GraphicsCommandList {ID3D12Device* device=nullptr;int copies=0,barriers=0;
 int GetDevice(ID3D12Device** out){*out=device;return device?0:-1;}
 void ResourceBarrier(UINT count,const D3D12_RESOURCE_BARRIER* b){for(UINT i=0;i<count;++i){
  assert(b[i].Transition.pResource->state==b[i].Transition.StateBefore);
  b[i].Transition.pResource->state=b[i].Transition.StateAfter;++barriers;}}
 void CopyTextureRegion(const D3D12_TEXTURE_COPY_LOCATION* to,UINT,UINT,UINT,const D3D12_TEXTURE_COPY_LOCATION* from,void*){
  assert(to->pResource->state==8 && from->pResource->state==4);to->pResource->pixels=from->pResource->pixels;++copies;}
};
struct ID3D12CommandQueue{};
// Exact-recording ownership admission is tested with the real registry in the
// shader helper suite. This native-caller fixture controls only its return.
namespace FrameLifecycle::Dx12 {struct Boundary {
 bool admit=true;std::uint64_t generation=1;int calls=0;
 auto Generation(std::uintptr_t){return generation;}
 bool KeepBatch(std::uintptr_t,std::uint64_t,std::initializer_list<ID3D12Resource*> objects,
                std::initializer_list<ID3D12Resource*>,std::initializer_list<ID3D12Resource*> writes){
  ++calls;assert(objects.size()==2 && writes.size()==1);return admit;}
};inline Boundary& Uses(){static Boundary value;return value;}}
struct Flag {bool value=true;int mutations=0;void set_volatile_value(bool v){value=v;++mutations;}};
struct Config {Flag OutputScalingEnabled,RcasEnabled;std::optional<int> OutputResourceBarrier;
 std::optional<int> ColorResourceBarrier,MVResourceBarrier,DepthResourceBarrier,ExposureResourceBarrier,MaskResourceBarrier;
 static Config* Instance(){static Config c;return &c;}};
struct State {std::array<bool,2> changeBackend{};static State& Instance(){static State s;return s;}};
struct HandleType{int Id=1;};HandleType* Handle(){static HandleType h;return &h;}
struct Helper {bool result=false,stateReady=true;int calls=0;
 bool createReady=true;ID3D12Resource scratch;
 bool CreateBufferResource(ID3D12Device* device,ID3D12Resource*,UINT width,UINT height,int){
  scratch.device=device;scratch.desc.Width=width;scratch.desc.Height=height;return createReady;}
 ID3D12Resource* Buffer(){return &scratch;}
 bool SetBufferState(ID3D12GraphicsCommandList*,int){return stateReady;}
 bool Dispatch(ID3D12GraphicsCommandList*,ID3D12Resource* input,ID3D12Resource* output){
  ++calls;if(result)output->pixels=input->pixels+10;return result;}
 bool Dispatch(ID3D12GraphicsCommandList* cmd,ID3D12Resource* input,ID3D12Resource*,int,ID3D12Resource* output,ID3D12Resource*){
  return Dispatch(cmd,input,output);}
};
constexpr int NVSDK_NGX_Parameter_Output=0;
struct Params {ID3D12Resource* output=nullptr;void Set(int,ID3D12Resource* p){output=p;}};
struct ShaderPass {ID3D12Resource* inputBuffer;ID3D12Resource* outputBuffer;
 std::function<bool(ID3D12Resource*,ID3D12Resource*)> Dispatch;};
constexpr int FFX_API_RESOURCE_STATE_COMPUTE_READ=2;
ID3D12Resource* ffxApiGetResourceDX12(ID3D12Resource* p,int){return p;}
void ResourceBarrier(ID3D12GraphicsCommandList* cmd,ID3D12Resource* r,int before,int after){
 if(before==after)return;D3D12_RESOURCE_BARRIER b;b.Transition={r,-1,before,after};cmd->ResourceBarrier(1,&b);}
struct ExposureObservation {bool gap=false;int frames=0,fallbackCalls=0,fallbackWrites=0;};
ExposureObservation exposureObservation;
struct ExposureHelper {bool ready=false,fallbackReady=false;ID3D12Resource exposure;
 bool Dispatch(ID3D12GraphicsCommandList*,ID3D12Resource*,UINT,UINT,float,float,bool){return ready;}
 // Shader execution is the native boundary: success must really write the
 // current input pixels to the requested output; failure leaves it untouched.
 bool Fallback(ID3D12GraphicsCommandList*,ID3D12Resource* color,ID3D12Resource* output,UINT width,UINT height){
  ++exposureObservation.fallbackCalls;if(!fallbackReady)return false;
  assert(color->state==2 && output->state==1 && width==64 && height==32);
  output->pixels=color->pixels;++exposureObservation.fallbackWrites;return true;
 }
 ID3D12Resource* Exposure(){return &exposure;}};
int providerCalls=0;
UINT targetWidth=64;
UINT TargetWidth(){return targetWidth;}UINT TargetHeight(){return 32;}
UINT DisplayWidth(){return 64;}UINT DisplayHeight(){return 32;}
'''+stage+'\n'+copy+r'''
bool RunSetup(Helper* OutputScaler,ID3D12Device* Device,ID3D12GraphicsCommandList* InCommandList,ID3D12Resource* output){
 bool enlargementReady=false,useDualFeature=false;
 auto setup='''+os_setup+r''';setup(output);
 '''+geometry_guard+r'''
 ++providerCalls;return true;
}
bool RunExposure(ID3D12GraphicsCommandList* InCommandList,std::array<ID3D12Resource,6>& resources,
                  bool _customAutoExposure,bool ready,bool fallbackReady){
 ExposureHelper helper;helper.ready=ready;helper.fallbackReady=fallbackReady;auto* _autoExposure=&helper;
 // Only the unchanged actual preparation/fallback block is extracted here.
 // The full SDK continuity tail has its own test_fsr_ae_fallback104 suite.
 bool& _aeFallbackGap104=exposureObservation.gap;int& _frameCount=exposureObservation.frames;
 struct {struct{UINT width=64,height=32;}renderSize;float preExposure=1,frameTimeDelta=16;
  bool reset=false;ID3D12Resource* exposure=nullptr;}params;
 auto* paramColor=&resources[0];auto* paramVelocity=&resources[1];auto* paramOutput=&resources[2];
 auto* paramDepth=&resources[3];auto* paramExp=&resources[4];auto* paramReactiveMask=&resources[5];
 const bool amdReplacement=false;
 '''+restore+'\n'+ae+r'''
 ++providerCalls;if(_customAutoExposure)assert(params.exposure==helper.Exposure());
 restoreResourceStates103();return true;
}
bool RunOutput(Helper* OutputScaler,ID3D12GraphicsCommandList* InCommandList,
               ID3D12Resource* input,ID3D12Resource* output,ID3D12Resource* paramOutput){
 auto call='''+os_lambda+r''';return call(input,output);
}
bool RunRcas(Helper* RCAS,ID3D12GraphicsCommandList* InCommandList,
             ID3D12Resource* input,ID3D12Resource* output,ID3D12Resource* paramOutput){
 ID3D12Resource* paramMotion=nullptr;ID3D12Resource* paramDepth=nullptr;int rcasConstants=0;
 '''+rcas_failure+r'''
 return true;
}
bool Forward(std::vector<ShaderPass>& pipeline,Params* InParameters,ID3D12Resource* paramOutput){
'''+forward+r'''
 return true;
}
struct DlssNrFrameInfo{};
struct {bool failed=false,wroteTarget=true;std::string reason;}g_nr;
std::mutex g_nrMutex;std::string reportedReason;unsigned reachedLegacyBackend=0;
void ReportSkipOnce(const char* reason){reportedReason=reason;}
struct DlssNr_Dx12 {void Dispatch(ID3D12GraphicsCommandList*,ID3D12Resource*,ID3D12Resource*,
 ID3D12Resource*,ID3D12Resource*,const DlssNrFrameInfo&,ID3D12CommandQueue*,std::optional<int>);};
'''+legacy_prefix+r'''
 // First boundary after the unchanged entry block. Reaching it would admit
 // historical allocation/evaluation/age retirement; the public entry must stop.
 ++reachedLegacyBackend;
}
int main(int argc,char** argv){
 assert(argc==2);const std::string mode=argv[1];ID3D12Device dev,foreign;
 ID3D12GraphicsCommandList cmd;cmd.device=&dev;
 ID3D12Resource input,output;input.device=output.device=&dev;input.state=2;input.pixels=42;output.pixels=7;
 if(mode.starts_with("setup_")){
  Helper shader;targetWidth=mode=="setup_full"?64:32;
  shader.createReady=mode!="setup_missing" && mode!="setup_full";
  shader.stateReady=mode!="setup_busy";
  const bool result=RunSetup(&shader,&dev,&cmd,&output);
  const bool expected=mode=="setup_full" || mode=="setup_ready";
  assert(result==expected && providerCalls==(expected?1:0) && cmd.copies==0 && output.pixels==7);
  std::puts("PASS: mandatory output geometry is admitted before native upscaling");return 0;
 }
 if(mode.starts_with("ae_")){
  std::array<ID3D12Resource,6> resources;for(auto& r:resources){r.device=&dev;r.state=2;}resources[2].state=1;
  auto* cfg=Config::Instance();cfg->ColorResourceBarrier=cfg->MVResourceBarrier=cfg->DepthResourceBarrier=
   cfg->ExposureResourceBarrier=cfg->MaskResourceBarrier=16;cfg->OutputResourceBarrier=32;
  resources[0].pixels=42;resources[2].pixels=7;
  const bool active=mode!="ae_native",ready=mode=="ae_ready",fallbackReady=mode=="ae_fallback";
  const bool result=RunExposure(&cmd,resources,active,ready,fallbackReady);
  const bool sdkPath=!active||ready;
  assert(result==(sdkPath||fallbackReady) && providerCalls==(sdkPath?1:0));
  assert(exposureObservation.gap==!sdkPath);
  assert(exposureObservation.frames==(fallbackReady?1:0));
  assert(exposureObservation.fallbackCalls==(sdkPath?0:1));
  assert(exposureObservation.fallbackWrites==(fallbackReady?1:0));
  assert(resources[2].pixels==(fallbackReady?42:7));
  for(unsigned i=0;i<resources.size();++i)assert(resources[i].state==(i==2?32:16));
  assert(!State::Instance().changeBackend[1]);
  std::puts("PASS: actual AE caller restores states and reports success only for current-frame fallback or the SDK path");return 0;
 }
 if(mode.starts_with("legacy_")){
  g_nr.failed=mode=="legacy_failed";DlssNr_Dx12 nr;
  nr.Dispatch(&cmd,mode=="legacy_missing"?nullptr:&input,&input,&input,&output,{},nullptr,{});
  assert(!g_nr.wroteTarget && reachedLegacyBackend==0 && cmd.copies==0 && !reportedReason.empty());
  std::puts("PASS: public dormant legacy entry admits no historical SDK/age-retirement work");return 0;
 }
 Helper shader;
 if(mode=="os_success")shader.result=true;
 if(mode=="os_state_refused")shader.stateReady=false;
 if(mode.ends_with("resize"))output.desc.Width*=2;
 if(mode=="os_device")output.device=&foreign;
 if(mode=="os_busy")FrameLifecycle::Dx12::Uses().admit=false;
 if(mode=="os_unknown")FrameLifecycle::Dx12::Uses().generation=0;
 if(mode=="os_output_state"){output.state=16;Config::Instance()->OutputResourceBarrier=16;}
 bool result=false;
 if(mode=="forward_failed"){
  std::vector<ShaderPass> passes{{&input,&output,[](auto*,auto*){return false;}}};Params params{&input};
  result=Forward(passes,&params,&output);assert(!result && params.output==&output && output.pixels==7);
 }else{
  result=mode.starts_with("rcas_")?RunRcas(&shader,&cmd,&input,&output,&output):RunOutput(&shader,&cmd,&input,&output,&output);
  const bool expected=mode=="os_same" || mode=="rcas_same" || mode=="os_success" || mode=="os_output_state";
  assert(result==expected);
  if(expected){assert(output.pixels==(mode=="os_success"?52:42));assert(cmd.copies==(mode=="os_success"?0:1));}
  else assert(cmd.copies==0 && output.pixels==7);
  assert(input.state==2 && output.state==(mode=="os_output_state"?16:1));
  if(mode=="os_state_refused")assert(shader.calls==0);
 }
 auto* cfg=Config::Instance();
 assert(cfg->OutputScalingEnabled.value && cfg->RcasEnabled.value);
 assert(cfg->OutputScalingEnabled.mutations==0 && cfg->RcasEnabled.mutations==0 && !State::Instance().changeBackend[1]);
 std::puts("PASS: actual caller preserves settings and reports only complete current output");
}
'''
cpp=a.out/'probe.cpp';exe=a.out/'probe';cpp.write_text(unit)
command=['g++','-std=c++20','-pthread','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-Wno-unused-variable',
         '-Wno-misleading-indentation','-fsanitize=address,undefined','-fno-omit-frame-pointer','-g',str(cpp),'-o',str(exe)]
build=subprocess.run(command,capture_output=True,text=True);(a.out/'compile.log').write_text(build.stdout+build.stderr)
names=['os_same','os_resize','os_device','os_busy','os_unknown','os_state_refused','os_success','os_output_state',
       'rcas_same','rcas_resize','forward_failed','legacy_valid','legacy_missing','legacy_failed',
       'ae_busy','ae_fallback','ae_ready','ae_native','setup_full','setup_missing','setup_busy','setup_ready']
rows=[]
if build.returncode:print(build.stderr)
else:
    for name in names:
        result=subprocess.run([str(exe),name],capture_output=True,text=True,timeout=10,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        (a.out/(name+'.log')).write_text(result.stdout+result.stderr)
        rows.append({'case':name,'exit_code':result.returncode});print(name,result.returncode,result.stdout+result.stderr)
passed=build.returncode==0 and len(rows)==len(names) and all(r['exit_code']==0 for r in rows)
(a.out/'results.json').write_text(json.dumps({'passed':passed,'compile_exit':build.returncode,'cases':rows,'physical_gpu':False,
 'source_ref':a.source_ref,'source_sha256':{p:hashlib.sha256(s.encode()).hexdigest() for p,s in sources.items()}},indent=2)+'\n')
raise SystemExit(0 if passed else 1)
