
#include <mutex>
#include <cassert>
#include <cstdio>
using HRESULT=int; using HWND=int;
struct RECT{}; struct IDirect3DSurface9{int identity;};
struct D3DPRESENT_PARAMETERS{HWND hDeviceWindow=0;};
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define KANE_DIAG(...) ((void)0)
constexpr int D3DBACKBUFFER_TYPE_MONO=0;
struct IDirect3DSwapChain9 {
 IDirect3DSurface9 back; HWND window; bool fail=false;
 HRESULT GetPresentParameters(D3DPRESENT_PARAMETERS* p){p->hDeviceWindow=window;return 0;}
 HRESULT GetBackBuffer(int,int,IDirect3DSurface9** p){*p=&back;return fail?-1:0;}
};
struct IDirect3DDevice9 {
 IDirect3DSwapChain9* primary;
 HRESULT GetSwapChain(int,IDirect3DSwapChain9** p){*p=primary;return 0;}
 HRESULT GetBackBuffer(int,int,int,IDirect3DSurface9** p){*p=&primary->back;return 0;}
};
template<class T> struct ComPtr {T* p=nullptr; T* Get(){return p;} T* operator->(){return p;} T** operator&(){return &p;}};
std::recursive_mutex lock; bool inPresent=false;
thread_local IDirect3DSwapChain9* presentingChain=nullptr;
struct {int native=0;} status;
struct Bridge {
 IDirect3DSurface9* received=nullptr; IDirect3DSwapChain9* context=nullptr; int calls=0;
 bool Present(IDirect3DDevice9*,IDirect3DSurface9* back,const RECT*,const RECT*) {
  received=back;context=presentingChain;++calls;return true;
 }
} bridge;
bool Bridged(IDirect3DDevice9* game, IDirect3DSwapChain9* chain, HWND target, const RECT* source, const RECT* dest)
{
    KANE_DIAG("Present intercepted: device=%p chain=%p target=%p", game, chain, target);
    if (inPresent)
    { KANE_DIAG("Present skipped: recursive call"); return false; }
    std::lock_guard guard(lock);
    ComPtr<IDirect3DSwapChain9> implicit;
    D3DPRESENT_PARAMETERS params {};
    const HRESULT swapResult = game->GetSwapChain(0, &implicit);
    if (FAILED(swapResult))
    { KANE_DIAG("GetSwapChain failed hr=%08lX", static_cast<unsigned long>(swapResult)); return false; }
    IDirect3DSwapChain9* selected = chain ? chain : implicit.Get();
    if (chain && implicit.Get() != chain)
        KANE_DIAG("additional chain accepted: chain=%p primary=%p", chain, implicit.Get());
    if (target && SUCCEEDED(selected->GetPresentParameters(&params)) && params.hDeviceWindow &&
        target != params.hDeviceWindow)
    { KANE_DIAG("Present skipped: target=%p deviceWindow=%p", target, params.hDeviceWindow); return false; }
    ComPtr<IDirect3DSurface9> back;
    const HRESULT backResult = selected->GetBackBuffer(0, D3DBACKBUFFER_TYPE_MONO, &back);
    if (FAILED(backResult))
    { KANE_DIAG("GetBackBuffer failed hr=%08lX", static_cast<unsigned long>(backResult)); return false; }
    struct PresentScope
    {
        IDirect3DSwapChain9* previous = presentingChain;
        explicit PresentScope(IDirect3DSwapChain9* value) { presentingChain = value; }
        ~PresentScope() { presentingChain = previous; }
    } scope(selected);
    inPresent = true;
    const bool done = bridge.Present(game, back.Get(), source, dest);
    inPresent = false;
    if (!done)
        ++status.native;
    return done;
}


int main(){
 IDirect3DSwapChain9 primary{{1},11}, additional{{2},22};
 IDirect3DDevice9 game{&primary};
 // Reproduce Dead Men: Present from an additional chain, no override window.
 if(!Bridged(&game,&additional,0,nullptr,nullptr)) return 10;
 assert(bridge.received==&additional.back);
 assert(bridge.context==&additional);
 assert(presentingChain==nullptr && !inPresent);
 // Device Present must still select the primary buffer.
 assert(Bridged(&game,nullptr,0,nullptr,nullptr));
 assert(bridge.received==&primary.back && bridge.context==&primary);
 // Preserve mismatch and failed backbuffer gates, do not feed a wrong frame.
 int calls=bridge.calls;
 assert(!Bridged(&game,&additional,33,nullptr,nullptr));
 additional.fail=true;assert(!Bridged(&game,&additional,0,nullptr,nullptr));
 assert(bridge.calls==calls && presentingChain==nullptr);
 puts("PASS: additional/primary buffer routing, scoped context, mismatch and backbuffer failure");
}
