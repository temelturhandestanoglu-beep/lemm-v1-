#pragma once
#include <cstdint>
#include <cassert>
#include <functional>
#include <vector>
#include <utility>
using UINT64=uint64_t;using UINT=unsigned;using DWORD=unsigned;using HRESULT=int;
constexpr HRESULT S_OK=0,E_INVALIDARG=-6,E_POINTER=-1,E_FAIL=-2,E_NOINTERFACE=-3,DXGI_ERROR_DEVICE_REMOVED=-4,DXGI_ERROR_WAS_STILL_DRAWING=-5;
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(x) x
constexpr int D3D12_FENCE_FLAG_NONE=0, FALSE=0, WAIT_OBJECT_0=0, WAIT_TIMEOUT=258, WAIT_FAILED=-1;
struct Event{bool signaled=false;};using HANDLE=Event*;
inline std::function<void()> onWait;
inline int handles=0;inline bool failEvent=false;inline DWORD waitResult=WAIT_TIMEOUT;
inline HANDLE CreateEvent(void*,bool,bool,void*){if(failEvent)return nullptr;++handles;return new Event;}
inline bool CloseHandle(HANDLE h){--handles;delete h;return true;}
inline bool ResetEvent(HANDLE h){h->signaled=false;return true;}
inline DWORD WaitForSingleObject(HANDLE,unsigned){if(onWait)onWait();return waitResult;}
inline DWORD GetLastError(){return 8;}
#ifndef LEMMY103_EXTERNAL_CLOCK
inline UINT64 GetTickCount64(){return 0;}
#else
UINT64 GetTickCount64();
#endif
inline HRESULT HRESULT_FROM_WIN32(DWORD v){return -int(v);}
struct ID3D12CommandQueue;
struct IUnknown{virtual HRESULT QueryInterface(ID3D12CommandQueue**){return E_NOINTERFACE;}virtual HRESULT QueryInterface(IUnknown** out){*out=this;AddRef();return S_OK;}int refs=1;virtual ~IUnknown()=default;void AddRef(){++refs;}unsigned Release(){assert(refs>0);auto r=--refs;if(!r)delete this;return r;}};
struct ID3D12Fence: IUnknown{UINT64 value=0;HRESULT registerResult=S_OK;UINT64 GetCompletedValue(){return value;}HRESULT SetEventOnCompletion(UINT64,HANDLE){return registerResult;}};
struct ID3D12Device: IUnknown{int created=0;HRESULT createResult=S_OK;ID3D12Fence* last=nullptr;HRESULT CreateFence(UINT64,int,ID3D12Fence** f){if(FAILED(createResult))return createResult;++created;last=*f=new ID3D12Fence;return S_OK;}};
struct ID3D12CommandQueue: IUnknown{ID3D12Device* device;HRESULT signalResult=S_OK,deviceResult=S_OK;bool complete=true,removed=false;int signals=0;HRESULT QueryInterface(ID3D12CommandQueue** q) override{*q=this;AddRef();return S_OK;}explicit ID3D12CommandQueue(ID3D12Device* d):device(d){} HRESULT GetDevice(ID3D12Device** d){if(FAILED(deviceResult))return deviceResult;*d=device;device->AddRef();return S_OK;}HRESULT Signal(ID3D12Fence* f,UINT64 target){++signals;if(FAILED(signalResult))return signalResult;if(removed)f->value=UINT64_MAX;else if(complete)f->value=target;return S_OK;}};
namespace DeferredRelease{struct Item{std::function<bool()> ready;std::function<void()> destroy;};inline std::vector<Item> items;inline void EnqueueWhen(std::function<bool()> a,std::function<void()> b){items.push_back({a,b});}inline void Collect(){for(auto i=items.begin();i!=items.end();)if(i->ready()){i->destroy();i=items.erase(i);}else ++i;}}
