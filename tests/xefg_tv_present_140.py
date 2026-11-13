from cadence_140_fixture import *

hook=(r/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
force=function('never') if False else ''
a=hook.index('    if (willPresent && !xefgPreparationRejected && config->ForceVsync.has_value())');b=hook.index('    // FSR-FG and XeFG with the Reflex output',a)
cadence=hook[a:b]
a=hook.index('    InputCommon::end_tv_cadence(cadenceTicket,result==S_OK);');b=hook.index('    // The present call and the FPS limiter',a)
cap=hook[a:b]
pre=pre.replace('static inline unsigned sleeps=0;static void sleepUntilQpc', 'static inline unsigned generic=0;static void sleep(bool){++generic;}static inline unsigned sleeps=0;static void sleepUntilQpc')
pre=pre.replace('static bool tv_cadence_profile();', 'static bool can_limit_fps(){return false;}static bool tv_cadence_profile();')
extra=r"""
#include <iostream>
#define LOG_DEBUG(...)
#define SUCCEEDED(x) ((x)>=0)
using UINT=unsigned;constexpr unsigned DXGI_PRESENT_ALLOW_TEARING=512;constexpr int S_OK=0;
template<class T>struct Option{T v{};bool has_value(){return true;}T value(){return v;}T value_or_default(){return v;}};
struct Config{Option<bool> ForceVsync{true},FGXeFGDynamicMFG{false},ForceXeLL{false};Option<unsigned> VsyncInterval{1};Option<double> FramerateLimit{60};};
enum class FGOutput{XeFG,NoFG};enum class SwapchainInteropApi{None,Other};
struct FG{virtual ~FG()=default;bool IsActive(){return true;}bool IsPaused(){return false;}};
struct XeFG_Dx12:FG{int RequestedInterpolationCount(){return 1;}int AcceptedInterpolationCount(){return 1;}};
struct State{FGOutput activeFgOutput=FGOutput::XeFG;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;void* currentD3D12Device=(void*)1;bool reflexLimitsFps=false,rtssReflexInjection=false,SCAllowTearing=true,realExclusiveFullscreen=false;};
namespace IdentifyGpu{struct Gpu{bool dxgiIsDxvk=false;};Gpu getPrimaryGpu(){return {};}}
bool RtssLoaded(){return false;}
struct DXGI_SWAP_CHAIN_DESC{struct{unsigned Width=3840,Height=2160;}BufferDesc;void* OutputWindow=(void*)1;};
struct IDXGISwapChain{int GetDesc(DXGI_SWAP_CHAIN_DESC* p){*p={};return 0;}};
namespace Util{struct DisplayCadence{struct{unsigned LowPart=1;int HighPart=0;}adapterLuid;unsigned targetId=2,numerator=60000,denominator=1001;};std::optional<DisplayCadence> GetActiveDisplayCadence(IDXGISwapChain*,void*){return DisplayCadence{};}}
unsigned forwardedSync=99,forwardedFlags=99;
void Present(bool rejected,uintptr_t source=11,int result=0){State state;Config cfg;auto* config=&cfg;XeFG_Dx12 object;FG* fg=&object;IDXGISwapChain sc;auto* This=&sc;
 struct{uintptr_t owner;uint64_t epoch;}xefgSource{source,7};
 bool willPresent=true,fgFeatureActive=true,xefgPreparationRejected=rejected;unsigned SyncInterval=0,Flags=DXGI_PRESENT_ALLOW_TEARING;
"""
test=r"""
 forwardedSync=SyncInterval;forwardedFlags=Flags;
"""+cap+r"""
}
int main(){auto x=std::make_shared<XeLL>();InputCommon::currently_active_tech=x;
 Present(false);assert(InputCommon::tv_cadence_profile());assert(FrameLimit::sleeps==0);assert(forwardedSync==1&&forwardedFlags==0);
 Present(true);assert(InputCommon::tv_cadence_profile());assert(FrameLimit::sleeps==1);assert(forwardedSync==0&&forwardedFlags==512);assert(tv.plan.realPeriod.numerator==2002&&tv.plan.realPeriod.denominator==60000);
 Present(true,22);assert(!InputCommon::tv_cadence_profile() && "a foreign source cannot inherit bypass-only admission from a previously valid output");assert(forwardedSync==0&&forwardedFlags==512);
 std::cout<<"PASS actual effective Present flags, nominal bypass interval and foreign-source admission boundary\n";
}
"""
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'x.cpp').write_text(pre+bodies+extra+cadence+test)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(r),str(p/'x.cpp'),'-o',str(p/'x')],check=True)
 subprocess.run([str(p/'x')],check=True,timeout=10)
