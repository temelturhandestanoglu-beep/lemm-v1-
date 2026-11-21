#include <cassert>
#define LOG_INFO(...)
struct DLSSG_Dx12 : IFGFeature {
    bool HostGuidePresentSafe()const{std::abort();}
    bool DanielPresentSafe()const{std::abort();}
    bool PresentWithToken(void*){std::abort();}
};
bool active=true, paused=false;
// @dynamic@
// @rearm@
// @hook_prefix@
    auto* fg=state.currentFG;
    bool willPresent=true,finalImageOwned=true,finalImagePrepared=false;
    [[maybe_unused]] bool xefgPreparationRejected=false;
    auto* bridgeDlssg=static_cast<DLSSG_Dx12*>(nullptr);
    void* localToken=nullptr;
    if (active && !paused) {
        // @prepare@
    }
    else{
        bool mutexUsed=false;IFGFeature* mutexOwner=nullptr;
        // @paused@
    }
    HRESULT result;
    // @native@
    return result;
}
int main()
{
    unsigned cases=0;
    for(unsigned flags:{0u,DXGI_PRESENT_DO_NOT_WAIT})
    for(bool present1:{false,true})
    for(bool modern:{false,true})
    for(int disable:{0,-1,1,2}) {
        XeFG_Dx12 fg;
        IDXGISwapChain chain,alias,foreign,unknown;
        alias.identity=&chain; unknown.failIdentity=true;
        DXGI_PRESENT_PARAMETERS params;
        auto& state=State::Instance();
        state.currentFG=&fg; state.slFGInputs.modern=modern;
        fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(&chain);
        XeFGProxy::observed=&fg; XeFGProxy::allowEnable=true;
        XeFGProxy::sdkResult=0; XeFGProxy::available=true;
        assert(fg.SetSdkEnabled(true)==0);
        XeFGProxy::sdkResult=disable; XeFGProxy::available=disable!=2;
        const auto invoke=[&](IDXGISwapChain& target,unsigned incoming){
            return FGHooks::FGPresent(&target,2,incoming,present1?&params:nullptr);
        };
        active=true;paused=false;
        const HRESULT expected=disable==0?S_OK:DXGI_ERROR_WAS_STILL_DRAWING;
        assert(invoke(alias,flags)==expected && alias.calls==unsigned(disable==0));
        for (int mode=0;mode<2;++mode) {
            active=mode!=0;paused=mode!=0;
            assert(invoke(alias,flags)==expected);
            assert(invoke(unknown,flags)==expected);
        }
        assert(invoke(foreign,flags)==S_OK && foreign.calls==1);
        fg._swapchainDestroyUncertain=true;
        assert(invoke(alias,flags)==DXGI_ERROR_WAS_STILL_DRAWING);
        assert(invoke(unknown,flags)==DXGI_ERROR_WAS_STILL_DRAWING);
        assert(invoke(foreign,flags)==S_OK);
        assert(invoke(alias,DXGI_PRESENT_TEST)==S_OK);
        fg._swapchainDestroyUncertain=false;
        XeFGProxy::available=true; XeFGProxy::sdkResult=0;
        assert(fg.SetSdkEnabled(false)==0 && fg.PresentSafe(false));
        assert(invoke(alias,flags)==S_OK);
        ++cases;
    }
    for(bool isActive:{false,true}){
        XeFG_Dx12 fg;IDXGISwapChain chain;auto& state=State::Instance();state.currentFG=&fg;
        fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(&chain);
        XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;
        XeFGProxy::sdkResult=0;active=isActive;paused=isActive;
        assert(fg.SetSdkEnabled(true)==0);
        const auto calls=XeFGProxy::calls;
        assert(FGHooks::FGPresent(&chain,0,0,nullptr)==S_OK && fg._admissionSuppressed);
        assert(XeFGProxy::calls==calls+1 && XeFGProxy::heldByCaller && fg.PresentSafe(false));
        assert(FGHooks::FGPresent(&chain,0,0,nullptr)==S_OK && XeFGProxy::calls==calls+1);
        ++cases;
    }
    for(int path=0;path<3;++path)for(bool available:{false,true}) {
        XeFG_Dx12 fg; XeFGProxy::observed=&fg;XeFGProxy::available=true;
        XeFGProxy::sdkResult=0;XeFGProxy::allowEnable=true;
        assert(fg.SetSdkEnabled(true)==0);
        if(path==1)fg.SetGenerationOff(true);
        if(path==2) {
            assert(fg.SuppressAdmission()); fg._probeCompleteSerial=fg._frameCount++;
        }
        XeFGProxy::available=available;XeFGProxy::sdkResult=-1;
        if(path==2)assert(!fg.RearmAdmission());else fg.SetGenerationOff(path==0);
        assert(!fg.PresentSafe(false) && !fg.PresentSafe(true));
        XeFGProxy::available=true;XeFGProxy::sdkResult=0;
        assert(fg.SetSdkEnabled(true)!=0 && !fg.PresentSafe(false));
        assert(fg.SetSdkEnabled(false)==0 && fg.PresentSafe(false));
        ++cases;
    }
    {
        auto& state=State::Instance();XeFG_Dx12 fg;IDXGISwapChain chain;
        state.currentFG=&fg;state.activeFgInput=FGInput::ForceXeLL;
        fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(&chain);
        XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;
        XeFGProxy::sdkResult=0;active=true;paused=false;
        state.activeFgInput=FGInput::Upscaler;
        assert(fg.SetSdkEnabled(true)==0);
        state.activeFgInput=FGInput::ForceXeLL;
        assert(!fg.PresentSafe(false)); // a settings change alone did not acknowledge latency-only operation
        assert(fg.SetSdkEnabled(true)==0);
        const auto calls=XeFGProxy::calls;
        for(unsigned flags:{0u,DXGI_PRESENT_DO_NOT_WAIT}){
            assert(FGHooks::FGPresent(&chain,0,flags,nullptr)==S_OK && XeFGProxy::calls==calls);
            assert(fg._sdkGeneration==XeFG_Dx12::SdkGeneration::LatencyOnly);
            ++cases;
        }
    }
    {
        XeFG_Dx12 fg;XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;
        XeFGProxy::sdkResult=0;State::Instance().activeFgInput=FGInput::Upscaler;
        assert(fg.SuppressAdmission());
        fg._probeCompleteSerial=fg._frameCount++;
        const auto calls=XeFGProxy::calls;
        {
            xefg::GenerationAccess::Lease display(fg.GenerationAccess(),xefg::GenerationAccess::Operation::Display);
            assert(display && !fg.RearmAdmission() && fg.PresentSafe(false) && !fg._admissionFailed);
            fg.SetGenerationOff(false);
            assert(fg.PresentSafe(false) && !fg._interpolationFailed && XeFGProxy::calls==calls);
        }
        assert(fg.RearmAdmission() && XeFGProxy::calls==calls+1 && !fg.PresentSafe(false));
        ++cases;
    }
    std::cout<<"PASS "<<cases<<" admission, alias, secondary window, paused/inactive, dynamic and rearm cases\n";
}
