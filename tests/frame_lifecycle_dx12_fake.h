#pragma once
#include "OptiScaler/framegen/lifecycle/FrameBundle.h"
#include <cassert>
#include <cstdio>
#include <memory>
#include <vector>
#include <condition_variable>
#include <thread>
#include <chrono>
using UINT64=std::uint64_t;using UINT=unsigned;using HRESULT=int;using ULONG=unsigned;
constexpr HRESULT S_OK=0,E_FAIL=-1;
#define FAILED(v) ((v)<0)
#define SUCCEEDED(v) ((v)>=0)
#define IID_PPV_ARGS(p) nullptr,reinterpret_cast<void**>(p)
struct LARGE_INTEGER{long long QuadPart=0;};
inline bool QueryPerformanceCounter(LARGE_INTEGER* p){static long long n=0;p->QuadPart=++n;return true;}
enum D3D12_RESOURCE_STATES{D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64};
constexpr int D3D12_FENCE_FLAG_NONE=0;
struct IUnknown
{
    std::atomic<int> refs{1};bool released=false;
    IUnknown* canonical=nullptr;
    std::function<void()> onRelease;
    ULONG AddRef(){return ++refs;}
    ULONG Release(){assert(refs>0);if(!--refs)released=true;if(onRelease)onRelease();return refs;}
    HRESULT QueryInterface(void*,void** out){auto* value=canonical?canonical:this;*out=value;value->AddRef();return S_OK;}
};
struct ID3D12Resource:IUnknown{};
struct ID3D12Fence:IUnknown{UINT64 completed=0;UINT64 GetCompletedValue(){return completed;}};
struct ID3D12Device:IUnknown
{
    std::vector<std::unique_ptr<ID3D12Fence>> fences;
    HRESULT CreateFence(UINT64 initial,int,void*,void** out)
    {auto f=std::make_unique<ID3D12Fence>();f->completed=initial;*out=f.get();fences.push_back(std::move(f));return S_OK;}
};
struct ID3D12CommandQueue:IUnknown
{
    ID3D12Device* device;bool fail=false;UINT64 signaled=0;ID3D12Fence* fence=nullptr;
    explicit ID3D12CommandQueue(ID3D12Device* d):device(d){}
    HRESULT GetDevice(void*,void** out){*out=device;device->AddRef();return S_OK;}
    HRESULT Signal(ID3D12Fence* f,UINT64 value){fence=f;signaled=value;return fail?E_FAIL:S_OK;}
};
namespace Microsoft::WRL
{
template<class T>class ComPtr
{
    T* p=nullptr;
  public:
    ComPtr()=default;
    ComPtr(T* v):p(v){if(p)p->AddRef();}
    ComPtr(const ComPtr& v):ComPtr(v.p){}
    ComPtr(ComPtr&& v)noexcept:p(v.p){v.p=nullptr;}
    ~ComPtr(){if(p)p->Release();}
    ComPtr& operator=(const ComPtr& v){return *this=v.p;}
    ComPtr& operator=(ComPtr&& v)noexcept{if(p)p->Release();p=v.p;v.p=nullptr;return *this;}
    ComPtr& operator=(T* v){if(v)v->AddRef();if(p)p->Release();p=v;return *this;}
    T* Get()const{return p;} T* operator->()const{return p;}
    void Attach(T* v){assert(!p);p=v;}
    explicit operator bool()const{return p!=nullptr;}
    T** operator&(){assert(!p);return &p;}
};
}
namespace GpuFence
{
enum class State{Pending,Complete,Removed,Unavailable};
inline State Read(ID3D12Fence* f,UINT64 n){if(!f)return State::Unavailable;auto x=f->GetCompletedValue();return x==UINT64_MAX?State::Removed:x>=n?State::Complete:State::Pending;}
}
namespace DeferredRelease
{
struct Entry{std::function<bool()> ready;std::function<void()> release;};
inline std::vector<Entry> entries;
inline void EnqueueWhen(std::function<bool()> ready,std::function<void()> release){entries.push_back({std::move(ready),std::move(release)});}
inline void Collect(){std::erase_if(entries,[](Entry& e){if(!e.ready())return false;e.release();return true;});}
}
