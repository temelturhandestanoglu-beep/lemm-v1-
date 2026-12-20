"""Native x64 DX9: execute the present/resize/release and provider selection against deterministic doubles."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from run import CXX, cut

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
op = root / 'OptiScaler'
dx = (op / 'with_dx12/dx9_with_dx12.cpp').read_text(encoding='utf-8-sig')
common = (op / 'dlssnr/AmdFinalGuides221.h').read_text(encoding='utf-8-sig')
selector = (op / 'dlssnr/backend/Selector.cpp').read_text(encoding='utf-8-sig')
assert 'params.Windowed && params.SwapEffect != D3DSWAPEFFECT_FLIPEX' in dx
assert 'state.activeFgOutput == FGOutput::FSRFG' in dx
assert 'SpaceFrameGeneration(' not in dx
assert dx.index('heldGuides = AmdPresentExperimental::LastGuides()') < dx.index('AmdPresentExperimental::BeforeResize()')
assert 'state.activeFgOutput == FGOutput::XeFG' in dx
# Reuse the production feed and pass the same storage as DX9. RenderFinal is only for DX11/native DX12.
cpp = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <dlssnr/backend/Kind.h>
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
using UINT=unsigned;using UINT64=uint64_t;using HRESULT=int;using DXGI_FORMAT=int;
constexpr int E_FAIL=-1,DXGI_ERROR_DEVICE_REMOVED=-2,DXGI_ERROR_WAS_STILL_DRAWING=-3;
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=1,DXGI_FORMAT_R16G16_FLOAT=2,DXGI_FORMAT_R32_FLOAT=3;
constexpr UINT D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8,D3D12_RESOURCE_STATE_COMMON=0;
constexpr int DXGI_FORMAT_UNKNOWN=0,D3DPRESENT_INTERVAL_IMMEDIATE=1,DXGI_PRESENT_ALLOW_TEARING=2;
constexpr int DXGI_MWA_NO_WINDOW_CHANGES=1,DXGI_MWA_NO_ALT_ENTER=2;
struct DXGI_SWAP_CHAIN_DESC1{UINT Flags=22;};
struct IDirect3DSurface9{};
struct ID3D12Device{};
struct ID3D12Resource {
    explicit ID3D12Resource(int f):Format(f){}
    DXGI_FORMAT Format; UINT Width=1920,Height=1080;
    int Dimension=1;struct{UINT Count=1;} SampleDesc;
    UINT DepthOrArraySize=1,MipLevels=1,Flags=0;
    auto GetDesc()const{return *this;}
};
template<class T>struct Ref{
    T* p{};
    T* Get()const{return p;}
    T* operator->(){return p;}
    explicit operator bool()const{return p;}
    bool operator==(std::nullptr_t)const{return p==nullptr;}
    void Reset(){p=nullptr;}
    int As(Ref* dest){dest->p=p;return 0;}
};
enum class FGOutput{NoFG,XeFG,FSRFG};
enum class FGInput{NoFG,Upscaler};
enum class SwapchainInteropApi{None,Dx9wDx12};
enum class FG_ResourceType{Velocity,Depth};
enum class FG_ResourceValidity{UntilPresent};
enum FG_Flags{DisplayResolutionMVs=1};
struct FG_Constants{int flags=0;UINT displayWidth=0,displayHeight=0;};
struct Dx12Resource {
    UINT width,height,state;FG_ResourceType type;FG_ResourceValidity validity;ID3D12Resource* resource;
};
struct IFGFeature_Dx12 {
    bool active=false,reject=false,reset=false,paused=false,retire=true;
    unsigned starts=0,disables=0,tags=0,release=0;double ms{};
    struct { int getOwner(){return 0;} } Mutex;
    void* FrameGenerationContext(){return this;}void* SwapchainContext(){return this;}
    bool IsActive(){return active;}bool IsPaused(){return paused;}
    void Deactivate(){active=false;}
    void Disable(){++disables;active=false;}
    void StartNewFrame(){++starts;}
    void GetInterpolationRect(UINT64& w,UINT& h){w=1920;h=1080;}
    void SetFrameTimeDelta(double t){ms=t;}
    void EvaluateState(ID3D12Device*,FG_Constants c){assert(c.flags==1);active=true;}
    void SetCameraValues(float,float,float,float,float=0){}
    void SetMVScale(float x,float y){assert(x==1&&y==1);}
    void SetJitter(float x,float y){assert(x==0&&y==0);}
    void SetReset(bool r){reset=r;}
    void SetInterpolationRect(UINT,UINT){}
    void SetInterpolationPos(UINT x,UINT y){assert(x==0&&y==0);}
    bool SetResource(Dx12Resource* r){
        assert(r->resource&&r->validity==FG_ResourceValidity::UntilPresent&&r->state==0);
        ++tags;
        return !(reject&&r->type==FG_ResourceType::Depth);
    }
    bool ReleaseSwapchain(int){++release;return retire;}
};
struct IDXGISwapChain {
    int presents=0,resizes=0,resize=0,describe=0;
    int GetDesc1(DXGI_SWAP_CHAIN_DESC1*){return describe;}
    int ResizeBuffers(UINT,UINT,UINT,int,UINT flags){++resizes;assert(flags==22);return resize;}
    int Present(UINT interval,UINT flags){++presents;assert(!interval&&flags==2);return 0;}
};
struct Factory{
    IDXGISwapChain* out{};
    int CreateSwapChainForHwnd(int,int,DXGI_SWAP_CHAIN_DESC1*,void*,void*,Ref<IDXGISwapChain>* p){p->p=out;return 0;}
    void MakeWindowAssociation(int,int){}
};
struct State{
    bool amdFinal221=true,openFgActive=false,currentFeature=false;
    std::atomic<bool> amdGuides221{false},amdFallback221{false},amdMfgBound22{true};
    bool fgChanged=false,scChanged=false,fgResetCapturedResources=false,fgOnlyUseCapturedResources=false;
    FGOutput activeFgOutput=FGOutput::FSRFG;
    FGInput activeFgInput=FGInput::Upscaler;
    IFGFeature_Dx12* currentFG{};
    IDXGISwapChain *currentFGSwapchain{},*currentSwapchain{};
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    static State& Instance(){static State s;return s;}
};
struct Config {
    struct Opt{bool active=true;bool value_or_default()const{return active;}} FGEnabled,DlssNrEnabled{false};
    static Config* Instance(){static Config c;return &c;}
};
static bool& neural=Config::Instance()->DlssNrEnabled.active;
static bool iconic=false,good=true,copy=true,lastNeural=false;
static int renders=0;
static double clockMs=100;
bool IsIconic(int){return iconic;}
int NrSettings(){return 0;}
namespace DlssNr::Backend{
    const char* selected="mochizuki";
    Kind ActiveKindFromConfig(){return ParseKind(selected);}
@RUNTIME_GATE@
}
namespace MenuOverlayDx{void CleanupRenderTarget(bool,int){}}
namespace FgQueues22{
    struct Scope{};int hr=0,waits=0,forgets=0;
    int Wait(IDXGISwapChain*,Scope&){++waits;return hr;}
    void Forget(IDXGISwapChain*){++forgets;}
}
namespace Util{std::filesystem::path DllPath(){return {};}double MillisecondsNow(){return clockMs;}}
namespace AmdPresentExperimental{
    struct Guides{Ref<ID3D12Resource> motion,depth;UINT width=0,height=0;bool reset=false;};
    ID3D12Resource flow{2},z{3};bool target=true;
    bool IsTarget(){return target;}
    Guides LastGuides(){return {{&flow},{&z},flow.Width,flow.Height};}
    bool Render(IDXGISwapChain*,int,std::filesystem::path,int,Guides* out,bool n,bool pipe,bool){
        assert(n==(neural&&DlssNr::Backend::PresentRuntimeSupported())&&!pipe);
        lastNeural=n;++renders;*out=LastGuides();return good;
    }
}
namespace LemmyAmd221 {
@COMMON@
}
@WANTED@
@FEED@
using xefg_swapchain_handle_t=void*;
struct xefg_swapchain_present_status_t{unsigned framesPresented;};
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
namespace XeFGProxy {
    unsigned queries=0;
    int query(void*,xefg_swapchain_present_status_t*){++queries;return 0;}
    auto GetLastPresentStatus(){return &query;}
}
struct Bridge {
    ID3D12Device dev; ID3D12Device* device12=&dev;
    UINT width=1920,height=1080,swapWidth=0,swapHeight=0;
    int window=2,flipWindow=0,queue12=1;
    Ref<IDXGISwapChain> swap;
    bool amdPresenter=false,plainSwap=false,presenterFailed=false,skipping=false,tearing=true;
    double presentReturned=0,spentCapture=0,spentNeural=0,spentPresent=0;
    AmdPresentExperimental::Guides heldGuides;
    bool Wait(){return true;}
    bool Capture(IDirect3DSurface9*){return copy;}
    bool CopyToSwap(){return true;}
    bool CreatePresenter(Factory* factory){
        DXGI_SWAP_CHAIN_DESC1 desc{};
@CREATE@
@RELEASE@
@INVALIDATE@
@SKIP@
@PRESENT@
    bool Query(){
        auto* fg=State::Instance().currentFG;
@QUERY@
        return queried;
    }
};
int main(){
    auto& state=State::Instance();auto& enabled=Config::Instance()->FGEnabled.active;
    IFGFeature_Dx12 fg;state.currentFG=&fg;
    IDXGISwapChain sc;Factory f{&sc};Bridge b;
    assert(PresenterWanted());state.openFgActive=true;assert(!PresenterWanted());state.openFgActive=false;
    state.currentFeature=true;assert(!PresenterWanted());state.currentFeature=false;
    state.amdFinal221=false;assert(!PresenterWanted());state.amdFinal221=true;
    Bridge missing;assert(!missing.CreatePresenter(&f)&&missing.presenterFailed&&!missing.swap);
    state.currentFGSwapchain=&sc;state.currentSwapchain=&sc;
    state.amdMfgBound22=false;Bridge stock;assert(!stock.CreatePresenter(&f));
    state.amdMfgBound22=true;assert(b.CreatePresenter(&f)&&b.amdPresenter&&!b.Query()&&!XeFGProxy::queries);
    assert(state.swapchainInteropApi==SwapchainInteropApi::Dx9wDx12);
    auto step=[&](){clockMs+=20;b.PresentThroughSwap(nullptr,1);};
    step();assert(fg.starts==1&&fg.tags==2&&fg.reset&&state.amdGuides221);
    for(int i=0;i<4096;++i)step();
    assert(!fg.reset&&fg.starts==4097&&fg.tags==8194&&sc.presents==4097&&fg.ms==20&&!FgQueues22::waits);
    clockMs+=450;step();assert(fg.reset&&fg.ms==100);
    copy=false;const int shown=sc.presents;step();assert(sc.presents==shown&&!state.amdGuides221&&!fg.active);
    copy=true;step();assert(fg.reset&&state.amdGuides221);
    good=false;step();assert(!state.amdGuides221&&!fg.active);good=true;
    fg.reject=true;step();assert(!state.amdGuides221&&!fg.active);fg.reject=false;
    neural=true;step();assert(fg.active&&state.amdGuides221);iconic=true;step();assert(!state.amdGuides221);
    iconic=false;neural=false;enabled=false;int before=renders;step();assert(renders==before&&!fg.active);
    for(const char* optout:{"off","NONE"}){
        DlssNr::Backend::selected=optout;
        for(bool nr:{false,true}){
            neural=nr;enabled=false;before=renders;step();
            assert(renders==before&&!fg.active&&!state.amdGuides221);
            enabled=true;step();assert(renders==before+1&&fg.active&&state.amdGuides221&&fg.reset&&!lastNeural);
            step();assert(!fg.reset&&state.amdGuides221);
            good=false;step();assert(!state.amdGuides221&&!fg.active);
            good=true;step();assert(fg.reset&&state.amdGuides221&&!lastNeural&&renders==before+4);
        }
    }
    DlssNr::Backend::selected="mochizuki";step();assert(lastNeural);neural=false;
    enabled=true;b.width=1280;b.heldGuides=AmdPresentExperimental::LastGuides();
    sc.resize=-1;step();assert(!state.amdGuides221&&b.heldGuides.motion&&b.swapWidth==1920);
    sc.resize=0;step();assert(!b.heldGuides.motion&&b.swapWidth==1280&&!state.amdGuides221);
    AmdPresentExperimental::flow.Width=AmdPresentExperimental::z.Width=1280;step();assert(state.amdGuides221&&fg.reset);
    FgQueues22::hr=-3;assert(!b.ReleasePresenter(true)&&b.swap&&!state.amdGuides221&&!fg.release&&!FgQueues22::forgets);
    FgQueues22::hr=0;assert(b.ReleasePresenter(true)&&!b.swap&&fg.release==1&&FgQueues22::forgets==1);
    assert(!state.currentFGSwapchain&&!state.currentSwapchain&&!b.heldGuides.motion);
    assert(b.CreatePresenter(&f)&&b.plainSwap&&!b.amdPresenter);
    int calls=renders;step();assert(renders==calls&&!b.Query());
    state.activeFgOutput=FGOutput::XeFG;state.amdFallback221=true;state.amdMfgBound22=false;state.currentFGSwapchain=&sc;
    Bridge xe;assert(xe.CreatePresenter(&f)&&!xe.amdPresenter&&xe.Query()&&XeFGProxy::queries==1);
    assert(NeedFlowOnly221(false,true));
    xe.PresentThroughSwap(nullptr,1);assert(renders==calls+1);
    DlssNr::Backend::selected="off";assert(!NeedFlowOnly221(false,true));
    xe.PresentThroughSwap(nullptr,1);assert(renders==calls+1);
    DlssNr::Backend::selected="mochizuki";
    state.amdFinal221=false;state.amdFallback221=false;
    assert(PresenterWanted()&&!NeedFlowOnly221(false,true));xe.PresentThroughSwap(nullptr,1);assert(renders==calls+1);
    puts("PASS DX9 x64: 4097 steady frames, NR-off flow, rejection, retry, reset, SDK separation, XeFG fallback");
}
"""
for name, body in {
    'COMMON':cut(common,'inline bool Bound()', 'inline void RenderFinal('),
    'WANTED':cut(dx,'bool NrWanted()', 'AmdPreSr::Settings NrSettings()'),
    'RUNTIME_GATE':cut(selector,'bool PresentRuntimeSupported()', 'MochizukiPlace MochizukiPlacementNow()'),
    'FEED':cut(dx,'bool NeedFlowOnly221(', 'struct Bridge'),
    'CREATE':cut(dx,'        ComPtr<IDXGISwapChain1> created;', '    // A frame that cannot reach'),
    'RELEASE':cut(dx,'    bool ReleasePresenter(', '    bool CreatePresenter()'),
    'INVALIDATE':cut(dx,'    void InvalidateAmd()', '    bool Size('),
    'SKIP':cut(dx,'    void Skip(', '    // The captured frame'),
    'PRESENT':cut(dx,'    void PresentThroughSwap(', '    bool Follow('),
    'QUERY':cut(dx,'        xefg_swapchain_present_status_t status', '        LOG_INFO("D3D9 bridge frame {}: {}, NR')
}.items():
    assert body, name
    cpp = cpp.replace('@' + name + '@',body.replace('ComPtr<IDXGISwapChain1>', 'Ref<IDXGISwapChain>'))
with TemporaryDirectory() as td:
    exe = Path(td)/'dx9'
    subprocess.run(CXX + ['-no-pie','-I',str(op),'-x','c++','-','-o',str(exe)],input=cpp,text=True,check=True)
    subprocess.run([exe],check=True)
