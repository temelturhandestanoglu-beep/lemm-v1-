#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <functional>
#include <iostream>
#include <limits>
#include <map>
#include <mutex>
#include <new>
#include <string>
#include <utility>
#include <vector>

using UINT=unsigned; using UINT64=std::uint64_t; using ULONG=unsigned;
using HRESULT=std::int32_t;
constexpr HRESULT E_POINTER=std::int32_t(0x80004003);
constexpr HRESULT S_OK=0,E_FAIL=std::int32_t(0x80004005),E_NOINTERFACE=std::int32_t(0x80004002),
    DXGI_ERROR_NOT_FOUND=std::int32_t(0x887a0002),E_INVALIDARG=std::int32_t(0x80070057);
constexpr bool FAILED(HRESULT hr){return hr<0;} constexpr bool SUCCEEDED(HRESULT hr){return hr>=0;}
struct GUID {std::uint32_t a;std::uint16_t b,c;std::uint8_t d[8];bool operator==(const GUID&)const=default;};
inline unsigned nextId=100;
template<class T> const GUID& Id(){static GUID id{++nextId,0,0,{}};return id;}
template<class T> const GUID& PointerId(T**){return Id<T>();}
using REFIID=const GUID&;
#define STDMETHODCALLTYPE
#define WINAPI
#define IID_PPV_ARGS(pp) PointerId(pp),reinterpret_cast<void**>(pp)
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_FENCE_FLAG_NONE=0;
struct D3D12_COMMAND_QUEUE_DESC{int Type=0;};
struct IUnknown {
    ULONG refs=1; bool heap=false;
    virtual ~IUnknown()=default;
    virtual HRESULT QueryInterface(const GUID& iid,void** out){
        *out=nullptr;if(iid!=Id<IUnknown>())return E_NOINTERFACE;*out=this;AddRef();return S_OK;
    }
    virtual ULONG AddRef(){return ++refs;}
    virtual ULONG Release(){auto n=--refs;if(!n&&heap)delete this;return n;}
};
inline const GUID& IID_IUnknown=Id<IUnknown>();
namespace Microsoft::WRL {
template<class T> class ComPtr {
    T* p=nullptr;
public:
    ComPtr()=default; ComPtr(T* v):p(v){if(p)p->AddRef();}
    ComPtr(const ComPtr& v):ComPtr(v.p){} ComPtr(ComPtr&& v):p(std::exchange(v.p,nullptr)){}
    ~ComPtr(){if(p)p->Release();}
    ComPtr& operator=(T* v){if(v)v->AddRef();if(p)p->Release();p=v;return *this;}
    ComPtr& operator=(const ComPtr& v){return *this=v.p;}
    ComPtr& operator=(ComPtr&& v){if(p)p->Release();p=std::exchange(v.p,nullptr);return *this;}
    T* Get()const{return p;} T* operator->()const{return p;} explicit operator bool()const{return p!=nullptr;}
    T** operator&(){Reset();return &p;} T** GetAddressOf(){return &p;}
    void Reset(){if(auto* old=std::exchange(p,nullptr))old->Release();}
    void Attach(T* v){Reset();p=v;}
};
}
using Microsoft::WRL::ComPtr;
struct ID3D12Fence: IUnknown {UINT64 completed=0;UINT64 GetCompletedValue(){return completed;}};
struct ID3D12Device;
namespace DlssNr::Submission {struct ILogicalCommandList: IUnknown {};}
struct ID3D12CommandList: IUnknown {
    ID3D12Device* device; bool logical=false,readFails=false;unsigned submits=0;
    std::map<std::uint32_t,std::vector<unsigned char>> data;
    std::map<std::uint32_t,IUnknown*> objects;
    ~ID3D12CommandList(){for(auto [key,value]:objects){(void)key;if(value)value->Release();}}
    explicit ID3D12CommandList(ID3D12Device* d):device(d){}
    HRESULT QueryInterface(const GUID& iid,void** out)override{
        if(iid==Id<DlssNr::Submission::ILogicalCommandList>()){
            *out=logical?this:nullptr;if(logical)AddRef();return logical?S_OK:E_NOINTERFACE;
        }
        return IUnknown::QueryInterface(iid,out);
    }
    HRESULT GetDevice(const GUID&,void**);
    HRESULT SetPrivateData(const GUID& tag,UINT bytes,const void* value){
        if(!bytes){data.erase(tag.a);auto i=objects.find(tag.a);if(i!=objects.end()){auto* old=i->second;objects.erase(i);if(old)old->Release();}return S_OK;}
        auto* first=static_cast<const unsigned char*>(value);data[tag.a]={first,first+bytes};return S_OK;
    }
    HRESULT SetPrivateDataInterface(const GUID& tag,const IUnknown* value){
        auto* next=const_cast<IUnknown*>(value);if(next)next->AddRef();
        SetPrivateData(tag,0,nullptr);if(next)objects[tag.a]=next;return S_OK;
    }
    HRESULT GetPrivateData(const GUID& tag,UINT* bytes,void* value){
        if(readFails)return E_FAIL;
        auto obj=objects.find(tag.a);if(obj!=objects.end()){if(!value){*bytes=sizeof(IUnknown*);return S_OK;}if(*bytes<sizeof(IUnknown*))return E_INVALIDARG;*bytes=sizeof(IUnknown*);*static_cast<IUnknown**>(value)=obj->second;if(obj->second)obj->second->AddRef();return S_OK;}
        auto i=data.find(tag.a);if(i==data.end())return DXGI_ERROR_NOT_FOUND;
        if(!value){*bytes=static_cast<UINT>(i->second.size());return S_OK;}
        if(*bytes<i->second.size())return E_INVALIDARG;
        *bytes=static_cast<UINT>(i->second.size());std::memcpy(value,i->second.data(),*bytes);return S_OK;
    }
    int GetType(){return D3D12_COMMAND_LIST_TYPE_DIRECT;}
};
using ID3D12GraphicsCommandList=ID3D12CommandList;
struct ID3D12CommandQueue: IUnknown {
    ID3D12Device* device; IUnknown* identity=nullptr;
    bool native=true,waitFails=false,signalFails=false;
    unsigned waits=0,signals=0,executions=0;int type=0;
    std::vector<std::pair<ComPtr<ID3D12Fence>,UINT64>> issued;
    std::vector<std::pair<ComPtr<ID3D12Fence>,UINT64>> dependencies;
    std::function<void()> onExecute;
    explicit ID3D12CommandQueue(ID3D12Device* d):device(d){}
    HRESULT QueryInterface(const GUID& iid,void** out)override{
        if(iid==Id<IUnknown>()&&identity)return identity->QueryInterface(iid,out);
        return IUnknown::QueryInterface(iid,out);
    }
    HRESULT GetDevice(const GUID&,void**);
    D3D12_COMMAND_QUEUE_DESC GetDesc(){return {type};}
    HRESULT Wait(ID3D12Fence* fence,UINT64 value){++waits;dependencies.emplace_back(fence,value);return waitFails?E_FAIL:S_OK;}
    HRESULT Signal(ID3D12Fence* f,UINT64 value){++signals;if(signalFails)return E_FAIL;issued.emplace_back(f,value);return S_OK;}
    void Complete(){for(const auto& [f,v]:issued)f->completed=std::max(f->completed,v);issued.clear();}
    void ExecuteCommandLists(UINT count,ID3D12CommandList* const* lists){
        ++executions;for(UINT i=0;i<count;++i)++lists[i]->submits;
        if(onExecute){auto cb=std::move(onExecute);cb();}
    }
};
struct ID3D12Device: IUnknown {
    HRESULT QueryInterface(const GUID& iid,void** out)override{
        if(iid==Id<ID3D12Device>()){*out=this;AddRef();return S_OK;}return IUnknown::QueryInterface(iid,out);
    }
    HRESULT CreateCommandQueue(const D3D12_COMMAND_QUEUE_DESC*,const GUID&,void** out){
        auto* q=new ID3D12CommandQueue(this);q->heap=true;*out=q;return S_OK;
    }
    HRESULT CreateFence(UINT64,int,const GUID&,void** out){auto* f=new ID3D12Fence;f->heap=true;*out=f;return S_OK;}
};
struct ID3D12Resource: IUnknown { ID3D12Device* device; explicit ID3D12Resource(ID3D12Device* d):device(d){}
    HRESULT GetDevice(const GUID& iid,void** out){return device->QueryInterface(iid,out);} };
inline HRESULT ID3D12CommandQueue::GetDevice(const GUID& iid,void** out){return device->QueryInterface(iid,out);}
inline HRESULT ID3D12CommandList::GetDevice(const GUID& iid,void** out){return device->QueryInterface(iid,out);}
#include "../OptiScaler/dlssnr/submission/SubmissionTls.h"
namespace Dx12SceneDepth {
using RawExecute=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*);
using RecordingObserver=void(*)(ID3D12GraphicsCommandList*);
inline std::atomic<RecordingObserver> recordingResetObserver{};
inline thread_local unsigned forwardingNative=0;
inline ComPtr<IUnknown> Identity(IUnknown* value){ComPtr<IUnknown> result;if(value)value->QueryInterface(IID_PPV_ARGS(&result));return result;}
inline bool NativeQueue(ID3D12CommandQueue* q){return q&&q->native;}
inline std::function<void(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*)> interceptRaw;
inline void Raw(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists){
    if(interceptRaw){auto invoke=std::exchange(interceptRaw,{});invoke(q,n,lists);}
    else q->ExecuteCommandLists(n,lists);
}
inline RawExecute QueueRaw(ID3D12CommandQueue* q){return NativeQueue(q)?Raw:nullptr;}
struct SubmissionBook {
    using PhysicalOrder=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*,RawExecute);
    inline static std::atomic<PhysicalOrder> physicalOrder{};
    static SubmissionBook& Instance(){static SubmissionBook b;return b;}
    void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw){raw(q,n,lists);}
};
inline void Physical(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists){
    DlssNr::Submission::PhysicalSubmissionScope104 scope(q,n,lists);
    if(auto order=SubmissionBook::physicalOrder.load())order(q,n,lists,Raw);else Raw(q,n,lists);
}
}
namespace DlssNr::AmdBridge {inline bool EnsureSubmissionHook(ID3D12CommandQueue* q,bool){q->native=true;return true;}}
namespace DanielRuntime {inline bool NrReady(){return true;} inline bool FgReady(){return true;}}
inline void Check(bool value,const char* message){if(!value){std::cerr<<"FAIL: "<<message<<'\n';std::exit(1);}}
