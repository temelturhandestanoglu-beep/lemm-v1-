#!/usr/bin/env python3
"""Actual shader helper methods; COM/driver boundary only is simulated."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from swapchain_lifetime_140 import function

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--out', type=Path, required=True)
p.add_argument('--source-ref', help='Run unchanged test expectations against immutable production bodies')
a = p.parse_args()
a.out = a.out.resolve()
a.out.mkdir(parents=True, exist_ok=True)

def source(path):
    if a.source_ref:
        return subprocess.check_output(['git','show',a.source_ref+':'+path],cwd=ROOT,text=True)
    return (ROOT/path).read_text()

def production_function(path, signature):
    text=source(path);start=text.index(signature);begin=text.index('{',start);depth=1;end=begin+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

fake = (ROOT / 'tests/frame_lifecycle_dx12_fake.h').read_text().replace('#pragma once', '')
fake = fake[:fake.index('namespace DeferredRelease')]
fake = fake.replace('struct ID3D12Resource:IUnknown{};', '''
using UINT8=unsigned char; using DXGI_FORMAT=int; using D3D12_RESOURCE_FLAGS=int;
using D3D12_ROOT_SIGNATURE_FLAGS=int;
using D3D12_HEAP_FLAGS=int;
struct D3D12_HEAP_PROPERTIES{};
constexpr D3D12_RESOURCE_STATES D3D12_RESOURCE_STATE_GENERIC_READ=static_cast<D3D12_RESOURCE_STATES>(1);
constexpr D3D12_RESOURCE_STATES D3D12_RESOURCE_STATE_COPY_DEST=static_cast<D3D12_RESOURCE_STATES>(2);
constexpr D3D12_RESOURCE_STATES D3D12_RESOURCE_STATE_UNORDERED_ACCESS=static_cast<D3D12_RESOURCE_STATES>(3);
constexpr D3D12_RESOURCE_STATES D3D12_RESOURCE_STATE_COPY_SOURCE=static_cast<D3D12_RESOURCE_STATES>(4);
constexpr int D3D12_QUERY_HEAP_TYPE_TIMESTAMP=0,D3D12_QUERY_TYPE_TIMESTAMP=0,D3D12_HEAP_TYPE_READBACK=1;
constexpr int D3D12_HEAP_FLAG_NONE=0;
constexpr int DXGI_FORMAT_UNKNOWN=0,DXGI_ERROR_DEVICE_REMOVED=-5;
constexpr int E_INVALIDARG=-6,E_OUTOFMEMORY=-7;
constexpr int D3D12_CONSTANT_BUFFER_DATA_PLACEMENT_ALIGNMENT=256;
constexpr int D3D12_ROOT_SIGNATURE_FLAG_NONE=0;
constexpr int D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV=0,D3D12_DESCRIPTOR_HEAP_TYPE_RTV=1;
constexpr int D3D12_DESCRIPTOR_HEAP_FLAG_NONE=0,D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE=1;
constexpr int D3D12_HEAP_TYPE_DEFAULT=0,D3D12_TEXTURE_LAYOUT_UNKNOWN=0;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET=1,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=2;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS=4;
struct CD3DX12_HEAP_PROPERTIES:D3D12_HEAP_PROPERTIES{explicit CD3DX12_HEAP_PROPERTIES(int){}};
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=2;
struct D3D12_RESOURCE_DESC{UINT64 Width=64;UINT Height=32;DXGI_FORMAT Format=1;int Flags=0,MipLevels=1,Alignment=0,Layout=0,Dimension=2,DepthOrArraySize=1;struct{unsigned Count=1,Quality=0;}SampleDesc;};
struct CD3DX12_RESOURCE_DESC{static D3D12_RESOURCE_DESC Buffer(UINT64 bytes,int=0){return {bytes,1,0};}};
struct D3D12_QUERY_HEAP_DESC{UINT Count=0,NodeMask=0;int Type=0;};
struct ID3D12QueryHeap:IUnknown{};
struct D3D12_CPU_DESCRIPTOR_HANDLE{std::uintptr_t ptr=0;};
struct D3D12_GPU_DESCRIPTOR_HANDLE{std::uintptr_t ptr=0;};
struct CD3DX12_CPU_DESCRIPTOR_HANDLE:D3D12_CPU_DESCRIPTOR_HANDLE{
 CD3DX12_CPU_DESCRIPTOR_HANDLE()=default;
 CD3DX12_CPU_DESCRIPTOR_HANDLE(D3D12_CPU_DESCRIPTOR_HANDLE x){ptr=x.ptr;}
 void Offset(UINT n,UINT size){ptr+=n*size;}
};
struct CD3DX12_GPU_DESCRIPTOR_HANDLE:D3D12_GPU_DESCRIPTOR_HANDLE{
 CD3DX12_GPU_DESCRIPTOR_HANDLE(D3D12_GPU_DESCRIPTOR_HANDLE x){ptr=x.ptr;}
};
struct D3D12_RANGE{std::size_t Begin,End;};
using CD3DX12_RANGE=D3D12_RANGE;
struct D3D12_CONSTANT_BUFFER_VIEW_DESC{UINT64 BufferLocation=0;UINT SizeInBytes=0;};
struct D3D12_DESCRIPTOR_HEAP_DESC{UINT NumDescriptors=0;int Type=0,Flags=0;};
struct CD3DX12_DESCRIPTOR_RANGE1{};
struct D3D12_STATIC_SAMPLER_DESC{};
struct D3D12_SHADER_BYTECODE{};
struct ID3DBlob:IUnknown{};
struct ID3D12RootSignature:IUnknown{};
struct ID3D12PipelineState:IUnknown{};
struct ID3D12Resource:IUnknown{
 D3D12_RESOURCE_DESC desc;unsigned maps=0;alignas(256) std::array<unsigned char,4096> memory{};
 auto GetDesc(){return desc;}
 HRESULT GetHeapProperties(D3D12_HEAP_PROPERTIES*,D3D12_HEAP_FLAGS*){return S_OK;}
 HRESULT Map(UINT,const CD3DX12_RANGE*,void** out){++maps;*out=memory.data();return S_OK;}
 void Unmap(UINT,const void*){}
 UINT64 GetGPUVirtualAddress(){return reinterpret_cast<UINT64>(this);}
 void SetName(const wchar_t*){}
};
constexpr int D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=-1;
struct D3D12_RESOURCE_BARRIER {int Type=0;struct {ID3D12Resource* pResource=nullptr;
 D3D12_RESOURCE_STATES StateBefore{},StateAfter{};int Subresource=0;}Transition;};
struct CD3DX12_RESOURCE_BARRIER {static D3D12_RESOURCE_BARRIER UAV(ID3D12Resource*){return {};}};
constexpr int D3D12_UAV_DIMENSION_BUFFER=1;
struct D3D12_UNORDERED_ACCESS_VIEW_DESC{int Format=0,ViewDimension=0;struct{UINT NumElements=0,StructureByteStride=0;}Buffer;};
struct ID3D12DescriptorHeap:IUnknown{
 std::uintptr_t address=0;
 D3D12_CPU_DESCRIPTOR_HANDLE GetCPUDescriptorHandleForHeapStart(){return {address};}
 D3D12_GPU_DESCRIPTOR_HANDLE GetGPUDescriptorHandleForHeapStart(){return {address};}
};
''')
fake = fake.replace('std::vector<std::unique_ptr<ID3D12Fence>> fences;', '''
 std::vector<std::unique_ptr<ID3D12Fence>> fences;
 std::vector<std::unique_ptr<ID3D12DescriptorHeap>> heaps;
 std::vector<std::unique_ptr<ID3D12Resource>> resources;
 std::vector<std::unique_ptr<ID3D12QueryHeap>> queries;
 std::vector<ID3D12Resource*> cbvResources;
 unsigned descriptorWrites=0;
 bool removed=false;
 HRESULT GetDeviceRemovedReason(){return removed?E_FAIL:S_OK;}
 UINT GetDescriptorHandleIncrementSize(int){return 16;}
 HRESULT CreateQueryHeap(const D3D12_QUERY_HEAP_DESC*,void*,void** out){
  auto q=std::make_unique<ID3D12QueryHeap>();*out=q.get();queries.push_back(std::move(q));return S_OK;
 }
 HRESULT CreateDescriptorHeap(const D3D12_DESCRIPTOR_HEAP_DESC*,void*,void** out){
  auto h=std::make_unique<ID3D12DescriptorHeap>();h->address=1024+heaps.size()*1024;
  *out=h.get();heaps.push_back(std::move(h));return S_OK;
 }
 HRESULT CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,D3D12_HEAP_FLAGS,const D3D12_RESOURCE_DESC* d,
                                  D3D12_RESOURCE_STATES,void*,void*,void** out){
  auto r=std::make_unique<ID3D12Resource>();r->desc=*d;*out=r.get();resources.push_back(std::move(r));return S_OK;
 }
 void CreateConstantBufferView(const D3D12_CONSTANT_BUFFER_VIEW_DESC* d,D3D12_CPU_DESCRIPTOR_HANDLE){
  ++descriptorWrites;cbvResources.push_back(reinterpret_cast<ID3D12Resource*>(d->BufferLocation));
 }
 void CreateUnorderedAccessView(ID3D12Resource*,ID3D12Resource*,const D3D12_UNORDERED_ACCESS_VIEW_DESC*,D3D12_CPU_DESCRIPTOR_HANDLE){++descriptorWrites;}
''')
fake += '''
#include <chrono>
#include <cstring>
#include <string>
#include <optional>
#define LOG_ERROR(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
template<class... Args>void BoundaryLog(const char*,Args&&...){}
#define LOG_INFO(...) BoundaryLog(__VA_ARGS__)
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define _countof(a) (sizeof(a)/sizeof(*(a)))
struct Feature{int GetFeatureFlags(){return 0;}UINT DisplayWidth(){return 64;}UINT DisplayHeight(){return 32;}
 UINT RenderWidth(){return 64;}UINT RenderHeight(){return 32;}};
struct State{bool isShuttingDown=false;Feature feature;Feature* currentFeature=&feature;
 static State& Instance(){static State s;return s;}};
struct Flag{bool value_or_default(){return false;}};
struct Config{Flag FGResourceFlipOffset;static Config* Instance(){static Config c;return &c;}};
constexpr int NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=1;
namespace Util{inline void GetDeviceRemovedReason(ID3D12Device*){}}
namespace magic_enum{template<class T>const char* enum_name(T){return "boundary-format";}}
struct ID3D12CommandAllocator:IUnknown{HRESULT Reset(){return S_OK;}};
struct ID3D12GraphicsCommandList:IUnknown{
 unsigned dispatches=0,queryWrites=0,resolves=0,barriers=0,copies=0;
 void ResourceBarrier(UINT count,const D3D12_RESOURCE_BARRIER*){barriers+=count;}
 void CopyResource(ID3D12Resource*,ID3D12Resource*){++copies;}
 unsigned resets=0,closes=0;HRESULT resetResult=S_OK,closeResult=S_OK;
 HRESULT Reset(ID3D12CommandAllocator*,ID3D12PipelineState*);
 HRESULT Close(){++closes;return closeResult;}
 ULONG Release();
 std::vector<ID3D12DescriptorHeap*> boundHeaps;
 void SetDescriptorHeaps(unsigned count,ID3D12DescriptorHeap** heaps){for(unsigned i=0;i<count;++i)boundHeaps.push_back(heaps[i]);}
 void SetComputeRootSignature(ID3D12RootSignature*){}
 void SetPipelineState(ID3D12PipelineState*){}
 void SetComputeRootDescriptorTable(unsigned,D3D12_GPU_DESCRIPTOR_HANDLE){}
 std::vector<UINT> historyResets;
 void SetComputeRoot32BitConstants(UINT,UINT count,const void* values,UINT){assert(count==8);historyResets.push_back(static_cast<const UINT*>(values)[5]);}
 void Dispatch(UINT,UINT,UINT){++dispatches;}
 void EndQuery(ID3D12QueryHeap*,int,UINT){++queryWrites;}
 void ResolveQueryData(ID3D12QueryHeap*,int,UINT,UINT,ID3D12Resource* target,UINT64){
  ++resolves;const UINT64 data[2]={10,1010};std::memcpy(target->memory.data(),data,sizeof(data));
 }
};
struct PresentDrawResources{void Keep(IUnknown*){}};
namespace DeferredRelease{
void Enqueue(std::function<void()>,uint64_t=0);
void EnqueueWhen(std::function<bool()>,std::function<void()>,uint64_t=0);
void DropOwnersExcept(uint64_t);void Process();void Collect();
template<class T>void Release(T*& p){if(!p)return;auto* held=p;p=nullptr;Enqueue([held]{held->Release();});}
}
'''
fake=fake.replace('struct D3D12_HEAP_PROPERTIES{};', 'struct D3D12_HEAP_PROPERTIES{int Type=0;};')
fake=fake.replace('HRESULT Signal(ID3D12Fence* f,UINT64 value)',
                  'HRESULT GetTimestampFrequency(UINT64* out){*out=1000000;return S_OK;}\n    HRESULT Signal(ID3D12Fence* f,UINT64 value)')

def without_includes(path):
    text=source(path)
    include='#include <framegen/lifecycle/GpuUseTracker103.inc>'
    if include in text:
        text=text.replace(include,source('OptiScaler/framegen/lifecycle/GpuUseTracker103.inc'))
    return '\n'.join(line for line in text.splitlines()
                     if not line.startswith('#include') and line != '#pragma once')

production_paths = [
    'OptiScaler/misc/DeferredRelease.cpp',
    'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h',
    'OptiScaler/shaders/Shader_Dx12Utils.h',
    'OptiScaler/shaders/Shader_Dx12.h',
    'OptiScaler/shaders/Shader_Dx12.cpp',
    'OptiScaler/shaders/format_transfer/FT_Dx12.h',
    'OptiScaler/shaders/format_transfer/FT_Dx12.cpp',
    'OptiScaler/shaders/resource_flip/RF_Dx12.h',
    'OptiScaler/shaders/resource_flip/RF_Dx12.cpp',
    'OptiScaler/shaders/resource_flip/RF_Common.h',
    'OptiScaler/gpu_time/GpuTime_Dx12.h',
    'OptiScaler/gpu_time/GpuTime_Dx12.cpp',
]
code = fake + '\n' + without_includes(production_paths[0])
code += '\n' + without_includes(production_paths[1])
if '#include <misc/GpuOwnedObject103.h>' in source(production_paths[2]):
    production_paths.append('OptiScaler/misc/GpuOwnedObject103.h')
    code += '\n#define TEST_HAS_GPU_OWNER103 1\n' + without_includes(production_paths[-1])
code += '\n#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"\n'
if '#include <framegen/lifecycle/GpuUseTracker103.inc>' in source(production_paths[1]):
    code += '\n#define TEST_HAS_GPU_USES103 1\n'
    production_paths.append('OptiScaler/framegen/lifecycle/GpuUseTracker103.inc')
code += '\n' + without_includes(production_paths[10])
code += '\n' + without_includes(production_paths[11])
code += '\n' + without_includes(production_paths[2])
code += '\n' + without_includes(production_paths[3])
code += '\n' + without_includes(production_paths[5])
code += '\n' + without_includes(production_paths[7])
code += '\n' + without_includes(production_paths[9])
for helper_name, helper_dir in [('HCC','hudless_compare_compute'),('HudCopy','hud_copy')]:
    if helper_name=='HudCopy':
        common_path='OptiScaler/shaders/hud_copy/HudCopy_Common.h'
        production_paths.append(common_path);code+='\n'+without_includes(common_path)
    header_path=f'OptiScaler/shaders/{helper_dir}/{helper_name}_Dx12.h'
    cpp_path=f'OptiScaler/shaders/{helper_dir}/{helper_name}_Dx12.cpp'
    production_paths += [header_path,cpp_path]
    code+='\n'+without_includes(header_path)
    for sig in (f'void {helper_name}_Dx12::ResourceBarrier(',f'bool {helper_name}_Dx12::Dispatch(',f'{helper_name}_Dx12::~{helper_name}_Dx12('):
        code+='\n'+production_function(cpp_path,sig)
ae_header='OptiScaler/shaders/auto_exposure/AE_Dx12.h'
ae_cpp='OptiScaler/shaders/auto_exposure/AE_Dx12.cpp'
production_paths += [ae_header,ae_cpp]
code+='\n'+without_includes(ae_header)
code+='\n'+next(line for line in source(ae_cpp).splitlines() if line.startswith('static constexpr uint32_t AE_TILE ='))
for sig in ('bool AE_Dx12::EnsureDataBuffer(','bool AE_Dx12::Dispatch(','AE_Dx12::~AE_Dx12('):
    code+='\n'+production_function(ae_cpp,sig)
for path, sig in [
    (production_paths[4], 'Shader_Dx12::Shader_Dx12('),
    (production_paths[4], 'Shader_Dx12::~Shader_Dx12('),
    (production_paths[4], 'bool Shader_Dx12::CreateBufferResource('),
    (production_paths[6], 'bool FT_Dx12::CreateBufferResource('),
    (production_paths[6], 'bool FT_Dx12::Dispatch('),
    (production_paths[6], 'FT_Dx12::~FT_Dx12('),
    (production_paths[8], 'bool RF_Dx12::Dispatch('),
    (production_paths[8], 'RF_Dx12::~RF_Dx12('),
]:
    code += '\n' + production_function(path, sig)
state_sig=('bool' if 'bool Shader_Dx12::SetBufferState(' in source(production_paths[4]) else 'void')+' Shader_Dx12::SetBufferState('
code += '\n' + production_function(production_paths[4],state_sig)
for sig in ('bool Shader_Dx12::KeepShaderRecording(', 'FrameDescriptorHeap* Shader_Dx12::AcquireShaderHeap(',
            'bool Shader_Dx12::PrepareOutputBuffer103('):
    if sig in source(production_paths[4]):
        code += '\n' + production_function(production_paths[4],sig)
has_uses = '#include <framegen/lifecycle/GpuUseTracker103.inc>' in source(production_paths[1])
if has_uses:
    code += '\n' + (ROOT/'tests/shader_helper_menu103_boundary.h').read_text().replace('#pragma once','')
    production_paths.append('OptiScaler/menu/menu_overlay_dx.cpp')
    code += '\n' + production_function(production_paths[-1],'static HRESULT CleanupRenderTargetDx12(')
    nr_path='OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp'
    production_paths.append(nr_path)
    code += '''\nnamespace NrSurfaceProbe {
struct PreOutputSlot103 { ID3D12Resource* resource=nullptr;D3D12_RESOURCE_STATES state=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;IUnknown* device=nullptr; };
struct {ID3D12Resource* preOut=nullptr;UINT preWidth=0,preHeight=0;DXGI_FORMAT preFormat=0;
 std::array<PreOutputSlot103,4> preOutputs103{};}g_nr;
void ParkNrResource(ID3D12Resource*& r){r=nullptr;}
void Barrier(ID3D12GraphicsCommandList*,ID3D12Resource*,D3D12_RESOURCE_STATES,D3D12_RESOURCE_STATES){}
'''
    code += production_function(nr_path,'ID3D12Resource* CreateScratch(')
    code += '\n'+production_function(nr_path,'ID3D12Resource* EnsurePreUpscaleSurface(')+'\n}\n'
    stats_path='OptiScaler/shaders/reproject/Reproject_Dx12.cpp'
    stats_base='OptiScaler/shaders/reproject/Reproject.cpp'
    production_paths += [stats_path,stats_base]
    stats_body=production_function(stats_base,'void Reproject::FilloutStruct(')
    stats_body=stats_body[stats_body.index('{')+1:stats_body.index('    auto negate =')]
    code += '''\nstruct ReprojectStatsProbe {
static constexpr unsigned StatsLatency=8;
ID3D12Resource* _statsReadback[StatsLatency]{};
FrameLifecycle::Dx12::RecordingUse103 _statsRecordings103[StatsLatency]{};
unsigned _statsSlot=0,processed=0;
bool _statsWritten[StatsLatency]{};
const uint32_t* _statsMapped[StatsLatency]{};
int _statsOrbit[StatsLatency]{},_statsFlip[StatsLatency]{};
void ProcessStats(const uint32_t*,int,int){++processed;}
bool StatsReady(uint32_t slot) const;
bool RecordStatsReadback103(ID3D12GraphicsCommandList* list,uint32_t slot);
void Read(){''' + stats_body + '\n}\n};\n'
    for sig, fallback in [
        ('bool Reproject_Dx12::StatsReady(', 'bool ReprojectStatsProbe::StatsReady(uint32_t)const{return true;}'),
        ('bool Reproject_Dx12::RecordStatsReadback103(', 'bool ReprojectStatsProbe::RecordStatsReadback103(ID3D12GraphicsCommandList*,uint32_t){return true;}'),
    ]:
        code += '\n'+(production_function(stats_path,sig).replace('Reproject_Dx12::','ReprojectStatsProbe::')
                      if sig in source(stats_path) else fallback)
code += '\n' + (ROOT/'tests/shader_helper_lifetime103.cpp.in').read_text()
cpp = a.out/'probe.cpp'
exe = a.out/'probe'
cpp.write_text(code)
command = ['g++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',
           '-Wno-unused-parameter','-Wno-misleading-indentation',
           '-Wno-missing-field-initializers',
           '-fsanitize=address,undefined','-fno-omit-frame-pointer','-g',
           '-I'+str(ROOT),str(cpp),'-o',str(exe)]
build = subprocess.run(command,capture_output=True,text=True)
(a.out/'compile.log').write_text(build.stdout+build.stderr)
cases=[]
if build.returncode:
    print(build.stdout+build.stderr)
else:
    names=['descriptor_reuse','recorded_retention','immutable_constants','timer_unknown','timer_pending_readback']
    if has_uses:
        names+=['heap_move_owner','heap_vector_owner','ae_recording_cycle','hcc_reader','hcc_vendor','hudcopy_reader','hudcopy_vendor',
                'state_other_recording','state_same_state_retention',
                'stats_pending','stats_discarded','stats_closed','stats_unknown','stats_removed','stats_completed',
                'nr_stage_device','owner_active_footprint','nr_stage_outputs','owner_admission','owner_release_thread','output_pool','timer_discarded','timer_completed','timer_multiqueue',
                'menu_cleanup','menu_cleanup_pending','menu_reset_failure','menu_full_cleanup','menu_native_release']
    for name in names:
        env=os.environ.copy()
        env['ASAN_OPTIONS']='detect_leaks=0'
        result=subprocess.run([str(exe),name],capture_output=True,text=True,env=env,timeout=20)
        (a.out/(name+'.log')).write_text(result.stdout+result.stderr)
        print(name,result.returncode,result.stdout+result.stderr,flush=True)
        cases.append({'name':name,'exit_code':result.returncode})
passed=build.returncode==0 and len(cases)==(34 if has_uses else 5) and all(x['exit_code']==0 for x in cases)
(a.out/'results.json').write_text(json.dumps({
    'passed':passed,'build_exit':build.returncode,'command':command,'cases':cases,
    'physical_gpu':False,'source_ref':a.source_ref,
    'source_sha256':{s:hashlib.sha256(source(s).encode()).hexdigest() for s in production_paths}
},indent=2)+'\n')
raise SystemExit(0 if passed else 1)
