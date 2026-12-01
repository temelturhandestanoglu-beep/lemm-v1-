// The hooked public entries, lower reuse, native release and both resize bodies are injected verbatim.
#include "framegen/lifecycle/FrameBundle.h"
#include "framegen/StreamlineInputGeneration.h"
#include <atomic>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <optional>
#include <shared_mutex>
#include <string>
#include <thread>
#define LOG_ERROR(...)
#define LOG_WARN(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define IID_PPV_ARGS(x) (x)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
using HRESULT=int; using UINT=unsigned; using ULONG=unsigned long; using DXGI_FORMAT=int; using HWND=void*;
constexpr int S_OK=0,E_FAIL=-1,E_NOINTERFACE=-2,E_INVALIDARG=-3,DXGI_ERROR_WAS_STILL_DRAWING=-4;
constexpr int DXGI_SWAP_EFFECT_SEQUENTIAL=1,DXGI_SWAP_EFFECT_DISCARD=2,DXGI_SWAP_EFFECT_FLIP_DISCARD=3,
 DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL=4,DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH=1,DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING=2;
struct DXGI_SWAP_CHAIN_DESC { HWND OutputWindow{};struct{UINT Width=100,Height=100;int Format=1;}BufferDesc;
 UINT BufferCount=2,Flags=0;int SwapEffect=3;bool Windowed=true; };
struct DXGI_SWAP_CHAIN_DESC1 { UINT Width=100,Height=100,BufferCount=2,Flags=0;int Format=1,SwapEffect=3; };
struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC { bool Windowed=true; };
struct IDXGIFactory{};struct IDXGIOutput{};
void expect(bool ok,const char* reason){if(!ok){std::cerr<<reason<<'\n';std::exit(1);}}
struct IUnknown {
 ULONG refs=1; IUnknown* identity=this;
 ULONG AddRef(){expect(identity->refs>0,"AddRef after final release");return ++identity->refs;}
 virtual ULONG Release(){expect(identity->refs>0,"release after destruction");return --identity->refs;}
 template<class T> HRESULT QueryInterface(T** result){*result=static_cast<T*>(this);AddRef();return S_OK;}
};
struct ID3D12CommandQueue:IUnknown{};
namespace Microsoft::WRL {
template<class T>struct ComPtr { T* p=nullptr; T* Get()const{return p;}T** operator&(){return &p;}
 ~ComPtr(){if(p)p->Release();} };
}
struct ID3D12Resource:IUnknown{};
struct CD3DX12_RESOURCE_BARRIER { static int Transition(ID3D12Resource*,int,int){return 0;} };
constexpr int D3D12_RESOURCE_STATE_RENDER_TARGET=1,D3D12_RESOURCE_STATE_COMMON=0;
struct IDXGISwapChain:IUnknown {
 int resizes=0,resizeHr=S_OK; bool hooked=false;
 ULONG Release() override;
 HRESULT ResizeBuffers(UINT,UINT,UINT,int,UINT){++resizes;return resizeHr;}
 HRESULT ResizeBuffers1(UINT,UINT,UINT,int,UINT,const UINT*,IUnknown* const*){return S_OK;}
 HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC*){return E_FAIL;} unsigned GetCurrentBackBufferIndex(){return 0;}
 HRESULT GetBuffer(UINT,ID3D12Resource**){return E_FAIL;} void Present(int,int){}
};
using IDXGISwapChain1=IDXGISwapChain;using IDXGISwapChain3=IDXGISwapChain;
namespace FrameLifecycle::Dx12 {
inline auto OwnerOf(IUnknown* p){return Owners().Snapshot(reinterpret_cast<std::uintptr_t>(p));}
namespace OwnerScopes
{
enum class Kind { Present, SdkTransaction, Maintenance };
inline Kind PresentKind(PresentRole role)
{return role==PresentRole::SdkTransaction?Kind::SdkTransaction:Kind::Present;}
struct State
{
    std::uintptr_t native=0,owner=0;
    Kind kind=Kind::Present;
    unsigned nativeForward=0,resizeForward=0;
    bool renewed=false;
    State* previous=nullptr;
};
inline thread_local State* current=nullptr;
inline State* Find(std::uintptr_t native,std::uintptr_t owner)
{for(auto* s=current;s;s=s->previous)if(s->native==native && s->owner==owner)return s;return nullptr;}
inline State* Find(std::uintptr_t native,std::uintptr_t owner,Kind kind)
{for(auto* s=current;s;s=s->previous)if(s->native==native && s->owner==owner && s->kind==kind)return s;return nullptr;}
}
// A nested public call is not a continuation merely because it is reentrant.
// Only the exact, same-thread call to the original native entry lends this
// permission; worker threads and foreign swapchains cannot inherit it.
class NativeForwardScope
{
    OwnerScopes::State* state=nullptr;
  public:
    explicit NativeForwardScope(IUnknown* source,bool maintenancePresent=false,
                                PresentRole role=PresentRole::Physical)
    {
        if(const auto owner=OwnerOf(source))
        {
            auto* s=OwnerScopes::Find(owner->native,owner->owner);
            if(s && s->kind==OwnerScopes::Kind::Maintenance)
            {if(maintenancePresent)state=s;}
            else
                state=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::PresentKind(role));
            if(state)++state->nativeForward;
        }
    }
    ~NativeForwardScope(){if(state)--state->nativeForward;}
    NativeForwardScope(const NativeForwardScope&)=delete;
};
class ResizeForwardScope
{
    OwnerScopes::State* state=nullptr;
  public:
    explicit ResizeForwardScope(IUnknown* source)
    {
        if(const auto owner=OwnerOf(source))
            if(auto* s=OwnerScopes::Find(owner->native,owner->owner);s && s->kind==OwnerScopes::Kind::Maintenance)
            {state=s;++state->resizeForward;}
    }
    ~ResizeForwardScope(){if(state)--state->resizeForward;}
    ResizeForwardScope(const ResizeForwardScope&)=delete;
};
class PresentScope
{
    OwnerScopes::State state;
    PresentRole role;
    bool entered=false,owned=false,maintenanceContinuation=false;
  public:
    PresentScope(IUnknown* source,std::uintptr_t expectedOwner,PresentRole admissionRole=PresentRole::Physical)
        : role(admissionRole)
    {
        const auto owner=OwnerOf(source);
        if(!owner || owner->owner!=expectedOwner || owner->retired)return;
        if(const auto* held=OwnerScopes::Find(owner->native,owner->owner))
        {
            if(held->kind==OwnerScopes::Kind::Maintenance)
            {entered=maintenanceContinuation=held->nativeForward!=0;return;}
            if(owner->maintenance || !held->nativeForward)return;
            if(const auto* same=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::PresentKind(role)))
            {entered=same->nativeForward!=0;return;}
            // SDK IUnknown may alias the inner native chain. Even on this
            // thread its physical Present needs a separate exclusive lease.
        }
        if(!Owners().EnterPresent(owner->native,owner->owner,role))return;
        state.native=owner->native;state.owner=owner->owner;state.kind=OwnerScopes::PresentKind(role);
        state.previous=OwnerScopes::current;
        OwnerScopes::current=&state;entered=owned=true;
    }
    ~PresentScope(){if(owned){OwnerScopes::current=state.previous;Owners().LeavePresent(state.native,state.owner,role);}}
    explicit operator bool()const{return entered;}
    bool MaintenanceContinuation()const{return maintenanceContinuation;}
    PresentScope(const PresentScope&)=delete;
};
class MaintenanceScope
{
    OwnerScopes::State state;
    OwnerScopes::State* held=nullptr;
    bool owned=false;
  public:
    MaintenanceScope(IUnknown* source,std::uintptr_t expectedOwner,bool internalResize=false)
    {
        const auto owner=OwnerOf(source);
        if(!owner || owner->owner!=expectedOwner || owner->retired)return;
        if(auto* existing=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::Maintenance))
        {if(existing->resizeForward)held=existing;return;}
        const auto* physical=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::Present);
        const auto* sdk=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::SdkTransaction);
        const bool allowPhysical=internalResize && physical && physical->nativeForward;
        const bool allowSdk=internalResize && sdk && sdk->nativeForward;
        if((physical && !allowPhysical) || (sdk && !allowSdk))return;
        if(!Owners().EnterMaintenance(owner->native,owner->owner,allowPhysical,allowSdk))return;
        state.native=owner->native;state.owner=owner->owner;state.kind=OwnerScopes::Kind::Maintenance;
        state.previous=OwnerScopes::current;OwnerScopes::current=&state;held=&state;owned=true;
    }
    ~MaintenanceScope(){if(owned){OwnerScopes::current=state.previous;Owners().LeaveMaintenance(state.native,state.owner);}}
    explicit operator bool()const{return held!=nullptr;}
    bool Renew()
    {
        if(!held)return false;
        const auto owner=Owners().Snapshot(held->native);
        if(!owner || owner->owner!=held->owner || owner->retired)return false;
        if(!held->renewed)held->renewed=Owners().Renew(held->native,held->owner);
        return held->renewed;
    }
    MaintenanceScope(const MaintenanceScope&)=delete;
};
}

class OwnedMutex
{
  private:
    std::shared_mutex mtx;
    std::atomic<uint32_t> owner { 0 }; // Operation label, not a thread identity; don't use 0.
    std::atomic<std::thread::id> ownerThread { std::thread::id {} };

  public:
    void lock(uint32_t _owner)
    {
        mtx.lock();
        ownerThread.store(std::this_thread::get_id(), std::memory_order_release);
        owner.store(_owner, std::memory_order_release);
    }

    bool try_lock(uint32_t _owner)
    {
        // Refuse same-thread reentry as well as known foreign owners. The
        // underlying try_lock is still the authority for acquiring the mutex.
        if (owner.load(std::memory_order_acquire) != 0 || !mtx.try_lock())
            return false;
        ownerThread.store(std::this_thread::get_id(), std::memory_order_release);
        owner.store(_owner, std::memory_order_release);
        return true;
    }

    // A shared operation label does not authorize a different thread to unlock.
    bool isOwnedByCurrentThread() const
    {
        return ownerThread.load(std::memory_order_acquire) == std::this_thread::get_id();
    }

    // Only the acquiring thread with the matching operation label may unlock.
    void unlockThis(uint32_t _owner)
    {
        uint32_t current_owner = owner.load(std::memory_order_acquire);

        if (current_owner == 0 || current_owner != _owner || !isOwnedByCurrentThread())
        {
            LOG_WARN("current_owner: {}, _owner: {}", current_owner, _owner);
            return;
        }

        ownerThread.store(std::thread::id {}, std::memory_order_release);
        owner.store(0, std::memory_order_release);
        mtx.unlock();
    }

    uint32_t getOwner() { return owner.load(std::memory_order_seq_cst); }
};

class OwnedLockGuard
{
  private:
    OwnedMutex& _mutex;
    uint32_t _owner_id;

  public:
    OwnedLockGuard(OwnedMutex& mutex, uint32_t owner_id) : _mutex(mutex), _owner_id(owner_id)
    {
        _mutex.lock(_owner_id);
    }

    ~OwnedLockGuard() { _mutex.unlockThis(_owner_id); }
    OwnedLockGuard(const OwnedLockGuard&) = delete;
    OwnedLockGuard& operator=(const OwnedLockGuard&) = delete;
};

class OwnedTryLockGuard
{
    OwnedMutex& _mutex;
    uint32_t _owner_id;
    bool _owns;

  public:
    OwnedTryLockGuard(OwnedMutex& mutex, uint32_t owner_id)
        : _mutex(mutex), _owner_id(owner_id), _owns(mutex.try_lock(owner_id)) {}
    ~OwnedTryLockGuard() { if (_owns) _mutex.unlockThis(_owner_id); }
    explicit operator bool() const { return _owns; }
    OwnedTryLockGuard(const OwnedTryLockGuard&) = delete;
    OwnedTryLockGuard& operator=(const OwnedTryLockGuard&) = delete;
};

enum class FGOutput{XeFG,FSRFG,DLSSG,Reprojection};enum class FGNvngxReplacement{None};
enum class SwapchainInteropApi{None,Dx11wDx12};
struct Option{bool value=false;bool value_or_default(){return value;}};
struct Config{
 Option FGPreserveSwapChain{true},FGDontUseSwapchainBuffers,FGXeFGForceBorderless,FGSkipResizeBuffers,
 FGModifyBufferState,FGModifySCIndex,OverlayMenu,FGUseMutexForSwapchain{true};
 static Config* Instance(){static Config c;return &c;}
};
struct IFGFeature_Dx12;
struct State{
 IDXGISwapChain *currentFGSwapchain=nullptr,*currentSwapchain=nullptr,*currentRealSwapchain=nullptr,*currentWrappedSwapchain=nullptr;
 IFGFeature_Dx12* currentFG=nullptr; FGOutput activeFgOutput=FGOutput::XeFG;FGNvngxReplacement activeFgNvngx{};
 SwapchainInteropApi swapchainInteropApi{};bool isShuttingDown=false,skipHeapCapture=false,fgChanged=false,SCExclusiveFullscreen=false,SCAllowTearing=false;
 UINT SCLastFlags=0;static State& Instance(){static State s;return s;}
};
static bool createOk=true,retireOk=true,clearContext=true;
static bool strictDestroy=false;
static std::atomic<bool> intercept=false, stopped=false, proceed=false;
static unsigned creates=0,retires=0,sdkRefs=2;
static IDXGISwapChain chains[4];
struct IFGFeature_Dx12 {
 virtual ~IFGFeature_Dx12()=default;
 HWND _hwnd{};void* context=nullptr;OwnedMutex Mutex;StreamlineInputGeneration streamlineInputGeneration;
 HWND Hwnd(){return _hwnd;}bool CanEnterSwapchainFactory(bool){return true;}
 void* SwapchainContext(){return context;}
 bool make(HWND wnd,IDXGISwapChain** out){++creates;if(!createOk)return false;
     auto* sc=&chains[creates-1];sc->refs=1+sdkRefs;*out=sc;context=sc;_hwnd=wnd;return true;}
 bool ReleaseSwapchain(HWND wnd){
     expect(wnd==_hwnd && context,"retired wrong window/context");++retires;
     if(!retireOk)return false;
     if(strictDestroy && static_cast<IDXGISwapChain*>(context)->refs>sdkRefs){
       std::cerr<<"destroy rejected, hook-owned refs="<<static_cast<IDXGISwapChain*>(context)->refs-sdkRefs<<"\n";return false;}

     if(clearContext){auto* sc=static_cast<IDXGISwapChain*>(context);context=nullptr;
         State::Instance().currentFGSwapchain=nullptr;for(unsigned i=0;i<sdkRefs;++i)sc->Release();}
     return true;
 }
 bool CreateSwapchainInternal(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC* d,IDXGISwapChain** o){return make(d->OutputWindow,o);}
 bool CreateSwapchain1Internal(IDXGIFactory*,ID3D12CommandQueue*,HWND w,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1** o){return make(w,o);}
 bool CreateSwapchain(IDXGIFactory*,ID3D12CommandQueue*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**,bool);
 bool CreateSwapchain1(IDXGIFactory*,ID3D12CommandQueue*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGISwapChain1**,bool);
 bool IsActive(){return false;}void UpdateTarget(){}void Deactivate(){}
 struct CommandList{void ResourceBarrier(int,int*){};};CommandList* GetUICommandList(){return nullptr;}
};
using IFGFeature=IFGFeature_Dx12;
struct XeFG_Dx12:IFGFeature_Dx12{};struct FSRFG_Dx12:IFGFeature_Dx12{};
struct DLSSG_Dx12:IFGFeature_Dx12{};struct Reprojection_Dx12:IFGFeature_Dx12{};
bool IFGFeature_Dx12::CreateSwapchain(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                      IDXGISwapChain** swapChain, bool readyToRelease)
{
    if (!CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr)) return false;

    if (State::Instance().currentFGSwapchain != nullptr && _hwnd == desc->OutputWindow)
    {
        if (Config::Instance()->FGPreserveSwapChain.value_or_default())
        {
            LOG_WARN("FG swapchain already created for the same output window!");
            auto result = State::Instance().currentFGSwapchain->ResizeBuffers(
                              desc->BufferCount, desc->BufferDesc.Width, desc->BufferDesc.Height,
                              desc->BufferDesc.Format, desc->Flags) == S_OK;

            if (!result)
                return false;
            streamlineInputGeneration.Renew();
            *swapChain = State::Instance().currentFGSwapchain;
            (*swapChain)->AddRef(); // the returned interface belongs to this caller
            return true;
        }
        // Game is creating new swapchain without releasing old one,
        // we need to release it to avoid errors
        else if (readyToRelease)
        {
            LOG_INFO("Releasing old swapchain");
            if (!ReleaseSwapchain(_hwnd))
                return false;
        }
        else
        {
            LOG_WARN("FG swapchain already exists for the same output window and is not ready to release!");
            return false;
        }
    }

    const bool created = CreateSwapchainInternal(factory, cmdQueue, desc, swapChain);
    if (created)
        streamlineInputGeneration.Renew();
    return created;
}
bool IFGFeature_Dx12::CreateSwapchain1(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                       DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                       IDXGISwapChain1** swapChain, bool readyToRelease)
{
    if (!CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr)) return false;

    if (State::Instance().currentFGSwapchain != nullptr && _hwnd == hwnd)
    {
        if (Config::Instance()->FGPreserveSwapChain.value_or_default())
        {
            LOG_WARN("FG swapchain already created for the same output window!");
            auto result = State::Instance().currentFGSwapchain->ResizeBuffers(
                              desc->BufferCount, desc->Width, desc->Height, desc->Format, desc->Flags) == S_OK;

            if (!result)
                return false;
            streamlineInputGeneration.Renew();
            *swapChain = (IDXGISwapChain1*) State::Instance().currentFGSwapchain;
            (*swapChain)->AddRef(); // the returned interface belongs to this caller
            return true;
        }
        // Game is creating new swapchain without releasing old one,
        // we need to release it to avoid errors
        else if (readyToRelease)
        {
            LOG_INFO("Releasing old swapchain");
            if (!ReleaseSwapchain(_hwnd))
                return false;
        }
        else
        {
            LOG_WARN("FG swapchain already exists for the same output window and is not ready to release!");
            return false;
        }
    }

    const bool created = CreateSwapchain1Internal(factory, cmdQueue, hwnd, desc, pFullscreenDesc, swapChain);
    if (created)
        streamlineInputGeneration.Renew();
    return created;
}
struct QueueIdleSet{ID3D12CommandQueue* queue=nullptr;void Add(ID3D12CommandQueue* q){queue=q;}
 HRESULT Capture(UINT,IUnknown* const*){return S_OK;}};
static std::shared_ptr<QueueIdleSet> fgIdleQueues;static IUnknown* fgQueueOwner=nullptr;
static std::uintptr_t fgQueueOwnerIdentity=0;
std::uintptr_t FGSwapchainIdentity(IUnknown* p){return p?reinterpret_cast<std::uintptr_t>(p->identity):0;}
bool IsActiveFGSwapchain(IUnknown* p){return p==State::Instance().currentFGSwapchain;}
bool IsWindow(HWND w){return w!=nullptr;}bool IsWindowVisible(HWND w){return w!=nullptr;}
bool sentMessage=false;bool InSendMessage(){return sentMessage;}
bool RegisterFGLifecycleOwner(IDXGISwapChain* sc){return FrameLifecycle::Owners().Claim(reinterpret_cast<std::uintptr_t>(sc),1,1).has_value();}
namespace DlssNr::LegacyFrame {void ResizeColor(IUnknown*){}void CreatedColor(IUnknown*){}}
namespace native::motion_debug {bool BeforeNativeResize103(IUnknown*){return true;}}
namespace InputCommon{void reset_tv_cadence(){}}
namespace Util{void InvalidateDisplayCadence(){}struct MonitorInfo{int x,y,width,height;};MonitorInfo GetMonitorInfoForWindow(HWND){return {};}}
namespace MenuOverlayDx {HRESULT PrepareRenderTargetCleanup(bool){return S_OK;}HRESULT CleanupRenderTarget(bool,void*){return S_OK;}}
constexpr int GWL_STYLE=0,WS_POPUP=0,WS_VISIBLE=0,GWL_EXSTYLE=0,WS_EX_APPWINDOW=0,HWND_TOP=0,SWP_FRAMECHANGED=0,SWP_SHOWWINDOW=0;
void SetWindowLongPtr(HWND,int,int){}void SetWindowPos(HWND,int,int,int,int,int,int){}
struct BridgeFGCreationScope{bool acquired=true;};struct ScopedSkipDxgiLoadChecks{};struct ScopedSkipSpoofingGlobal{};
bool CheckForFGStatus(){return true;}
int waitHr=0,waits=0;bool failSecondWait=false;ID3D12CommandQueue* lastWait=nullptr;
HRESULT WaitForFGOwner(IUnknown* sc){expect(sc==fgQueueOwner && fgIdleQueues,"wrong wait owner");lastWait=fgIdleQueues->queue;return (++waits==2 && failSecondWait)?-72:waitHr;}
ULONG o_FGRelease(IUnknown* p){
 auto count=p->IUnknown::Release();
 if(intercept.exchange(false)){stopped.store(true);while(!proceed.load())std::this_thread::yield();}
 return count;
}
struct FGHooks {
 static inline HWND _hwnd=nullptr,_dx12InteropPresentHwnd=nullptr;static inline IDXGISwapChain* _dx12InteropPresentSC=nullptr;
     inline static thread_local bool _skipResize = false;
    inline static thread_local bool _skipResize1 = false;
 static bool IsSecondWindow(HWND);static ULONG hkFGRelease(IUnknown*);
 static void SetFGSwapchain(IDXGISwapChain*,HWND);
 static void HookFGSwapchain(IDXGISwapChain* p){p->hooked=true;}static void ClearDx12InteropPresentSC(IUnknown*){}
 static HRESULT CreateSwapChain(IDXGIFactory*,IUnknown*,DXGI_SWAP_CHAIN_DESC*,IDXGISwapChain**);
 static HRESULT CreateSwapChainForHwnd(IDXGIFactory*,IUnknown*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGIOutput*,IDXGISwapChain1**);
 static HRESULT hkResizeBuffers(IDXGISwapChain*,UINT,UINT,UINT,int,UINT);
 static HRESULT hkResizeBuffers1(IDXGISwapChain3*,UINT,UINT,UINT,int,UINT,const UINT*,IUnknown* const*);
};
ULONG IDXGISwapChain::Release(){return hooked?FGHooks::hkFGRelease(this):IUnknown::Release();}
static bool hwndApi=false;static int calls=0;static unsigned expectedOwner;
HRESULT resize(IDXGISwapChain* p){return hwndApi?FGHooks::hkResizeBuffers1(p,2,128,128,1,0,nullptr,nullptr):FGHooks::hkResizeBuffers(p,2,128,128,1,0);}
HRESULT nativeResize(IDXGISwapChain* p){++calls;
 expect(State::Instance().currentFG->Mutex.getOwner()==expectedOwner,"wrong FG mutex owner at native forward");
 if(calls==1)return resize(p);
 expect(calls==2,"unbounded resize recursion");return -73;
}
HRESULT o_FGSCResizeBuffers(IDXGISwapChain* p,UINT,UINT,UINT,int,UINT){return nativeResize(p);}
HRESULT o_FGSCResizeBuffers1(IDXGISwapChain* p,UINT,UINT,UINT,int,UINT,const UINT*,IUnknown* const*){return nativeResize(p);}
namespace FGRetention
{
struct Record
{
    IDXGISwapChain* chain;
    IFGFeature_Dx12* provider;
    std::uintptr_t queueIdentity;
    std::shared_ptr<QueueIdleSet> creationQueues; // keeps the creation queue identity valid across ResizeBuffers1
    ULONG sdkRefs;
    std::atomic<bool> released { false };
    std::atomic<bool> pinned { false };

    Record(IDXGISwapChain* sc, IFGFeature_Dx12* fg, std::uintptr_t queue,
           std::shared_ptr<QueueIdleSet> queues, ULONG refs)
        : chain(sc), provider(fg), queueIdentity(queue), creationQueues(std::move(queues)), sdkRefs(refs) {}
    ~Record() { if (pinned.load()) chain->Release(); }
};

// Clear the published pointer before the last pin's COM Release re-enters this hook.
struct Registry
{
    std::atomic<std::shared_ptr<Record>> active;
    ~Registry() { active.store(nullptr); }
};
static Registry registry;

static void Publish(IDXGISwapChain* chain, ID3D12CommandQueue* queue)
{
    auto& state = State::Instance();
    registry.active.store(nullptr);
    const bool eligible = (state.activeFgOutput == FGOutput::FSRFG && dynamic_cast<FSRFG_Dx12*>(state.currentFG)) ||
                          (state.activeFgOutput == FGOutput::XeFG && dynamic_cast<XeFG_Dx12*>(state.currentFG));
    if (state.currentFGSwapchain != chain || !eligible) return;
    chain->AddRef();
    const auto refs = chain->Release();
    if (refs)
        registry.active.store(std::make_shared<Record>(chain, state.currentFG, FGSwapchainIdentity(queue), fgIdleQueues, refs - 1));
}

static std::shared_ptr<Record> ForRelease(IUnknown* chain)
{
    auto record = registry.active.load();
    if (!record || record->chain != chain) return {};
    auto& state = State::Instance();
    if (state.currentFGSwapchain != chain || state.currentFG != record->provider ||
        !Config::Instance()->FGPreserveSwapChain.value_or_default() || state.isShuttingDown)
    {
        registry.active.compare_exchange_strong(record, nullptr);
        return {};
    }
    // A provider with no native reference needs exactly one of ours. Acquire it
    // while the caller is still alive and release it with this record.
    if (!record->sdkRefs && !record->pinned.exchange(true)) chain->AddRef();
    return record;
}

// A later AddRef by an overlay does not undo the game's last Release.
static std::shared_ptr<Record> Released()
{
    auto record = registry.active.load();
    auto& state = State::Instance();
    if (record && record->chain == state.currentFGSwapchain && record->provider == state.currentFG &&
        record->released.load()) return record;
    return {};
}

// Call only after waiting the captured owner queues and entering factory admission.
static bool Retire(IDXGISwapChain* chain)
{
    auto record = Released();
    if (!record || record->chain != chain) return false;
    auto& state = State::Instance();
    auto* fg = record->provider;
    if (!fg->ReleaseSwapchain(fg->Hwnd()) || fg->SwapchainContext() != nullptr) return false;
    if (state.currentFGSwapchain == chain) state.currentFGSwapchain = nullptr;
    if (state.currentSwapchain == chain) state.currentSwapchain = nullptr;
    if (fgQueueOwner == chain)
    {
        fgQueueOwner = nullptr;
        fgQueueOwnerIdentity = 0;
        fgIdleQueues.reset();
    }
    registry.active.compare_exchange_strong(record, nullptr);
    return true;
}

static HRESULT Prepare(HWND hwnd, ID3D12CommandQueue* queue, IDXGISwapChain*& previous, bool& retained)
{
    auto record = Released();
    retained = record && record->chain == previous;
    if (!retained) return FGHooks::IsSecondWindow(hwnd) ? E_NOINTERFACE : S_OK;
    if (record->provider->Hwnd() == hwnd && record->queueIdentity &&
        record->queueIdentity == FGSwapchainIdentity(queue) && Config::Instance()->FGPreserveSwapChain.value_or_default())
        return S_OK;
    if (!Retire(previous)) return E_FAIL;
    previous = nullptr;
    retained = false;
    return S_OK;
}

static void Acquired(IDXGISwapChain* chain, ID3D12CommandQueue* queue, bool reused)
{
    if (!reused) Publish(chain, queue);
    else if (auto record = registry.active.load(); record && record->chain == chain)
        record->released.store(false);
}
}
struct ResizeScope
{
    inline static thread_local unsigned depth = 0;
    std::optional<OwnedLockGuard> lock;

    ResizeScope(IFGFeature_Dx12* fg, uint32_t owner)
    {
        if (depth++ == 0 && fg && Config::Instance()->FGUseMutexForSwapchain.value_or_default() &&
            !fg->Mutex.isOwnedByCurrentThread() && !(fg->Mutex.getOwner() == 7 && InSendMessage()))
            lock.emplace(fg->Mutex, owner);
    }
    ~ResizeScope() { lock.reset(); --depth; }
};
bool FGHooks::IsSecondWindow(HWND hWnd)
{
    return State::Instance().currentFGSwapchain != nullptr && _hwnd != nullptr && hWnd != nullptr && hWnd != _hwnd &&
           IsWindow(_hwnd) && IsWindowVisible(_hwnd);
}
HRESULT FGHooks::CreateSwapChain(IDXGIFactory* pFactory, IUnknown* pDevice, DXGI_SWAP_CHAIN_DESC* pDesc,
                                 IDXGISwapChain** ppSwapChain)
{
    BridgeFGCreationScope bridgeRetirement;
    if (!bridgeRetirement.acquired) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (IsSecondWindow(pDesc->OutputWindow) && !FGRetention::Released())
    {
        LOG_INFO("Swapchain for another window ({:X}) while the game's FG swapchain is up, created without FG",
                 (size_t) pDesc->OutputWindow);
        return E_NOINTERFACE;
    }

    if (auto* fg = State::Instance().currentFG;
        fg && !fg->CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (!CheckForFGStatus())
    {
        LOG_WARN("Can't init FG Feature or invalid FGOutput setting!");
        return E_NOINTERFACE;
    }

    // Check if it's Dx12
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> cq;
    if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) != S_OK)
    {
        LOG_ERROR("FG Feature requires D3D12 Command Queue!");
        return E_INVALIDARG;
    }

    auto* previousSwapchain = State::Instance().currentFGSwapchain;
    if (previousSwapchain)
    {
        const auto idle = WaitForFGOwner(State::Instance().currentFGSwapchain);
        if (FAILED(idle)) return idle;
    }
    auto nextQueues = std::make_shared<QueueIdleSet>();
    nextQueues->Add(cq.Get());

    if (State::Instance().currentFG == nullptr)
    {
        // FG Init
        if (State::Instance().activeFgOutput == FGOutput::FSRFG)
        {
            State::Instance().currentFG = new FSRFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            State::Instance().currentFG = new XeFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::DLSSG)
        {
            State::Instance().currentFG = new DLSSG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::Reprojection)
        {
            State::Instance().currentFG = new Reprojection_Dx12();
        }
    }

    bool retained = false;
    const auto prepared = FGRetention::Prepare(pDesc->OutputWindow, cq.Get(), previousSwapchain, retained);
    if (FAILED(prepared)) return prepared;
    bool reuseSwapchain = previousSwapchain && State::Instance().currentFG->Hwnd() == pDesc->OutputWindow &&
                          Config::Instance()->FGPreserveSwapChain.value_or_default();
    if (previousSwapchain && !reuseSwapchain)
    {
        // The provider's convenience Create method discards this boolean. Gate
        // replacement explicitly so failed retirement cannot become new creation.
        if (!State::Instance().currentFG->ReleaseSwapchain(State::Instance().currentFG->Hwnd())) return E_FAIL;
        if (State::Instance().currentFGSwapchain == previousSwapchain)
            State::Instance().currentFGSwapchain = nullptr;
        if (State::Instance().currentSwapchain == previousSwapchain)
            State::Instance().currentSwapchain = nullptr;
    }

    // Create FG swapchain
    auto fg = State::Instance().currentFG;
    bool scResult = false;

    {
        ScopedSkipDxgiLoadChecks skipDxgiLoadChecks {};

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = true;

        if (State::Instance().activeFgOutput == FGOutput::XeFG && !pDesc->Windowed)
            LOG_WARN("Using exclusive fullscreen with XeFG!!!");

        // These effects are not supported in DX12
        if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_SEQUENTIAL)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_SEQUENTIAL is not supported in DX12, changing to FLIP_SEQUENTIAL");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
        }
        else if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_DISCARD)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_DISCARD is not supported in DX12, changing to FLIP_DISCARD");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        }

        const auto create = [&] { return fg->CreateSwapchain(pFactory, cq.Get(), pDesc, ppSwapChain, true); };
        scResult = create();
        if (!scResult && retained && SUCCEEDED(WaitForFGOwner(previousSwapchain)) && FGRetention::Retire(previousSwapchain))
        {
            reuseSwapchain = false;
            scResult = create();
        }

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = false;
    }

    if (scResult)
    {
        // The lower CreateSwapchain method already transferred one caller reference.
        if (!reuseSwapchain)
        {
            fgIdleQueues = std::move(nextQueues);
            fgQueueOwner = *ppSwapChain;
            fgQueueOwnerIdentity = FGSwapchainIdentity(fgQueueOwner);
        }
        SetFGSwapchain(*ppSwapChain, pDesc->OutputWindow);
        FGRetention::Acquired(*ppSwapChain, cq.Get(), reuseSwapchain);

        return S_OK;
    }

    return E_INVALIDARG;
}
HRESULT FGHooks::CreateSwapChainForHwnd(IDXGIFactory* pFactory, IUnknown* pDevice, HWND hWnd,
                                        DXGI_SWAP_CHAIN_DESC1* pDesc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                        IDXGIOutput* pRestrictToOutput, IDXGISwapChain1** ppSwapChain)
{
    BridgeFGCreationScope bridgeRetirement;
    if (!bridgeRetirement.acquired) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (IsSecondWindow(hWnd) && !FGRetention::Released())
    {
        LOG_INFO("Swapchain for another window ({:X}) while the game's FG swapchain is up, created without FG",
                 (size_t) hWnd);
        return E_NOINTERFACE;
    }

    if (auto* fg = State::Instance().currentFG;
        fg && !fg->CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (!CheckForFGStatus())
    {
        LOG_WARN("Can't init FG Feature or invalid FGOutput setting!");
        return E_NOINTERFACE;
    }

    // Check if it's Dx12
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> cq;
    if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) != S_OK)
    {
        LOG_ERROR("FG Feature requires D3D12 Command Queue!");
        return E_INVALIDARG;
    }

    auto* previousSwapchain = State::Instance().currentFGSwapchain;
    if (previousSwapchain)
    {
        const auto idle = WaitForFGOwner(State::Instance().currentFGSwapchain);
        if (FAILED(idle)) return idle;
    }
    auto nextQueues = std::make_shared<QueueIdleSet>();
    nextQueues->Add(cq.Get());

    if (State::Instance().currentFG == nullptr)
    {
        // FG Init
        if (State::Instance().activeFgOutput == FGOutput::FSRFG)
        {
            State::Instance().currentFG = new FSRFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            State::Instance().currentFG = new XeFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::DLSSG)
        {
            State::Instance().currentFG = new DLSSG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::Reprojection)
        {
            State::Instance().currentFG = new Reprojection_Dx12();
        }
    }

    bool retained = false;
    const auto prepared = FGRetention::Prepare(hWnd, cq.Get(), previousSwapchain, retained);
    if (FAILED(prepared)) return prepared;
    bool reuseSwapchain = previousSwapchain && State::Instance().currentFG->Hwnd() == hWnd &&
                          Config::Instance()->FGPreserveSwapChain.value_or_default();
    if (previousSwapchain && !reuseSwapchain)
    {
        // The provider's convenience Create method discards this boolean. Gate
        // replacement explicitly so failed retirement cannot become new creation.
        if (!State::Instance().currentFG->ReleaseSwapchain(State::Instance().currentFG->Hwnd())) return E_FAIL;
        if (State::Instance().currentFGSwapchain == previousSwapchain)
            State::Instance().currentFGSwapchain = nullptr;
        if (State::Instance().currentSwapchain == previousSwapchain)
            State::Instance().currentSwapchain = nullptr;
    }

    // Create FG swapchain
    auto fg = State::Instance().currentFG;
    bool scResult = false;

    {
        ScopedSkipDxgiLoadChecks skipDxgiLoadChecks {};

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = true;

        if (State::Instance().activeFgOutput == FGOutput::XeFG && pFullscreenDesc != nullptr &&
            !pFullscreenDesc->Windowed)
            LOG_WARN("Using exclusive fullscreen with XeFG!!!");

        // These effects are not supported in DX12
        if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_SEQUENTIAL)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_SEQUENTIAL is not supported in DX12, changing to FLIP_SEQUENTIAL");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
        }
        else if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_DISCARD)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_DISCARD is not supported in DX12, changing to FLIP_DISCARD");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        }

        const auto create = [&] { return fg->CreateSwapchain1(pFactory, cq.Get(), hWnd, pDesc, pFullscreenDesc, ppSwapChain, true); };
        scResult = create();
        if (!scResult && retained && SUCCEEDED(WaitForFGOwner(previousSwapchain)) && FGRetention::Retire(previousSwapchain))
        {
            reuseSwapchain = false;
            scResult = create();
        }

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = false;
    }

    if (scResult)
    {
        // The lower CreateSwapchain method already transferred one caller reference.
        if (!reuseSwapchain)
        {
            fgIdleQueues = std::move(nextQueues);
            fgQueueOwner = *ppSwapChain;
            fgQueueOwnerIdentity = FGSwapchainIdentity(fgQueueOwner);
        }
        SetFGSwapchain((IDXGISwapChain*) *ppSwapChain, hWnd);
        FGRetention::Acquired(*ppSwapChain, cq.Get(), reuseSwapchain);

        return S_OK;
    }

    return E_INVALIDARG;
}
void FGHooks::SetFGSwapchain(IDXGISwapChain* pSwapChain, HWND hWnd)
{
    if (pSwapChain == nullptr)
        return;
    if (!RegisterFGLifecycleOwner(pSwapChain))
    {
        LOG_ERROR("FG swapchain lifecycle registration failed");
        return;
    }

    _hwnd = hWnd;

    if (_dx12InteropPresentSC == pSwapChain)
    {
        _dx12InteropPresentSC = nullptr;
        _dx12InteropPresentHwnd = nullptr;
    }

    DlssNr::LegacyFrame::CreatedColor(pSwapChain);
    State::Instance().currentFGSwapchain = pSwapChain;
    State::Instance().currentSwapchain = pSwapChain;

    HookFGSwapchain(pSwapChain);
}
ULONG FGHooks::hkFGRelease(IUnknown* This)
{
    // Consume one caller reference. Context retirement belongs to the provider;
    // the observed publication count only tells us when to consider reuse.
    const auto lifecycleOwner = FrameLifecycle::Owners().Snapshot(reinterpret_cast<std::uintptr_t>(This));
    auto record = FGRetention::ForRelease(This);
    const auto remaining = o_FGRelease(This);
    if (record)
    {
        if (remaining && remaining == record->sdkRefs + unsigned(record->pinned.load()))
            record->released.store(true);
        if (!remaining) FGRetention::registry.active.compare_exchange_strong(record, nullptr);
    }
    if (remaining == 0)
    {
        if (lifecycleOwner)
            FrameLifecycle::Owners().Remove(lifecycleOwner->native, lifecycleOwner->owner);
        auto& state = State::Instance();
        // Compare identities only: This is already dead.
        if (state.currentFGSwapchain == This) state.currentFGSwapchain = nullptr;
        if (state.currentSwapchain == This) state.currentSwapchain = nullptr;
        if (state.currentRealSwapchain == This) state.currentRealSwapchain = nullptr;
        if (state.currentWrappedSwapchain == This) state.currentWrappedSwapchain = nullptr;
        ClearDx12InteropPresentSC(This);
        if (fgQueueOwner == This)
        {
            fgQueueOwner = nullptr;
            fgQueueOwnerIdentity = 0;
            fgIdleQueues.reset();
        }
    }
    return remaining;
}
HRESULT FGHooks::hkResizeBuffers(IDXGISwapChain* This, UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT NewFormat,
                                 UINT SwapChainFlags)
{
    const auto lifecycleOwner = FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleResize;
    if (lifecycleOwner)
    {
        lifecycleResize.emplace(This, lifecycleOwner->owner,
            State::Instance().activeFgNvngx != FGNvngxReplacement::None);
        if (!static_cast<bool>(*lifecycleResize)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardResize = [&]() {
        if (!native::motion_debug::BeforeNativeResize103(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(This);
        const auto nativeResult = o_FGSCResizeBuffers(This, BufferCount, Width, Height, NewFormat, SwapChainFlags);
        if (SUCCEEDED(nativeResult) && lifecycleResize)
        { lifecycleResize->Renew(); DlssNr::LegacyFrame::ResizeColor(This); }
        return nativeResult;
    };
    Util::InvalidateDisplayCadence();
    InputCommon::reset_tv_cadence();
    // Only this chain and this thread may consume a synchronous internal-call grant.
    if (!IsActiveFGSwapchain(This)) return forwardResize();
    // Skip XeFG's internal call
    if (_skipResize)
    {
        LOG_DEBUG("XeFG call skipping");
        _skipResize = false;

        IDXGISwapChain* sc = nullptr;

        if (sc != nullptr)
        {
            auto result = sc->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags);
            LOG_DEBUG("XeFG internal ResizeBuffers result: {:X}", (UINT) result);
            return result;
        }

        return forwardResize();
    }

    const auto idleResult = WaitForFGOwner(This);
    if (FAILED(idleResult)) return idleResult;

    if (State::Instance().activeFgOutput == FGOutput::XeFG)
    {
        if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
        {
            SwapChainFlags &= ~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH;
        }

        if (State::Instance().SCLastFlags != SwapChainFlags)
        {
            LOG_WARN("SwapChainFlags changed from {:X} to {:X}", State::Instance().SCLastFlags, SwapChainFlags);

            if (State::Instance().activeFgOutput == FGOutput::XeFG)
            {
                LOG_WARN("Preventing flag change for XeFG!");
                SwapChainFlags = State::Instance().SCLastFlags;
            }
        }
    }

    // DLSSG creates its swapchain with ALLOW_TEARING and DXGI rejects resizes that add or remove it
    if (State::Instance().activeFgOutput == FGOutput::DLSSG && !(SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING))
    {
        LOG_DEBUG("Keeping DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING for DLSSG");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    LOG_DEBUG("BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", BufferCount, Width, Height,
              (UINT) NewFormat, SwapChainFlags);

    auto fgDx12 = State::Instance().currentFG;
    IFGFeature* fg = fgDx12;

    if (!State::Instance().SCExclusiveFullscreen && Config::Instance()->FGSkipResizeBuffers.value_or_default())
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (This->GetDesc(&desc) == S_OK)
        {
            LOG_DEBUG("SC BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", desc.BufferCount,
                      desc.BufferDesc.Width, desc.BufferDesc.Height, (UINT) desc.BufferDesc.Format,
                      State::Instance().SCLastFlags);

            if (BufferCount == 0)
                BufferCount = desc.BufferCount;

            if ((desc.BufferDesc.Width == Width || Width == 0) && (desc.BufferDesc.Height == Height || Height == 0) &&
                (NewFormat == desc.BufferDesc.Format || NewFormat == 0) &&
                State::Instance().SCLastFlags == SwapChainFlags &&
                (BufferCount == desc.BufferCount || BufferCount == 0))
            {
                LOG_DEBUG("Skipping resize");

                if (Config::Instance()->FGModifyBufferState.value_or_default() ||
                    Config::Instance()->FGModifySCIndex.value_or_default())
                {
                    auto swapchain = ((IDXGISwapChain3*) This);
                    auto swapchainIndex = swapchain->GetCurrentBackBufferIndex();

                    if (fgDx12 != nullptr && Config::Instance()->FGModifyBufferState.value_or_default())
                    {
                        LOG_INFO("Trying to change backbuffer state to COMMON");

                        auto cmdList = fgDx12->GetUICommandList();

                        if (cmdList != nullptr)
                        {
                            for (size_t i = 0; i < desc.BufferCount; i++)
                            {
                                ID3D12Resource* backBuffer = nullptr;
                                if (swapchain->GetBuffer(swapchainIndex, IID_PPV_ARGS(&backBuffer)) == S_OK)
                                {
                                    auto barrier = CD3DX12_RESOURCE_BARRIER::Transition(
                                        backBuffer, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COMMON);

                                    cmdList->ResourceBarrier(1, &barrier);

                                    backBuffer->Release();
                                }
                            }
                        }
                    }

                    if (swapchainIndex != 0 && Config ::Instance()->FGModifySCIndex.value_or_default())
                    {
                        auto presents = desc.BufferCount - swapchainIndex;

                        LOG_DEBUG("Trying to reset backbuffer index: {} with {} present calls", swapchainIndex,
                                  presents);

                        FrameLifecycle::Dx12::NativeForwardScope maintenanceForward(This, true);
                        for (size_t i = 0; i < presents; i++)
                        {
                            swapchain->Present(0, 0);
                        }
                    }
                }

                return S_OK;
            }
        }

        // Docs say you cannot do that
        // SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    State::Instance().SCLastFlags = SwapChainFlags;

    ResizeScope resizeScope(fgDx12, 6677);
    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    _skipResize1 = true;


    HRESULT result;
    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        result = forwardResize();
    }

    _skipResize1 = false;

    LOG_DEBUG("Result: {:X}, Caller: {}", (UINT) result, Util::WhoIsTheCaller(_ReturnAddress()));

    if (result == S_OK)
    {
        if (fg != nullptr)
        {
            State::Instance().fgChanged = true;
            fg->Deactivate();
            fg->UpdateTarget();
        }
    }

    // Resize window to cover the screen
    if (result == S_OK && Config::Instance()->FGXeFGForceBorderless.value_or_default() &&
        State::Instance().SCExclusiveFullscreen)
    {
        SetWindowLongPtr(_hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_APPWINDOW);

        Util::MonitorInfo info;
        info = Util::GetMonitorInfoForWindow(_hwnd);

        LOG_DEBUG("Overriding window size: {}x{}, and pos: {}x{} at monitor: {}", info.width, info.height, info.x,
                  info.y, wstring_to_string(info.name));

        SetWindowPos(_hwnd, HWND_TOP, info.x, info.y, info.width, info.height, SWP_FRAMECHANGED | SWP_SHOWWINDOW);
    }

    return result;
}
HRESULT FGHooks::hkResizeBuffers1(IDXGISwapChain3* This, UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT Format,
                                  UINT SwapChainFlags, const UINT* pCreationNodeMask, IUnknown* const* ppPresentQueue)
{
    const auto lifecycleOwner = FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleResize;
    if (lifecycleOwner)
    {
        lifecycleResize.emplace(This, lifecycleOwner->owner,
            State::Instance().activeFgNvngx != FGNvngxReplacement::None);
        if (!static_cast<bool>(*lifecycleResize)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardResize = [&]() {
        if (!native::motion_debug::BeforeNativeResize103(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(This);
        const auto nativeResult = o_FGSCResizeBuffers1(This, BufferCount, Width, Height, Format, SwapChainFlags,
                                                       pCreationNodeMask, ppPresentQueue);
        if (SUCCEEDED(nativeResult) && lifecycleResize)
        { lifecycleResize->Renew(); DlssNr::LegacyFrame::ResizeColor(This); }
        return nativeResult;
    };
    Util::InvalidateDisplayCadence();
    InputCommon::reset_tv_cadence();
    // Only this chain and this thread may consume a synchronous internal-call grant.
    if (!IsActiveFGSwapchain(This)) return forwardResize();
    // Skip XeFG's internal call
    if (_skipResize1)
    {
        LOG_DEBUG("XeFG call skipping");
        _skipResize1 = false;

        IDXGISwapChain3* sc = nullptr;

        if (sc != nullptr)
        {
            auto result = sc->ResizeBuffers1(BufferCount, Width, Height, Format, SwapChainFlags, pCreationNodeMask,
                                             ppPresentQueue);

            LOG_DEBUG("XeFG internal ResizeBuffers1 result: {:X}", (UINT) result);
            return result;
        }

        return forwardResize();
    }

    const auto idleResult = WaitForFGOwner(This);
    if (FAILED(idleResult)) return idleResult;
    auto nextQueues = std::make_shared<QueueIdleSet>();
    if (ppPresentQueue)
    {
        DXGI_SWAP_CHAIN_DESC previous {};
        const auto descResult = This->GetDesc(&previous);
        if (FAILED(descResult)) return descResult;
        const auto capture = nextQueues->Capture(BufferCount ? BufferCount : previous.BufferCount, ppPresentQueue);
        if (FAILED(capture)) return capture;
    }

    if (State::Instance().activeFgOutput == FGOutput::XeFG)
    {
        if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
        {
            SwapChainFlags &= ~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH;
        }

        if (State::Instance().SCLastFlags != SwapChainFlags)
        {
            LOG_WARN("SwapChainFlags changed from {:X} to {:X}", State::Instance().SCLastFlags, SwapChainFlags);

            if (State::Instance().activeFgOutput == FGOutput::XeFG)
            {
                LOG_WARN("Preventing flag change for XeFG!");
                SwapChainFlags = State::Instance().SCLastFlags;
            }
        }
    }

    // DLSSG creates its swapchain with ALLOW_TEARING and DXGI rejects resizes that add or remove it
    if (State::Instance().activeFgOutput == FGOutput::DLSSG && !(SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING))
    {
        LOG_DEBUG("Keeping DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING for DLSSG");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    LOG_DEBUG("BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}, Caller: {}", BufferCount,
              Width, Height, (UINT) Format, SwapChainFlags, Util::WhoIsTheCaller(_ReturnAddress()));

    auto fgDx12 = State::Instance().currentFG;
    IFGFeature* fg = fgDx12;

    if (!ppPresentQueue && !State::Instance().SCExclusiveFullscreen &&
        Config::Instance()->FGSkipResizeBuffers.value_or_default())
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (This->GetDesc(&desc) == S_OK)
        {
            LOG_DEBUG("SC BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", desc.BufferCount,
                      desc.BufferDesc.Width, desc.BufferDesc.Height, (UINT) desc.BufferDesc.Format,
                      State::Instance().SCLastFlags);

            if (BufferCount == 0)
                BufferCount = desc.BufferCount;

            if ((desc.BufferDesc.Width == Width || Width == 0) && (desc.BufferDesc.Height == Height || Height == 0) &&
                (Format == desc.BufferDesc.Format || Format == 0) && State::Instance().SCLastFlags == SwapChainFlags &&
                (BufferCount == desc.BufferCount || BufferCount == 0))
            {
                LOG_DEBUG("Skipping resize");

                if (Config::Instance()->FGModifyBufferState.value_or_default() ||
                    Config::Instance()->FGModifySCIndex.value_or_default())
                {
                    auto swapchain = ((IDXGISwapChain3*) This);
                    auto swapchainIndex = swapchain->GetCurrentBackBufferIndex();

                    if (fgDx12 != nullptr && Config::Instance()->FGModifyBufferState.value_or_default())
                    {
                        LOG_INFO("Trying to change backbuffer state to COMMON");

                        auto cmdList = fgDx12->GetUICommandList();
                        if (cmdList != nullptr)
                        {
                            for (size_t i = 0; i < desc.BufferCount; i++)
                            {
                                ID3D12Resource* backBuffer = nullptr;
                                if (swapchain->GetBuffer(swapchainIndex, IID_PPV_ARGS(&backBuffer)) == S_OK)
                                {
                                    auto barrier = CD3DX12_RESOURCE_BARRIER::Transition(
                                        backBuffer, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COMMON);

                                    cmdList->ResourceBarrier(1, &barrier);

                                    backBuffer->Release();
                                }
                            }
                        }
                    }

                    if (swapchainIndex != 0 && Config ::Instance()->FGModifySCIndex.value_or_default())
                    {
                        auto presents = desc.BufferCount - swapchainIndex;

                        LOG_DEBUG("Trying to reset backbuffer index: {} with {} present calls", swapchainIndex,
                                  presents);

                        FrameLifecycle::Dx12::NativeForwardScope maintenanceForward(This, true);
                        for (size_t i = 0; i < presents; i++)
                        {
                            swapchain->Present(0, 0);
                        }
                    }
                }

                return S_OK;
            }
        }

        // SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    // Menu retirement must succeed before changing game flags or FG state.
    // Healthy calls keep their existing cleanup ordering below.
    if (Config::Instance()->OverlayMenu.value_or_default())
    {
        const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(false);
        if (FAILED(menuPrepared))
            return menuPrepared;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    State::Instance().SCLastFlags = SwapChainFlags;

    ResizeScope resizeScope(fgDx12, 6678);
    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    // Release menu render targets
    if (Config::Instance()->OverlayMenu.value_or_default())
    {
        const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(false, NULL);
        if (FAILED(menuCleanup))
            return menuCleanup;
    }


    HRESULT result;
    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        _skipResize = true;

        result = forwardResize();

        _skipResize = false;
    }

    LOG_DEBUG("Result: {:X}, Caller: {}", (UINT) result, Util::WhoIsTheCaller(_ReturnAddress()));

    if (result == S_OK)
    {
        if (fg != nullptr)
        {
            State::Instance().fgChanged = true;
            fg->Deactivate();
            fg->UpdateTarget();
        }
    }

    // Resize window to cover the screen
    if (result == S_OK && Config::Instance()->FGXeFGForceBorderless.value_or_default() &&
        State::Instance().SCExclusiveFullscreen)
    {
        SetWindowLongPtr(_hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_APPWINDOW);

        Util::MonitorInfo info;
        info = Util::GetMonitorInfoForWindow(_hwnd);

        LOG_DEBUG("Overriding window size: {}x{}, and pos: {}x{} at monitor: {}", info.width, info.height, info.x,
                  info.y, wstring_to_string(info.name));

        SetWindowPos(_hwnd, HWND_TOP, info.x, info.y, info.width, info.height, SWP_FRAMECHANGED | SWP_SHOWWINDOW);
    }

    if (SUCCEEDED(result) && ppPresentQueue)
        fgIdleQueues = std::move(nextQueues);

    return result;
}
int main(int argc,char** argv){
 expect(argc==3,"arguments");hwndApi=std::string(argv[1])=="hwnd";std::string mode=argv[2];
 XeFG_Dx12 xe;FSRFG_Dx12 fsr;DLSSG_Dx12 dlss;
 IFGFeature_Dx12& fg=(mode=="other-provider" || mode=="wrong-provider")?static_cast<IFGFeature_Dx12&>(dlss):
     hwndApi?static_cast<IFGFeature_Dx12&>(fsr):static_cast<IFGFeature_Dx12&>(xe);
 auto& state=State::Instance();state.currentFG=&fg;
 if(mode=="other-provider")state.activeFgOutput=FGOutput::DLSSG;
 else if(hwndApi)state.activeFgOutput=FGOutput::FSRFG;
 if(mode=="preserve-off")Config::Instance()->FGPreserveSwapChain.value=false;
 if(mode=="zero-base" || mode=="strict-zero")sdkRefs=0;
 ID3D12CommandQueue q1,q2;IDXGIFactory factory;int w1,w2;
 IDXGISwapChain* sc=nullptr;
 auto create=[&](HWND w,ID3D12CommandQueue* q){DXGI_SWAP_CHAIN_DESC d;d.OutputWindow=w;DXGI_SWAP_CHAIN_DESC1 d1;sc=nullptr;
   return hwndApi?FGHooks::CreateSwapChainForHwnd(&factory,q,w,&d1,nullptr,nullptr,&sc):FGHooks::CreateSwapChain(&factory,q,&d,&sc);};
 expect(create(&w1,&q1)==S_OK && sc==&chains[0] && fgIdleQueues->queue==&q1,"initial creation failed");
 auto* old=sc;
 if(mode=="strict-zero"){
    strictDestroy=true;old->Release();
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\n";
    return hr==S_OK&&creates==2 ? 0 : 1;
 }
 if(mode=="release-race"){
    intercept=true;
    std::thread releaser([&]{old->Release();});
    while(!stopped.load())std::this_thread::yield();
    auto reused=create(&w1,&q1);
    expect(reused==S_OK&&old==sc&&old->refs==sdkRefs+1,"live caller has reacquired old chain");
    proceed.store(true);releaser.join();
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\n";
    return hr==E_NOINTERFACE&&retires==0 ? 0 : 1;
 }
 if(mode=="release-alias"){
    auto* alias=&chains[3];alias->identity=old;alias->hooked=true;
    alias->AddRef();old->Release();expect(alias->Release()==sdkRefs,"one game ref transferred to/from alias");
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\n";
    return hr==S_OK&&creates==2 ? 0 : 1;
 }
 if(mode=="nested" || mode=="wrapper-lock" || mode=="mutex-off" || mode=="mode-switch"){
    std::atomic<bool> ready=false,done=false;
    std::thread modeSetter;
    if(mode=="mode-switch"){
        sentMessage=true;
        modeSetter=std::thread([&]{fg.Mutex.lock(7);ready=true;while(!done.load())std::this_thread::yield();fg.Mutex.unlockThis(7);});
        while(!ready.load())std::this_thread::yield();
    }
    if(mode=="wrapper-lock")fg.Mutex.lock(3);
    if(mode=="mutex-off")Config::Instance()->FGUseMutexForSwapchain.value=false;
    expectedOwner=mode=="mode-switch"?7:mode=="wrapper-lock"?3:(mode=="mutex-off"?0:(hwndApi?6678:6677));
    expect(resize(old)==-73 && calls==2,"nested native result/count");
    if(mode=="mode-switch"){expect(fg.Mutex.getOwner()==7,"mode owner unlocked");done=true;modeSetter.join();}
    expect(fg.Mutex.getOwner()==(mode=="wrapper-lock"?3u:0u),"borrowed owner lost or guard leaked");
    if(mode=="wrapper-lock")fg.Mutex.unlockThis(3);
    return 0;
 }
 if(mode=="foreign-ref")old->AddRef();
 if(mode!="live-window" && mode!="live-resize-fails")old->Release();
 if(mode=="late-foreign-ref"){
    old->AddRef();
    expect(create(&w2,&q2)==S_OK && retires==1 && creates==2 && old->refs==1,
           "retained context must retire while preserving a later external reference");
    expect(old->Release()==0 && state.currentFGSwapchain==sc,"late external release cleared the new chain");
    return 0;
 }
 if(mode=="reuse" || mode=="queue-alias"){
    q2.identity=q1.identity;auto queues=fgIdleQueues;
    for(int cycle=0;cycle<3;++cycle){expect(create(&w1,mode=="reuse"?&q1:&q2)==S_OK && sc==old,"reuse failed");
        expect(sc->refs==sdkRefs+1 && fgIdleQueues==queues && creates==1 && !retires,"one caller ref; original queues");
        expect(sc->Release()==sdkRefs,"caller release should restore provider ownership");}
    return 0;
 }
 if(mode=="live-window" || mode=="other-provider" || mode=="wrong-provider" || mode=="foreign-ref" || mode=="preserve-off"){
    expect(create(&w2,&q1)==E_NOINTERFACE && !sc && !retires && creates==1,"visible window must keep live/ineligible chain");return 0;
 }
 bool different=mode=="window" || mode=="queue" || mode=="zero-base" || mode=="wait-fails";
 if(!different)old->resizeHr=E_FAIL;
 if(mode=="retry-fails")createOk=false;
 if(mode=="retire-fails" || mode=="next-after-refusal")retireOk=false;
 if(mode=="second-wait-fails")failSecondWait=true;
 if(mode=="context-live")clearContext=false;
 if(mode=="wait-fails")waitHr=-72;
 auto result=create((mode=="window"||mode=="zero-base")?&w2:&w1,different?&q2:&q1);
 if(mode=="next-after-refusal"){
    expect(FAILED(result)&&retires==1&&creates==1&&!sc&&fg.context==old,"refused teardown lost ownership");
    retireOk=true;
    expect(create(&w2,&q2)==S_OK && retires==2 && creates==2 && old->refs==0,"later request could not retire retained context");
 }
 else if(mode=="second-wait-fails")expect(FAILED(result)&&waits==2&&!retires&&creates==1&&!sc,"retry after failed post-resize queue wait");
 else if(mode=="wait-fails")expect(result==waitHr && !retires && !sc && old->refs==sdkRefs,"failed captured wait must block retirement");
 else if(mode=="retire-fails" || mode=="context-live")expect(FAILED(result)&&retires==1&&creates==1&&!sc&&fg.context==old&&old->refs==sdkRefs,"failed context release must block retry");
 else if(mode=="live-resize-fails")expect(FAILED(result)&&!retires&&creates==1&&!sc,"live resize must not trigger retirement");
 else{
    expect(retires==1&&creates==2&&old->refs==0&&lastWait==&q1,"one retirement and one fresh attempt using old owner queues");
    expect(old->resizes==(different?0:1),"wrong number of retained resize attempts");
    if(mode=="retry-fails")expect(FAILED(result)&&!sc&&!state.currentFGSwapchain,"failed retry was published or retried again");
    else expect(result==S_OK&&sc==&chains[1]&&fgIdleQueues->queue==(different?&q2:&q1),"fresh chain/queue ownership");
 }
}
