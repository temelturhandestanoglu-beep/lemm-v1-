"""Exercise the final-image AMD input and Present handoff with D3D12-shaped CPU doubles."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "OptiScaler"
dx11 = (root / "with_dx12/dx11_with_dx12_sc.cpp").read_text(encoding="utf-8-sig")
native = (root / "menu/menu_overlay_dx.cpp").read_text(encoding="utf-8-sig")
hooks = (root / "hooks/FG_Hooks.cpp").read_text(encoding="utf-8-sig")
ffx = (root / "framegen/ffx/FSRFG_Dx12.cpp").read_text(encoding="utf-8-sig")
assert "LemmyAmd221::RenderFinal(" in dx11, "The bridge never feeds final-image motion to AMD"
assert "LemmyAmd221::RenderFinal(" in native, "The native DX12 hook never feeds final-image motion to AMD"
assert hooks.index("MenuOverlayDx::FinalImageFrameGen(This)") < hooks.index("fg->Present();")
assert "const bool submitted = Dispatch();" in ffx and "Api22().Dispatch(&_fgContext, &dfgPrepare.header)" in ffx
assert "Api22().Dispatch(&_fgContext, &params->header)" in ffx
helper = (root / "dlssnr/AmdFinalGuides221.h").read_text(encoding="utf-8-sig")
feed = helper[helper.index("namespace LemmyAmd221"):]
assert all(x not in feed for x in ("SpaceFrameGeneration(", "FrameLimit::", "Sleep(", "->Present(", "->Dispatch("))
assert dx11.index("if (!_WaitForInteropCopyOnPresentQueue())") < dx11.index("LemmyAmd221::RenderFinal(") < dx11.index(
    "auto result = _fgSwapChain->Present(SyncInterval, Flags)")
assert "state.swapchainInteropApi == SwapchainInteropApi::None" in native[native.index(
    "void MenuOverlayDx::FinalImageFrameGen"):native.index("LemmyAmd221::RenderFinal(")]
assert "State::Instance().amdGuides221.store(false)" in native[native.index(
    "void MenuOverlayDx::CleanupRenderTarget("):native.index("void MenuOverlayDx::HoldForResize(")]
present = (root / "dlssnr/amd/PresentExperimental.h").read_text(encoding="utf-8-sig")
assert "guides && !context->stopped && context->lastFlowValid" in present
assert "guides->reset = context->lastReset" in present
assert "depth.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON" in present
assert "motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE," in present
backend_guard = present[present.index("if (neural && !mochizuki && !runtimeLoaded &&"):present.index(
    "// WaitForFrame has already covered both lists")]
assert "if (record && mochizuki)" in present
assert present.index("const bool record = neural && mochizuki;") < present.index(
    "RecordMotion(realDepth, flowValid, sceneCut, flowJustValid, usedF5);")
selector = (root / "dlssnr/backend/Selector.cpp").read_text(encoding="utf-8-sig")
runtime_gate = selector[selector.index("bool PresentRuntimeSupported()"):selector.index("MochizukiPlace MochizukiPlacementNow()")]

cpp = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <memory>
#include <dlssnr/backend/Kind.h>
using UINT = unsigned;
using UINT64 = uint64_t;
using DXGI_FORMAT = int;
enum { DXGI_FORMAT_R16G16_FLOAT=34, DXGI_FORMAT_R32_FLOAT=41, D3D12_RESOURCE_DIMENSION_TEXTURE2D=3,
       D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8, D3D12_RESOURCE_STATE_COMMON=0 };
enum class FGOutput { FSRFG, XeFG, NoFG, DLSSG };
enum class FGInput { Upscaler, Other };
enum FG_Flags { DisplayResolutionMVs=16 };
enum class FG_ResourceType { Velocity, Depth };
enum class FG_ResourceValidity { ValidNow, UntilPresent };
struct FG_Constants { UINT flags=0,displayWidth=0,displayHeight=0; };
struct ID3D12Device {};
struct Queue {
    ID3D12Device device;
    bool fail=false;
    int GetDevice(ID3D12Device** d) {*d=&device;return fail?-1:0;}
} queue;
template<class T> struct Ptr {T* raw=nullptr; T* Get()const{return raw;}};
namespace Microsoft::WRL {template<class T> using ComPtr=Ptr<T>;}
#define FAILED(x) ((x)<0)
#define IID_PPV_ARGS(x) (&(x)->raw)
struct Desc {
    DXGI_FORMAT Format;
    UINT Width=1920, Height=1080, Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D, DepthOrArraySize=1, MipLevels=1, Flags=0;
    struct {UINT Count=1;} SampleDesc;
};
struct ID3D12Resource {
    Desc d;
    explicit ID3D12Resource(int f):d{} {d.Format=f;}
    Desc GetDesc(){return d;}
} mv(DXGI_FORMAT_R16G16_FLOAT),depth(DXGI_FORMAT_R32_FLOAT);
struct Dx12Resource {
    UINT width=0, height=0;
    int state=-1;
    FG_ResourceValidity validity{};
    FG_ResourceType type{};
    ID3D12Resource* resource=nullptr;
};
struct DXGI_SWAP_CHAIN_DESC {
    struct {UINT Width=1920,Height=1080;} BufferDesc;
    int OutputWindow=1;
};
struct IDXGISwapChain {
    DXGI_SWAP_CHAIN_DESC desc{};
    bool fail=false;
    int GetDesc(DXGI_SWAP_CHAIN_DESC* d){*d=desc;return fail?-1:0;}
} chain;
static bool iconic=false;
static bool IsIconic(int){return iconic;}
template<class T> struct Option {T val;T value_or_default()const{return val;}};
struct Config {
    Option<bool> DlssNrEnabled{true}, FGEnabled{true};
    Option<float> AmdNrScale{1};
    bool IsFGEnabled()const{return FGEnabled.val;}
    static Config* Instance(){static Config c;return &c;}
};
struct IFGFeature_Dx12;
struct State {
    FGOutput activeFgOutput=FGOutput::FSRFG;
    bool amdFinal221=true;
    std::atomic<bool> amdMfgBound22{true},amdGuides221{false};
    FGInput activeFgInput=FGInput::Upscaler;
    bool fgChanged=false,scChanged=false,currentFeature=false;
    IFGFeature_Dx12* currentFG=nullptr;
    IDXGISwapChain* currentFGSwapchain=&chain;
    double lastFGFrameTime=12.5;
    static State& Instance(){static State s;return s;}
};
namespace Util {
double now=100;
double MillisecondsNow(){return now;}
struct Path {int parent_path(){return 0;}};
Path DllPath(){return {};}
}
namespace DlssNr::Backend {
const char* selected="mochizuki";
Kind ActiveKindFromConfig(){return ParseKind(selected);}
@RUNTIME_GATE@
struct MochizukiBackend {
    MochizukiBackend(ID3D12Device*,Queue*,int,bool){assert(PresentRuntimeSupported());}
};
}
namespace DlssNr::AmdBridge {
struct Settings {int spinDraw=9;};
Settings SettingsFromConfig(const Config&,float){return {};}
}
namespace AmdPresentExperimental {
struct Guides {Ptr<ID3D12Resource> motion,depth;UINT width=0,height=0;bool reset=false;};
bool target=true,valid=true,cut=false,lastBridge=false,lastNeural=false;
unsigned renders=0;
bool IsTarget(){return target;}
bool Render(IDXGISwapChain* sc,Queue* q,int,DlssNr::AmdBridge::Settings settings,Guides* out,bool neural,bool bridge,bool){
    assert(sc==&chain&&q==&queue&&!settings.spinDraw);
    assert(bool(out)==Config::Instance()->FGEnabled.val);
    assert(!neural || DlssNr::Backend::PresentRuntimeSupported());
    // Exercise the actual first-frame runtime creation and recording guard from Context::Frame.
    Ptr<ID3D12Device> device{&q->device};
    Ptr<Queue> queue{q};
    int directory=0;
    bool runtimeLoaded=false;
    std::unique_ptr<DlssNr::Backend::MochizukiBackend> mochizuki;
    @BACKEND_GUARD@
    assert(runtimeLoaded==neural&&record==neural);
    ++renders;lastBridge=bridge;lastNeural=neural;
    if(!valid||!out)return false;
    *out={{&mv},{&::depth},mv.d.Width,mv.d.Height,cut};
    return true;
}
}
struct IFGFeature_Dx12 {
    UINT width=0,height=0;
    bool active=false,paused=false,haveQueue=true,context=true,activation=true,badMV=false,badDepth=false,reset=false;
    unsigned starts=0,disables=0,calls=0,dispatches=0,evaluations=0,step=0;
    double delta=0;
    Queue* GetCommandQueue(){return haveQueue?&queue:nullptr;}
    bool IsActive(){return active;}
    bool IsPaused(){return paused;}
    bool FrameGenerationContext(){return context;}
    void Disable(){active=false;++disables;}
    void GetInterpolationRect(UINT64& w, UINT& h){w=width;h=height;}
    void StartNewFrame(){assert(!State::Instance().amdGuides221);++starts;step=1;calls=0;}
    void SetFrameTimeDelta(double d){assert(step==1&&std::isfinite(d)&&d>=1&&d<=100);delta=d;step=2;}
    void EvaluateState(ID3D12Device* d,FG_Constants c){
        ++evaluations;
        assert(d==&queue.device&&c.flags==DisplayResolutionMVs&&c.displayWidth&&c.displayHeight);
        if(Config::Instance()->FGEnabled.val){assert(step==2);step=3;active=activation&&context;}
        else active=false;
        State::Instance().fgChanged=State::Instance().scChanged=false;
    }
    void SetCameraValues(float n,float f,float v,float a,float meter){
        assert(step==3&&n==.1f&&f==1000.f&&v==1.5707963f&&meter==1.f&&a==float(mv.d.Width)/mv.d.Height);
        step=4;
    }
    void SetMVScale(float x,float y){assert(step==4&&x==1&&y==1);step=5;}
    void SetJitter(float x,float y){assert(step==5&&!x&&!y);step=6;}
    void SetReset(bool value){assert(step==6);step=7;reset=value;}
    void SetInterpolationPos(UINT x,UINT y){assert(step==7&&!x&&!y);step=8;}
    void SetInterpolationRect(UINT w,UINT h){
        assert(step==8&&w==mv.d.Width&&h==mv.d.Height);
        width=w;height=h;step=9;
    }
    bool SetResource(Dx12Resource* r){
        assert(step==9&&calls<2&&!State::Instance().amdGuides221);
        assert(r->state==D3D12_RESOURCE_STATE_COMMON&&r->validity==FG_ResourceValidity::UntilPresent);
        assert(r->width==width&&r->height==height&&active&&!paused);
        if(!calls++){
            assert(r->type==FG_ResourceType::Velocity&&r->resource==&mv);
            return !badMV;
        }
        assert(r->type==FG_ResourceType::Depth&&r->resource==&depth);
        return !badDepth;
    }
    void Present(){
        assert(active&&!paused&&State::Instance().amdGuides221&&calls==2);
        ++dispatches;
    }
} provider;
@FEED@
int main(){
    using namespace LemmyAmd221;
    using namespace AmdPresentExperimental;
    auto& s=State::Instance();
    auto& c=*Config::Instance();
    auto& f=provider;
    s.currentFG=&f;
    for(int mask=0;mask<16;++mask){
        s.activeFgOutput=(mask&1)?FGOutput::FSRFG:FGOutput::XeFG;
        s.activeFgInput=(mask&2)?FGInput::Upscaler:FGInput::Other;
        s.amdFinal221=(mask&4)!=0;
        s.amdMfgBound22=(mask&8)!=0;
        assert(Bound()==(mask==15));
        if(!Bound()) RenderFinal(&chain,false,0);
        assert(!renders);
    }
    IDXGISwapChain other;
    RenderFinal(&other,false,0);
    s.currentFeature=true;RenderFinal(&chain,false,0);s.currentFeature=false;
    assert(!renders&&!f.starts);
    auto draw=[&](bool bridge,bool accepted,bool expectReset){
        const auto before=f.dispatches;
        RenderFinal(&chain,bridge,93.25);
        assert(s.amdGuides221==accepted);
        if(!accepted)assert(!f.active);
        if(f.active&&!f.paused)f.Present();
        assert(f.dispatches==before+unsigned(accepted));
        if(accepted)assert(f.reset==expectReset);
    };
    for(bool bridge:{false,true}){
        Miss(&f);
        const auto first=f.starts;
        valid=false; draw(bridge,false,false);assert(f.starts==first);
        valid=true;draw(bridge,true,true);
        assert(lastBridge==bridge&&lastNeural&&f.delta==(bridge?6.75:12.5));
        draw(bridge,true,false);
        cut=true;draw(bridge,true,true);cut=false;draw(bridge,true,false);
        f.paused=true;draw(bridge,false,false);draw(bridge,false,false);
        f.paused=false;draw(bridge,true,true);draw(bridge,true,false);
        s.fgChanged=true;draw(bridge,true,true);draw(bridge,true,false);
        s.scChanged=true;draw(bridge,true,true);draw(bridge,true,false);
        c.DlssNrEnabled.val=false;draw(bridge,true,false);assert(!lastNeural);
        const auto frames=renders;
        c.FGEnabled.val=false;draw(bridge,false,false);assert(renders==frames);
        c.DlssNrEnabled.val=true;draw(bridge,false,false);assert(renders==frames+1);
        c.FGEnabled.val=true;draw(bridge,true,true);
        // An explicit backend opt-out survives an upgrade. AMD needs motion even when NR cannot run.
        for(const char* optout:{"off","NONE"}){
            DlssNr::Backend::selected=optout;
            for(bool nr:{false,true}){
                c.DlssNrEnabled.val=nr;
                Miss(&f);
                const auto before=renders;
                c.FGEnabled.val=false;draw(bridge,false,false);assert(renders==before);
                c.FGEnabled.val=true;draw(bridge,true,true);
                assert(renders==before+1&&!lastNeural&&lastBridge==bridge);
                draw(bridge,true,false);
                valid=false;draw(bridge,false,false);
                valid=true;draw(bridge,true,true);
                assert(!lastNeural&&renders==before+4);
            }
        }
        DlssNr::Backend::selected="mochizuki";draw(bridge,true,false);assert(lastNeural);
        for(int k=0;k<12;++k){
            iconic=k==0;queue.fail=k==1;chain.fail=k==2;f.haveQueue=k!=3;
            target=k!=4;valid=k!=6;f.activation=k!=7;
            if(k==5)chain.desc.BufferDesc.Height=0;
            f.badMV=k==8;f.badDepth=k==9;f.context=k!=10;
            if(k==11)chain.desc.BufferDesc.Width++;
            draw(bridge,false,false);
            if(k==8)assert(f.calls==1);
            if(k==9)assert(f.calls==2);
            if(k==11)chain.desc.BufferDesc.Width--;
            if(k==5)chain.desc.BufferDesc.Height=mv.d.Height;
            iconic=queue.fail=chain.fail=f.badMV=f.badDepth=false;
            f.haveQueue=target=valid=f.activation=f.context=true;
            draw(bridge,true,true);draw(bridge,true,false);
        }
        mv.d.Width=depth.d.Width=chain.desc.BufferDesc.Width=bridge?1920:2560;
        mv.d.Height=depth.d.Height=chain.desc.BufferDesc.Height=bridge?1080:1440;
        draw(bridge,true,true);draw(bridge,true,false);
    }
    mv.d.Width=depth.d.Width=chain.desc.BufferDesc.Width=2560;
    mv.d.Height=depth.d.Height=chain.desc.BufferDesc.Height=1440;
    for(int k=0;k<16;++k){
        Guides g{{&mv},{&depth},mv.d.Width,mv.d.Height,false};
        auto save=mv.d,oldDepth=depth.d;
        if(k==0)g.motion.raw=nullptr;
        if(k==1)g.depth.raw=nullptr;
        if(k==2)g.height--;
        if(k==3)g.width--;
        if(k==4)mv.d.Format=41;
        if(k==5)depth.d.Format=34;
        if(k==6)mv.d.SampleDesc.Count=2;
        if(k==7)depth.d.DepthOrArraySize=2;
        if(k==8)depth.d.MipLevels=2;
        if(k==9)mv.d.Dimension=2;
        if(k==10)depth.d.Height--;
        if(k==11)mv.d.Width++;
        if(k==12)mv.d.Flags=8;
        if(k==13)depth.d.Flags=8;
        const auto starts=f.starts;
        Feed(&f,k==14?nullptr:&queue.device,k==15?0:2560,1440,true,true,g,8.0);
        assert(!s.amdGuides221&&!f.active&&f.starts==starts);
        mv.d=save;depth.d=oldDepth;
        draw(false,true,true);
    }
    for(double t:{0.,-1.,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN(),.2,180.,250.,3000.}){
        s.lastFGFrameTime=t;
        draw(false,true,!std::isfinite(t)||t<=0||t>=250);
        assert(f.delta==((std::isfinite(t)&&t>0)?std::clamp(t,1.,100.):1000./60.));
    }
    s.lastFGFrameTime=15.;
    for(unsigned i=0;i<65536;++i){
        cut=(i%241)==7;
        valid=(i%997)!=17;
        bool expected=cut||!s.amdGuides221.load();
        draw(bool((i/32768)%2),valid,expected);
    }
    std::printf("PASS final guides: 16 routing masks, two presentation paths, invalid textures, timing, pause, "
                "resize, cut, %u frame starts, %u accepted pairs, %u disable calls\n",f.starts,f.dispatches,f.disables);
}
"""
with tempfile.TemporaryDirectory() as temp:
    binary = Path(temp) / "guides"
    subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1", "-no-pie", "-I", root,
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-xc++", "-", "-o", binary],
                   input=cpp.replace("@FEED@", feed).replace("@RUNTIME_GATE@", runtime_gate).replace(
                       "@BACKEND_GUARD@", backend_guard), text=True, check=True)
    subprocess.run([binary], check=True)
