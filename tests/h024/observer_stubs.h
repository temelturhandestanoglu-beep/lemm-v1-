#include <array>
#include <cstdint>
#include <functional>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string>
#include <utility>
#include "ExternalNrFfxPolicy.h"

#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
using UINT=unsigned;using UINT64=uint64_t;using DWORD=unsigned;using ULONGLONG=uint64_t;
using HRESULT=int;
static bool SUCCEEDED(HRESULT result){return result>=0;}
enum { D3D12_COMMAND_LIST_TYPE_DIRECT=0, D3D12_COMMAND_LIST_TYPE_COMPUTE=1 };
struct IUnknown { int refs=1; virtual ~IUnknown()=default; void AddRef(){++refs;}void Release(){--refs;} };
struct ID3D12CommandList:IUnknown{};
struct ID3D12GraphicsCommandList:ID3D12CommandList{};
struct ID3D12Resource:IUnknown{};
struct ID3D12Fence:IUnknown{UINT64 completed=0;UINT64 GetCompletedValue(){return completed;}};
struct ID3D12CommandQueue:IUnknown{
 struct Desc{unsigned Type=D3D12_COMMAND_LIST_TYPE_DIRECT;}desc;
 Desc GetDesc(){return desc;}
 HRESULT signalResult=0;UINT64 signaled=0;
 HRESULT Signal(ID3D12Fence*,UINT64 value){signaled=value;return signalResult;}
};
template<class T> class ComPtr {
 T* p=nullptr;
 public:
 ComPtr()=default;ComPtr(T* q):p(q){if(p)p->AddRef();}
 ComPtr(const ComPtr& q):ComPtr(q.p){}
 template<class U> ComPtr(const ComPtr<U>& q):ComPtr(q.Get()){}
 ComPtr(ComPtr&& q)noexcept:p(std::exchange(q.p,nullptr)){}
 ~ComPtr(){Reset();}
 ComPtr& operator=(const ComPtr& q){if(p!=q.p){Reset();p=q.p;if(p)p->AddRef();}return *this;}
 ComPtr& operator=(ComPtr&& q)noexcept{if(this!=&q){Reset();p=std::exchange(q.p,nullptr);}return *this;}
 ComPtr& operator=(T* q){return *this=ComPtr(q);}
 T* Get()const{return p;}T* operator->()const{return p;}explicit operator bool()const{return p!=nullptr;}
 void Reset(){if(auto old=std::exchange(p,nullptr))old->Release();}
};
constexpr unsigned BUFFER_COUNT=3;
struct IFGFeature_Dx12{};
struct State{IFGFeature_Dx12* currentFG=nullptr;static State& Instance(){static State s;return s;}};
namespace InputOwnership{bool NativeFfxFG(){return true;}}
static DWORD sourceThread=101;
static DWORD GetCurrentThreadId(){return sourceThread;}
static ULONGLONG GetTickCount64(){return 100;}
static void check(bool v,const char* message){if(!v)throw std::runtime_error(message);}
