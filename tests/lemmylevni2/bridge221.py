"""Bounded bridge waits, poll-only retirement and release plumbing. No Windows SDK required."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "OptiScaler"
up = root / "upscalers"
dx = (up / "IFeature_Dx11wDx12.cpp").read_text()
vk = (up / "IFeature_VkwDx12.cpp").read_text()
for src in (dx, vk):
    assert "INFINITE" not in src, "unbounded bridge wait"
    assert "BridgeWait221::Wait" in src
    assert "if (bridgeFailed)" in src
assert vk.count("BridgeWait221::Wait") == 2
assert vk.index("BridgeWait221::Wait") < vk.index("Dx12CommandAllocator[frame]->Reset()")
assert 'BridgeFailed()' in (up / "FeatureProvider_Vk.cpp").read_text()
assert 'BridgeFailed()' in (root / "inputs/NVNGX_DLSS_Vk.cpp").read_text()
assert "RefreshDx11Context(dc)" in dx, "DX11 static copy context must follow the active feature"
assert "BridgeWait221::AbortSubmitted" in vk, "unconfirmed frame must preserve its D3D12 marker"
assert "deferred.running" in vk and "deferredSubmit[i].running" in vk
assert "deferredSubmit[frame].running" in vk[:vk.index("Dx12CommandAllocator[frame]->Reset()")]
assert "BridgeWait221::SubmitDeferred" in vk and "deferred.frameCount = UINT64(_frameCount) + 1;" in vk
assert vk.index("BridgeWait221::AbortSubmitted") < vk.rindex("lastCopyBack[frame] = copyBackValue")
def method(source, name):
    start = source.index(name)
    return source[start:source.index("\n}", start)+2]

provider = (up/"FeatureProvider_Vk.cpp").read_text()
nv = (root/"inputs/NVNGX_DLSS_Vk.cpp").read_text()
release = method(nv,"NVSDK_NGX_Result NVSDK_NGX_VULKAN_ReleaseFeature(")
evaluate = method(nv,"NVSDK_NGX_Result NVSDK_NGX_VULKAN_EvaluateFeature(")
createVk = method(nv,"NVSDK_NGX_Result NVSDK_NGX_VULKAN_CreateFeature1(")
assert "VkContexts[" not in release + evaluate, "missing Vulkan handle was inserting an empty context"
assert "if (!deviceContext)" in evaluate and evaluate.index("if (!deviceContext)")<evaluate.index("UpscalerInputsVk::UpscaleStart")
assert "if (!InParameters)" in evaluate
assert "if (!OutHandle" in createVk and createVk.index("*OutHandle = nullptr;") < createVk.index("IFeature::GetNextHandleId")
assert "ReleaseParameters(context)" in release
assert "Util::DelayedDestroy" not in provider, "a detached destructor can outlive the Vulkan device"
assert "!CanSwitch(*contextData, device)" in provider and "BlockBridge()" in release
assert "bridgeFailed && Dx12Fence" not in dx, "even an immediately released successful dispatch can still be in flight"
assert "ownerDevice" in dx and "BridgeWait221::Retry" in dx
assert "queueRepair" in vk and "BridgeWait221::Retry" in vk
copyback = method(vk, "bool IFeature_VkwDx12::CopyBackOutput(")
settled = method(vk, "void IFeature_VkwDx12::Settled(")
abort = method(vk, "void IFeature_VkwDx12::AbortPendingInterop(")
assert copyback.index("submission.settled = &Settled") < copyback.index("if (deferSubmit)"), "direct submission has no lifetime callback"
assert "if (!feature->deferSubmit)" in settled, "never replay a direct submission"
assert "CancelPendingSubmission" not in abort, "a failed registration cannot cancel the existing owner"
assert "RestoreVulkanParameters();" in vk[vk.index('if (!CopyBackOutput(InCmdBuffer))'):].split("return false;",1)[1].split("_frameCount++;",1)[0]
cpp = r"""
#include <atomic>
#include <memory>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <utility>
#include <vector>
#include <functional>
using UINT64=uint64_t; using DWORD=uint32_t; using HANDLE=void*; using HRESULT=int;
constexpr HRESULT S_OK=0, DXGI_ERROR_DEVICE_REMOVED=-2, DXGI_ERROR_WAS_STILL_DRAWING=-3;
constexpr DWORD WAIT_OBJECT_0=0, WAIT_TIMEOUT=258, WAIT_FAILED=0xffffffff;
#define FAILED(x) ((x)<0)
struct { UINT64 now=0,done=1; int arms=0, waits=0, stale=0; bool timeout=false, removed=false, reg=false, late=false; } s;
UINT64 GetTickCount64(){return s.now;}
DWORD WaitForSingleObject(HANDLE e,DWORD delay){
    assert(e && delay>0 && s.now+delay<=5000 && ++s.waits<5002);
    if(s.stale>0){--s.stale;++s.now;return WAIT_OBJECT_0;}
    if(s.timeout){s.now+=delay;if(s.late)s.done=2;return WAIT_TIMEOUT;}
    s.done=s.removed?UINT64_MAX:2;
    return WAIT_OBJECT_0;
}
HANDLE CreateEvent(void*,bool,bool,void*){return &s;}
void CloseHandle(HANDLE h){assert(h==&s);}
struct Fence{
    UINT64 GetCompletedValue(){return s.done;}
    HRESULT Signal(UINT64 n){assert(n==3 && s.done>=2);s.done=n;return 0;}
    HRESULT SetEventOnCompletion(UINT64 n,HANDLE e){
        assert(n==2 && e && ++s.arms==1);
        return s.reg?-1:0;
    }
};
namespace DeferredRelease {
    std::vector<std::function<void()>> work;
    void Enqueue(std::function<void()> f){work.emplace_back(std::move(f));}
    void tick(){auto jobs=std::move(work);work.clear();for(auto& f:jobs) f();}
}
int freed=0;
struct Pending{
    bool Finished() const{return s.done>=2;}
    ~Pending(){++freed;}
};
#include "upscalers/BridgeWait221.h"
// Exercise the real DX11 rebinding branch with a fake context, queue and cache.
struct ID3D11Device {void Release(){}};
struct ID3D11DeviceContext4 {
    ID3D11Device* owner;
    void GetDevice(ID3D11Device** out){*out=owner;}
};
struct WithDx12 {
    inline static int* q=nullptr;
    inline static int* d=nullptr;
    static int* GetD3D12CommandQueue(){return q;}
    static int* GetD3D12Device(){return d;}
};
struct Dx11WithDx12 {
    inline static ID3D11DeviceContext4* dc=nullptr;
    inline static ID3D11Device* device=nullptr;
    inline static int* q=nullptr;
    inline static int* d=nullptr;
    inline static unsigned CacheGeneration=1,binds=0;
    inline static bool fail=false;
    static ID3D11DeviceContext4* GetD3D11DeviceContext(){return dc;}
    static ID3D11Device* GetD3D11Device(){return device;}
    static int* GetD3D12CommandQueue(){return q;}
    static int* GetD3D12Device(){return d;}
    static void Init(ID3D11Device* dev,ID3D11DeviceContext4* ctx,int* gpu,int* queue){
        ++binds;
        if(!fail){dc=ctx;device=dev;d=gpu;q=queue;++CacheGeneration;}
    }
};
struct IFeature_Dx11wDx12 {
    ID3D11Device* Dx11Device;
    ID3D11DeviceContext4* Dx11DeviceContext;
    int* Dx12CommandQueue;
    Fence* Dx12Fence;
    UINT64 Dx12FenceValue=2;
    struct Cache{unsigned Generation=0;} ResourceCache{};
    bool RefreshDx11Context(ID3D11DeviceContext4*);
};
@REFRESH@
struct Queue {
    unsigned signals=0;
    bool refuses=false;
    UINT64 target=0;
    HRESULT Signal(Fence*,UINT64 value){++signals;target=value;return refuses?-1:S_OK;}
};
struct Shared {
    UINT64 done=0;
    unsigned signals=0;
    UINT64 GetCompletedValue(){return done;}
    HRESULT Signal(UINT64 value){++signals;done=value;return S_OK;}
};
struct DeferredQueue{
    Fence *priv;
    unsigned badWait=0, badShared=0, badPrivate=0;
    int waitCalls=0, sharedCalls=0, privateCalls=0;
    HRESULT Wait(Fence*,UINT64){return ++waitCalls<=int(badWait)?-1:S_OK;}
    HRESULT Signal(Fence* f,UINT64){
        if(f==priv)return ++privateCalls<=int(badPrivate)?-1:S_OK;
        return ++sharedCalls<=int(badShared)?-1:S_OK;
    }
};
using VkDevice=int;
constexpr int VK_SUCCESS=0, VKDX12_BUFFER_COUNT=2;
using PFN_vkGetSemaphoreCounterValue=int (*)(VkDevice,int,uint64_t*);
bool found=true;
uint64_t counters[2]={};
int counter(int,int index,uint64_t* value){*value=counters[index];return 0;}
auto vkGetDeviceProcAddr(int,const char*){return found?counter:nullptr;}
struct IFeature_VkwDx12{
    struct Deferred{std::atomic<bool> queued{false},running{false},aborted{false};} deferredSubmit[2];
    Fence *initFence=nullptr,*Dx12Fence=nullptr;
    unsigned _frameCount=0;UINT64 cancelledTarget=0;
    int VulkanDevice=1, vkSemaphoreCopyBack[2]={0,1};
    UINT64 lastCopyBack[2]={4,7};
    int GetDevice(){return VulkanDevice;}
    bool BridgeRetired()const;
};
using IFeature_Vk=IFeature_VkwDx12;
int idleCalls=0, idleStatus=0, destroyed=0;
int vkDeviceWaitIdle(VkDevice device){assert(device==1);++idleCalls;return idleStatus;}
struct NVNGXProxy{static int VULKAN_DestroyParameters(){return 1;}};
void TryDestroyNGXParameters(int* v,int which){assert(*v==42 && which==1);++destroyed;}
template<class T> struct ContextData{
    std::vector<std::unique_ptr<T>> pendingBridges;
    int* createParams=nullptr;bool createParamsOwned=false;
};
struct FeatureProvider_Vk{
    static bool CanDrain(ContextData<IFeature_Vk>&, VkDevice);
    static bool CanSwitch(ContextData<IFeature_Vk>&, VkDevice);
    static void ReleaseParameters(ContextData<IFeature_Vk>&);
};
@RETIRED@
@DRAIN@
int main(){
    Fence f;
    auto wait=[&](){return BridgeWait221::Wait(&f,&f,2);};
    s.done=2; assert(wait()==WAIT_OBJECT_0 && !s.arms && !s.waits);
    s.done=UINT64_MAX; assert(wait()==WAIT_FAILED && !s.arms && !s.waits);
    s={};s.reg=true;assert(wait()==WAIT_FAILED && !s.waits);
    s={};s.removed=true;assert(wait()==WAIT_FAILED);
    s={};s.timeout=true;s.late=true;assert(wait()==WAIT_OBJECT_0 && s.now==5000);
    for(int stale=0;stale<=5001;++stale){
        s={};s.stale=stale;s.timeout=true;assert(wait()==WAIT_TIMEOUT && s.now==5000);
        s={};s.stale=stale;
        assert(wait()==(stale<5000?WAIT_OBJECT_0:WAIT_TIMEOUT));
    }
    s={};
    BridgeWait221::Poll(new Pending);
    for(int i=0;i<1000;++i){
        DeferredRelease::tick();
        assert(freed==0 && DeferredRelease::work.size()==1 && !s.waits);
    }
    s.done=2;
    DeferredRelease::tick();
    assert(freed==1 && DeferredRelease::work.empty() && !s.waits);
    ID3D11Device d11,other;
    ID3D11DeviceContext4 a{&d11},b{&d11},bad{&other};
    int q,d,q2;
    WithDx12::q=&q;WithDx12::d=&d;
    IFeature_Dx11wDx12 feature{&d11,&a,&q,&f};
    assert(feature.RefreshDx11Context(&a) && Dx11WithDx12::dc==&a);
    feature.ResourceCache.Generation=Dx11WithDx12::CacheGeneration;
    s.done=1;
    assert(feature.RefreshDx11Context(&a) && Dx11WithDx12::binds==1);
    assert(!feature.RefreshDx11Context(&b) && Dx11WithDx12::dc==&a);
    s.done=UINT64_MAX; assert(!feature.RefreshDx11Context(&b));
    s.done=2;
    assert(!feature.RefreshDx11Context(&bad));
    Dx11WithDx12::fail=true;assert(!feature.RefreshDx11Context(&b));
    Dx11WithDx12::fail=false;
    assert(feature.RefreshDx11Context(&b) && Dx11WithDx12::dc==&b);
    assert(feature.Dx11DeviceContext==&b);
    Dx11WithDx12::dc=&a;assert(feature.RefreshDx11Context(&b) && Dx11WithDx12::dc==&b);
    s.done=1;assert(!feature.RefreshDx11Context(&b)); // stale generation
    WithDx12::q=&q2;s.done=2;assert(!feature.RefreshDx11Context(&a));
    assert(!s.waits);
    puts("PASS DX11 static/feature contexts, queue changes, stale generations, no new waits");
    Fence sharedFence;
    for(unsigned a=0;a<3;++a)for(unsigned b=0;b<3;++b)for(unsigned c=0;c<3;++c){
        s={};DeferredQueue q{&f,a,b,c};
        int executed=0;
        auto execute=[&](){++executed;};
        const bool ok=BridgeWait221::SubmitDeferred(&q,&f,&sharedFence,2,3,2,false,execute);
        assert(executed==(a<2?1:0));
        assert(ok==(a<2 && b<2 && c<2));
        if(a<2 && b<2)assert(s.waits==0);
        if(b==2 && c<2)assert(s.done==3);
    }
    s={};s.timeout=true;DeferredQueue blocked{&f,0,2,0};
    assert(!BridgeWait221::SubmitDeferred(&blocked,&f,&sharedFence,2,3,2,false,[]{}));
    assert(s.done==1 && s.waits==1);
    s={};DeferredQueue aborted{&f};
    assert(BridgeWait221::SubmitDeferred(&aborted,&f,&sharedFence,2,3,2,true,[]{assert(false);}));
    assert(aborted.privateCalls==1 && !aborted.sharedCalls && !aborted.waitCalls && !s.waits);
    puts("PASS deferred queue: 27 refusal combinations, timeout and aborted submit");
    // Exhaust both attempts on both fences. Retry only the signals, exactly once.
    BridgeWait221::QueueRepair repair;
    s={}; DeferredQueue refused{&f,0,2,2};
    int dispatches=0;
    assert(!BridgeWait221::SubmitDeferred(&refused,&f,&sharedFence,2,3,2,false,[&]{++dispatches;},&repair));
    assert(!s.waits && !repair.handed && !repair.tracked);
    assert(BridgeWait221::Retry(&refused,&f,&sharedFence,repair));
    assert(BridgeWait221::Retry(&refused,&f,&sharedFence,repair));
    assert(refused.privateCalls==3 && refused.sharedCalls==3 && dispatches==1);
    // A denied input dependency must never be repaired before Vulkan publishes input.
    s={};s.timeout=true;DeferredQueue late{&f,2,0,0};
    assert(!BridgeWait221::SubmitDeferred(&late,&f,&sharedFence,2,3,2,false,[]{assert(false);},&repair));
    for(unsigned n=0;n<1000;++n)assert(!BridgeWait221::Retry(&late,&f,&sharedFence,repair));
    assert(!late.sharedCalls && s.done==1);
    s.done=2;assert(BridgeWait221::Retry(&late,&f,&sharedFence,repair) && s.done==3);
    s.done=9;assert(BridgeWait221::Retry(&late,&f,&sharedFence,repair) && s.done==9);
    s={}; DeferredQueue cancelled{&f,0,0,2};
    assert(!BridgeWait221::SubmitDeferred(&cancelled,&f,&sharedFence,2,3,2,true,[]{assert(false);},&repair));
    assert(BridgeWait221::Retry(&cancelled,&f,&sharedFence,repair));
    assert(cancelled.privateCalls==3 && !cancelled.sharedCalls && !cancelled.waitCalls);
    // A later marker arrived while this repair waited. Never signal an older value.
    s.done=7; DeferredQueue later{&f};repair={2,3,2,true,true,false};
    assert(BridgeWait221::Retry(&later,&f,&sharedFence,repair));
    assert(!later.privateCalls && !later.sharedCalls);
    puts("PASS deferred queue recovery after two refusals and late Vulkan input, no replay");
    ContextData<IFeature_Vk> ctx;
    int owned=42,borrowed=17;
    ctx.createParams=&borrowed;
    FeatureProvider_Vk::ReleaseParameters(ctx);assert(!destroyed && !ctx.createParams);
    ctx.createParams=&owned;ctx.createParamsOwned=true;
    FeatureProvider_Vk::ReleaseParameters(ctx);FeatureProvider_Vk::ReleaseParameters(ctx);
    assert(destroyed==1 && !ctx.createParams && !ctx.createParamsOwned);
    auto ready=[&]{return FeatureProvider_Vk::CanDrain(ctx,1);};
    assert(ready());
    auto& bridge=*ctx.pendingBridges.emplace_back(std::make_unique<IFeature_Vk>());
    assert(!FeatureProvider_Vk::CanDrain(ctx,2));
    bridge.initFence=&f;
    s.done=0;assert(!ready());
    s.done=UINT64_MAX;assert(!ready());
    s.done=1;assert(ready());
    bridge.initFence=nullptr;bridge.Dx12Fence=&f;
    bridge.deferredSubmit[0].queued=true;assert(!ready());
    bridge.deferredSubmit[0].queued=false;bridge.deferredSubmit[0].running=true;assert(!ready());
    bridge.deferredSubmit[0].running=false;
    assert(!ready() && "frame zero cannot retire while its copy-back is outstanding");
    bridge._frameCount=3;
    assert(!ready());
    s.done=2;assert(!ready());
    counters[0]=4;assert(!ready());
    counters[1]=7;assert(!ready()); // one-based private fence
    s.done=3;assert(ready());
    for(unsigned i:{0u,1u}){
        --counters[i];assert(!ready());
        bridge.deferredSubmit[i].aborted=true;assert(ready());
        bridge.deferredSubmit[i].aborted=false;++counters[i];assert(ready());
    }
    bridge.deferredSubmit[1].queued=true;assert(!ready());
    bridge.deferredSubmit[1].queued=false;found=false;assert(!ready());
    found=true;assert(ready() && !s.waits);
    bridge.deferredSubmit[0].running=true;assert(!ready());bridge.deferredSubmit[0].running=false;
    s.done=UINT64_MAX;assert(!ready());
    for(unsigned frame:{0u,1u,2u,100u}){
        bridge._frameCount=frame;
        for(bool refuses:{true,false}){
            Queue q; q.refuses=refuses;
            for(UINT64 done:{0u,4u,6u}){
                Shared shared{done};
                s.done=frame;
                bridge.cancelledTarget=BridgeWait221::AbortSubmitted(&q,&f,&shared,4,frame);
                assert(shared.signals==(done<4?1u:0u) && q.target==frame+1);
                assert(!ready());
                s.done=UINT64_MAX;assert(!ready());
                if(!refuses){s.done=frame+1;assert(ready());}
            }
        }
    }
    s.done=0;
    for(unsigned n=0;n<10000;++n)assert(!FeatureProvider_Vk::CanSwitch(ctx,1));
    assert(!idleCalls && ctx.pendingBridges.size()==1);
    s.done=101;idleStatus=-1;assert(!FeatureProvider_Vk::CanSwitch(ctx,1));
    assert(idleCalls==1 && ctx.pendingBridges.size()==1);
    idleStatus=0;assert(FeatureProvider_Vk::CanSwitch(ctx,1));
    assert(idleCalls==2 && ctx.pendingBridges.empty());
    assert(FeatureProvider_Vk::CanSwitch(ctx,1) && idleCalls==2);
    puts("PASS 10000 blocked Vulkan switches, single quarantine, owned and borrowed parameters");
    puts("PASS Vulkan cancelled submissions, first frame, refused signal, shared fence monotonicity");
    puts("PASS Vulkan owner, init, queue, both copies, pending callback, missing timeline and device loss");
    puts("PASS poll-only suspension until completion, 1000 late polls, one release");
    puts("PASS bridge 10009 bounded wait cases, stale signals, failure, late completion and device removal");
}
"""
cpp = cpp.replace("@REFRESH@",method(dx, "bool IFeature_Dx11wDx12::RefreshDx11Context("))
cpp = cpp.replace("@RETIRED@",method(vk, "bool IFeature_VkwDx12::BridgeRetired("))
cpp = cpp.replace("@DRAIN@", "\n".join(method(provider, sig) for sig in (
    "bool FeatureProvider_Vk::CanDrain(", "bool FeatureProvider_Vk::CanSwitch(",
    "void FeatureProvider_Vk::ReleaseParameters(")))
with tempfile.TemporaryDirectory() as td:
    exe = Path(td)/"bridge221"
    sanitize = ["-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie"] if os.environ.get("SANITIZE") else []
    subprocess.run(["g++","-std=c++20","-O1","-Wall","-Wextra","-Werror", *sanitize,
                    "-I",str(root),"-x","c++","-","-o",str(exe)],input=cpp,text=True,check=True)
    subprocess.run([exe],check=True)
