"""Run extracted production FG ownership/preflight decisions with native test doubles."""
from swapchain_lifetime_140 import ROOT, function, run as native_run, menu_generation_fixture

def run(source,name,sanitize=False):
 native_run(f'#include "{ROOT / "tests/native_owner103_boundary_fake.h"}"\n'+source,name,sanitize)
import re

def preserve_reuse():
 source=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
 start=0
 for index in range(2):
  start=source.index('    if (scResult)',start)
  # This fixture executes the successful ownership branch only. Its prior
  # return-E_INVALIDARG delimiter also captured unrelated failure cleanup.
  end=source.index('{',start)+1;depth=1
  while depth:
   depth+=(source[end]=='{')-(source[end]=='}');end+=1
  block=source[start:end];start=end
  # The overload casts the same pointer to its base, so aliases suffice here.
  code=r'''
#include <cassert>
#include <cstdint>
#include <memory>
using HRESULT=int;constexpr int S_OK=0;
struct IUnknown{int refs=1;void AddRef(){++refs;}int Release(){return --refs;}};
using IDXGISwapChain=IUnknown;
struct Desc{int OutputWindow=1;};
std::shared_ptr<int> fgIdleQueues;IUnknown* fgQueueOwner;
std::uintptr_t fgQueueOwnerIdentity=0;
std::uintptr_t FGSwapchainIdentity(IUnknown* owner){return reinterpret_cast<std::uintptr_t>(owner);}
void SetFGSwapchain(IUnknown*,int){}
bool reuse=true;
int create(IUnknown** ppSwapChain){
 bool scResult=true;bool reuseSwapchain=reuse; auto nextQueues=std::make_unique<int>(9);auto previousSwapchain=*ppSwapChain;
 Desc desc;auto* pDesc=&desc;int hWnd=1;
'''+block+r'''
 return -1;
}
int main(){
 IUnknown provider;auto* returned=&provider;
 fgIdleQueues=std::make_shared<int>(7);fgQueueOwner=&provider;fgQueueOwnerIdentity=FGSwapchainIdentity(&provider);
 for(int i=0;i<3;++i){assert(create(&returned)==0);assert(provider.refs==2);assert(*fgIdleQueues==7);assert(fgQueueOwnerIdentity==FGSwapchainIdentity(&provider));assert(returned->Release()==1);}
 reuse=false;IUnknown replacement;returned=&replacement;
 assert(create(&returned)==0);assert(replacement.refs==1);assert(*fgIdleQueues==9);assert(fgQueueOwner==&replacement);
 assert(fgQueueOwnerIdentity==FGSwapchainIdentity(&replacement));
 assert(replacement.Release()==0);assert(provider.Release()==0);fgIdleQueues.reset();
}
'''
  run(code,'preserved factory reference and unchanged owner overload '+str(index),True)

def release_once():
 body=function('OptiScaler/hooks/FG_Hooks.cpp','ULONG FGHooks::hkFGRelease(')
 run(r'''
#include <cassert>
#include <cstdint>
#include <memory>
using ULONG=unsigned long;
struct IUnknown {unsigned refs=1,calls=0;};
struct State{IUnknown* currentFGSwapchain=nullptr;IUnknown* currentSwapchain=nullptr;IUnknown* currentRealSwapchain=nullptr;IUnknown* currentWrappedSwapchain=nullptr;static State& Instance(){static State s;return s;}};
static std::shared_ptr<int> fgIdleQueues;static IUnknown* fgQueueOwner=nullptr;static std::uintptr_t fgQueueOwnerIdentity=0;
static unsigned released=0;
ULONG o_FGRelease(IUnknown* p){++released;auto result=--p->refs;if(!result)delete p;return result;}
struct FGHooks { static ULONG hkFGRelease(IUnknown*);static void ClearDx12InteropPresentSC(IUnknown*){} };
'''+body+r'''
int main(){
 auto* a=new IUnknown;auto* b=new IUnknown;b->refs=3;
 auto& s=State::Instance();s.currentFGSwapchain=b;fgQueueOwner=b;fgIdleQueues=std::make_shared<int>(1);fgQueueOwnerIdentity=1;
 assert(FGHooks::hkFGRelease(a)==0);assert(s.currentFGSwapchain==b);
 assert(FGHooks::hkFGRelease(b)==2);assert(FGHooks::hkFGRelease(b)==1);
 s.currentSwapchain=b;s.currentRealSwapchain=b;s.currentWrappedSwapchain=b;
 assert(FGHooks::hkFGRelease(b)==0);assert(released==4);
 assert(!s.currentFGSwapchain&&!s.currentSwapchain&&!s.currentRealSwapchain&&!s.currentWrappedSwapchain&&!fgIdleQueues);
 assert(!fgQueueOwnerIdentity);
}
''','one native Release per caller, dead pointer identity cleanup',True)


def assert_resize_main_path_order(body):
 # Remove only the named native internal-call bypass and non-owner forwarding.
 # Inspect every remaining destructive call from the start of the full method.
 main=body
 if 'HRESULT FGHooks::' in body:
  # Lambda definition does not execute a native resize. Calls to it remain checked.
  start=main.index('    const auto forwardResize = [&]()')
  begin=main.index('{',start);depth=1;end=begin+1
  while depth: depth+=(main[end]=='{')-(main[end]=='}');end+=1
  main=main[:start]+main[end+1:]
  a=main.index('    if (_skipResize')
  brace=main.index('{',a);depth=1;end=brace+1
  while depth:
   depth+=(main[end]=='{')-(main[end]=='}');end+=1
  main=main[:a]+main[end:]
  forwarding=re.compile(r'    if \(!IsActiveFGSwapchain\(This\)\)\s*return (?:o_FGSCResizeBuffers1?\([^;]+|forwardResize\(\));')
  main,count=forwarding.subn('',main)
  assert count==1,'missing explicit non-owner bypass'
 gate=main.index('    if (FAILED(idleResult)) return idleResult;')+len('    if (FAILED(idleResult)) return idleResult;')
 markers=['forwardResize()', 'CleanupRenderTarget(', 'PrepareRenderTargetCleanup(', 'fg->UpdateTarget()', 'fg->Deactivate()',
          'o_FGSCResizeBuffers(', 'o_FGSCResizeBuffers1(', '_real->ResizeBuffers(',
          '_real3->ResizeBuffers(', '_real3->ResizeBuffers1(', 'DanielSwapchainInterop::ForwardResizeBuffers1(']
 seen=0
 for marker in markers:
  for occurrence in re.finditer(re.escape(marker),main):
   seen+=1
   assert occurrence.start()>=gate, 'destructive operation precedes idle gate: '+marker
 assert seen,'no main-path destructive operation inspected'

# Execute exactly the wait/return boundary present in each production resize method.
def resize_failure_boundaries():
 for path,signature in [
  ('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers('),
  ('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1('),
  ('OptiScaler/hooks/FG_Hooks.cpp','HRESULT FGHooks::hkResizeBuffers('),
  ('OptiScaler/hooks/FG_Hooks.cpp','HRESULT FGHooks::hkResizeBuffers1('),
 ]:
  body=function(path,signature)
  a=body.index('    const auto idleResult = ')
  b=body.index('    if (FAILED(idleResult)) return idleResult;',a)+len('    if (FAILED(idleResult)) return idleResult;')
  snippet=body[a:b]
  assert_resize_main_path_order(body)
  # Prove the ordering assertion rejects the regression it claims to guard.
  for moved in ['MenuOverlayDx::CleanupRenderTarget(true, 0);', 'fg->Deactivate();']:
   mutant=body[:a]+'    '+moved+'\n'+body[a:]
   try: assert_resize_main_path_order(mutant)
   except AssertionError: pass
   else: raise AssertionError('ordering regression was not detected: '+moved)
  run(r'''
#include <cassert>
#include <initializer_list>
#define FAILED(x) ((x)<0)
int status=0,nativeCalls=0;int WaitForGPUIdle(){return status;}int WaitForFGOwner(void*){return status;}
int resize(){void* This=nullptr;
'''+snippet+r'''
 ++nativeCalls;return -71;
}
int main(){for(int failure:{-4,-5,-37,-39}){status=failure;assert(resize()==failure);assert(nativeCalls==0);}status=0;assert(resize()==-71);assert(nativeCalls==1);}
'''.replace('#include <cassert>','#include <cassert>\n#include <initializer_list>'),signature+' failure blocks native call')

def one_native_resize():
 text=function('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(')
 a=text.index('    auto resize = [&]()');b=text.index('\n    if (Config::Instance()->FGDontUseSwapchainBuffers',a)
 run(r'''
#include <cassert>
struct Native {int calls=0;int ResizeBuffers(int,int,int,int,int){++calls;return -61;}int ResizeBuffers1(int,int,int,int,int,void*,void*){++calls;return -63;}};
namespace DanielSwapchainInterop {
 struct ResizeReceipt {};
 int ForwardResizeBuffers1(Native* native,int c,int w,int h,int f,int flags,void* masks,void* queues,ResizeReceipt&){return native->ResizeBuffers1(c,w,h,f,flags,masks,queues);}
}
int main(){Native native;auto* _real=&native;auto* _real3=&native;int _lastFlags=0,SwapChainFlags=0,BufferCount=2,Width=10,Height=10,Format=1;void* pCreationNodeMask=nullptr;void* ppPresentQueue=nullptr;bool usedResizeBuffers=false;
 DanielSwapchainInterop::ResizeReceipt queueReceipt;
'''+text[a:b]+r'''
 assert(resize()==-63);assert(native.calls==1);usedResizeBuffers=true;assert(resize()==-61);assert(native.calls==2);
}
''','native resize API selected once, original HRESULT')


def provider_cleanup_failure():
 source=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
 start=0
 for index in range(2):
  a=source.index('    if (previousSwapchain && !reuseSwapchain',start)
  b=source.index('    // Create FG swapchain',a);start=b
  snippet=source[a:b]
  run(r'''
#include <cassert>
constexpr int E_FAIL=-1;
struct FG{bool released=false,success=false;int Hwnd(){return 1;}bool ReleaseSwapchain(int){released=true;return success;}};
struct State{FG* currentFG=nullptr;void* currentFGSwapchain=nullptr;void* currentSwapchain=nullptr;static State& Instance(){static State s;return s;}};
struct Desc{int OutputWindow=1;};
int creates=0;bool reuseSwapchain=false;
int create(){auto* previousSwapchain=State::Instance().currentFGSwapchain;int hWnd=1;Desc d;auto* pDesc=&d;
'''+snippet+r'''
 ++creates;return 0;
}
int main(){FG fg;auto& s=State::Instance();s.currentFG=&fg;s.currentFGSwapchain=&fg;s.currentSwapchain=&fg;
 assert(create()==E_FAIL);assert(creates==0);assert(s.currentFGSwapchain==&fg);
 fg.success=true;assert(create()==0);assert(creates==1);assert(!s.currentFGSwapchain&&!s.currentSwapchain);
 s.currentFGSwapchain=&fg;fg.released=false;reuseSwapchain=true;assert(create()==0);assert(!fg.released);
}
''','provider cleanup failure blocks replacement overload '+str(index))


def menu_generation_boundaries():
 method=function('OptiScaler/menu/menu_overlay_dx.cpp','static HRESULT PrepareMenuRendererChange(')
 # The helper's retirement certificate is issued by the backend only after its
 # owned resources were surrendered. These anchors cover full production bodies.
 dx12=function('OptiScaler/menu/menu_overlay_dx.cpp','static HRESULT CleanupRenderTargetDx12(')
 certificate=dx12.index('RetireMenuGeneration();')
 assert dx12.index('const HRESULT prepared = PrepareMenuCleanup')<certificate
 assert dx12.index('if (FAILED(prepared))')<certificate
 for release in ['SAFE_RELEASE(g_mainRenderTargetResource[i])','SAFE_RELEASE(g_pd3dCommandQueue)',
                 'SAFE_RELEASE(g_pd3dDeviceParam)','SAFE_RELEASE(g_menuFence)']:
  assert dx12.index(release)<certificate
 dx11=function('OptiScaler/menu/menu_overlay_dx.cpp','static void CleanupRenderTargetDx11(')
 assert dx11.index('SAFE_RELEASE(g_pd3dRenderTarget)')<dx11.index('RetireMenuGeneration();')
 present=function('OptiScaler/menu/menu_overlay_dx.cpp','void MenuOverlayDx::Present(')
 assert 'g_menuGeneration->source != nativeOwner' in present
 assert present.count('if (FAILED(BindMenuGeneration(nativeOwner)))')==2
 run(menu_generation_fixture()+r"""
using ID3D12CommandQueue=void;using ID3D12Device=void;
static ID3D12CommandQueue* g_pd3dCommandQueue=nullptr;static ID3D12Device* g_pd3dDeviceParam=nullptr;
namespace MenuOverlayBase {HWND Handle(){return 1;}}
"""+method+r"""
int main(){
 Real a,b;Resource menuA{&a},menuB{&b};int queue,device;FG replacement;
 g_pd3dCommandQueue=&queue;g_pd3dDeviceParam=&device;bind(menuA);
 std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> old,absent;
 assert(MenuOverlayDx::CaptureRenderTargetGeneration(&a,old)==S_OK);assert(old&&!old->retired);
 assert(MenuOverlayDx::CaptureRenderTargetGeneration(&b,absent)==S_OK&&!absent);
 assert(MenuOverlayDx::CaptureRenderTargetGeneration(nullptr,absent)==E_POINTER&&!absent);
 assert(menuA.live&&!old->retired);
 assert(PrepareMenuRendererChange(&queue,&device,1,&a)==S_OK);assert(menuA.live);
 // Same queue/device/HWND is not the same source. Failed old cleanup cannot
 // publish B or mark A retired, even with completed wrapper queue work.
 menuCleanupResult=-7;
 assert(PrepareMenuRendererChange(&queue,&device,1,&b)==-7);assert(!old->retired&&menuA.live);
 assert(BindMenuGeneration(&b)==DXGI_ERROR_WAS_STILL_DRAWING);
 assert(g_menuGeneration==old);activate(nullptr,&replacement);
 menuCleanupResult=0;assert(PrepareMenuRendererChange(&queue,&device,1,&b)==S_OK);
 assert(old->retired&&!menuA.live&&menuA.releases==1);bind(menuB);
 assert(MenuOverlayDx::CleanupRenderTargetGeneration(old)==S_OK);assert(menuB.live);
 assert(replacement.updates==0&&replacement.deactivations==0&&replacement.releases==0);
 // A mismatch without a retirement certificate fails closed, rather than
 // treating "not current" as permission to destroy the old wrapper.
 auto unknown=std::make_shared<MenuOverlayDx::RenderTargetGeneration>();unknown->source=&a;
 assert(MenuOverlayDx::CleanupRenderTargetGeneration(unknown)==DXGI_ERROR_WAS_STILL_DRAWING);
 assert(!unknown->retired&&menuB.live&&menuB.releases==0&&beforeResizeCalls==0);
 CleanupRenderTargetDx12(true);
}
""",'source replacement requires menu retirement evidence; stale cleanup cannot mutate B',True)

if __name__=='__main__':
 preserve_reuse();release_once();resize_failure_boundaries();one_native_resize();provider_cleanup_failure();menu_generation_boundaries()
