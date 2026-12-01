#!/usr/bin/env python3
"""Run real native binding and outer Present bodies after competing factories.

Break caught: a transient Bind installation collision permanently loses the
creation queue, or a later presentation retries terminal failure/blocks TEST.
COM/Win32, native presentation, overlay and limiter are external boundaries.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def enclosing(text, needle):
    pos = text.index(needle)
    stack, pairs = [], []
    for offset, char in enumerate(text):
        if char == '{':
            stack.append(offset)
        elif char == '}':
            pairs.append((stack.pop(), offset + 1))
    start, end = min((p for p in pairs if p[0] < pos < p[1]), key=lambda p: p[1] - p[0])
    return text[start:end]


FIXTURE = r'''
#include <cstring>
#include <optional>
#include <shared_mutex>
#include <stdexcept>
#include <condition_variable>
#include <mutex>
#include <limits>
#include "../OptiScaler/diagnostics/HostProgress.h"
#define TEST_WRAPPER_OWNER103
#include "fg_lifecycle_boundary103.h"
#include "../OptiScaler/dlssnr/backend/NrAssetValidity.h"
#include "../OptiScaler/diagnostics/FaultEvidenceOperations.h"
// @BOUNDARY@
// @API@
// @KIND@
// @LIVE_API@
// @SELECTOR_API@
// Mochi route ownership is an external boundary of this Daniel/selection fixture.
// Its real admission and generation logic is exercised by the mochi110 route tests.
namespace DlssNr::Backend { void MochizukiSelectionChanged() noexcept {} }
// @SELECTOR@
// @INTEROP@
// @MUTEX@

using HWND=void*;
constexpr UINT DXGI_PRESENT_TEST=1, DXGI_PRESENT_DO_NOT_WAIT=8;
constexpr HRESULT DXGI_ERROR_DEVICE_REMOVED=static_cast<HRESULT>(0x887a0005u);
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=static_cast<HRESULT>(0x887a000au);
namespace MenuOverlayDx { void SpaceFrameGenerationPresent(UINT){} }
namespace FrameLimit { void sleep(bool){} }
namespace IdentifyGpu { struct Gpu{bool dxgiIsDxvk=false;};Gpu getPrimaryGpu(){return {};} }
namespace InputCommon { bool can_limit_fps(){return true;} }
bool IsCompositionWindow(HWND){return true;}
HWND FindCompositionWindow(){return nullptr;}

static unsigned presented=0;
static HRESULT hostLookup=E_FAIL;
static IUnknown* hostQueue=nullptr;
static UINT nativeFlags=0;
static const DXGI_PRESENT_PARAMETERS* nativeParameters=nullptr;
HRESULT NativePresent(IDXGISwapChain* chain,UINT,UINT flags,const DXGI_PRESENT_PARAMETERS* parameters)
{
    ++presented;nativeFlags=flags;nativeParameters=parameters;
    void* out=nullptr;
    hostLookup=Read(chain,IID_ID3D12CommandQueue,&out);
    hostQueue=static_cast<IUnknown*>(out);
    if(out)hostQueue->Release();
    return S_OK;
}
HRESULT LocalPresent(IDXGISwapChain* chain,UINT interval,UINT flags,const DXGI_PRESENT_PARAMETERS* parameters,
                     IUnknown*,HWND,bool,IDXGISwapChain*)
{
    return parameters?chain->Present1(interval,flags,parameters):chain->Present(interval,flags);
}
#define USE_LOCAL_MUTEX
struct WrappedIDXGISwapChain4 {
    IDXGISwapChain* _real=nullptr;
    IDXGISwapChain1* _real1=nullptr;
    IUnknown* _device=nullptr;
    HWND _handle=nullptr;
    bool _composition=false,_uwp=false;
    // Native owner admission is an external boundary in this binding fixture.
    std::uintptr_t _lifecycleOwner=1;
    bool _retired=false;
    OwnedMutex _localMutex;
    WrappedIDXGISwapChain4()=default;
    WrappedIDXGISwapChain4(IDXGISwapChain* native,IUnknown* device,HWND handle,UINT,bool uwp,bool=false)
        :_real(native),_real1(native),_device(device),_handle(handle),_uwp(uwp){}
    // @TRANSFER_CREATION@
    HRESULT PresentImpl(UINT,UINT);
    HRESULT Present1Impl(UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
};
// @PRESENT@
// @PRESENT1@

// Only queue-reference ownership is modeled here; the native resize call,
// accepted generation and wrapper publication below are production statements.
struct QueueIdleSet {
    std::vector<IUnknown*> queues;
    QueueIdleSet()=default;
    QueueIdleSet(QueueIdleSet&& other)noexcept:queues(std::move(other.queues)){other.queues.clear();}
    QueueIdleSet& operator=(QueueIdleSet&& other)noexcept{
        for(auto* queue:queues)queue->Release();
        queues=std::move(other.queues);other.queues.clear();return *this;
    }
    ~QueueIdleSet(){for(auto* queue:queues)queue->Release();}
    void Capture(IUnknown* value){if(value){value->AddRef();queues.push_back(value);}}
};
struct ScopedSkipHeapCapture {~ScopedSkipHeapCapture(){}};
void ResizeOutcome(IDXGISwapChain* _real,HRESULT expected,IUnknown* nextQueue,bool explicitQueues,bool usedResizeBuffers=false)
{
    struct RestoreNativeResult {
        std::optional<HRESULT> before=Fake::resizeResultOverride;
        ~RestoreNativeResult(){Fake::resizeResultOverride=before;}
    } restore;
    Fake::resizeResultOverride=expected;
    auto* _real3=_real;
    const UINT BufferCount=1,Width=1920,Height=1080,SwapChainFlags=0;
    const UINT* pCreationNodeMask=nullptr;
    const DXGI_FORMAT Format=28;
    UINT _lastFlags=0;
    HRESULT result=E_FAIL;
    IUnknown* queues[]={nextQueue};
    IUnknown* const* ppPresentQueue=explicitQueues?queues:nullptr;
    IUnknown* _device=nullptr;
    QueueIdleSet _idleQueues,nextQueues;
    if(explicitQueues)nextQueues.Capture(nextQueue);
    bool _isD3D11=true;
    // @RESIZE_OUTCOME@
    Check(result==expected,"wrapper preserves the exact native resize result");
    if(_device)_device->Release();
    (void)_lastFlags;(void)_isD3D11;
}
namespace Util {
    double MillisecondsNow(){return 0;}
    auto& realObjects=Fake::realObjects;
}
HRESULT PresentBridge(IDXGISwapChain* _fgSwapChain,UINT Flags)
{
    const UINT SyncInterval=2;
    const bool traceEnabled=false;
    // This binding replay has no ANR guide-tagging stage. Its optional first-use
    // log sink is disabled; preserve the complete production Present call below.
    const bool anrTagsAcceptedThisFrame=false;
    const auto firstAnrCall=[](unsigned,const char*,bool,auto&& call){return call();};
    // @BRIDGE_PRESENT@
    (void)visibleStarted;
    return result;
}

struct ScopedSkipParentWrapping { ~ScopedSkipParentWrapping(){} };
struct ScopedSkipDxgiLoadChecks { ~ScopedSkipDxgiLoadChecks(){} };
struct Descriptor {HWND OutputWindow=nullptr;UINT Flags=0;BOOL Windowed=1;};
constexpr UINT DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING=2048;
struct Factory { IDXGISwapChain* chain; };
// @FACTORY_BIND_HELPER@
HRESULT o_CreateSwapChain(Factory* factory,IUnknown*,Descriptor*,IDXGISwapChain** output)
{*output=factory->chain;return S_OK;}
HRESULT o_CreateSwapChainForHwnd(Factory* factory,IUnknown*,HWND,Descriptor*,Descriptor*,void*,IDXGISwapChain** output)
{*output=factory->chain;return S_OK;}
HRESULT o_CreateSwapChainForCoreWindow(Factory* factory,IUnknown*,IUnknown*,Descriptor*,void*,IDXGISwapChain** output)
{*output=factory->chain;return S_OK;}
HRESULT Create(Factory* realFactory,IUnknown* pDevice,IDXGISwapChain** ppSwapChain)
{
    Descriptor originalDesc{},localDesc{};
    auto* pDesc=&originalDesc;
    std::memcpy(&localDesc,pDesc,sizeof(localDesc));
    HRESULT result=E_FAIL;
    // @FACTORY@
    return result;
}

WrappedIDXGISwapChain4* CreateRetained(const std::string& name,Factory* realFactory,IUnknown* pDevice)
{
    Descriptor originalDesc{},localDesc{},localFullscreenDesc{};
    auto* pDesc=&originalDesc;
    std::memcpy(&localDesc,pDesc,sizeof(localDesc));
    Descriptor* pFullscreenDesc=nullptr;
    HWND hWnd=nullptr;
    IUnknown* pWindow=nullptr;
    void* pRestrictToOutput=nullptr;
    IDXGISwapChain* created=nullptr;
    IDXGISwapChain** ppSwapChain=&created;
    HRESULT result=E_FAIL;
    // @FACTORY_RETAINED@
    Check(false,"known retained factory path");
    return nullptr;
}

int InitialBind(const std::string& name)
{
    Device device;
    Queue originalQueue(&device),replacementQueue(&device);
    Swapchain<0> chain(&device);
    bool interrupted=false;
    Fake::onCas=[&](PVOID volatile* entry,void*,void*){
        if(entry!=Entry(&chain,7)||interrupted)return;
        interrupted=true;
        if(name=="initial-bind-rebind")
        {
            std::thread newer([&]{
                Check(DanielSwapchainInterop::TryBind(&chain,&replacementQueue)==
                      DanielSwapchainInterop::BindResult::RetryLater,
                      "newer same-SC binding must remain pending while initial installation is busy");
                Check(replacementQueue.refs==2,"newer pending record must retain its own creation queue");
            });
            newer.join();
        }
        else ResizeOutcome(&chain,S_OK,&replacementQueue,true);
    };
    DanielSwapchainInterop::TryBind(&chain,&originalQueue);
    Fake::onCas={};
    Check(interrupted,"initial binding must overlap the explicit state change");
    DanielSwapchainInterop::RetryPending(&chain);
    NativePresent(&chain,0,0,nullptr);
    if(name=="initial-bind-rebind")
        Check(hostLookup==S_OK && hostQueue==&replacementQueue && originalQueue.refs==1,
              "older initial binding must not overwrite the newer explicit queue record");
    else
        Check(hostLookup==S_OK && hostQueue==&replacementQueue && originalQueue.refs==1,
              "resize during initial installation must publish only its verified replacement, never stale creation proof");
    std::cout<<"PASS "<<name<<'\n';
    return 0;
}

struct ReadPauseSwapchain : Swapchain<1>
{
    std::function<void()> afterRead;
    std::atomic<bool> pauseClaimed { false };
    using Swapchain<1>::Swapchain;
    HRESULT GetPrivateData(REFGUID key,UINT* size,void* out) override
    {
        const auto result=Swapchain<1>::GetPrivateData(key,size,out);
        // Pause only the reader that already retained the real association.
        // A later successful-but-null metadata read must not enter this gate.
        if(SUCCEEDED(result) && afterRead && !pauseClaimed.exchange(true))afterRead();
        return result;
    }
};

int RetainedReader(const std::string& name)
{
    const bool pending=name=="retained-reader-cancel" || name=="retained-reader-cancel-null";
    const bool nullRead=name.ends_with("-null");
    Device device;
    Queue installerQueue(&device),creationQueue(&device),replacementQueue(&device);
    Swapchain<0> installer(&device);
    ReadPauseSwapchain game(&device);
    bool overlapped=false;
    if(pending)
    {
        Fake::onCas=[&](PVOID volatile* entry,void*,void*){
            if(entry!=Entry(&installer,7)||overlapped)return;
            overlapped=true;
            std::thread other([&]{
                Check(DanielSwapchainInterop::TryBind(&game,&creationQueue)==DanielSwapchainInterop::BindResult::RetryLater,
                      "game must start with an exact pending creation queue");
            });
            other.join();
        };
        Check(DanielSwapchainInterop::Bind(&installer,&installerQueue)&&overlapped,"actual initial contention");
    }
    else Check(DanielSwapchainInterop::Bind(&game,&creationQueue),"native resize case starts bound");
    std::mutex schedule;
    std::condition_variable changed;
    bool installingResize=false,allowInstall=false,readerCaptured=false,allowReader=false;
    Fake::onCas=[&](PVOID volatile* entry,void*,void*){
        if(entry!=Entry(&game,39))return;
        std::unique_lock lock(schedule);
        installingResize=true;changed.notify_all();
        changed.wait(lock,[&]{return allowInstall;});
    };
    std::thread retry;
    if(pending)
    {
        retry=std::thread([&]{DanielSwapchainInterop::RetryPending(&game);});
        std::unique_lock lock(schedule);
        changed.wait(lock,[&]{return installingResize;});
        Check(EntryValue(Entry(&game,7))!=Method(&game,7) && EntryValue(Entry(&game,39))==Method(&game,39),
              "GetDevice must be hooked while native resize remains unhooked");
    }
    game.afterRead=[&]{
        std::unique_lock lock(schedule);
        readerCaptured=true;changed.notify_all();
        changed.wait(lock,[&]{return allowReader;});
    };
    HRESULT lookup=E_FAIL;
    bool stale=false;
    std::thread reader([&]{
        void* resolved=nullptr;
        lookup=Read(&game,IID_ID3D12CommandQueue,&resolved);
        stale=resolved==&creationQueue;
        if(resolved)static_cast<IUnknown*>(resolved)->Release();
    });
    {
        std::unique_lock lock(schedule);
        changed.wait(lock,[&]{return readerCaptured;});
    }
    // Treating a null interface as an absent key would leave the captured
    // Bound/Installing record alive and able to expose its old creation queue.
    game.readFails=!nullRead;
    game.readNull=nullRead;
    IUnknown* queues[]={&replacementQueue};
    if(pending)ResizeOutcome(&game,S_OK,&replacementQueue,true);
    else Check(Resize(&game,queues,1)==S_OK,"native explicit resize succeeds with retained host reader");
    game.readFails=false;game.readNull=false;
    const bool metadataCleared=!game.privateValue;
    if(pending)
    {
        {std::lock_guard lock(schedule);allowInstall=true;}
        changed.notify_all();retry.join();
    }
    {std::lock_guard lock(schedule);allowReader=true;}
    changed.notify_all();reader.join();
    Fake::onCas={};game.afterRead={};
    Check(lookup==E_NOINTERFACE && !stale,
          "clearing unreadable private data must also reject a previously retained queue reader");
    Check(metadataCleared,"private-data clear must have succeeded");
    Check(creationQueue.refs==1,"detached record/reader must release the old creation queue");
    std::cout<<"PASS "<<name<<'\n';
    return 0;
}

int ClearedAssociationFollowup(const std::string& name)
{
    Device device;
    Queue creationQueue(&device),otherQueue(&device),replacementQueue(&device),freshQueue(&device);
    Swapchain<0> game(&device),other(&device),fresh(&device);
    auto expectQueue=[&](IDXGISwapChain* chain,Queue* expected,const char* message){
        void* found=nullptr;
        Check(Read(chain,IID_ID3D12CommandQueue,&found)==S_OK && found==expected,message);
        static_cast<IUnknown*>(found)->Release();
    };
    Check(DanielSwapchainInterop::Bind(&game,&creationQueue) &&
          DanielSwapchainInterop::Bind(&other,&otherQueue),"two independent chains must start bound");
    void* retainedQueue=nullptr;
    Check(Read(&game,IID_ID3D12CommandQueue,&retainedQueue)==S_OK && retainedQueue==&creationQueue,
          "caller must retain the first chain's creation queue before resize");
    IUnknown* queues[]={&replacementQueue};
    Check(Resize(&game,queues,1)==S_OK,"first native explicit resize must succeed");
    expectQueue(&other,&otherQueue,"first resize must preserve the independent binding");
    if(name=="native-clear-cancel-followup")
        ResizeOutcome(&game,S_OK,&replacementQueue,true);
    else
        Check(Resize(&game,queues,1)==S_OK,"repeated native explicit resize must succeed");
    expectQueue(&game,&replacementQueue,
                "resize follow-up must retain only its verified replacement, never revive the old creation binding");
    expectQueue(&other,&otherQueue,"resize follow-up must preserve the independent binding");
    Check(DanielSwapchainInterop::Bind(&fresh,&freshQueue),"resize follow-up must allow a fresh binding");
    expectQueue(&fresh,&freshQueue,"fresh binding must resolve its own queue");
    static_cast<IUnknown*>(retainedQueue)->Release();
    Check(creationQueue.refs==1,"retirement and the caller's final release must balance old queue ownership");
    std::cout<<"PASS "<<name<<'\n';
    return 0;
}

struct CallbackQueue : Queue
{
    std::function<void()> beforeQuery;
    using Queue::Queue;
    HRESULT QueryInterface(REFIID iid,void** out) override
    {
        if(beforeQuery)beforeQuery();
        return Queue::QueryInterface(iid,out);
    }
};

template<int Family> int Run(const std::string& name)
{
    Device device,otherDevice;
    Queue auxiliaryQueue(&device),replacementQueue(&device);
    CallbackQueue gameQueue(&device);
    Swapchain<0> auxiliary(&device);
    auto game=std::make_unique<Swapchain<Family>>(&device);
    Factory auxiliaryFactory{&auxiliary},gameFactory{game.get()};
    Swapchain<3> proxy(&device);
    const bool proxyFactory=name.starts_with("factory-");
    std::unique_ptr<WrappedIDXGISwapChain4> retainedWrapper;
    if(proxyFactory)
    {
        proxy.privateOwner=game.get();gameFactory.chain=&proxy;
        Util::realObjects[&proxy]=game.get();
    }
    WrappedIDXGISwapChain4 wrapper;
    wrapper._real=game.get();wrapper._real1=game.get();wrapper._device=&gameQueue;
    DXGI_PRESENT_PARAMETERS parameters;
    auto present=[&](UINT flags=0){
        if(name=="bridge-present")return PresentBridge(game.get(),flags);
        if(retainedWrapper)return retainedWrapper->PresentImpl(2,flags);
        return name=="present1"?wrapper.Present1Impl(2,flags,&parameters):wrapper.PresentImpl(2,flags);
    };
    if(name=="terminal-failure")
    {
        Fake::failProtectCalls={1};
        IDXGISwapChain* returned=nullptr;
        Check(Create(&gameFactory,&gameQueue,&returned)==S_OK,"native success must be preserved");
        Fake::failProtectCalls.clear();
        const auto protections=Fake::protectCalls;
        Check(present()==S_OK,"terminal bind failure must not suppress real presentation");
        Check(hostLookup==E_NOINTERFACE && Fake::protectCalls==protections,
              "terminal installation failure must not be retried from Present");
        Check(gameQueue.refs==1,"terminal binding failure leaked queue ownership");
    }
    else
    {
        bool raced=false;
        Fake::onCas=[&](PVOID volatile* entry,void*,void*){
            if(entry!=Entry(&auxiliary,7)||raced)return;
            raced=true;
            std::thread other([&]{
                IDXGISwapChain* returned=nullptr;
                if(proxyFactory)
                {
                    retainedWrapper.reset(CreateRetained(name,&gameFactory,&gameQueue));
                    Check(retainedWrapper && retainedWrapper->_real==game.get(),
                          "actual factory unwrap/constructor must retain the native presentation endpoint");
                }
                else Check(Create(&gameFactory,&gameQueue,&returned)==S_OK && returned==game.get(),
                           "concurrent native result must survive Bind contention");
                if(name=="still-busy")
                {
                    Check(present()==S_OK && hostLookup==E_NOINTERFACE,
                          "busy retry must fail promptly without exposing an uninstalled queue");
                }
            });
            other.join();
        };
        IDXGISwapChain* returned=nullptr;
        Check(Create(&auxiliaryFactory,&auxiliaryQueue,&returned)==S_OK && raced,"overlap required");
        Fake::onCas={};
        if(name=="pending-lifetime")
        {
            Check(gameQueue.refs==2,"pending native swapchain must retain its exact creation queue once");
            game.reset();
            Check(gameQueue.refs==1,"destroying an unpresented pending swapchain must release its queue");
        }
        else
        {
            if(name=="foreign-endpoint")
            {
                Swapchain<2> alias(&device);
                alias.privateOwner=game.get();
                const auto protections=Fake::protectCalls;
                Check(DanielSwapchainInterop::RetryPending(&alias)==DanielSwapchainInterop::BindResult::Rejected &&
                      Fake::protectCalls==protections,
                      "forwarded private data must not install another endpoint or consume the native pending record");
            }
            const bool cancelReadFails=name=="cancel-read-failure" || name=="cancel-read-clear-failure";
            const bool resizeCompletesLate=name=="resize-finishes-after-retry";
            const bool cancelBefore=name=="explicit-resize" || cancelReadFails || resizeCompletesLate;
            const bool cancelInQuery=name=="cancel-during-queue-query";
            const bool cancelDuring=name=="resize-during-retry" || cancelInQuery;
            const bool rebindDuring=name=="rebind-during-retry";
            const bool terminalRetry=name.starts_with("pending-terminal-");
            if(name=="pending-terminal-protection")Fake::failProtectCalls={Fake::protectCalls+1};
            if(name=="pending-terminal-identity")gameQueue.device=&otherDevice;
            if(name=="pending-terminal-capacity")
            {
                auto fill=[&]<std::size_t Index>(){
                    Swapchain<static_cast<int>(Index)+10> distinct(&device);
                    Check(DanielSwapchainInterop::Bind(&distinct,&auxiliaryQueue),"consume remaining native entry slots");
                };
                [&]<std::size_t... Index>(std::index_sequence<Index...>){(fill.template operator()<Index>(),...);}
                    (std::make_index_sequence<31>{});
            }
            if(resizeCompletesLate)
            {
                game->onResize=[&]{
                    std::thread retry([&]{
                        Check(DanielSwapchainInterop::RetryPending(game.get())==DanielSwapchainInterop::BindResult::Bound,
                              "retry must finish while the original unhooked native resize is running");
                    });
                    retry.join();
                };
            }
            if(cancelReadFails){game->readFails=true;game->clearFails=name=="cancel-read-clear-failure";}
            if(cancelBefore || name=="failed-resize" || name=="implicit-resize" || name=="resizebuffers-fallback")
                ResizeOutcome(game.get(),name=="failed-resize"?E_FAIL:S_OK,&replacementQueue,
                              name!="implicit-resize",name=="resizebuffers-fallback");
            game->onResize={};
            game->readFails=false;game->clearFails=false;
            bool interrupted=false;
            if(cancelInQuery)
            {
                gameQueue.beforeQuery=[&]{
                    interrupted=true;
                    ResizeOutcome(game.get(),S_OK,&replacementQueue,true);
                    Check(gameQueue.refs==2,"Installing cancellation released the record's queue before its COM callback returned");
                };
            }
            else if(cancelDuring || rebindDuring)
            {
                Fake::onCas=[&](PVOID volatile* entry,void*,void*){
                    if(entry!=Entry(game.get(),7)||interrupted)return;
                    interrupted=true;
                    if(cancelDuring)
                        ResizeOutcome(game.get(),S_OK,&replacementQueue,true);
                    else
                        Check(!DanielSwapchainInterop::Bind(game.get(),&replacementQueue),
                              "same-SC explicit rebind must remain pending while installation is busy");
                };
            }
            if(name=="probe")
            {
                const auto protections=Fake::protectCalls;
                Check(present(DXGI_PRESENT_TEST)==S_OK && hostLookup==E_NOINTERFACE,
                      "TEST must neither bind nor publish a pending queue");
                Check(Fake::protectCalls==protections,"TEST performed a vtable installation");
            }
            if(name=="busy-wrapper")
            {
                const auto before=presented;
                wrapper._localMutex.lock(17);
                Check(present(DXGI_PRESENT_DO_NOT_WAIT)==DXGI_ERROR_WAS_STILL_DRAWING && presented==before,
                      "DO_NOT_WAIT must reject before retry/native work when the wrapper is busy");
                wrapper._localMutex.unlockThis(17);
            }
            const UINT flags=name=="do-not-wait"?DXGI_PRESENT_DO_NOT_WAIT:0;
            Check(present(flags)==S_OK,"admitted source Present must retain native result");
            Fake::onCas={};
            gameQueue.beforeQuery={};Fake::failProtectCalls.clear();gameQueue.device=&device;
            if(cancelDuring || rebindDuring)Check(interrupted,"retry must overlap the explicit state change");
            if(cancelReadFails || terminalRetry || (cancelDuring && !cancelInQuery))
                Check(hostLookup==E_NOINTERFACE && !hostQueue,
                      "unreadable or still-installing replacement proof must never expose the old creation queue");
            else if(cancelBefore || cancelInQuery)
                Check(hostLookup==S_OK && hostQueue==&replacementQueue && gameQueue.refs==1,
                      "successful explicit resize must expose only its verified replacement, even during retry");
            else if(rebindDuring)
            {
                Check(hostLookup==E_NOINTERFACE && !hostQueue && gameQueue.refs==1,
                      "old retry must not republish its detached creation queue over a newer pending binding");
                Check(present()==S_OK && hostLookup==S_OK && hostQueue==&replacementQueue,
                      "next Present must resolve only the newer explicit binding");
            }
            else
                Check(hostLookup==S_OK && hostQueue==&gameQueue,
                      "next real Present must recover the exact creation queue after transient contention");
            Check(nativeFlags==flags && nativeParameters==(name=="present1"?&parameters:nullptr),
                  "retry changed Present flags or Present1 parameter identity");
            const auto publications=Fake::publications.size();
            const auto protections=Fake::protectCalls;
            for(int i=0;i<3;++i)Check(present(flags)==S_OK,"later presentation");
            const auto retainedRefs=(rebindDuring || terminalRetry || ((cancelBefore || cancelDuring) &&
                                      name!="cancel-read-clear-failure"))?1u:2u;
            Check(Fake::publications.size()==publications && Fake::protectCalls==protections &&
                  gameQueue.refs==retainedRefs,
                  "settled binding was installed again or retained extra queue references");
            if(cancelReadFails || terminalRetry)
                Check(hostLookup==E_NOINTERFACE && !hostQueue,"failed proof revived on later Present");
            else if(cancelBefore || cancelDuring)
                Check(hostLookup==S_OK && hostQueue==&replacementQueue,
                      "later Present must recover only the accepted resize queue, never retired creation proof");
            game.reset();
            Check(gameQueue.refs==1 && replacementQueue.refs==1,
                  "settled swapchain destruction must balance both old and replacement queue ownership");
        }
    }
    std::cout<<"PASS "<<name<<'\n';
    return 0;
}
int main(int argc,char**argv)
{
    Check(argc==2,"case required");
    const std::string name=argv[1];
    if(name=="initial-bind-rebind" || name=="resize-during-initial-bind")return InitialBind(name);
    if(name=="retained-reader-cancel" || name=="retained-reader-native-resize" ||
       name=="retained-reader-cancel-null" || name=="retained-reader-native-resize-null")return RetainedReader(name);
    if(name=="native-clear-cancel-followup" || name=="native-clear-repeat-resize")return ClearedAssociationFollowup(name);
    return name=="resize-during-retry" || name=="rebind-during-retry" || name=="foreign-endpoint" ||
           name=="resize-finishes-after-retry" || name.starts_with("factory-") ||
           name.starts_with("pending-terminal-") ? Run<1>(name) : Run<0>(name);
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--case',action='append')
    args=parser.parse_args();root=args.repo.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    paths={name:root/path for name,path in {
        'interop':'OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp',
        'api':'OptiScaler/framegen/nvngx/DanielSwapchainInterop.h',
        'kind':'OptiScaler/dlssnr/backend/Kind.h',
        'live_api':'OptiScaler/dlssnr/backend/NrLiveSwitch.h',
        'selector_api':'OptiScaler/dlssnr/backend/Selector.h',
        'selector':'OptiScaler/dlssnr/backend/Selector.cpp',
        'wrapper':'OptiScaler/wrapped/wrapped_swapchain.cpp',
        'wrapper_api':'OptiScaler/wrapped/wrapped_swapchain.h',
        'factory':'OptiScaler/hooks/DxgiFactory_Hooks.cpp',
        'mutex':'OptiScaler/OwnedMutex.h',
        'bridge':'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',
        'progress':'OptiScaler/diagnostics/HostProgress.h',
        'progress_state':'OptiScaler/diagnostics/HostProgressState.h',
    }.items()}
    source={key:path.read_text() for key,path in paths.items()}
    boundary=(root/'tests/daniel_swapchain_interop_win32_fake.h').read_text().replace('#pragma once','')
    boundary=boundary.replace('struct IDXGISwapChain: IUnknown {', '''struct DXGI_PRESENT_PARAMETERS {};
struct IDXGISwapChain;
HRESULT NativePresent(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
struct IDXGISwapChain: IUnknown {
    HRESULT Present(UINT interval,UINT flags){return NativePresent(this,interval,flags,nullptr);}
    HRESULT Present1(UINT interval,UINT flags,const DXGI_PRESENT_PARAMETERS* parameters){return NativePresent(this,interval,flags,parameters);}
''')
    boundary=boundary.replace('using IDXGISwapChain3=IDXGISwapChain;','using IDXGISwapChain1=IDXGISwapChain;\nusing IDXGISwapChain3=IDXGISwapChain;')
    boundary=boundary.replace('struct State {','''enum class FGOutput {NoFG,DLSSG};
struct State {
    IUnknown* currentRealSwapchain=nullptr;
    bool reflexLimitsFps=false;
    FGOutput activeFgOutput=FGOutput::DLSSG;
    bool SCAllowTearing=false,realExclusiveFullscreen=false;
    UINT SCLastFlags=0;
''')
    boundary=boundary.replace('inline bool hostCaller=true;','inline bool hostCaller=true;\ninline std::optional<HRESULT> resizeResultOverride;')
    boundary=boundary.replace('const auto result=resizeResult;','const auto result=Fake::resizeResultOverride.value_or(resizeResult);')
    boundary=boundary.replace('++resizeCalls;return resizeResult;','++resizeCalls;return Fake::resizeResultOverride.value_or(resizeResult);')
    resize=function(source['wrapper'],'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(')
    replacements={
        'BOUNDARY':boundary,
        'API':re.sub(r'^#pragma once\s*','',source['api']),
        'KIND':re.sub(r'^#pragma once\s*','',source['kind']),
        'LIVE_API':re.sub(r'^\s*#include[^\n]*\n','',
                          re.sub(r'^#pragma once\s*','',source['live_api']),flags=re.M),
        'SELECTOR_API':re.sub(r'^\s*#include[^\n]*\n','',
                              re.sub(r'^#pragma once\s*','',source['selector_api']),flags=re.M),
        'SELECTOR':re.sub(r'^\s*#include[^\n]*\n','',source['selector'],flags=re.M),
        'INTEROP':re.sub(r'^\s*#include[^\n]*\n','',source['interop'],flags=re.M),
        'MUTEX':source['mutex'][source['mutex'].index('class OwnedMutex'):],
        'TRANSFER_CREATION':function(source['wrapper_api'],'static WrappedIDXGISwapChain4* WrapCreationReference('),
        'PRESENT':function(source['wrapper'],'HRESULT WrappedIDXGISwapChain4::PresentImpl('),
        'PRESENT1':function(source['wrapper'],'HRESULT WrappedIDXGISwapChain4::Present1Impl('),
        'FACTORY':enclosing(source['factory'],'result = o_CreateSwapChain(realFactory, pDevice, &localDesc, ppSwapChain);'),
        'FACTORY_BIND_HELPER':function(source['factory'],'static void BindDanielNativeResult(')
                              if 'static void BindDanielNativeResult(' in source['factory'] else '',
        'RESIZE_OUTCOME':resize[resize.index('    DanielSwapchainInterop::ResizeReceipt queueReceipt;'):
                                resize.index('    if (SUCCEEDED(result))')],
    }
    factory_parts=[]
    for path,needle,device_var in [
        ('legacy','result = o_CreateSwapChain(realFactory, pDevice, &localDesc, ppSwapChain);','realDevice'),
        ('hwnd','result = o_CreateSwapChainForHwnd(realFactory, pDevice, hWnd, &localDesc,','readDevice'),
        ('core','o_CreateSwapChainForCoreWindow(realFactory, pDevice, pWindow, &localDesc, pRestrictToOutput, ppSwapChain);','readDevice')]:
        call=enclosing(source['factory'],needle)
        pos=source['factory'].index(needle)
        start=source['factory'].index('IDXGISwapChain',pos+len(needle))
        end=source['factory'].index(device_var+' = pDevice;',start)+len(device_var+' = pDevice;')
        unwrap=source['factory'][start:end]
        start=source['factory'].index('WrappedIDXGISwapChain4::WrapCreationReference(',end)
        constructor=source['factory'][start:source['factory'].index(';',start)]
        factory_parts.append('if(name=="factory-'+path+'-proxy"){'+call+
                             '\nCheck(result==S_OK && created,"native factory success");\n'+unwrap+
                             '\nreturn '+constructor+';\n}')
    replacements['FACTORY_RETAINED']='\n'.join(factory_parts)
    start=source['bridge'].index('    const auto visibleStarted = traceEnabled ?')
    end=source['bridge'].index('    if (traceEnabled)',start)
    replacements['BRIDGE_PRESENT']=source['bridge'][start:end]
    unit=FIXTURE
    for key,value in replacements.items():unit=unit.replace('// @'+key+'@',value)
    cpp=out/'binding_retry.cpp';cpp.write_text(unit);binary=out/'binding_retry'
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread',
             '-I'+str(root/'tests'),str(cpp),'-o',str(binary)]
    build=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
    records=[]
    if build.returncode:print(build.stdout+build.stderr)
    else:
        for case in args.case or ['present','present1','do-not-wait','busy-wrapper','probe','still-busy','pending-lifetime','terminal-failure',
                                 'bridge-present','explicit-resize','failed-resize','implicit-resize','resizebuffers-fallback',
                                 'resize-during-retry','rebind-during-retry','initial-bind-rebind','resize-during-initial-bind',
                                 'cancel-read-failure','cancel-read-clear-failure','foreign-endpoint','resize-finishes-after-retry',
                                 'retained-reader-cancel','retained-reader-native-resize',
                                 'retained-reader-cancel-null','retained-reader-native-resize-null',
                                 'native-clear-cancel-followup','native-clear-repeat-resize',
                                 'factory-legacy-proxy','factory-hwnd-proxy','factory-core-proxy',
                                 'pending-terminal-protection','pending-terminal-identity','pending-terminal-capacity',
                                 'cancel-during-queue-query']:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                               env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            output=run.stdout+run.stderr;(out/(case+'.log')).write_text(output)
            records.append(dict(case=case,exit_code=run.returncode,output=output));print(case,run.returncode,output.strip())
    (out/'results.json').write_text(json.dumps(dict(compile_command=command,compile_exit_code=build.returncode,
        cases=records,production_sha256={str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths.values()},
        windows_executed=False,real_host_executed=False,gpu_executed=False,
        boundary='Complete production native binding, outer PresentImpl/Present1Impl and OwnedMutex, native factory bind block; external COM/Win32/menu/native-present doubles.'),indent=2)+'\n')
    return int(bool(build.returncode) or any(row['exit_code'] for row in records))


if __name__=='__main__':raise SystemExit(main())
