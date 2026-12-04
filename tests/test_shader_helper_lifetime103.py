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
p.add_argument('--fixture', type=Path, help='Focused native-boundary fixture using the same production methods')
p.add_argument('--cases', nargs='+', help='Run only these named fixture cases')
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
fake = fake.replace('ULONG AddRef(){', 'virtual ULONG AddRef(){').replace('ULONG Release(){', 'virtual ULONG Release(){')
fake = fake.replace('HRESULT QueryInterface(void*,void** out)', 'virtual HRESULT QueryInterface(void*,void** out)')
fake = fake.replace('struct ID3D12Resource:IUnknown{};', '''
#include <cmath>
#include <map>
#define STDMETHODCALLTYPE
#define WINAPI
using REFIID=void*;
inline void* IID_IUnknown=nullptr;
constexpr int E_POINTER=-8,E_NOINTERFACE=-9;
struct GUID{unsigned a;unsigned short b,c;unsigned char d[8];};
using D3D12_COMMAND_LIST_TYPE=int;
constexpr D3D12_COMMAND_LIST_TYPE D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_COMMAND_LIST_TYPE_COMPUTE=2;
struct ID3D12GraphicsCommandList;struct ID3D12CommandAllocator;struct ID3D12CommandQueue;
struct D3D12_COMMAND_QUEUE_DESC{D3D12_COMMAND_LIST_TYPE Type=0;};
using ID3D12CommandList=ID3D12GraphicsCommandList;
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
constexpr int D3D12_HEAP_TYPE_DEFAULT=0,D3D12_HEAP_TYPE_UPLOAD=2,D3D12_TEXTURE_LAYOUT_UNKNOWN=0;
constexpr int DXGI_FORMAT_R32_FLOAT=41;
constexpr int D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8,D3D12_FEATURE_FORMAT_SUPPORT=1,D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE=1;
struct D3D12_FEATURE_DATA_FORMAT_SUPPORT {int Format;int Support1=0,Support2=1;};
constexpr int D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET=1,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=2;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS=4;
struct CD3DX12_HEAP_PROPERTIES:D3D12_HEAP_PROPERTIES{explicit CD3DX12_HEAP_PROPERTIES(int){}};
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=2;
struct D3D12_RESOURCE_DESC{UINT64 Width=64;UINT Height=32;DXGI_FORMAT Format=1;int Flags=0,MipLevels=1,Alignment=0,Layout=0,Dimension=2,DepthOrArraySize=1;struct{unsigned Count=1,Quality=0;}SampleDesc;};
struct CD3DX12_RESOURCE_DESC{
 static D3D12_RESOURCE_DESC Buffer(UINT64 bytes,int flags=0){D3D12_RESOURCE_DESC d;d.Width=bytes;d.Height=1;d.Format=0;d.Flags=flags;d.Dimension=1;return d;}
 static D3D12_RESOURCE_DESC Tex2D(int format,UINT64 width,UINT height,int,int,int,int,int flags){D3D12_RESOURCE_DESC d;d.Width=width;d.Height=height;d.Format=format;d.Flags=flags;return d;}
};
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
 D3D12_RESOURCE_DESC desc;D3D12_RESOURCE_STATES gpuState=D3D12_RESOURCE_STATE_COMMON;float logLuma=0;unsigned maps=0;alignas(256) std::array<unsigned char,4096> memory{};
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
struct CD3DX12_RESOURCE_BARRIER {
 static D3D12_RESOURCE_BARRIER UAV(ID3D12Resource*){D3D12_RESOURCE_BARRIER b;b.Type=1;return b;}
 static D3D12_RESOURCE_BARRIER Transition(ID3D12Resource* r,D3D12_RESOURCE_STATES before,D3D12_RESOURCE_STATES after){D3D12_RESOURCE_BARRIER b;b.Transition={r,before,after,0};return b;}
};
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
 std::vector<std::shared_ptr<ID3D12CommandQueue>> queues;
 std::vector<std::unique_ptr<ID3D12DescriptorHeap>> heaps;
 std::vector<std::unique_ptr<ID3D12Resource>> resources;
 std::vector<std::unique_ptr<ID3D12QueryHeap>> queries;
 std::vector<ID3D12Resource*> cbvResources;
 std::map<std::uintptr_t,ID3D12Resource*> descriptors;
 std::vector<std::shared_ptr<ID3D12GraphicsCommandList>> commands;
 std::vector<std::shared_ptr<ID3D12CommandAllocator>> allocators;
 bool failAllocation=false,failCommand=false,failClose=false,failTag=false,failFormat=false,failQueue=false,failSeedSignal=false;
 HRESULT CreateCommandQueue(const D3D12_COMMAND_QUEUE_DESC*,void*,void**);
 HRESULT CheckFeatureSupport(int,void* data,UINT){static_cast<D3D12_FEATURE_DATA_FORMAT_SUPPORT*>(data)->Support2=failFormat?0:1;return S_OK;}
 HRESULT CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE,void*,void**);
 HRESULT CreateCommandList(UINT,D3D12_COMMAND_LIST_TYPE,ID3D12CommandAllocator*,ID3D12PipelineState*,void*,void**);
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
                                  D3D12_RESOURCE_STATES initial,void*,void*,void** out){
  if(failAllocation)return E_OUTOFMEMORY;
  auto r=std::make_unique<ID3D12Resource>();r->desc=*d;r->gpuState=initial;*out=r.get();resources.push_back(std::move(r));return S_OK;
 }
 void CreateConstantBufferView(const D3D12_CONSTANT_BUFFER_VIEW_DESC* d,D3D12_CPU_DESCRIPTOR_HANDLE){
  ++descriptorWrites;cbvResources.push_back(reinterpret_cast<ID3D12Resource*>(d->BufferLocation));
 }
 void CreateUnorderedAccessView(ID3D12Resource* r,ID3D12Resource*,const D3D12_UNORDERED_ACCESS_VIEW_DESC*,D3D12_CPU_DESCRIPTOR_HANDLE h){++descriptorWrites;descriptors[h.ptr]=r;}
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
 ID3D12Device* device=nullptr;
 D3D12_COMMAND_LIST_TYPE type=D3D12_COMMAND_LIST_TYPE_DIRECT;
 IUnknown* privateTag=nullptr;bool privateRaw=false;UINT privateSize=sizeof(IUnknown*);
 std::vector<std::function<void()>> commands;
 D3D12_COMMAND_LIST_TYPE GetType(){return type;}
 HRESULT SetPrivateDataInterface(const GUID&,const IUnknown* value){
  if(device && device->failTag)return E_FAIL;
  auto* incoming=const_cast<IUnknown*>(value);if(incoming)incoming->AddRef();
  if(privateTag&&!privateRaw)privateTag->Release();privateTag=incoming;privateRaw=false;privateSize=sizeof(privateTag);return S_OK;
 }
 HRESULT SetPrivateData(const GUID&,UINT size,const void* value){
  if(privateTag&&!privateRaw)privateTag->Release();privateTag=nullptr;privateRaw=true;privateSize=size;
  if(size==sizeof(privateTag))std::memcpy(&privateTag,value,size);return S_OK;
 }
 HRESULT GetPrivateData(const GUID&,UINT* size,void* value){
  if(!privateTag)return E_FAIL;if(*size<privateSize)return E_FAIL;
  *size=privateSize;*static_cast<IUnknown**>(value)=privateTag;if(!privateRaw)privateTag->AddRef();return S_OK;
 }
 ~ID3D12GraphicsCommandList(){if(privateTag&&!privateRaw)privateTag->Release();}
 void CopyBufferRegion(ID3D12Resource* dst,UINT64 doff,ID3D12Resource* src,UINT64 soff,UINT64 size){
  ++copies;commands.push_back([=]{std::memcpy(dst->memory.data()+doff,src->memory.data()+soff,size);});
 }
 unsigned dispatches=0,queryWrites=0,resolves=0,barriers=0,copies=0;
 void ResourceBarrier(UINT count,const D3D12_RESOURCE_BARRIER* values){barriers+=count;
  for(UINT i=0;i<count;++i){auto b=values[i];if(b.Type==0 && b.Transition.pResource)commands.push_back([b]{
   auto* r=b.Transition.pResource;assert(r->gpuState==b.Transition.StateBefore);r->gpuState=b.Transition.StateAfter;
  });}
 }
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
 std::array<UINT,8> aeConstants{};bool aeDispatch=false;
 std::vector<UINT> historyResets;
 void SetComputeRoot32BitConstants(UINT,UINT count,const void* values,UINT){assert(count==8);historyResets.push_back(static_cast<const UINT*>(values)[5]);std::memcpy(aeConstants.data(),values,32);aeDispatch=true;}
 void Dispatch(UINT,UINT,UINT){++dispatches;
  if(aeDispatch && device && !boundHeaps.empty()){
   const auto base=boundHeaps.back()->address;auto* color=device->descriptors[base];
   auto* data=device->descriptors[base+16];auto* exposure=device->descriptors[base+32];auto c=aeConstants;
   commands.push_back([=]{
    if(c[6]==2){
     assert(color&&exposure);const auto* src=reinterpret_cast<const float*>(color->memory.data());auto* dst=reinterpret_cast<float*>(exposure->memory.data());
     for(UINT y=0;y<c[3];++y)for(UINT x=0;x<c[2];++x){
      const float px=(x+0.5f)*c[0]/c[2]-0.5f,py=(y+0.5f)*c[1]/c[3]-0.5f;
      const int bx=static_cast<int>(std::floor(px)),by=static_cast<int>(std::floor(py));const float fx=px-std::floor(px),fy=py-std::floor(py);
      for(unsigned channel=0;channel<4;++channel){auto load=[&](int sx,int sy){return src[(std::clamp(sy,0,static_cast<int>(c[1])-1)*color->desc.Width+std::clamp(sx,0,static_cast<int>(c[0])-1))*4+channel];};
       const float a=load(bx,by),b=load(bx+1,by),v=load(bx,by+1),d=load(bx+1,by+1);
       dst[(y*c[2]+x)*4+channel]=(a+(b-a)*fx)+((v+(d-v)*fx)-(a+(b-a)*fx))*fy;
      }
     }return;
    }
    if(c[6]!=1)return;assert(color&&data&&exposure);float values[2];std::memcpy(values,data->memory.data(),8);
    float delta;std::memcpy(&delta,&c[4],4);float log=color->logLuma;
    if(c[5]==0 && values[1]!=0)log=values[0]+(log-values[0])*(1.0f-std::exp(-delta));
    values[0]=log;values[1]=1;std::memcpy(data->memory.data(),values,8);
    float result=1.0f/((78.0f/(0.65f*100.0f))*((std::exp(log)*100.0f)/12.5f));
    std::memcpy(exposure->memory.data(),&result,4);
   });
  }
 }
 void EndQuery(ID3D12QueryHeap*,int,UINT){++queryWrites;}
 void ResolveQueryData(ID3D12QueryHeap*,int,UINT,UINT,ID3D12Resource* target,UINT64){
  ++resolves;const UINT64 data[2]={10,1010};std::memcpy(target->memory.data(),data,sizeof(data));
 }
};
HRESULT ID3D12Device::CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE,void*,void** out){
 if(failCommand)return E_FAIL;auto a=std::make_shared<ID3D12CommandAllocator>();*out=a.get();allocators.push_back(a);return S_OK;
}
HRESULT ID3D12Device::CreateCommandList(UINT,D3D12_COMMAND_LIST_TYPE type,ID3D12CommandAllocator*,ID3D12PipelineState*,void*,void** out){
 if(failCommand)return E_FAIL;auto l=std::make_shared<ID3D12GraphicsCommandList>();l->device=this;l->type=type;l->closeResult=failClose?E_FAIL:S_OK;*out=l.get();commands.push_back(l);return S_OK;
}
HRESULT ID3D12Device::CreateCommandQueue(const D3D12_COMMAND_QUEUE_DESC*,void*,void** out){
 if(failQueue)return E_FAIL;auto q=std::make_shared<ID3D12CommandQueue>(this);q->privateSeed=true;q->fail=failSeedSignal;*out=q.get();queues.push_back(q);return S_OK;
}
void ID3D12CommandQueue::ExecuteCommandLists(UINT count,ID3D12CommandList* const* lists){
 ++executes;for(UINT i=0;i<count;++i)for(auto& op:lists[i]->commands)op();
}
struct PresentDrawResources{void Keep(IUnknown*){}};
namespace DeferredRelease{
void Enqueue(std::function<void()>,uint64_t=0);
void EnqueueWhen(std::function<bool()>,std::function<void()>,uint64_t=0);
void DropOwnersExcept(uint64_t);void Process();void Collect();
template<class T>void Release(T*& p){if(!p)return;auto* held=p;p=nullptr;Enqueue([held]{held->Release();});}
}
'''
fake=fake.replace('HRESULT Signal(ID3D12Fence* f,UINT64 value)', 'unsigned waits=0;bool failWait=false; HRESULT Wait(ID3D12Fence*,UINT64){++waits;return failWait?E_FAIL:S_OK;}\n    HRESULT Signal(ID3D12Fence* f,UINT64 value)')
fake=fake.replace('struct ID3D12Fence:IUnknown{UINT64 completed=0;',
                  'struct ID3D12Fence:IUnknown{unsigned cpuWaits=0;bool trackCpuWait=false,cpuCompletes=false;std::function<void()> onCpuWait;UINT64 lastSignaled=0;UINT64 completed=0;')
fake=fake.replace('ID3D12Device* device;bool fail=false;',
                  'D3D12_COMMAND_QUEUE_DESC GetDesc(){return {D3D12_COMMAND_LIST_TYPE_DIRECT};}void ExecuteCommandLists(UINT,ID3D12CommandList* const*);unsigned executes=0;bool privateSeed=false;unsigned signals=0,failSignals=0;ID3D12Device* device;bool fail=false;')
fake=fake.replace('fence=f;signaled=value;return fail?E_FAIL:S_OK;',
                  '++signals;fence=f;signaled=value;if(fail||failSignals){if(failSignals)--failSignals;return E_FAIL;}f->lastSignaled=value;if(privateSeed)f->completed=value;return S_OK;')
fake=fake.replace('UINT64 GetCompletedValue(){return completed;}',
                  'UINT64 GetCompletedValue(){if(trackCpuWait){++cpuWaits;if(onCpuWait){auto complete=std::move(onCpuWait);complete();}if(cpuCompletes)completed=lastSignaled;}return completed;}')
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
if 'TemporalSubmission104' in source(ae_header):
    temporal='OptiScaler/framegen/lifecycle/TemporalSubmission104.h'
    production_paths.append(temporal)
    production_paths.append('OptiScaler/dlssnr/submission/SubmissionTls.h')
    code+='\n'+without_includes('OptiScaler/dlssnr/submission/SubmissionTls.h')
    code+='\n#define TEST_HAS_AE_TEMPORAL104 1\n'+without_includes(temporal)
code+='\n'+without_includes(ae_header)
if 'AE_Temporal104.inc' in source(ae_cpp):
    temporal='OptiScaler/shaders/auto_exposure/AE_Temporal104.inc'
    production_paths.append(temporal)
    code+='\n'+without_includes(temporal)
code+='\n'+next(line for line in source(ae_cpp).splitlines() if line.startswith('static constexpr uint32_t AE_TILE ='))
if 'bool AE_Dx12::Fallback(' in source(ae_cpp):
    code+='\n'+production_function(ae_cpp,'bool AE_Dx12::Fallback(')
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
code += '\nDXGI_FORMAT Shader_Dx12::TranslateTypelessFormats(DXGI_FORMAT f){return f;}\n'
code += '\n' + (a.fixture or ROOT/'tests/shader_helper_lifetime103.cpp.in').read_text()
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
                # 1.1.8: stats_* retired; they pinned Lemmylevni's Reproject_Dx12 statistics lifetime, replaced by
                # OpenNR's reprojection shader with its FG (tests/RETIRED-1.1.8.md); the expected case count drops 34 -> 28
                'nr_stage_device','owner_active_footprint','nr_stage_outputs','owner_admission','owner_release_thread','output_pool','timer_discarded','timer_completed','timer_multiqueue',
                'menu_cleanup','menu_cleanup_pending','menu_reset_failure','menu_full_cleanup','menu_native_release']
    if a.cases:
        names = a.cases
    for name in names:
        env=os.environ.copy()
        env['ASAN_OPTIONS']='detect_leaks=0'
        result=subprocess.run([str(exe),name],capture_output=True,text=True,env=env,timeout=20)
        (a.out/(name+'.log')).write_text(result.stdout+result.stderr)
        print(name,result.returncode,result.stdout+result.stderr,flush=True)
        cases.append({'name':name,'exit_code':result.returncode if 'ERROR: AddressSanitizer' not in result.stderr and 'runtime error:' not in result.stderr else 99})
passed=build.returncode==0 and len(cases)==(len(a.cases) if a.cases else (28 if has_uses else 5)) and all(x['exit_code']==0 for x in cases)
(a.out/'results.json').write_text(json.dumps({
    'passed':passed,'build_exit':build.returncode,'command':command,'cases':cases,
    'physical_gpu':False,'source_ref':a.source_ref,
    'fixture_sha256':hashlib.sha256((a.fixture or ROOT/'tests/shader_helper_lifetime103.cpp.in').read_bytes()).hexdigest(),
    'boundary_generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'probe_sha256':hashlib.sha256(code.encode()).hexdigest(),
    'source_sha256':{s:hashlib.sha256(source(s).encode()).hexdigest() for s in production_paths}
},indent=2)+'\n')
raise SystemExit(0 if passed else 1)
