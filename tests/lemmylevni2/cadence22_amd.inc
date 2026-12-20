// Compiled only from the pinned, patched MIT source via AMD22_SRC.
#include <memory>
constexpr int S_OK=0, DXGI_ERROR_WAS_STILL_DRAWING=-2, D3D12_FENCE_FLAG_NONE=0;
constexpr UINT MIN_REAL_SWAPCHAIN_BUFFERS=12, WAIT_OBJECT_0=0;
#define STDMETHODCALLTYPE
using IDXGISwapChain=int;
using IDXGISwapChain3=int;
using IUnknown=int;
enum class Fault { None, Signal, Arm, Timeout, Stale, Removed, Ready, Device, Fence, Event };
Fault fault;
UINT64 tick;
UINT64 GetTickCount64() { return tick; }
void Sleep(int ms) { tick+=ms; }
struct Object { int releases=0; void Release() { ++releases; } };
struct DummyFence : Object {
    UINT64 complete{}, target{};
    UINT64 GetCompletedValue() { return fault==Fault::Removed ? UINT64_MAX : complete; }
    HRESULT SetEventOnCompletion(UINT64 value,void*) {
        target=value;
        return fault==Fault::Arm ? -1 : S_OK;
    }
} fence;
struct Device : Object {
    HRESULT CreateFence(int,int,DummyFence** p) {
        if(fault==Fault::Fence) return -1;
        *p=&fence;
        return S_OK;
    }
} dev;
struct Queue : Object {
    HRESULT Signal(DummyFence* f,UINT64 value) {
        assert(f);
        if(fault==Fault::Signal) return -1;
        if(fault==Fault::Ready) f->complete=value;
        return S_OK;
    }
    HRESULT GetDevice(Device** d) {
        if(fault==Fault::Device) return -1;
        *d=&dev;
        return S_OK;
    }
} queue;
constexpr bool FALSE=false;
int eventsClosed=0;
void CloseHandle(void* handle) { assert(handle); ++eventsClosed; }
void* CreateEventA(void*,bool,bool,void*) { return fault==Fault::Event ? nullptr : &fence; }
DWORD WaitForSingleObject(void* event,DWORD timeout) {
    assert(event && timeout==1000);
    if(fault==Fault::Timeout) return 258;
    if(fault!=Fault::Stale) fence.complete=fence.target;
    return WAIT_OBJECT_0;
}
struct EngineState {
    std::atomic<int> submittedBatch22{2};
    std::atomic<uint64_t> unmatchedReal221{};
    struct ContextPsos {
        struct { bool active=false; } scale;
        struct { bool enabled=false; int activeShaderSet=0, initShaderSet=0; } hotSwap;
        Device* fgDevice=&dev;
    };
    std::map<void*,std::unique_ptr<ContextPsos>> ctxPsos;
    std::atomic<bool> scShuttingDown{}, hasAnyNeuralScaleCtx{}, hotSwapPsoOverrideActive{};
    std::atomic<UINT64> totalRealPresents{},totalMfgBursts{},pacerHookHits{},pacerResetCount{},
                        ratchetUnwindCount{},antiLag2TagCount{};
    std::atomic<Device*> lastFgDevice{};
    Object* cmdList[CMD_RING_SLOTS]{}, *cmdAlloc[CMD_RING_SLOTS]{};
    UINT64 cmdFenceVal[CMD_RING_SLOTS]{};
    void *scContext{}, *proxySC{}, *al2NegCachedSc{};
    bool gpuProbeInitDone{}, gpuProbeReady{};
    int gpuProbeSamples{}, gpuActiveNodeMask{}, gpuPollCycle{}, al2NegProbeTick{};
    std::atomic<bool> scResizing{}, fgConfiguredEnabled{}, hasPresentCb{};
    std::atomic<int> activeRealPresents{},activeProxyPresents{},activeMfgDispatches{},requestPacerReset{};
    std::atomic<UINT64> lastRealFramePresentQpc{},dispatchedFrameSeq{},lastSeenDispatchSeq{},lastFgDispatchTick{};
    std::mutex mtx, queueMtx;
    std::deque<PresentQueueEntry> presentQueueFifo;
    DummyFence *fence{};
    void* fenceEv{};
    Device *presentDev{};
    Queue *presentQueue{};
    ID3D12Resource* extraRing[RING_SLOTS][MAX_EXTRA_FRAMES]{};
    int extraLayersAlloc{};
    UINT extraW{},extraH{};
    DXGI_FORMAT extraFmt{};
    UINT64 fenceVal{},pacerPrevQpc{},pacerRingIdx{},pacerRingCount{},pacerLastMult{},pacerLastBaseT{},
           pacerDecayStreak{},realPresentTargetQpc{},lastOutPresentQpc{},vrrNextProxyQpc{},lastGamePresentQpc{},
           dfgUpSinceTick{},dfgDownSinceTick{},dfgLastDownTick{},dfgDownBackoffMs{},dfgProbeBackoffMs{},
           dfgProbeReadySinceTick{},dfgLightSceneSinceTick{},dfgBlockedDownMult{};
    double realPresentMaxWaitMs{},dfgProbeFailUtil{};
    bool haveRealTarget{},cachedBbValid{};
    void (*log)(const char*,...) = nullptr;
    struct { void releaseGpu() {} } overlay;
    struct {
        struct { void release() {} } gpuTs;
        void releaseGpu() {}
        void flushSessionReport(const char*) {}
    } tele;
    IDXGISwapChain* realSC{};
    int calls{};
    HRESULT origResizeBuffers(IDXGISwapChain*,UINT n,UINT,UINT,DXGI_FORMAT,UINT) {
        assert(scResizing && !live && n==12); ++calls; return S_OK;
    }
    HRESULT origResizeBuffers1(IDXGISwapChain3* sc,UINT n,UINT w,UINT h,DXGI_FORMAT f,UINT flags,
                              const UINT* masks,IUnknown* const* queues) {
        assert(masks && masks[1]==2 && masks[11]==1 && queues && queues[1]==sc && !queues[11]);
        return origResizeBuffers(sc,n,w,h,f,flags);
    }
} g_mfg;
@GUARD@
@DRAIN@
@WAIT@
@LAYERS@
@CONFIGURE@
@RESIZE@
int unhooks=0, psosReleased=0, providerDestroys=0, providerResult=0;
void unhookSwapChainsLocked() { ++unhooks; }
void flushPendingIniSave(bool) {}
void releaseContextPsos(EngineState::ContextPsos&) { ++psosReleased; }
void retire(std::unique_ptr<EngineState::ContextPsos> oldToRelease) {
    @RETIRE@
@DESTROY@
using ffxContext=void*;
using ffxReturnCode_t=unsigned;
void ensureLoaded() {}
bool g_monolithicMode=false, g_isFsr402Core=true, g_cfgEnablePacingStats=false;
int g_cfgTargetBaseFps=0;
struct { int QuadPart; } g_lastFgQpc, g_pacerNextQpc;
void flushPacingReport(const char*,bool) {}
std::mutex g_pacingMtx, g_hookMtx;
std::vector<double> g_pacingDtMs;
struct Context { bool fp16TailUploaded=false; };
std::map<void*,Context> g_contexts;
std::atomic<int> g_pendingTailUploads{};
bool isFgContext(ffxContext*) { return true; }
bool unregisterFgContext(ffxContext) { return true; }
ffxReturnCode_t (*g_hostDestroyContext)(ffxContext*,const void*)=nullptr;
ffxReturnCode_t (*g_origDispatch)(ffxContext*,const void*)=nullptr;
ffxReturnCode_t dispatchEntry(ffxContext* context,const void* desc) {
    @ADMIT_DISPATCH@
    assert(g_mfg.activeMfgDispatches.load()>0);
    return 0;
}
ffxReturnCode_t ffxDestroyContext(ffxContext*,const void*);
ffxReturnCode_t destroyProvider(ffxContext* context,const void*) {
    ++providerDestroys;
    static bool reentered=false;
    assert(!reentered && destroyingContext);
    reentered=true;
    assert(ffxDestroyContext(context,nullptr)!=0);
    assert(dispatchEntry(context,nullptr)!=0 && !g_mfg.activeMfgDispatches && destroyingContext);
    reentered=false;
    if(providerResult) return providerResult;
    *context=nullptr;
    return 0;
}
auto g_origDestroyContext=&destroyProvider;
@CALL_DESTROY@

void checkDestroy(ID3D12Device* device, ID3D12Resource* ref) {
    auto& state=g_mfg;
    ffxContext swap=state.realSC,fg=device;
    state.scContext=swap;
    state.ctxPsos[fg]=std::make_unique<EngineState::ContextPsos>();
    state.lastFgDevice.store(&dev);
    g_contexts[fg]={};
    g_pendingTailUploads.store(1);
    Object list,alloc;
    state.cmdList[0]=&list;
    state.cmdAlloc[0]=&alloc;
    assert(ensureExtraTextures(device,ref,4));
    state.scResizing=true;
    assert(ffxDestroyContext(&swap,nullptr)!=0 && !state.scShuttingDown);
    assert(hook_RealResizeBuffers(state.realSC,2,3840,2160,2,0)==DXGI_ERROR_WAS_STILL_DRAWING);
    assert(state.scResizing && !providerDestroys && !destroyingContext && live==24);
    state.scResizing=false;
    state.scShuttingDown=true;
    assert(hook_RealResizeBuffers(state.realSC,2,3840,2160,2,0)==DXGI_ERROR_WAS_STILL_DRAWING);
    assert(!state.scResizing && state.scShuttingDown && live==24);
    state.scShuttingDown=false;
    for(auto* counter:{&state.activeRealPresents,&state.activeProxyPresents,&state.activeMfgDispatches}) {
        counter->store(1);
        assert(ffxDestroyContext(&swap,nullptr)!=0);
        assert(swap && state.scContext==swap && !state.scShuttingDown && live==24);
        assert(!providerDestroys && !list.releases && !alloc.releases && !unhooks && !eventsClosed);
        counter->store(0);
    }
    for(Fault faultMode:{Fault::Signal,Fault::Arm,Fault::Timeout,Fault::Stale,Fault::Removed}) {
        fault=faultMode;
        assert(ffxDestroyContext(&swap,nullptr)!=0 && swap && !state.scShuttingDown);
        assert(!unhooks && !providerDestroys && !list.releases && !queue.releases && live==24);
    }
    fault=Fault::None;
    state.activeMfgDispatches.store(1);
    retire(std::make_unique<EngineState::ContextPsos>());
    assert(!psosReleased && retiredPsos.size()==1);
    assert(ffxDestroyContext(&fg,nullptr)!=0 && !providerDestroys);
    state.activeMfgDispatches.store(0);
    assert(state.ctxPsos.count(fg) && !psosReleased && g_contexts.count(fg) && g_pendingTailUploads==1);
    assert(!dispatchEntry(&fg,nullptr) && !state.activeMfgDispatches);
    providerResult=3;
    assert(ffxDestroyContext(&fg,nullptr)==3 && fg && !psosReleased);
    assert(state.ctxPsos.count(fg) && g_contexts.count(fg) && g_pendingTailUploads==1);
    providerResult=0;
    assert(!ffxDestroyContext(&fg,nullptr) && !fg && psosReleased==2);
    assert(state.ctxPsos.empty() && g_contexts.empty() && !g_pendingTailUploads && !state.lastFgDevice);
    assert(retiredPsos.empty() && !destroyingContext);
    retire(std::make_unique<EngineState::ContextPsos>());
    assert(psosReleased==3 && retiredPsos.empty());
    providerResult=3;
    assert(ffxDestroyContext(&swap,nullptr)==3 && swap && state.scContext==swap);
    assert(live==24 && !list.releases && !queue.releases && !eventsClosed);
    providerResult=0;
    assert(!ffxDestroyContext(&swap,nullptr) && !swap && !state.scContext && !live && !used);
    assert(list.releases==1 && alloc.releases==1 && queue.releases==1 && fence.releases==1 && eventsClosed==1);
    assert(providerDestroys==4);
    std::puts("AMD teardown: active callbacks, GPU drain failures, provider errors and retry passed.");
}
void enqueue(int m,int slot) {
    const auto before=g_mfg.dispatchedFrameSeq.load();
    @PUSH@
    pushFgPair(m,slot,m-2);
    assert(g_mfg.submittedBatch22.load()==m && g_mfg.dispatchedFrameSeq.load()==before+1);
}
PresentQueueEntry pop() {
    @POP@
    assert(fifoLeft==g_mfg.presentQueueFifo.size());
    return ent;
}
void proxyReturned(HRESULT hr, bool realInside=false) {
    @BEFORE@
    if(realInside) {
        auto early=pop();
        assert(!early.isGenerated && early.mult==1 && early.ringSlot==-1 && !early.extraCnt);
    }
    @SEQ@
    @SINGLE@
}
void checkAmd() {
    auto& state=g_mfg;
    ID3D12Device device;
    ID3D12Resource ref{hd}, bigger{uhd}, otherFormat{hd};
    otherFormat.d.Format=2;
    IDXGISwapChain sc=0;
    state.realSC=&sc;
    state.presentQueue=&queue;
    state.fence=&fence;
    state.fenceEv=&fence;
    for(int fail=1;fail<=24;++fail) {
        device.fail=device.calls+fail;
        assert(!ensureExtraTextures(&device,&ref,4));
        assert(!live && !used && !state.extraLayersAlloc);
    }
    assert(ensureExtraTextures(&device,&ref,1) && live==6);
    auto* preserved=state.extraRing[0][0];
    for(int fail=1;fail<=18;++fail) {
        device.fail=device.calls+fail;
        assert(!ensureExtraTextures(&device,&ref,4) && live==6);
        assert(state.extraRing[0][0]==preserved && state.extraLayersAlloc==1);
    }
    assert(ensureExtraTextures(&device,&ref,4) && live==24);
    assert(!ensureExtraTextures(&device,&bigger,3) && live==24);
    assert(!ensureExtraTextures(&device,&otherFormat,2) && state.extraRing[0][0]==preserved);
    auto resize=[&](int which) {
        UINT masks[]={1,2};
        IUnknown* queues[]={nullptr,&sc};
        return which ? hook_RealResizeBuffers1(&sc,2,3840,2160,2,0,masks,queues) :
                       hook_RealResizeBuffers(&sc,2,3840,2160,2,0);
    };
    for(int mode:{0,1}) {
        for(auto* counter:{&state.activeRealPresents,&state.activeProxyPresents,&state.activeMfgDispatches}) {
            counter->store(1);
            assert(resize(mode)==DXGI_ERROR_WAS_STILL_DRAWING && !state.scResizing && live==24);
            counter->store(0);
        }
        for(Fault err:{Fault::Signal, Fault::Arm, Fault::Timeout, Fault::Stale, Fault::Removed,
                       Fault::Device, Fault::Fence, Fault::Event}) {
            if(err==Fault::Device || err==Fault::Fence || err==Fault::Event) {
                state.presentDev=nullptr;
                state.fence=nullptr;
                state.fenceEv=nullptr;
            }
            fault=err;
            assert(FAILED(resize(mode)) && !state.scResizing && live==24);
            assert(!state.calls && state.extraRing[0][0]==preserved);
            fault=Fault::None;
        }
    }
    for(int n=0;n<2000;++n) {
        fault=n%2 ? Fault::Ready : Fault::None;
        enqueue(6,0);
        assert(resize(n%2)==S_OK && !state.scResizing && !live && !used && state.calls==n+1);
        assert(state.presentQueueFifo.empty() && !state.extraLayersAlloc && !state.extraW);
        auto& src=n%2 ? ref : bigger;
        for(int layers:{1,4,2,3,1}) assert(ensureExtraTextures(&device,&src,layers));
        assert(live==24 && used==24*bytes(src.d));
    }
    const int before=device.calls;
    onConfigureFg(true,true);
    for(int n=0;n<1000000;++n) {
        int m=2+n%5, slot=m==2 ? -1 : n%6;
        switch(n%31) {
        case 0: // suspend with a pending real after one generated present
            enqueue(m,slot);
            assert(pop().isGenerated);
            onConfigureFg(false,false);
            onConfigureFg(true,true);
            assert(state.presentQueueFifo.empty() && state.requestPacerReset==2);
            break;
        case 1: // no dispatch
            proxyReturned(S_OK);
            assert(state.presentQueueFifo.size()==1 && state.submittedBatch22==1);
            { auto real=pop(); assert(!real.isGenerated && real.mult==1 && !real.extraCnt); }
            break;
        case 2: proxyReturned(-1); break;
        default:
            if(m>=3) assert(ensureExtraTextures(&device,&ref,m-2));
            if(m==2) onSlowPathFgDispatched(); else enqueue(m,slot);
            proxyReturned(S_OK);
            assert(state.presentQueueFifo.size()==2 && state.submittedBatch22==m);
            { auto gen=pop(); auto real=pop();
              assert(gen.isGenerated && gen.mult==m && gen.ringSlot==slot && gen.extraCnt==m-2);
              assert(!real.isGenerated && real.mult==m && real.ringSlot==-1 && !real.extraCnt); }
        }
        assert(state.presentQueueFifo.empty() && live==24 && device.calls==before);
    }
    // An unmatched real consumed during callOrig must not shift subsequent FG pairs.
    constexpr HRESULT occluded=0x087A0001;
    for(int pattern=0;pattern<4;++pattern) {
        for(int t=0;t<100000;++t) {
            if(t%61==1) {
                const int last=state.submittedBatch22.load();
                if(pattern==0) {
                    proxyReturned(S_OK);
                    assert(state.presentQueueFifo.size()==1 && state.submittedBatch22==1);
                    auto real=pop();
                    assert(!real.isGenerated && real.mult==1);
                } else if(pattern==1) {
                    proxyReturned(S_OK,true);
                    assert(state.submittedBatch22==1);
                } else {
                    proxyReturned(pattern==2 ? occluded : -1);
                    assert(state.submittedBatch22==last);
                }
            } else {
                int m=3+t%4;
                enqueue(m,t%6);
                proxyReturned(S_OK);
                assert(state.submittedBatch22==m && state.presentQueueFifo.size()==2);
                auto gen=pop(), real=pop();
                assert(gen.isGenerated && gen.ringSlot==t%6 && gen.mult==m && gen.extraCnt==m-2);
                assert(!real.isGenerated && real.mult==m);
            }
            assert(state.presentQueueFifo.empty());
        }
    }
    // A pending older real can drain inside a new proxy without consuming its marker.
    proxyReturned(S_OK);
    proxyReturned(S_OK,true);
    assert(state.presentQueueFifo.size()==1 && pop().mult==1);
    for(int mode:{0,1}) {
        enqueue(6,2);
        assert(resize(mode)==S_OK && state.presentQueueFifo.empty());
        proxyReturned(S_OK,true);
        assert(state.presentQueueFifo.empty() && state.submittedBatch22==1);
        onSlowPathFgDispatched();
        proxyReturned(S_OK);
        assert(state.submittedBatch22==2 && state.presentQueueFifo.size()==2);
        assert(pop().isGenerated && !pop().isGenerated && state.presentQueueFifo.empty());
    }
    std::puts("AMD MFG: 400k proxy phase steps, queued and synchronous reals, occlusion, failure and resize passed.");
    assert(!resize(0) && !live && !used);
    checkDestroy(&device,&ref);
    std::puts("AMD MFG: 1M FIFO steps, 2k resizes, 42 allocation failures, both resize guard paths passed.");
}
