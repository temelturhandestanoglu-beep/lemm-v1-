#include <cassert>
#include "OptiScaler/framegen/dlssg/GuideFormatState.h"
#define LOG_INFO(...)
struct DLSSG_Dx12 : IFGFeature {
    bool HostGuidePresentSafe()const{std::abort();}
    bool DanielPresentSafe()const{std::abort();}
    bool PresentWithToken(void*){std::abort();}
    template<class Forward> HRESULT ForwardWithGuideSafety(Forward, bool=true, GuideFormatState::NativeMask* = nullptr){std::abort();}
};
// DLSSG ownership is outside this XeFG fixture; its branch must stay unentered.
static std::uintptr_t FGSwapchainIdentity(IUnknown*){std::abort();}
bool active=true, paused=false, exclusiveObservation=false;
#include "OptiScaler/hooks/PresentRecursion.h"
// @nested@
// @entries@
void XeFG_Dx12::StaticDispatch(bool dynamic)
{
    auto& state=State::Instance();
    if(dynamic) {}
    // @static_dispatch@
}
// @dynamic@
// @rearm@
// @hook_prefix@
    auto* fg=state.currentFG;
    IDXGISwapChain* finalImageChain=state.currentFGSwapchain;
    bool willPresent=true,finalImageOwned=true,finalImagePrepared=false;
    const bool fgFeatureActive=active && !paused;
    [[maybe_unused]] bool xefgPreparationRejected=false;
    auto* bridgeDlssg=static_cast<DLSSG_Dx12*>(nullptr);
    void* localToken=nullptr;
    if (active && !paused) {
        // @prepare@
    }
    else{
        IFGFeature* nativeSourceLease=nullptr;
        LmvEvidence::PresentMutexLease<IFGFeature> frameLock;
        // @paused@
    }
    HRESULT result;
    bool nativeForwarded=false;
    // @observe@
    // @native@
    exclusiveObservation=xefgObservation.Finish();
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
    // Run the actual hook wrappers with a callback first during preparation,
    // then inside the acknowledged native forward. An alias shares COM identity.
    for(bool present1:{false,true})for(bool atNative:{false,true})
    for(int kind=0;kind<6;++kind){
        XeFG_Dx12 fg;IDXGISwapChain chain, alias, foreign, unknown;DXGI_PRESENT_PARAMETERS params;
        auto& state=State::Instance();state.currentFG=&fg;state.activeFgInput=FGInput::Upscaler;
        alias.identity=&chain;unknown.failIdentity=true;
        fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(&chain);
        XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;XeFGProxy::sdkResult=0;
        active=true;paused=false;fg.prepared=atNative;assert(fg.SetSdkEnabled(true)==0);
        XeFGProxy::sdkResult=-1;
        auto invoke=[&](IDXGISwapChain* sc){return present1?FGHooks::hkFGPresent1(sc,2,0,&params):FGHooks::hkFGPresent(sc,2,0);};
        HRESULT inner=-1;unsigned callbacks=0;
        auto callback=[&]{
            if(callbacks++)return;
            if(kind==4)++fg._admissionEpoch;
            if(kind==5)++fg._sdkContextGeneration;
            inner=invoke(kind==1?&alias:kind==2?&foreign:kind==3?&unknown:&chain);
        };
        if(atNative)nativeCallback=callback;else duringPreparation=callback;
        const auto outer=invoke(&chain);
        duringPreparation={};nativeCallback={};
        assert(callbacks>0 && outer==(atNative?S_OK:DXGI_ERROR_WAS_STILL_DRAWING));
        const bool allowed=kind==2 || (atNative && kind<=1);
        assert(inner==(allowed?S_OK:DXGI_ERROR_WAS_STILL_DRAWING));
        // An admitted true continuation supplies the outer SDK group; a
        // refused call and an unrelated window did not replace its status.
        if(atNative)assert(exclusiveObservation);
        assert(chain.calls+alias.calls+foreign.calls+unknown.calls==unsigned(atNative)+unsigned(allowed));
        ++cases;
    }
    for(bool present1:{false,true}){
        XeFG_Dx12 fg;IDXGISwapChain owner, foreign;DXGI_PRESENT_PARAMETERS params;
        auto& state=State::Instance();state.currentFG=&fg;state.activeFgInput=FGInput::Upscaler;
        XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;XeFGProxy::sdkResult=0;
        fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(&owner);
        const auto call=[&](IDXGISwapChain* sc){return present1?FGHooks::hkFGPresent1(sc,1,0,&params):FGHooks::hkFGPresent(sc,1,0);};
        // Original owner -> foreign native callback -> original owner again.
        // The foreign call cannot relay the saved preparation.
        fg.prepared=true;assert(fg.SetSdkEnabled(true)==0);
        unsigned callbacks=0;HRESULT middle=-1,inner=-1;
        nativeCallback=[&]{
            const auto depth=++callbacks;
            if(depth==1)middle=call(&foreign);
            if(depth==2)inner=call(&owner);
        };
        assert(call(&owner)==S_OK && middle==S_OK && inner==DXGI_ERROR_WAS_STILL_DRAWING);
        assert(exclusiveObservation && owner.calls==1 && foreign.calls==1);
        // Real-only outer and inner may both forward. No preparation was
        // lent, so the inner SDK call invalidates the outer observation.
        assert(fg.SetSdkEnabled(false)==0);fg.prepared=false;callbacks=0;
        nativeCallback=[&]{if(++callbacks==1)inner=call(&owner);};
        assert(call(&owner)==S_OK && inner==S_OK && owner.calls==3 && !exclusiveObservation);
        nativeCallback={};cases+=2;
    }
    for(bool busy:{false,true})for(bool sdkError:{false,true}){
        XeFG_Dx12 fg;XeFGProxy::observed=&fg;XeFGProxy::available=true;XeFGProxy::allowEnable=true;XeFGProxy::sdkResult=0;
        fg.SetGenerationOff(true);assert(fg._generationOff);
        const auto before=XeFGProxy::calls;XeFGProxy::sdkResult=sdkError?-1:0;
        {
            xefg::GenerationAccess::Lease display(busy?fg.GenerationAccess():nullptr,xefg::GenerationAccess::Operation::Display);
            fg.StaticDispatch();
            assert(!fg._dynamicActive && XeFGProxy::calls-before==unsigned(!busy));
            if(busy)assert(fg._generationOff && !fg._admissionFailed);
        }
        for(unsigned i=0;i<10;++i)fg.StaticDispatch();
        assert(fg._dynamicCount.resets==1 && fg._dynamicCap.resets==1);
        assert(fg._generationOff==sdkError && fg._admissionFailed==sdkError && XeFGProxy::calls-before==1);
        ++cases;
    }
    std::cout<<"PASS "<<cases<<" admission, alias, secondary window, paused/inactive, dynamic and rearm cases\n";
}
