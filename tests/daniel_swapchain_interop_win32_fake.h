#pragma once
#include <array>
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <new>
#include <optional>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace AllocationFault {
inline thread_local bool armed=false,paused=false,fired=false,afterNative=false;
inline thread_local unsigned remaining=0,attempts=0;
inline void Arm(unsigned index){armed=true;paused=fired=afterNative=false;remaining=index;attempts=0;}
inline void Stop(){armed=false;}
struct Boundary {bool before=paused;Boundary(){paused=true;}~Boundary(){paused=before;}};
}

#define STDMETHODCALLTYPE
#define WINAPI
using HRESULT = std::int32_t;
using LONG = std::int32_t;
using ULONG = std::uint32_t;
using UINT = std::uint32_t;
using DWORD = std::uint32_t;
using BOOL = int;
using HANDLE = void*;
using PVOID = void*;
using SIZE_T = std::size_t;
constexpr BOOL FALSE = 0;
constexpr HRESULT S_OK=0, S_FALSE=1, E_FAIL=std::int32_t(0x80004005), E_POINTER=std::int32_t(0x80004003),
    E_NOINTERFACE=std::int32_t(0x80004002), E_INVALIDARG=std::int32_t(0x80070057), E_OUTOFMEMORY=std::int32_t(0x8007000E),
    DXGI_ERROR_NOT_FOUND=std::int32_t(0x887A0002);
constexpr LONG NO_ERROR=0;
constexpr DWORD ERROR_INVALID_PARAMETER=87, ERROR_NO_MORE_FILES=18, ERROR_NOT_ENOUGH_MEMORY=8,
    ERROR_ACCESS_DENIED=5, ERROR_BUSY=170, TH32CS_SNAPTHREAD=4,
    THREAD_SUSPEND_RESUME=2, THREAD_GET_CONTEXT=8, THREAD_SET_CONTEXT=16, THREAD_QUERY_INFORMATION=64;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(std::intptr_t(-1))
constexpr bool SUCCEEDED(HRESULT hr){return hr>=0;}
constexpr bool FAILED(HRESULT hr){return hr<0;}
struct GUID {std::uint32_t Data1;std::uint16_t Data2,Data3;std::uint8_t Data4[8];bool operator==(const GUID&)const=default;};
using REFIID=const GUID&;
using REFGUID=const GUID&;
constexpr GUID IID_IUnknown{1,0,0,{}},IID_ID3D12Device{2,0,0,{}},IID_ID3D12CommandQueue{3,0,0,{}},
    IID_IDXGISwapChain3{4,0,0,{}},ForeignIID{5,0,0,{}},IID_IDXGISwapChain{10,0,0,{}},
    IID_IDXGISwapChain1{11,0,0,{}},IID_IDXGISwapChain2{12,0,0,{}},IID_IDXGISwapChain4{13,0,0,{}},
    IID_IDXGIDeviceSubObject{14,0,0,{}};
struct IUnknown {virtual HRESULT QueryInterface(REFIID,void**)=0;virtual ULONG AddRef()=0;virtual ULONG Release()=0;};
struct ID3D12Device: IUnknown {};
enum D3D12_COMMAND_LIST_TYPE{D3D12_COMMAND_LIST_TYPE_DIRECT,D3D12_COMMAND_LIST_TYPE_COMPUTE};
struct D3D12_COMMAND_QUEUE_DESC {D3D12_COMMAND_LIST_TYPE Type=D3D12_COMMAND_LIST_TYPE_DIRECT;};
struct ID3D12CommandQueue: IUnknown {virtual HRESULT GetDevice(REFIID,void**)=0;virtual D3D12_COMMAND_QUEUE_DESC GetDesc()=0;};
using DXGI_FORMAT=UINT;
struct DXGI_SWAP_CHAIN_DESC {UINT BufferCount=2;};
struct IDXGISwapChain: IUnknown {
    virtual HRESULT SetPrivateData(REFGUID,UINT,const void*)=0;
    virtual HRESULT SetPrivateDataInterface(REFGUID,const IUnknown*)=0;
    virtual HRESULT GetPrivateData(REFGUID,UINT*,void*)=0;
    virtual HRESULT GetParent(REFIID,void**)=0;
    virtual HRESULT GetDevice(REFIID,void**)=0;
    virtual void Pad8(){} virtual void Pad9(){} virtual void Pad10(){} virtual void Pad11(){}
    virtual HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC*)=0;
    virtual HRESULT ResizeBuffers(UINT,UINT,UINT,DXGI_FORMAT,UINT)=0;
    virtual void Pad14(){} virtual void Pad15(){}
    virtual void Pad16(){} virtual void Pad17(){} virtual void Pad18(){} virtual void Pad19(){}
    virtual void Pad20(){} virtual void Pad21(){} virtual void Pad22(){} virtual void Pad23(){}
    virtual void Pad24(){} virtual void Pad25(){} virtual void Pad26(){} virtual void Pad27(){}
    virtual void Pad28(){} virtual void Pad29(){} virtual void Pad30(){} virtual void Pad31(){}
    virtual void Pad32(){} virtual void Pad33(){} virtual void Pad34(){} virtual void Pad35(){}
    virtual void Pad36(){} virtual void Pad37(){} virtual void Pad38(){}
    virtual HRESULT ResizeBuffers1(UINT,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown* const*)=0;
};
using IDXGISwapChain3=IDXGISwapChain;
using IDXGIDeviceSubObject=IDXGISwapChain;

namespace Microsoft::WRL {
template<class T> class ComPtr {
    T* p=nullptr;
public:
    ComPtr()=default;
    ~ComPtr(){if(p)p->Release();}
    ComPtr(const ComPtr&)=delete;
    ComPtr& operator=(const ComPtr&)=delete;
    ComPtr(ComPtr&& other)noexcept:p(other.Detach()){}
    ComPtr& operator=(ComPtr&& other)noexcept{if(this!=&other){if(p)p->Release();p=other.Detach();}return *this;}
    T* Get()const{return p;}
    T** GetAddressOf(){return &p;}
    T* operator->()const{return p;}
    explicit operator bool()const{return p!=nullptr;}
    void Attach(T* v){if(p)p->Release();p=v;}
    T* Detach(){return std::exchange(p,nullptr);}
};
}
enum class FGNvngxReplacement{Custom,Daniel};
struct FakeSetting {FGNvngxReplacement v=FGNvngxReplacement::Daniel;FGNvngxReplacement value_or_default()const{return v;}};
struct Config {
    struct Flag {bool value=false;bool value_or_default()const{return value;}};
    Flag FGDontUseSwapchainBuffers;
    FakeSetting FGNvngxReplacement;
    struct BackendSetting {
        std::string value;
        BackendSetting& operator=(const char* next){value=next;return *this;}
        const std::string& value_or_default()const{return value;}
    } NrBackend;
    struct Profile {bool enabled=false,present=false;};
    template<class Kind> Profile NrProfile(Kind)const{return {};}
    static Config* Instance(){static Config c;return &c;}
};
struct State {FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;static State& Instance(){static State s;return s;}};
namespace Fake {
inline bool hostCaller=true;
inline bool hostModuleLoaded=true,nrReady=false;
inline std::map<IUnknown*,IUnknown*> realObjects;
inline DWORD error=0;
inline int openHandles=0,beginCalls=0,attachCalls=0,commitCalls=0,abortCalls=0,threadIndex=0;
inline int failBegin=0,failSnapshot=0,failOpen=0,failEnroll=0,failAttach=0,failCommit=0;
inline int failQuery=0,queryCalls=0,protectCalls=0,enrollCalls=0;
inline std::vector<int> failProtectCalls;
inline DWORD pageState=0x1000,defaultProtect=2;
inline std::map<std::uintptr_t,DWORD> protection;
inline std::map<PVOID volatile*,void*> entries;
struct Publication{PVOID volatile* entry;void* before;void* after;};
inline std::vector<Publication> publications;
inline std::function<void(PVOID volatile*,void*,void*)> onCas;
inline bool lostExecute=false,casOnReadonly=false;
struct Hook {void* target=nullptr;void* replacement=nullptr;};
inline std::vector<Hook> pending,installed;
inline std::function<void()> onCommit;
inline const void* caller=reinterpret_cast<void*>(std::uintptr_t(0x1234));
}
namespace DanielRuntime {
inline bool IsHostCaller(const void*){return Fake::hostModuleLoaded&&Fake::hostCaller;}
inline bool NrReady(){return Fake::nrReady;}
}
namespace Util {
// Native unwrapping is a borrowed-pointer boundary. The production factory
// helper, not this map, chooses which endpoint gets the queue association.
inline bool CheckForRealObject(const char*,IUnknown* object,IUnknown** result){
    auto found=Fake::realObjects.find(object);
    if(found==Fake::realObjects.end())return false;
    *result=found->second;return true;
}
}
inline const void* _ReturnAddress(){return Fake::caller;}
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
struct THREADENTRY32 {DWORD dwSize;DWORD cntUsage=0,th32ThreadID=0,th32OwnerProcessID=0;};
inline DWORD GetCurrentProcessId(){return 111;}
inline DWORD GetCurrentThreadId(){return 1;}
inline HANDLE GetCurrentThread(){return reinterpret_cast<HANDLE>(std::uintptr_t(1));}
inline DWORD GetLastError(){return Fake::error;}
inline HANDLE CreateToolhelp32Snapshot(DWORD,DWORD){
    if(Fake::failSnapshot){Fake::error=ERROR_ACCESS_DENIED;return INVALID_HANDLE_VALUE;}
    ++Fake::openHandles;return reinterpret_cast<HANDLE>(std::uintptr_t(100));
}
inline BOOL Thread32First(HANDLE,THREADENTRY32* e){Fake::threadIndex=0;e->th32OwnerProcessID=111;e->th32ThreadID=1;return 1;}
inline BOOL Thread32Next(HANDLE,THREADENTRY32* e){
    if(++Fake::threadIndex==1){e->th32OwnerProcessID=111;e->th32ThreadID=2;return 1;}
    Fake::error=ERROR_NO_MORE_FILES;return 0;
}
inline HANDLE OpenThread(DWORD,BOOL,DWORD id){
    if(Fake::failOpen){Fake::error=ERROR_ACCESS_DENIED;return nullptr;}
    ++Fake::openHandles;return reinterpret_cast<HANDLE>(std::uintptr_t(id));
}
inline BOOL CloseHandle(HANDLE){--Fake::openHandles;return 1;}
struct DETOUR_TRAMPOLINE {};
using PDETOUR_TRAMPOLINE=DETOUR_TRAMPOLINE*;
inline LONG DetourTransactionBegin(){++Fake::beginCalls;Fake::pending.clear();return Fake::failBegin?ERROR_BUSY:0;}
inline LONG DetourUpdateThread(HANDLE){++Fake::enrollCalls;return Fake::failEnroll?ERROR_ACCESS_DENIED:0;}
inline LONG DetourAttachEx(void** p,void* replacement,PDETOUR_TRAMPOLINE* trampoline,void**,void**){
    ++Fake::attachCalls;
    if(Fake::failAttach)return ERROR_ACCESS_DENIED;
    *trampoline=reinterpret_cast<PDETOUR_TRAMPOLINE>(*p);
    Fake::pending.push_back({*p,replacement});return 0;
}
inline LONG DetourTransactionAbort(){++Fake::abortCalls;Fake::pending.clear();return 0;}
inline LONG DetourTransactionCommit(){
    ++Fake::commitCalls;
    if(Fake::onCommit)Fake::onCommit();
    if(Fake::failCommit){Fake::pending.clear();return ERROR_ACCESS_DENIED;}
    Fake::installed.insert(Fake::installed.end(),Fake::pending.begin(),Fake::pending.end());Fake::pending.clear();return 0;
}
constexpr DWORD MEM_COMMIT=0x1000,PAGE_NOACCESS=1,PAGE_READONLY=2,PAGE_READWRITE=4,PAGE_WRITECOPY=8,
    PAGE_EXECUTE=0x10,PAGE_EXECUTE_READ=0x20,PAGE_EXECUTE_READWRITE=0x40,PAGE_EXECUTE_WRITECOPY=0x80,
    PAGE_GUARD=0x100,PAGE_NOCACHE=0x200,PAGE_WRITECOMBINE=0x400;
struct MEMORY_BASIC_INFORMATION {PVOID BaseAddress=nullptr;SIZE_T RegionSize=0;DWORD State=0,Protect=0;};
inline SIZE_T VirtualQuery(const void* address,MEMORY_BASIC_INFORMATION* memory,SIZE_T bytes){
    AllocationFault::Boundary external;
    ++Fake::queryCalls;if(Fake::failQuery){Fake::error=ERROR_ACCESS_DENIED;return 0;}
    const auto base=reinterpret_cast<std::uintptr_t>(address)&~std::uintptr_t(4095);
    memory->BaseAddress=reinterpret_cast<void*>(base);memory->RegionSize=4096;memory->State=Fake::pageState;
    memory->Protect=Fake::protection.count(base)?Fake::protection[base]:Fake::defaultProtect;
    return bytes;
}
inline BOOL VirtualProtect(void* address,SIZE_T,DWORD protect,DWORD* previous){
    AllocationFault::Boundary external;
    ++Fake::protectCalls;
    for(int call:Fake::failProtectCalls)if(call==Fake::protectCalls){Fake::error=ERROR_ACCESS_DENIED;return 0;}
    const auto base=reinterpret_cast<std::uintptr_t>(address)&~std::uintptr_t(4095);
    *previous=Fake::protection.count(base)?Fake::protection[base]:Fake::defaultProtect;
    const DWORD execute=PAGE_EXECUTE|PAGE_EXECUTE_READ|PAGE_EXECUTE_READWRITE|PAGE_EXECUTE_WRITECOPY;
    if((*previous&execute)&&!(protect&execute))Fake::lostExecute=true;
    Fake::protection[base]=protect;return 1;
}
inline PVOID ReadPointerAcquire(PVOID const volatile* source){
    auto* entry=const_cast<PVOID volatile*>(source);
    const auto found=Fake::entries.find(entry);
    return found==Fake::entries.end()?*source:found->second;
}
inline void* InterlockedCompareExchangePointer(void* volatile* entry,void* exchange,void* compare){
    AllocationFault::Boundary external;
    const auto base=reinterpret_cast<std::uintptr_t>(entry)&~std::uintptr_t(4095);
    const auto protect=Fake::protection.count(base)?Fake::protection[base]:Fake::defaultProtect;
    if(!(protect&(PAGE_READWRITE|PAGE_WRITECOPY|PAGE_EXECUTE_READWRITE|PAGE_EXECUTE_WRITECOPY)))Fake::casOnReadonly=true;
    if((exchange||compare)&&Fake::onCas)Fake::onCas(entry,exchange,compare);
    const auto found=Fake::entries.find(entry);
    void* previous=found==Fake::entries.end()?*entry:found->second;
    if(previous==compare){Fake::entries[entry]=exchange;if(exchange||compare)Fake::publications.push_back({entry,previous,exchange});}
    return previous;
}

struct Device: ID3D12Device {
    ULONG refs=1;IUnknown* identity=nullptr;
    HRESULT QueryInterface(REFIID iid,void** out)override{
        if(!out)return E_POINTER;
        *out=nullptr;
        if(iid==IID_IUnknown){*out=identity?identity:this;static_cast<IUnknown*>(*out)->AddRef();return S_OK;}
        if(iid==IID_ID3D12Device){*out=this;AddRef();return S_OK;}return E_NOINTERFACE;
    }
    ULONG AddRef()override{return ++refs;}
    ULONG Release()override{assert(refs);return --refs;}
};
struct Queue: ID3D12CommandQueue {
    Device* device;ULONG refs=1;D3D12_COMMAND_LIST_TYPE type=D3D12_COMMAND_LIST_TYPE_DIRECT;
    IUnknown* identity=nullptr;
    std::function<void()> onQuery,onRelease;
    explicit Queue(Device* d):device(d){}
    HRESULT QueryInterface(REFIID iid,void** out)override{
        if(!out)return E_POINTER;
        *out=nullptr;
        if(iid==IID_IUnknown||iid==IID_ID3D12CommandQueue){
            *out=iid==IID_IUnknown&&identity?identity:this;
            static_cast<IUnknown*>(*out)->AddRef();if(onQuery){auto call=std::exchange(onQuery,{});call();}return S_OK;}return E_NOINTERFACE;
    }
    ULONG AddRef()override{return ++refs;}
    ULONG Release()override{assert(refs);const auto remaining=--refs;if(onRelease){auto call=onRelease;call();}return remaining;}
    HRESULT GetDevice(REFIID iid,void** out)override{return device->QueryInterface(iid,out);}
    D3D12_COMMAND_QUEUE_DESC GetDesc()override{return {type};}
};
template<int Family=0> struct Swapchain: IDXGISwapChain {
    Device* device;ULONG refs=1;IUnknown* privateValue=nullptr;GUID privateKey{};
    bool privateKeyPresent=false;
    bool setFails=false,readFails=false,clearFails=false,hasResize=true,readNull=false;
    UINT returnedSize=sizeof(IUnknown*);
    std::map<std::uint32_t,IDXGISwapChain*> aliases;
    IDXGISwapChain* privateOwner=nullptr;
    HRESULT resizeResult=S_OK;int originalCalls=0,resizeCalls=0;void** lastOut=nullptr;GUID lastIid{};
    UINT bufferCount=2;HRESULT descResult=S_OK;
    std::function<void()> onResize,onRead,onGetDevice,onDesc;
    std::vector<IUnknown*> acceptedQueues;
    explicit Swapchain(Device* d):device(d){}
    ~Swapchain(){if(privateValue)privateValue->Release();}
    HRESULT QueryInterface(REFIID iid,void** out)override{
        if(!out)return E_POINTER;
        *out=nullptr;
        if(iid==IID_IUnknown&&privateOwner)return privateOwner->QueryInterface(iid,out);
        if(auto it=aliases.find(iid.Data1);it!=aliases.end()){*out=it->second;it->second->AddRef();return S_OK;}
        if(iid==IID_IUnknown||iid==IID_IDXGISwapChain||iid==IID_IDXGISwapChain1||iid==IID_IDXGISwapChain2||
           iid==IID_IDXGIDeviceSubObject||((iid==IID_IDXGISwapChain3||iid==IID_IDXGISwapChain4)&&hasResize)){
            *out=this;AddRef();return S_OK;
        }
        return E_NOINTERFACE;
    }
    ULONG AddRef()override{return ++refs;}
    ULONG Release()override{assert(refs);return --refs;}
    HRESULT SetPrivateData(REFGUID key,UINT bytes,const void* data)override{
        if(privateOwner)return privateOwner->SetPrivateData(key,bytes,data);
        if(bytes||data||clearFails)return E_FAIL;
        if(privateKeyPresent&&key==privateKey){
            auto* retired=std::exchange(privateValue,nullptr);privateKeyPresent=false;
            if(retired)retired->Release();
        }
        return S_OK;
    }
    HRESULT SetPrivateDataInterface(REFGUID key,const IUnknown* value)override{
        if(privateOwner)return privateOwner->SetPrivateDataInterface(key,value);
        if((value&&setFails)||(!value&&clearFails))return E_FAIL;
        auto* next=const_cast<IUnknown*>(value);if(next)next->AddRef();
        if(privateValue)privateValue->Release();
        // Native Windows probe 44779813063: an interface-null value leaves a
        // pointer-sized null record; only zero-size SetPrivateData erases it.
        privateValue=next;privateKey=key;privateKeyPresent=true;return S_OK;
    }
    HRESULT GetPrivateData(REFGUID key,UINT* size,void* out)override{
        if(privateOwner)return privateOwner->GetPrivateData(key,size,out);
        if(onRead){auto call=std::exchange(onRead,{});call();}
        if(readFails)return E_FAIL;
        if(!privateKeyPresent||key!=privateKey){if(size)*size=0;return DXGI_ERROR_NOT_FOUND;}
        if(!size||*size<sizeof(IUnknown*)||!out)return E_INVALIDARG;
        *size=returnedSize;
        if(readNull){*static_cast<IUnknown**>(out)=nullptr;return S_OK;}
        if(privateValue)privateValue->AddRef();
        *static_cast<IUnknown**>(out)=privateValue;return S_OK;
    }
    HRESULT GetParent(REFIID,void**)override{return E_FAIL;}
    HRESULT GetDevice(REFIID iid,void** out)override{
        ++originalCalls;lastOut=out;lastIid=iid;
        if(onGetDevice){auto call=std::exchange(onGetDevice,{});call();}
        if(!out)return E_POINTER;
        *out=nullptr;
        if(iid==IID_ID3D12Device)return device->QueryInterface(iid,out);
        if(iid==ForeignIID)return HRESULT(100+Family);
        return E_NOINTERFACE;
    }
    HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* out)override{
        if(onDesc){auto call=std::exchange(onDesc,{});call();}
        if(FAILED(descResult))return descResult;
        out->BufferCount=bufferCount;return S_OK;
    }
    HRESULT ResizeBuffers(UINT,UINT,UINT,DXGI_FORMAT,UINT)override{++resizeCalls;return resizeResult;}
    HRESULT ResizeBuffers1(UINT count,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown*const* queues)override{
        AllocationFault::Boundary external;AllocationFault::afterNative=true;
        ++resizeCalls;const auto result=resizeResult;
        const auto n=count?count:bufferCount;
        std::vector<IUnknown*> captured;
        if(queues)captured.assign(queues,queues+n);
        if(onResize){auto call=std::exchange(onResize,{});call();}
        if(SUCCEEDED(result)){if(count)bufferCount=count;if(queues)acceptedQueues=std::move(captured);}
        return result;
    }
};
inline void* Method(IUnknown* object,unsigned slot){return (*reinterpret_cast<void***>(object))[slot];}
inline void* Installed(void* target){for(auto& h:Fake::installed)if(h.target==target)return h.replacement;return target;}
using TestGetDevice=HRESULT(*)(IDXGIDeviceSubObject*,REFIID,void**);
using TestResize=HRESULT(*)(IDXGISwapChain3*,UINT,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown*const*);
inline PVOID volatile* Entry(IUnknown* object,unsigned slot){return &(*reinterpret_cast<void***>(object))[slot];}
inline void* EntryValue(PVOID volatile* entry){return ReadPointerAcquire(entry);}
inline HRESULT Read(IDXGISwapChain* sc,REFIID iid,void** out){return reinterpret_cast<TestGetDevice>(EntryValue(Entry(sc,7)))(sc,iid,out);}
inline HRESULT Resize(IDXGISwapChain* sc,IUnknown*const* queues,UINT count=2){return reinterpret_cast<TestResize>(EntryValue(Entry(sc,39)))(sc,count,1920,1080,28,0,nullptr,queues);}
inline HRESULT ThirdPartyGetDevice(IDXGIDeviceSubObject*,REFIID,void** out){if(out)*out=nullptr;return 107;}
inline void Check(bool good,const char* why){if(!good){std::cerr<<"FAIL: "<<why<<'\n';std::exit(1);}}
