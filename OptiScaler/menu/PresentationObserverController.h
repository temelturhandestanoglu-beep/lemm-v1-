#pragma once
#include "PresentationObserverMenu.h"
#include <atomic>
#include <string>
#include <utility>

namespace Lemmylevni::UI
{
// The same control policy is used by the Windows client and the CPU boundary
// fixture. No process is started by construction, Read, or a target change.
template<class ObserverClient> class PresentationController final
{
    ObserverClient client;
    std::wstring executable;
    Telemetry::DisplayTarget bound{};
    std::atomic<std::uint64_t> stopGeneration{0};
    bool enabled=false, localFailure=false;
    Telemetry::Presentation::ClientStatus failure=Telemetry::Presentation::ClientStatus::Disabled;
    static bool Valid(const Telemetry::DisplayTarget& t){return t.processId && t.hwnd && t.epoch;}
    static bool Same(const Telemetry::DisplayTarget&a,const Telemetry::DisplayTarget&b){
        return a.processId==b.processId && a.hwnd==b.hwnd && a.epoch==b.epoch;
    }
  public:
    void SetExecutable(std::wstring value){executable=std::move(value);}
    // Safe from the configuration/shutdown thread when the concrete client's
    // RequestStop is safe there. No non-atomic UI field is touched here.
    void RequestStop()noexcept{stopGeneration.fetch_add(1,std::memory_order_acq_rel);client.RequestStop();}
    PresentationPanelState Read(const Telemetry::DisplayTarget& target,bool telemetryEnabled)
    {
        using namespace Telemetry::Presentation;
        enabled=telemetryEnabled;
        if(Valid(bound) && (!enabled || !Same(bound,target))){RequestStop();bound={};}
        if(!enabled && client.Active())RequestStop();
        Snapshot snapshot{};const bool received=client.Poll(snapshot);
        PresentationPanelState view;
        view.targetAvailable=enabled && Valid(target);view.active=client.Active();
        view.statusText=ClientStatusText(localFailure ? failure : client.Status());
        view.errorCode=localFailure ? 0 : client.LastError();
        if(received && enabled && Valid(bound) && Same(bound,target) &&
           snapshot.source.processId==target.processId && snapshot.source.hwnd==target.hwnd && snapshot.source.epoch==target.epoch){
            view.snapshot=snapshot;view.hasSnapshot=true;
        }
        return view;
    }
    void Apply(PresentationAction action,const Telemetry::DisplayTarget& target)
    {
        using namespace Telemetry::Presentation;
        if(action==PresentationAction::Stop){RequestStop();localFailure=false;return;}
        if(action!=PresentationAction::Start || !enabled || client.Active())return;
        const auto startGeneration=stopGeneration.load(std::memory_order_acquire);
        localFailure=false;
        SourceIdentity source{};
        try{
            if(!Valid(target) || !ObserverClient::IdentifyTarget(target.processId,target.hwnd,0,target.epoch,source)){
                failure=ClientStatus::InvalidSource;localFailure=true;return;
            }
            if(client.Start(executable,source)){
                if(stopGeneration.load(std::memory_order_acquire)!=startGeneration){RequestStop();bound={};}
                else bound=target;
            }else bound={};
        }catch(...){
            RequestStop();bound={};failure=ClientStatus::InternalFailure;localFailure=true;
        }
    }
};
} // namespace Lemmylevni::UI
