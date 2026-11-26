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
 int refs=1;bool released=false;std::function<void()> onRelease;
 ULONG AddRef(){assert(refs>0);return ++refs;}
 ULONG Release(){assert(refs>0);if(!--refs)released=true;if(onRelease)onRelease();return refs;}
 HRESULT QueryInterface(void*,void** p){*p=this;AddRef();return S_OK;}
};
struct ID3D12Fence:IUnknown{uint64_t completed=0,lastSignaled=0;uint64_t GetCompletedValue(){return completed;}};
constexpr int D3D12_FENCE_FLAG_NONE=0;
struct ID3D12Device:IUnknown{
 std::vector<std::unique_ptr<ID3D12Fence>> fences;
 HRESULT CreateFence(uint64_t value,int,void*,void** out){auto f=std::make_unique<ID3D12Fence>();f->completed=value;*out=f.get();fences.push_back(std::move(f));return S_OK;}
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
struct ID3D12Resource:IUnknown{D3D12_RESOURCE_DESC desc;auto GetDesc(){return desc;}};
#include "OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h"
inline void CompleteTestGpu103(){for(auto& f:TestDevice103().fences)if(f->completed!=UINT64_MAX)f->completed=f->lastSignaled;DeferredRelease::Collect();}
inline void TestOpenSl103(uintptr_t id){FrameLifecycle::Dx12::Recordings().Cancel(id);slxefg::Recordings().Open(id);}
inline void TestReleaseSl103(uintptr_t id){FrameLifecycle::Dx12::Recordings().Cancel(id);slxefg::Recordings().Release(id);}
inline void CompleteSl103(const slxefg::RecordingBook::Batch& batch){
 auto point=FrameLifecycle::Dx12::Timelines().Signal(TestQueue103(batch.queue));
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
