"""Native probes execute extracted production lifecycle code, never a model of it."""
from pathlib import Path
import subprocess, tempfile, sys
ROOT = Path(__file__).resolve().parents[1]

def function(path, signature):
    text = (ROOT / path).read_text()
    start = text.index(signature)
    begin = text.index('{', start)
    depth = 1; end = begin + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}'); end += 1
    return text[start:end]

def safe_release_macro():
    text = (ROOT/'OptiScaler/SysUtils.h').read_text()
    return text[text.index('#define SAFE_RELEASE('):text.index('#define SAFE_CLOSE_HANDLE(')]


def nr_retirement_stubs():
    """Only source metadata/NR boundary spies; the final Release body is production code."""
    return (f'#include "{ROOT / "OptiScaler/framegen/lifecycle/FrameBundle.h"}"\n'
            f'#include "{ROOT / "OptiScaler/dlssnr/backend/LegacyFrameHistory.h"}"\n')+r'''
#include <map>
#include <vector>
namespace DlssNr::LegacyFrame {
 inline std::map<void*,SourceStamp> sources;
 inline unsigned sourceReads=0;
 SourceStamp SwapchainSource(void* source){++sourceReads;return sources[source];}
}
namespace AmdPresentExperimental {
 inline std::vector<DlssNr::LegacyFrame::SourceStamp> retiredSources;
 void RetireSource(DlssNr::LegacyFrame::SourceStamp source){retiredSources.push_back(source);}
}
'''


def run(source, name, sanitize=False):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td); (p/'probe.cpp').write_text(source)
        flags = ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g'] if sanitize else []
        subprocess.run(['g++','-std=c++20','-pthread',*flags,'-include',str(ROOT/'OptiScaler/misc/StageTiming103.h'),str(p/'probe.cpp'),'-o',str(p/'probe')],check=True)
        result = subprocess.run([str(p/'probe')],capture_output=True,text=True)
        assert result.returncode == 0, name+'\n'+result.stderr
        print('PASS', name)

def release_probe():
    guard = (ROOT/'OptiScaler/OwnedMutex.h').read_text().replace('#include "SysUtils.h"','').replace('#pragma once','')
    body = function('OptiScaler/wrapped/wrapped_swapchain.cpp','ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::Release()')
    prelude = '''#include <cstdint>
#include <cassert>
#define LOG_WARN(...)
#define LOG_TRACE(...)
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define USE_LOCAL_MUTEX
#define STDMETHODCALLTYPE
using ULONG=unsigned long; using LONG=long;using HRESULT=int;constexpr int S_OK=0;
inline LONG InterlockedIncrement(LONG* v){return ++*v;}
inline LONG InterlockedDecrement(LONG* v){return --*v;}
'''
    stubs = r'''
#include <functional>
#include <memory>
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
using UINT=unsigned;
struct Flag { bool value=false; bool value_or_default(){return value;} };
struct Config { Flag FGPreserveSwapChain; static Config* Instance(){static Config c;return &c;} };
struct FG { bool live=false; int releases=0; OwnedMutex Mutex; int Hwnd(){return 0;} void* GetCommandQueue(){return nullptr;} void* SwapchainContext(){return live?this:nullptr;} void Deactivate(){} bool ReleaseSwapchain(int){++releases;return true;} };
struct State { void* currentSwapchain=nullptr; void* currentRealSwapchain=nullptr; void* currentWrappedSwapchain=nullptr; void* currentFGSwapchain=nullptr; FG* currentFG=nullptr; static State& Instance(){static State s;return s;} };
namespace MenuOverlayDx { struct RenderTargetGeneration {};inline int result=0;
 inline int captureResult=0;
 int CaptureRenderTargetGeneration(void*,std::shared_ptr<RenderTargetGeneration>& out){if(captureResult<0)return captureResult;out=std::make_shared<RenderTargetGeneration>();return 0;}
 int CleanupRenderTargetGeneration(const std::shared_ptr<RenderTargetGeneration>&){return result;}
}
namespace DeferredRelease { inline std::function<bool()> ready; inline std::function<void()> destroy; void EnqueueWhen(std::function<bool()> a,std::function<void()> b){ready=a;destroy=b;} void Collect(){if(ready&&ready()){auto f=destroy;ready={};destroy={};f();}} }
struct Real { int count=1; ULONG Release(){
 using namespace Lemmylevni::Diagnostics::Stage103;const auto timing=Read(Kind::SwapchainRelease);
 assert(timing.phase==Phase::Running && !timing.hasResult && timing.domain==Domain::ComRefcount && timing.owner==reinterpret_cast<std::uintptr_t>(this));
 return --count;} };
struct WrappedIDXGISwapChain4 { LONG _refcount=2; OwnedMutex _localMutex; int _handle=0; Real* _real; Real* _real1=nullptr,*_real2=nullptr,*_real3=nullptr,*_real4=nullptr; struct Idle{void Add(void*){}} _idleQueues; bool _isD3D11=false; bool _retired=false; void* _fgAtRetirement=nullptr; std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> _menuAtRetirement;bool _menuCaptured=false; DlssNr::LegacyFrame::SourceStamp _nrAtRetirement{};bool _nrCaptured=false; bool _lifecycleRegistration=false;std::uintptr_t _lifecycleNative=0; int idle=0; int WaitForGPUIdle(int=5000){return idle;} static inline int destroyed=0; WrappedIDXGISwapChain4(Real* r):_real(r){} ~WrappedIDXGISwapChain4(){++destroyed;} ULONG Release(); };
'''
    run(prelude+safe_release_macro()+guard+nr_retirement_stubs()+stubs+body+r'''
int main(){
 Real r;auto* w=new WrappedIDXGISwapChain4(&r);
 using namespace Lemmylevni::Diagnostics::Stage103;
 assert(w->Release()==1);assert(!WrappedIDXGISwapChain4::destroyed);
 assert(Read(Kind::SwapchainRelease).phase==Phase::Unseen);
 assert(w->Release()==0);assert(WrappedIDXGISwapChain4::destroyed==1);assert(r.count==0);
 const auto sample=Read(Kind::SwapchainRelease);
 assert(sample.phase==Phase::Returned && sample.hasResult && sample.success && sample.result==0);
 Real retained;w=new WrappedIDXGISwapChain4(&retained);w->_refcount=1;w->idle=-5;
 State::Instance().currentWrappedSwapchain=w;
 assert(w->Release()==0);assert(retained.count==1);assert(!State::Instance().currentWrappedSwapchain);
 DeferredRelease::Collect();assert(WrappedIDXGISwapChain4::destroyed==1);
 w->idle=0;MenuOverlayDx::result=-7;DeferredRelease::Collect();assert(retained.count==1);
 MenuOverlayDx::result=0;DeferredRelease::Collect();assert(retained.count==0);assert(WrappedIDXGISwapChain4::destroyed==2);
 FG fg;fg.live=true;State::Instance().currentFG=&fg;
 for(bool preserve : {true,false}){
   Config::Instance()->FGPreserveSwapChain.value=preserve;
   Real real;auto* owned=new WrappedIDXGISwapChain4(&real);owned->_refcount=1;
   State::Instance().currentWrappedSwapchain=owned;State::Instance().currentFGSwapchain=&fg;
   owned->Release();assert(real.count==0);assert(fg.releases==(preserve?0:1));
 }
 assert(!State::Instance().currentFGSwapchain);
 Real failedCapture;auto* missing=new WrappedIDXGISwapChain4(&failedCapture);missing->_refcount=1;
 MenuOverlayDx::captureResult=-31;assert(missing->Release()==0);assert(failedCapture.count==1);
 DeferredRelease::Collect();assert(failedCapture.count==1);
 MenuOverlayDx::captureResult=0;DeferredRelease::Collect();assert(failedCapture.count==0);
 // An old wrapper with the same window never tears down the replacement's FG context.
 Config::Instance()->FGPreserveSwapChain.value=false;Real old;auto* stale=new WrappedIDXGISwapChain4(&old);stale->_refcount=1;
 State::Instance().currentFGSwapchain=&fg;State::Instance().currentWrappedSwapchain=nullptr;
 stale->Release();assert(fg.releases==1);

}
''','last Release guard order and deferred cleanup',True)

def menu_generation_fixture():
    """Actual wrapper/global-menu/scoped-menu code; only native resource/FG operations are spies."""
    menu=(ROOT/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
    guard=(ROOT/'OptiScaler/OwnedMutex.h').read_text().replace('#include "SysUtils.h"','').replace('#pragma once','')
    release=function('OptiScaler/wrapped/wrapped_swapchain.cpp','ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::Release()')
    global_cleanup=function('OptiScaler/menu/menu_overlay_dx.cpp','HRESULT MenuOverlayDx::CleanupRenderTarget(')
    tracked='struct MenuOverlayDx::RenderTargetGeneration' in menu
    helpers=''
    if tracked:
        struct=function('OptiScaler/menu/menu_overlay_dx.cpp','struct MenuOverlayDx::RenderTargetGeneration')+';'
        helpers=struct+'\nstatic std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> g_menuGeneration;\n'
        for signature in ['static HRESULT BindMenuGeneration(', 'static void RetireMenuGeneration(',
                          'HRESULT MenuOverlayDx::CaptureRenderTargetGeneration(',
                          'HRESULT MenuOverlayDx::CleanupRenderTargetGeneration(']:
            helpers+=function('OptiScaler/menu/menu_overlay_dx.cpp',signature)+'\n'
    prelude=r"""
#include <cassert>
#include <cstdint>
#include <memory>
#include <mutex>
#include <functional>
#define LOG_WARN(...)
#define LOG_TRACE(...)
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define LOG_FUNC(...)
#define USE_LOCAL_MUTEX
#define STDMETHODCALLTYPE
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
using ULONG=unsigned long;using LONG=long;using UINT=unsigned;using HRESULT=int;using HWND=int;using IUnknown=void;
constexpr HRESULT S_OK=0,E_POINTER=-2,E_FAIL=-1,DXGI_ERROR_WAS_STILL_DRAWING=-5;
inline LONG InterlockedIncrement(LONG* v){return ++*v;}
inline LONG InterlockedDecrement(LONG* v){return --*v;}
"""
    stubs=r"""
struct FG { bool live=true,releaseSuccess=true;int updates=0,deactivations=0,releases=0;OwnedMutex Mutex;
 int Hwnd(){return 1;}void* GetCommandQueue(){return nullptr;}void* SwapchainContext(){return live?this:nullptr;}
 void* FrameGenerationContext(){return live?this:nullptr;}bool IsActive(){return live;}
 void UpdateTarget(){++updates;}void Deactivate(){++deactivations;}bool ReleaseSwapchain(int){++releases;return releaseSuccess;}
};
struct State { void* currentSwapchain=nullptr;void* currentRealSwapchain=nullptr;void* currentWrappedSwapchain=nullptr;void* currentFGSwapchain=nullptr;FG* currentFG=nullptr;bool fgChanged=false,isShuttingDown=false;static State& Instance(){static State s;return s;} };
struct Flag {bool value=false;bool value_or_default(){return value;}};
struct Config{Flag FGPreserveSwapChain;static Config* Instance(){static Config c;return &c;}};
struct Resource{void* source;bool live=true;int releases=0;};
static Resource* activeResource=nullptr;
static int menuCleanupResult=0,beforeResizeCalls=0;
static bool _dx11Device=false,g_menuCleanupClearQueue=false;
static std::recursive_mutex _overlayMutex;
namespace AmdPresentExperimental {bool IsTarget(){return false;}void BeforeResize(){++beforeResizeCalls;}}
namespace MenuOverlayDx {
 struct RenderTargetGeneration;
 HRESULT CaptureRenderTargetGeneration(IUnknown* source,std::shared_ptr<RenderTargetGeneration>& generation);
 HRESULT CleanupRenderTargetGeneration(const std::shared_ptr<RenderTargetGeneration>& generation);
 HRESULT CleanupRenderTarget(bool clearQueue,HWND hWnd);
 HRESULT PrepareRenderTargetCleanup(bool){return menuCleanupResult;}
}
static HRESULT PrepareMenuCleanup(bool,bool){return menuCleanupResult;}
static HRESULT CleanupRenderTargetDx12(bool);
static void CleanupRenderTargetDx11(bool);
namespace DeferredRelease {inline std::function<bool()> ready;inline std::function<void()> destroy;
 void EnqueueWhen(std::function<bool()> a,std::function<void()> b){ready=a;destroy=b;}
 void Collect(){if(ready&&ready()){auto f=destroy;ready={};destroy={};f();}}
}
struct Real {int count=1;ULONG Release(){return --count;}};
struct WrappedIDXGISwapChain4 {LONG _refcount=1;OwnedMutex _localMutex;int _handle=1;Real* _real;
 Real* _real1=nullptr,*_real2=nullptr,*_real3=nullptr,*_real4=nullptr;
 struct Idle{void Add(void*){}} _idleQueues;bool _isD3D11=false,_retired=false;void* _fgAtRetirement=nullptr;
 std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> _menuAtRetirement;bool _menuCaptured=false;
 DlssNr::LegacyFrame::SourceStamp _nrAtRetirement{};bool _nrCaptured=false;
 bool _lifecycleRegistration=false;std::uintptr_t _lifecycleNative=0;
 int idle=0;int WaitForGPUIdle(int=5000){return idle;}static inline int destroyed=0;
 WrappedIDXGISwapChain4(Real* r):_real(r){}~WrappedIDXGISwapChain4(){++destroyed;}ULONG Release();};
"""
    native=r"""
static HRESULT CleanupRenderTargetDx12(bool){
 if(FAILED(menuCleanupResult))return menuCleanupResult;
 if(activeResource){assert(activeResource->live);activeResource->live=false;++activeResource->releases;activeResource=nullptr;}
 RETIRE_GENERATION
 return S_OK;
}
static void CleanupRenderTargetDx11(bool){CleanupRenderTargetDx12(true);}
void bind(Resource& resource){assert(!activeResource);BIND_GENERATION activeResource=&resource;}
void activate(WrappedIDXGISwapChain4* wrapper,FG* provider){auto& s=State::Instance();s.currentWrappedSwapchain=wrapper;s.currentSwapchain=wrapper;s.currentFG=provider;s.currentFGSwapchain=provider;}
""".replace('RETIRE_GENERATION','RetireMenuGeneration();' if tracked else '').replace('BIND_GENERATION','assert(BindMenuGeneration(resource.source)==S_OK);' if tracked else '')
    return prelude+safe_release_macro()+guard+nr_retirement_stubs()+stubs+helpers+native+global_cleanup+'\n'+release

def nr_retirement_probe():
    run(menu_generation_fixture()+r'''
int main(){
 using namespace DlssNr::LegacyFrame;
 auto& retired=AmdPresentExperimental::retiredSources;
 FG provider;Real native;Resource menu{&native};auto* owner=new WrappedIDXGISwapChain4(&native);
 sources[&native]={41,7};activate(owner,&provider);bind(menu);owner->_refcount=2;
 assert(owner->Release()==1&&sourceReads==0&&retired.empty());
 owner->idle=-5;assert(owner->Release()==0&&native.count==1&&retired.empty());
 assert(sourceReads==1);
 // A later generation at the retained native address must never become the retirement target.
 sources[&native]={41,8};owner->idle=0;menuCleanupResult=-7;DeferredRelease::Collect();
 assert(native.count==1&&retired.empty()&&sourceReads==1);
 menuCleanupResult=0;provider.releaseSuccess=false;DeferredRelease::Collect();
 assert(native.count==1&&retired.empty()&&sourceReads==1);
 provider.releaseSuccess=true;DeferredRelease::Collect();
 assert(native.count==0&&retired.size()==1&&retired[0].identity==41&&retired[0].generation==7);
 assert(sourceReads==1);
 // An unidentified swapchain cannot retire anonymous or unrelated NR owners.
 Real unknown;auto* other=new WrappedIDXGISwapChain4(&unknown);activate(other,nullptr);
 assert(other->Release()==0&&unknown.count==0&&retired.size()==1);
}
''','native final Release retires the original NR source only after all cleanup succeeds',True)

def deferred_generation_probe():
    run(menu_generation_fixture()+r"""
int main(){
 FG providerA,providerB;Real realA,realB;Resource menuA{&realA},menuB{&realB};
 auto* a=new WrappedIDXGISwapChain4(&realA);a->idle=-5;activate(a,&providerA);bind(menuA);
 assert(a->Release()==0);assert(realA.count==1);assert(menuA.live);
 // Replacement's native cleanup establishes A's menu retirement before B binds.
 assert(CleanupRenderTargetDx12(true)==S_OK);assert(!menuA.live&&menuA.releases==1);bind(menuB);
 activate(nullptr,&providerB);a->idle=0;DeferredRelease::Collect();
 assert(realA.count==0);assert(providerB.updates==0&&providerB.deactivations==0&&providerB.releases==0);
 assert(menuB.live&&menuB.releases==0);assert(beforeResizeCalls==0);
 CleanupRenderTargetDx12(true);
 // Provider B may publish before its menu. A's still-owned menu must retire,
 // without calling global cleanup against provider B.
 Real realC;Resource menuC{&realC};auto* c=new WrappedIDXGISwapChain4(&realC);activate(c,&providerA);bind(menuC);
 menuCleanupResult=-7;assert(c->Release()==0);assert(realC.count==1&&menuC.live);
 activate(nullptr,&providerB);menuCleanupResult=0;DeferredRelease::Collect();
 assert(realC.count==0&&!menuC.live&&menuC.releases==1);
 assert(providerB.updates==0&&providerB.deactivations==0&&providerB.releases==0);
 // A provider-release failure also preserves the already-retired menu ticket.
 Real realD;Resource menuD{&realD};auto* d=new WrappedIDXGISwapChain4(&realD);activate(d,&providerA);bind(menuD);
 providerA.releaseSuccess=false;assert(d->Release()==0);assert(realD.count==1&&!menuD.live);
 menuB.live=true;menuB.releases=0;bind(menuB);activate(nullptr,&providerB);DeferredRelease::Collect();
 assert(realD.count==0&&menuB.live&&menuB.releases==0);
 assert(providerB.updates==0&&providerB.deactivations==0&&providerB.releases==0);
 assert(beforeResizeCalls==0);CleanupRenderTargetDx12(true);
}
""",'deferred old wrapper retires only its menu generation, never replacement FG/menu',True)

def interface_alias_probe():
    """Execute production owner-key call expressions with distinct COM interface addresses."""
    import re
    wrapped='OptiScaler/wrapped/wrapped_swapchain.cpp'
    menu='OptiScaler/menu/menu_overlay_dx.cpp'
    present=function(wrapped,'HRESULT WrappedIDXGISwapChain4::PresentImpl(')
    present1=function(wrapped,'HRESULT WrappedIDXGISwapChain4::Present1Impl(')
    call=re.search(r'result = LocalPresent\([^;]+;',present).group()
    call1=re.search(r'result = LocalPresent\([^;]+;',present1).group()
    local=function(wrapped,'static HRESULT LocalPresent(')
    menu_call=re.search(r'MenuOverlayDx::Present\([^;]+;',local).group()
    menu_body=function(menu,'void MenuOverlayDx::Present(')
    recursive_call=re.search(r'\n        Present\([^;]+;',menu_body).group().strip()
    renderer_call=re.search(r'const HRESULT rendererChange = PrepareMenuRendererChange\([^;]+;',menu_body).group()
    bind_call=re.search(r'BindMenuGeneration\([^\)]+\)',menu_body).group()
    owner_guard='if (!nativeOwner) return;' if 'if (!nativeOwner) return;' in menu_body else ''
    menu_signature=menu_body[:menu_body.index('{')].replace('MenuOverlayDx::Present','Present')
    local_signature=local[:local.index('{')]
    # The production header supplies this default; the extracted definition does not.
    menu_header=(ROOT/'OptiScaler/menu/menu_overlay_dx.h').read_text()
    menu_declaration=re.search(r'void Present\(IDXGISwapChain\* pSwapChain,[^;]+;',menu_header).group().removesuffix(';')
    renderer=function(menu,'static HRESULT PrepareMenuRendererChange(')
    bridge=(ROOT/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
    bridge_call=re.search(r'MenuOverlayDx::Present\([^;]+;',bridge).group()
    code=menu_generation_fixture()+r"""
using IDXGISwapChain=void;using ID3D12CommandQueue=void;using ID3D12Device=void;
struct ID3D12Resource {};
struct DXGI_PRESENT_PARAMETERS {};
static ID3D12CommandQueue* g_pd3dCommandQueue=nullptr;static ID3D12Device* g_pd3dDeviceParam=nullptr;
namespace MenuOverlayBase {HWND Handle(){return 1;}}
static int menuInitializations=0;
static Resource* nextResource=nullptr;
static void* lastRenderInterface=nullptr;
"""+'namespace MenuOverlayDx {\n'+menu_declaration+';\n}\n'+renderer+'\nnamespace MenuOverlayDx {\n'+menu_signature+r"""
{
"""+owner_guard+r"""
 lastRenderInterface=pSwapChain;
 ID3D12Device* device12=g_pd3dDeviceParam;IUnknown* candidateQueue=g_pd3dCommandQueue;
"""+renderer_call+r"""
 assert(rendererChange==S_OK);
 if(!activeResource){
   assert("""+bind_call+r"""==S_OK);
   activeResource=nextResource;activeResource->live=true;++menuInitializations;
 }
}
}
"""+local_signature+'{\n'+menu_call+'\nreturn S_OK;\n}\n'+r"""
void forward(bool present1,Real* real,void* alias){
 IDXGISwapChain* _real=real;IDXGISwapChain* _real1=alias;IUnknown* _device=nullptr;
 HWND _handle=1;bool _uwp=false;UINT SyncInterval=0,Flags=0;
 const DXGI_PRESENT_PARAMETERS* pPresentParameters=nullptr;HRESULT result;
 if(present1){
"""+call1+r"""
 }else{
"""+call+r"""
 }
 assert(result==S_OK);assert(lastRenderInterface==(present1?alias:real));
}
void bridgeForward(Real* native){
 IDXGISwapChain* _fgSwapChain=native;IUnknown* _dx12CommandQueue=nullptr;HWND _handle=1;UINT SyncInterval=0,Flags=0;
 ID3D12Resource* realDepth=nullptr;
"""+bridge_call+r"""
}
namespace MenuOverlayDx {void bridge10Forward(Real* owner,void* alias){
 IDXGISwapChain* pSwapChain=alias;IUnknown* nativeOwner=owner;IUnknown* device11=nullptr;
 HWND hWnd=1;bool isUWP=false;UINT SyncInterval=0,Flags=0;const DXGI_PRESENT_PARAMETERS* pPresentParameters=nullptr;
"""+recursive_call+r"""
}}
int main(){
 int queue,device;g_pd3dCommandQueue=&queue;g_pd3dDeviceParam=&device;
 // A base interface and its Present1 QI alias are distinct addresses for one owner.
 Real native;int present1Alias;assert((void*)&native!=(void*)&present1Alias);
 Resource menuA{&native};nextResource=&menuA;
 forward(true,&native,&present1Alias);assert(menuInitializations==1&&menuA.live);
 auto* a=new WrappedIDXGISwapChain4(&native);a->idle=-5;activate(a,nullptr);
 assert(a->Release()==0&&native.count==1);a->idle=0;DeferredRelease::Collect();
 assert(native.count==0&&!menuA.live&&menuA.releases==1);
 // Alternating Present/Present1 must leave one live renderer generation intact.
 Real alternating;int alternatingAlias;Resource menuAlternating{&alternating};nextResource=&menuAlternating;
 const int initializations=menuInitializations;
 for(int i=0;i<8;++i)forward(i%2,&alternating,&alternatingAlias);
 assert(menuInitializations==initializations+1&&menuAlternating.releases==0&&alternating.count==1);
 auto* other=new WrappedIDXGISwapChain4(&alternating);activate(other,nullptr);
 assert(other->Release()==0&&alternating.count==0&&!menuAlternating.live&&menuAlternating.releases==1);
 // The other production caller supplies its retained FG swapchain key too.
 Real bridgeOwner;Resource bridgeMenu{&bridgeOwner};nextResource=&bridgeMenu;bridgeForward(&bridgeOwner);
 std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> bridgeTicket;
 assert(MenuOverlayDx::CaptureRenderTargetGeneration(&bridgeOwner,bridgeTicket)==S_OK&&bridgeTicket);
 assert(MenuOverlayDx::CleanupRenderTargetGeneration(bridgeTicket)==S_OK&&!bridgeMenu.live&&bridgeOwner.count==1);
 assert(bridgeOwner.Release()==0);
 // D3D10's recursive bridge changes the rendering device, not source ownership.
 Real bridge10Owner;int bridge10Alias;Resource bridge10Menu{&bridge10Owner};nextResource=&bridge10Menu;
 MenuOverlayDx::bridge10Forward(&bridge10Owner,&bridge10Alias);assert(lastRenderInterface==&bridge10Alias);
 std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> bridge10Ticket;
 assert(MenuOverlayDx::CaptureRenderTargetGeneration(&bridge10Owner,bridge10Ticket)==S_OK&&bridge10Ticket);
 assert(MenuOverlayDx::CleanupRenderTargetGeneration(bridge10Ticket)==S_OK&&!bridge10Menu.live);
 assert(bridge10Owner.Release()==0);
 // A missing explicit owner cannot publish an anonymous menu generation.
 Real unknown;const int beforeUnknown=menuInitializations;
 MenuOverlayDx::Present(&unknown,0,0,nullptr,nullptr,1,false,nullptr);
 assert(menuInitializations==beforeUnknown&&!activeResource);
}
"""
    run(code,'distinct Present1 interface aliases share owner key and final/deferred menu retirement',True)

def old_fence_probe():
    import subprocess
    baseline=subprocess.check_output(['git','show','286badaa3fb49782a7be12f14e880a87b41b4187:OptiScaler/hooks/FG_Hooks.cpp'],cwd=ROOT,text=True)
    a=baseline.index('static bool WaitForQueueIdle(');b=baseline.index('\nstatic bool CheckForFGStatus()',a)
    code=baseline[a:b]
    prelude='''#include <cstdint>
#include <cassert>
using UINT64=uint64_t;using UINT=unsigned;using HANDLE=void*;
#define FAILED(x) ((x)<0)
#define LOG_ERROR(...)
constexpr int WAIT_OBJECT_0=0;
int WaitForSingleObject(HANDLE,int){return 0;}
struct ID3D12Fence{UINT64 value;UINT64 GetCompletedValue(){return value;}int SetEventOnCompletion(UINT64,HANDLE){return 0;}};
struct ID3D12CommandQueue{int Signal(ID3D12Fence*,UINT64){return 0;}};
'''
    run(prelude+code+'\nint main(){ID3D12CommandQueue q;ID3D12Fence f{'+('0' if '--stale' in sys.argv else 'UINT64_MAX')+'};UINT64 v=0;assert(!WaitForQueueIdle(&q,&f,(void*)1,v));}\n','removed/stale event must fail')

if __name__=='__main__':
    if '--red-fence' in sys.argv: old_fence_probe()
    elif '--release' in sys.argv: release_probe()
    elif '--generation' in sys.argv: deferred_generation_probe()
    elif '--alias' in sys.argv: interface_alias_probe()
    elif '--nr-retirement' in sys.argv: nr_retirement_probe()
    else:
        release_probe()
        deferred_generation_probe()
        interface_alias_probe()
        nr_retirement_probe()
        subprocess.run([sys.executable,str(ROOT/'tests/swapchain_queue_idle_140.py')],check=True)
        subprocess.run([sys.executable,str(ROOT/'tests/swapchain_hooks_140.py')],check=True)
