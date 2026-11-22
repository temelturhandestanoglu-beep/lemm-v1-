// latest SDK status is overwritten by an owner probe or nonblocking forward.
struct IDXGISwapChain {bool owned=true;};using IDXGISwapChain1=IDXGISwapChain;
static std::uintptr_t FGSwapchainIdentity(IDXGISwapChain*){std::abort();}
// The actual DLSSG guard is exercised by test_anr_guide_hold --format-review.
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,const void* = nullptr,bool=false){
    if(State::Instance().activeFgOutput==FGOutput::DLSSG)std::abort();
    return forward();
}
struct DXGI_PRESENT_PARAMETERS {};
constexpr unsigned DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=-14;
namespace MenuOverlayDx{void DiscardFrameGenerationTiming(){}}
thread_local std::function<void()> insideFast;
bool fast1=false;
HRESULT o_FGSCPresent(IDXGISwapChain* chain, UINT sync, UINT flags)
{
    assert(sync==2 && (flags==0 || flags==DXGI_PRESENT_TEST || flags==DXGI_PRESENT_DO_NOT_WAIT));
    if(chain->owned)nextStatus={flags==0?2u:0u,XEFG_SWAPCHAIN_RESULT_SUCCESS,1};
    if(insideFast){auto run=std::exchange(insideFast,{});run();}
    return S_OK;
}
HRESULT o_FGSCPresent1(IDXGISwapChain1* chain,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* params)
{
    assert(params);fast1=true;return o_FGSCPresent(chain,sync,flags);
}
XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource(IDXGISwapChain* chain)const
{
    return chain->owned ? PresentSource{_presentOwnerIdentity,_admissionEpoch,false} : PresentSource{0,0,true};
}
HRESULT Fast(IDXGISwapChain* This, UINT SyncInterval, UINT Flags,const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    auto& state=State::Instance();
// @fast@
    std::abort();
}

struct FGHooks {
    static HRESULT hkFGPresent(IDXGISwapChain*,UINT,UINT);
    static HRESULT hkFGPresent1(IDXGISwapChain1*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
    static HRESULT FGPresent(IDXGISwapChain* chain,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* params){
        return Fast(chain,sync,flags,params);
    }
};
