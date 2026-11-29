#include "pch.h"
#include "NrAssetValidity.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include "Selector.h"
#include "MochizukiRouteController.h"
#include <Config.h>
#include <atomic>
#include <array>
namespace DlssNr::Backend
{
namespace
{
std::atomic<std::uint64_t>& Selection()
{
    static std::atomic<std::uint64_t> value{(std::uint64_t(1)<<2) |
        static_cast<unsigned>(ParseKind(Config::Instance()->NrBackend.value_or_default()))};
    return value;
}
std::atomic<Kind> observed{Kind::Off};
struct OwnerStatus {std::atomic<std::uintptr_t> owner{0};std::atomic<Kind> kind{Kind::Off};std::atomic<bool> pending{false},finalImage{false};};
std::array<OwnerStatus,128> owners;
}
Live::Request RequestedSelection(){const auto value=Selection().load(std::memory_order_acquire);
    return {static_cast<Kind>(value&3),value>>2};}
void ModelChanged(Kind kind){
    auto previous=Selection().load(std::memory_order_acquire);
    while ((previous&3)==static_cast<unsigned>(kind) && (previous>>2)!=(UINT64_MAX>>2)) {
        if (Selection().compare_exchange_weak(previous,previous+4,std::memory_order_acq_rel)) {
            DlssNr::AssetValidity::Invalidate();
            LmvEvidence::Observe(LmvEvidence::Site::NrModelChange,LmvEvidence::EventKind::Request,LmvEvidence::Request({},(previous+4)>>2),LmvEvidence::Value(static_cast<unsigned>(kind)));
            if(kind==Kind::Mochizuki)MochizukiSelectionChanged();
            return;
        }
    }
}
bool RequestSelection(Kind kind){
    auto previous=Selection().load(std::memory_order_acquire);
    for(;;){
        if((previous&3)==static_cast<unsigned>(kind)){
            LmvEvidence::Observe(LmvEvidence::Site::NrSelection,LmvEvidence::EventKind::Request,LmvEvidence::Request({},previous>>2),LmvEvidence::Value(static_cast<unsigned>(kind)));
            return true;
        }
        if((previous>>2)==(UINT64_MAX>>2))return false;
        const auto next=(((previous>>2)+1)<<2)|static_cast<unsigned>(kind);
        if(Selection().compare_exchange_weak(previous,next,std::memory_order_release,std::memory_order_acquire)) {
            DlssNr::AssetValidity::Invalidate();
            LmvEvidence::Observe(LmvEvidence::Site::NrSelection,LmvEvidence::EventKind::Request,LmvEvidence::Request({},next>>2),LmvEvidence::Value(static_cast<unsigned>(kind)));
            MochizukiSelectionChanged();
            return true;
        }
    }
}
Kind RequestedKind(){return RequestedSelection().kind;}
Kind ActiveKindFromConfig() { return ActiveKind(RequestedKind()); }
void ObserveSelection(Kind kind){observed.store(kind,std::memory_order_release);}
void ObserveSelection(std::uintptr_t owner,Kind kind,bool pending,bool finalImage){
    if(!owner)return;
    for(auto& status:owners){
        auto identity=status.owner.load(std::memory_order_acquire);
        if(!identity)status.owner.compare_exchange_strong(identity,owner);
        if(identity==owner || status.owner.load()==owner){status.finalImage.store(finalImage);status.kind.store(kind);status.pending.store(pending);ObserveSelection(kind);return;}
    }
}
Kind ObservedSelection(){return observed.load(std::memory_order_acquire);}
// Existing lists and swapchains cannot acquire missing wrappers retrospectively.
// Process capability is constant; real owners decide whether NR work is active.
bool SubmissionHooksWanted() { return true; }
bool PresentRuntimeSupported() { return true; }
bool WorkRequested(){
    const auto request=RequestedKind();
    if(HasFrameRoute(request) && Config::Instance()->NrProfile(request).enabled)return true;
    for(auto& status:owners)if(status.pending.load(std::memory_order_acquire) ||
        HasFrameRoute(status.kind.load(std::memory_order_acquire)))return true;
    return false;
}
bool PresentWorkRequested(){
    const auto request=RequestedKind();const auto profile=Config::Instance()->NrProfile(request);
    if(HasFrameRoute(request) && profile.enabled && profile.present)return true;
    for(auto& status:owners)if(status.finalImage.load(std::memory_order_acquire) &&
        (status.pending.load(std::memory_order_acquire) || HasFrameRoute(status.kind.load(std::memory_order_acquire))))return true;
    return false;
}
}
