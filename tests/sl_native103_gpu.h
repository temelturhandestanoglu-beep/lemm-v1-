#pragma once
// Minimal CPU interfaces for the real FrameLifecycleDx12 implementation.
// Signals/retention are real calls into production; completion is explicitly
// advanced by a test, not by the source model or the fake vendor return.
using ULONG=unsigned;
constexpr HRESULT S_OK=0,E_FAIL=-1;
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(p) nullptr,reinterpret_cast<void**>(p)
struct LARGE_INTEGER{long long QuadPart=0;};
inline bool QueryPerformanceCounter(LARGE_INTEGER* p){static std::atomic<long long> n{0};p->QuadPart=++n;return true;}
struct IUnknown{
 std::atomic<int> refs{1};bool released=false;std::function<void()> onRelease;
 ULONG AddRef(){assert(refs>0);return ++refs;}
 ULONG Release(){assert(refs>0);if(!--refs)released=true;if(onRelease)onRelease();return refs;}
 HRESULT QueryInterface(void*,void** p){*p=this;AddRef();return S_OK;}
};
struct ID3D12Fence:IUnknown{uint64_t completed=0,lastSignaled=0;uint64_t GetCompletedValue(){return completed;}};
constexpr int D3D12_FENCE_FLAG_NONE=0;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0;
constexpr unsigned D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=128,
 D3D12_RESOURCE_STATE_COPY_SOURCE=2048,D3D12_RESOURCE_STATE_COPY_DEST=1024;
constexpr int D3D12_HEAP_FLAG_NONE=0,D3D12_HEAP_TYPE_DEFAULT=1,D3D12_RESOURCE_FLAG_NONE=0,D3D12_TEXTURE_LAYOUT_UNKNOWN=0;
struct D3D12_HEAP_PROPERTIES{int Type=0;};
struct ID3D12Device:IUnknown{
 std::vector<std::unique_ptr<ID3D12Fence>> fences;
 HRESULT CreateFence(uint64_t value,int,void*,void** out){auto f=std::make_unique<ID3D12Fence>();f->completed=value;*out=f.get();fences.push_back(std::move(f));return S_OK;}
 HRESULT CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC*,D3D12_RESOURCE_STATES,void*,void*,void**);
};
struct ID3D12CommandQueue:IUnknown{
 ID3D12Device* device;bool failSignal=false,autoComplete=false;unsigned signals=0;int type=0;struct Desc{int Type;};Desc GetDesc(){return {type};}
 explicit ID3D12CommandQueue(ID3D12Device* d):device(d){}
 HRESULT GetDevice(void*,void** out){*out=device;device->AddRef();return S_OK;}
 HRESULT Signal(ID3D12Fence* fence,uint64_t value){++signals;if(failSignal)return E_FAIL;fence->lastSignaled=value;if(autoComplete)fence->completed=value;return S_OK;}
};
inline ID3D12Device& TestDevice103(){static auto* d=new ID3D12Device;return *d;}
inline ID3D12CommandQueue* TestQueue103(uintptr_t which=21){static auto* a=new ID3D12CommandQueue(&TestDevice103());static auto* b=new ID3D12CommandQueue(&TestDevice103());return which==21?a:b;}
namespace Microsoft::WRL {template<class T>class ComPtr{
 T* p=nullptr;
 public:
 ComPtr()=default;ComPtr(T* v):p(v){if(p)p->AddRef();}
 ComPtr(const ComPtr& o):ComPtr(o.p){}ComPtr(ComPtr&& o)noexcept:p(o.p){o.p=nullptr;}
 ~ComPtr(){Reset();}ComPtr& operator=(const ComPtr& o){return *this=o.p;}
 ComPtr& operator=(ComPtr&& o)noexcept{if(p)p->Release();p=o.p;o.p=nullptr;return *this;}
 ComPtr& operator=(T* v){if(v)v->AddRef();if(p)p->Release();p=v;return *this;}
 void Reset(){if(p)p->Release();p=nullptr;}T* Get()const{return p;}T* operator->()const{return p;}
 void Attach(T* value){assert(!p);p=value;}
 explicit operator bool()const{return p!=nullptr;}T** operator&(){assert(!p);return &p;}
};}
namespace GpuFence{
 enum class State{Pending,Complete,Removed,Unavailable};
 inline State Read(ID3D12Fence* f,uint64_t v){if(!f)return State::Unavailable;auto c=f->GetCompletedValue();return c==UINT64_MAX?State::Removed:c>=v?State::Complete:State::Pending;}
}
namespace DeferredRelease{
 struct Entry{std::function<bool()> ready;std::function<void()> release;};inline std::vector<Entry> entries;
 inline void EnqueueWhen(std::function<bool()> ready,std::function<void()> release){entries.push_back({std::move(ready),std::move(release)});}
 inline void Collect(){std::erase_if(entries,[](Entry& e){if(!e.ready())return false;e.release();return true;});}
}
struct ID3D12Resource:IUnknown{D3D12_RESOURCE_DESC desc;float pixels=0;auto GetDesc(){return desc;}
 HRESULT GetDevice(void*,void** out){*out=&TestDevice103();TestDevice103().AddRef();return S_OK;}};
inline std::vector<std::unique_ptr<ID3D12Resource>> allocatedDebug103;
inline HRESULT ID3D12Device::CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC* d,D3D12_RESOURCE_STATES,void*,void*,void** out){
 auto r=std::make_unique<ID3D12Resource>();r->desc=*d;*out=r.get();allocatedDebug103.push_back(std::move(r));return S_OK;}
constexpr int D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=-1,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=0;
struct D3D12_RESOURCE_BARRIER{int Type=0;struct{ID3D12Resource* pResource=nullptr;int Subresource=0;D3D12_RESOURCE_STATES StateBefore=0,StateAfter=0;}Transition;};
struct D3D12_TEXTURE_COPY_LOCATION{ID3D12Resource* pResource=nullptr;int Type=0;unsigned SubresourceIndex=0;};
struct ID3D12GraphicsCommandList;
inline std::vector<ID3D12GraphicsCommandList*> testLists103;
struct ID3D12GraphicsCommandList{
 std::vector<std::function<void()>> commands;unsigned copies=0,barriers=0;int type=D3D12_COMMAND_LIST_TYPE_DIRECT;
 ID3D12GraphicsCommandList(){testLists103.push_back(this);}
 ~ID3D12GraphicsCommandList(){std::erase(testLists103,this);}
 int GetType()const{return type;}
 HRESULT GetDevice(void*,void** out){*out=&TestDevice103();TestDevice103().AddRef();return S_OK;}
 void ResourceBarrier(unsigned n,const D3D12_RESOURCE_BARRIER*){barriers+=n;}
 void CopyTextureRegion(const D3D12_TEXTURE_COPY_LOCATION* to,unsigned,unsigned,unsigned,const D3D12_TEXTURE_COPY_LOCATION* from,void*){
  ++copies;auto* dest=to->pResource;auto* src=from->pResource;commands.push_back([dest,src]{assert(dest->refs>0&&src->refs>0);dest->pixels=src->pixels;});}
};
#include "OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h"
inline void CompleteTestGpu103(){for(auto& f:TestDevice103().fences)if(f->completed!=UINT64_MAX)f->completed=f->lastSignaled;DeferredRelease::Collect();
 FrameLifecycle::Dx12::Uses().Collect();assert(FrameLifecycle::Dx12::Uses().WaitForRetirement(1000));}
inline void TestOpenSl103(uintptr_t id){FrameLifecycle::Dx12::Uses().Reset(id);FrameLifecycle::Dx12::Recordings().Cancel(id);
 assert(FrameLifecycle::Dx12::Uses().WaitForRetirement(1000));slxefg::Recordings().Open(id);FrameLifecycle::Dx12::Uses().Open(id,true);
 for(auto* list:testLists103)if(reinterpret_cast<uintptr_t>(list)==id)list->commands.clear();}
inline void TestReleaseSl103(uintptr_t id){FrameLifecycle::Dx12::Uses().Released(id);FrameLifecycle::Dx12::Recordings().Cancel(id);
 slxefg::Recordings().Release(id);DeferredRelease::Collect();assert(FrameLifecycle::Dx12::Uses().WaitForRetirement(1000));}
inline void CompleteSl103(const slxefg::RecordingBook::Batch& batch){
 auto& uses=FrameLifecycle::Dx12::Uses();
 const auto reservation=uses.Before(batch.stamps.size(),[&](size_t i){return batch.stamps[i].listIdentity;},true,TestQueue103(batch.queue));
 for(const auto& s:batch.stamps)FrameLifecycle::Dx12::Recordings().Submitting(s.listIdentity,s.recordingGeneration);
 for(auto s:batch.stamps)for(auto* list:testLists103)if(reinterpret_cast<uintptr_t>(list)==s.listIdentity)
  for(auto& command:list->commands)command();
 auto point=FrameLifecycle::Dx12::Timelines().Signal(TestQueue103(batch.queue));
 if(reservation)uses.Submitted(reservation,point);
 for(const auto& s:batch.stamps)FrameLifecycle::Dx12::Recordings().Submitted(s.listIdentity,s.recordingGeneration,point);
 slxefg::Recordings().After(batch);
}

namespace Lemmylevni::Diagnostics::Frame103 {
struct Observation {FrameLifecycle::FrameBundle bundle;bool exact=false,state=false,ordered=false,completed=false;std::string reason;};
inline std::optional<Observation> observation;
inline void Request(unsigned,ID3D12CommandQueue*){}
inline void Observe(const FrameLifecycle::FrameBundle& b,bool exact,bool state,bool ordered,bool completed,const char* reason)
{observation=Observation{b,exact,state,ordered,completed,reason};}
}
