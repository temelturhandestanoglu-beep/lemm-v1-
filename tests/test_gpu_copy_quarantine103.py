#!/usr/bin/env python3
"""Actual bounded copy quarantine and transactional production allocators."""
import argparse,json,os,subprocess
from pathlib import Path
from swapchain_lifetime_140 import function
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
fake=(ROOT/'tests/frame_lifecycle_dx12_fake.h').read_text()
fake=fake.replace('void Attach(T* v){assert(!p);p=v;}', 'void Attach(T* v){assert(!p);p=v;} T* Detach(){auto* result=p;p=nullptr;return result;}')
fake=fake.replace('struct ID3D12Resource:IUnknown{};',r'''
struct ID3D12Device;
struct D3D12_RESOURCE_DESC{UINT64 Width=16;UINT Height=16;int Format=7,Flags=0;};
struct D3D12_HEAP_PROPERTIES{};using D3D12_HEAP_FLAGS=int;
constexpr int D3D12_HEAP_FLAG_NONE=0,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=1,DXGI_FORMAT_R32_FLOAT=5;
struct ID3D12Resource:IUnknown{
 ID3D12Device* device=nullptr;D3D12_RESOURCE_DESC desc;bool heapFails=false;
 auto GetDesc(){return desc;}
 HRESULT GetDevice(void*,void** out);
 HRESULT GetHeapProperties(D3D12_HEAP_PROPERTIES*,D3D12_HEAP_FLAGS*){return heapFails?E_FAIL:S_OK;}
};
''')
fake=fake.replace('std::vector<std::unique_ptr<ID3D12Fence>> fences;',r'''
 std::vector<std::unique_ptr<ID3D12Fence>> fences;
 bool removed=false,allocationFails=false;int allocations=0;
 std::vector<std::unique_ptr<ID3D12Resource>> resources;
 HRESULT GetDeviceRemovedReason(){return removed?E_FAIL:S_OK;}
 struct Allocation{UINT64 SizeInBytes;};
 Allocation GetResourceAllocationInfo(int,int,const D3D12_RESOURCE_DESC* d){return {d->Width*d->Height*(d->Format==16?8:4)};}
 HRESULT CreateCommittedResource(D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC* d,int,void*,void*,void** out){
  ++allocations;if(allocationFails)return E_FAIL;
  auto value=std::make_unique<ID3D12Resource>();value->device=this;value->desc=*d;
  *out=value.get();resources.push_back(std::move(value));return S_OK;
 }
''')
fake+='\nHRESULT ID3D12Resource::GetDevice(void*,void** out){if(!device)return E_FAIL;device->AddRef();*out=device;return S_OK;}\n'
(a.out/'fake.h').write_text(fake)
header=(ROOT/'OptiScaler/misc/GpuCopyRetirement103.h').read_text()
header=header[header.index('namespace GpuCopyRetirement103'):]
lifecycle=(ROOT/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h').read_text()
header=lifecycle[lifecycle.index('namespace FrameLifecycle::Dx12'):]+'\n'+header
code=r'''#include "fake.h"
#include <algorithm>
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
'''+header+r'''
struct IFGFeature_Dx12{
 bool CreateBufferResourceWithSize(ID3D12Device*,ID3D12Resource*,D3D12_RESOURCE_STATES,ID3D12Resource**,UINT,UINT,bool,bool);
 bool CreateBufferResource(ID3D12Device*,ID3D12Resource*,D3D12_RESOURCE_STATES,ID3D12Resource**,bool,bool);
};
using NVSDK_NGX_Result=int;using NVSDK_NGX_Handle=int;constexpr int NVSDK_NGX_Result_Success=1,NVSDK_NGX_Result_Fail=0;
struct Nvngx_DllProxy{ID3D12Resource* depthCopy[2]{};std::function<int(int*)> _DLSSG_D3D12_ReleaseFeature;bool isDx12Available(){return true;}int D3D12_ReleaseFeature(int*);};
'''
for name,sig in [('IFGFeature_Dx12.cpp','bool IFGFeature_Dx12::CreateBufferResourceWithSize('),
                 ('IFGFeature_Dx12.cpp','bool IFGFeature_Dx12::CreateBufferResource('),
                 ('nvngx/Nvngx_DllProxy.cpp','static bool CreateBufferResource('),
                 ('nvngx/Nvngx_DllProxy.cpp','NVSDK_NGX_Result Nvngx_DllProxy::D3D12_ReleaseFeature(')]:
    code+='\n'+function('OptiScaler/framegen/'+name,sig)
code+=r'''
void collect(GpuCopyRetirement103::Book& book){
 auto& uses=FrameLifecycle::Dx12::Uses();uses.Collect();assert(uses.WaitForRetirement(2000));
 book.Collect();assert(uses.WaitForRetirement(2000));book.Collect();
}
int main(){
 using namespace GpuCopyRetirement103;
 ID3D12Device device;ID3D12Resource texture;texture.device=&device;
 Book b;assert(b.Track(&texture)&&texture.refs==2);assert(b.Track(&texture)&&texture.refs==2);
 assert(b.Status().resourcesObserved==1&&b.Status().peakBytes==1024&&b.Status().replacementsPublished==0);
 ID3D12Resource* current=&texture;assert(b.Retire(current)&&!current&&texture.refs==1);
 assert(b.Status().peakRetiredBytes==1024);
 for(int i=0;i<10000;++i)b.Collect();assert(texture.refs==1&&b.Status().retired==1);
 device.removed=true;collect(b);assert(texture.released&&b.Status().bytes==0&&device.refs==1);device.removed=false;
 assert(b.Status().peakBytes==1024&&b.Status().peakRetiredBytes==1024&&b.Status().resourcesObserved==1);

 {
  Book cap;std::array<ID3D12Resource,MaxObjects+1> values;
  for(auto& value:values){value.device=&device;assert(cap.Track(&value));}
  for(size_t i=0;i<MaxObjects;++i){auto* value=&values[i];assert(cap.Retire(value)&&!value);}
  auto* held=&values.back();assert(!cap.Retire(held));
  assert(held==&values.back()&&held->refs==2&&cap.Status().retired==MaxObjects&&cap.Status().pressure);
  device.removed=true;collect(cap);device.removed=false;assert(cap.Status().bytes==0);
 }
 {
  Book cap;std::array<ID3D12Resource,9> values;
  for(auto& value:values){value.device=&device;value.desc={3840,2160,16,0};assert(cap.Track(&value));}
  assert(cap.Status().activeBytes>MaxBytes&&cap.Status().retiredBytes==0);
  assert(cap.Status().peakBytes==9ull*3840*2160*8&&cap.Status().resourcesObserved==9);
  for(size_t i=0;i<8;++i){auto* value=&values[i];assert(cap.Retire(value));}
  auto* held=&values.back();assert(!cap.Retire(held)&&held==&values.back());
  assert(cap.Status().retiredBytes==8ull*3840*2160*8&&cap.Status().retiredBytes<=MaxBytes&&cap.Status().active==1);
  Replacement denied(nullptr,&device,values[0].desc,cap);assert(!denied);
  device.removed=true;collect(cap);device.removed=false;
 }
 {
  Book cap;ID3D12Resource first,second,third;
  for(auto* value:{&first,&second,&third}){value->device=&device;value->desc.Width=MaxBytes/2/4;value->desc.Height=1;assert(cap.Track(value));}
  const auto one=cap.Reserve(&first,&device,first.desc),two=cap.Reserve(&second,&device,second.desc);
  assert(one&&two&&cap.Status().reservedBytes==MaxBytes);
  assert(!cap.Reserve(&third,&device,third.desc));
  cap.Cancel(one);const auto three=cap.Reserve(&third,&device,third.desc);assert(three);
  cap.Cancel(two);cap.Cancel(three);assert(cap.Status().reservedBytes==0);
  device.removed=true;collect(cap);device.removed=false;
 }

 ID3D12Resource source,old;source.device=old.device=&device;source.desc={1920,1080,7,0};old.desc={1280,720,7,0};
 IFGFeature_Dx12 fg;ID3D12Resource* target=&old;device.allocationFails=true;
 assert(!fg.CreateBufferResourceWithSize(&device,&source,D3D12_RESOURCE_STATE_COMMON,&target,1920,1080,false,false));
 assert(target==&old&&old.refs==2&&Status().active==1);
 assert(!CreateBufferResource(&device,&source,D3D12_RESOURCE_STATE_COMMON,&target));assert(target==&old&&old.refs==2);
 device.allocationFails=false;assert(fg.CreateBufferResourceWithSize(&device,&source,D3D12_RESOURCE_STATE_COMMON,&target,1920,1080,false,false));
 assert(target!=&old&&old.refs==1&&Status().retired==1&&Status().active==1);
 assert(Status().resourcesObserved==2&&Status().replacementsPublished==1&&
        Status().peakBytes==1280ull*720*4+1920ull*1080*4&&Status().peakRetiredBytes==1280ull*720*4);
 Nvngx_DllProxy proxy;proxy.depthCopy[0]=target;
 proxy._DLSSG_D3D12_ReleaseFeature=[&](int*){assert(proxy.depthCopy[0]==target);return NVSDK_NGX_Result_Fail;};
 assert(proxy.D3D12_ReleaseFeature(nullptr)==NVSDK_NGX_Result_Fail&&proxy.depthCopy[0]==target);
 proxy._DLSSG_D3D12_ReleaseFeature=[&](int*){assert(proxy.depthCopy[0]==target);return NVSDK_NGX_Result_Success;};
 assert(proxy.D3D12_ReleaseFeature(nullptr)==NVSDK_NGX_Result_Success&&!proxy.depthCopy[0]);
 assert(target->refs==1&&!target->released&&Status().retired==2);
 device.removed=true;collect(Copies());assert(target->released&&old.released&&Status().bytes==0);
 device.removed=false;std::array<ID3D12Resource,MaxObjects> full;
 for(auto& value:full){value.device=&device;assert(Copies().Track(&value));auto* p=&value;assert(Copies().Retire(p));}
 const int before=device.allocations;ID3D12Resource* none=nullptr;
 assert(!fg.CreateBufferResource(&device,&source,D3D12_RESOURCE_STATE_COMMON,&none,false,false));
 assert(!none&&device.allocations==before);device.removed=true;collect(Copies());
 std::puts("PASS actual quarantine: indefinite pending ownership, dead-device release, 64-object/512MiB retired-only caps, active HDR footprint above512MiB, atomic reservations, allocation failure and failed vendor release retain old copies");
}
'''
cpp=a.out/'probe.cpp';exe=a.out/'probe';cpp.write_text(code)
cmd=['g++','-std=c++20','-O1','-g','-pthread','-fno-pie','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-I'+str(ROOT),'-I'+str(ROOT/'OptiScaler'),'-I'+str(a.out),str(cpp),'-o',str(exe)]
compile=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(compile.stdout+compile.stderr)
r=compile if compile.returncode else subprocess.run([str(exe)],capture_output=True,text=True,timeout=10,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',LSAN_OPTIONS='detect_leaks=0'))
(a.out/'run.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr)
(a.out/'results.json').write_text(json.dumps(dict(passed=r.returncode==0,compiled=compile.returncode==0,physical_gpu=False,command=cmd),indent=2)+'\n')
raise SystemExit(r.returncode)
