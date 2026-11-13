#pragma once
// Dar Win32/D3D12 sınır çiftleri. GPU veya Windows çalıştırılmaz.
#include <atomic>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include <limits>
using HRESULT=std::int32_t;using UINT=unsigned;using UINT64=std::uint64_t;
using ULONG=unsigned long;using DWORD=std::uint32_t;using BOOL=int;using HANDLE=void*;
inline constexpr HRESULT S_OK=0,E_FAIL=-1,E_UNEXPECTED=-2,E_INVALIDARG=-3,E_OUTOFMEMORY=-4,E_NOINTERFACE=-5;
inline constexpr HRESULT DXGI_ERROR_DEVICE_REMOVED=-6;
inline bool FAILED(HRESULT hr){return hr<0;}inline bool SUCCEEDED(HRESULT hr){return hr>=0;}
#define WINAPI
#define STDMETHODCALLTYPE
#define IID_PPV_ARGS(value) 0,reinterpret_cast<void**>(value)
inline constexpr int FALSE=0,TRUE=1,D3D12_FENCE_FLAG_NONE=0,D3D12_COMMAND_LIST_TYPE_DIRECT=0;
inline constexpr DWORD WAIT_TIMEOUT=258,WAIT_OBJECT_0=0;
inline unsigned hostWaits=0,eventCreates=0;inline DWORD lastWaitMs=0;
inline HANDLE CreateEventW(void*,BOOL,BOOL,void*){++eventCreates;return reinterpret_cast<void*>(1);}
inline DWORD WaitForSingleObject(HANDLE,DWORD ms){++hostWaits;lastWaitMs=ms;return WAIT_TIMEOUT;}
inline BOOL CloseHandle(HANDLE){return TRUE;}
struct IUnknown {
    unsigned refs=1,releaseCalls=0,zeroTransitions=0;
    virtual ~IUnknown()=default;
    virtual ULONG AddRef(){return ++refs;}
    virtual ULONG Release(){++releaseCalls;if(refs&&!--refs)++zeroTransitions;return refs;}
    virtual HRESULT QueryInterface(int,void** out){*out=this;AddRef();return S_OK;}
};
struct ID3D12CommandAllocator: IUnknown{};
struct ID3D12PipelineState: IUnknown{};
struct ID3D12CommandList: IUnknown{};
struct ID3D12GraphicsCommandList: ID3D12CommandList {
    HRESULT closeResult=S_OK,resetResult=S_OK;unsigned closes=0,resets=0;
    virtual HRESULT Close(){++closes;return closeResult;}
    virtual HRESULT Reset(ID3D12CommandAllocator*,ID3D12PipelineState*){++resets;return resetResult;}
};
using ID3D12GraphicsCommandList10=ID3D12GraphicsCommandList;
struct ID3D12Fence: IUnknown {
    UINT64 completed=0;HRESULT eventResult=S_OK;
    UINT64 GetCompletedValue(){return completed;}
    HRESULT SetEventOnCompletion(UINT64,HANDLE){return eventResult;}
};
struct ID3D12Device: IUnknown {
    HRESULT removed=S_OK,fenceResult=S_OK,allocatorResult=S_OK,listResult=S_OK;
    std::vector<std::unique_ptr<ID3D12CommandAllocator>> allocators;
    std::vector<std::unique_ptr<ID3D12GraphicsCommandList>> lists;
    std::vector<std::unique_ptr<ID3D12Fence>> fences;
    HRESULT GetDeviceRemovedReason(){return removed;}
    HRESULT CreateFence(UINT64,int,int,void** out){
        if(FAILED(fenceResult))return fenceResult;
        fences.push_back(std::make_unique<ID3D12Fence>());*out=fences.back().get();return S_OK;}
    HRESULT CreateCommandAllocator(int,int,void** out){
        if(FAILED(allocatorResult))return allocatorResult;
        allocators.push_back(std::make_unique<ID3D12CommandAllocator>());*out=allocators.back().get();return S_OK;}
    HRESULT CreateCommandList(UINT,int,ID3D12CommandAllocator*,ID3D12PipelineState*,int,void** out){
        if(FAILED(listResult))return listResult;
        lists.push_back(std::make_unique<ID3D12GraphicsCommandList>());*out=lists.back().get();return S_OK;}
};
struct ID3D12CommandQueue: IUnknown {
    std::string name;std::vector<std::string>* trace=nullptr;
    IUnknown* identity=nullptr;HRESULT queryResult=S_OK,signalResult=S_OK,waitResult=S_OK;
    unsigned executes=0,signals=0,waits=0,throwExecute=0;
    bool autoComplete=false;ID3D12Fence* waitedFence=nullptr;UINT64 waitedValue=0,lastSignal=0;
    explicit ID3D12CommandQueue(std::string n="Q",std::vector<std::string>* events=nullptr):name(std::move(n)),trace(events){}
    HRESULT QueryInterface(int,void** out)override{
        if(FAILED(queryResult)){*out=nullptr;return queryResult;}
        *out=identity?identity:static_cast<IUnknown*>(this);static_cast<IUnknown*>(*out)->AddRef();return S_OK;}
    void ExecuteCommandLists(UINT count,ID3D12CommandList* const*){
        executes+=count;if(trace)trace->push_back(name+".Execute");
        if(throwExecute&&executes==throwExecute)throw std::runtime_error("CPU sınırında gönderim kesildi");}
    HRESULT Signal(ID3D12Fence* fence,UINT64 value){
        ++signals;lastSignal=value;if(trace)trace->push_back(name+".Signal");
        if(SUCCEEDED(signalResult)&&autoComplete&&(!waitedFence||waitedFence->completed>=waitedValue))fence->completed=value;
        return signalResult;}
    HRESULT Wait(ID3D12Fence* fence,UINT64 value){
        ++waits;if(trace)trace->push_back(name+".Wait");
        if(SUCCEEDED(waitResult)){waitedFence=fence;waitedValue=value;}return waitResult;}
};
