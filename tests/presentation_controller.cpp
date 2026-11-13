#include "../OptiScaler/menu/PresentationObserverController.h"
#include <cassert>
#include <iostream>
using namespace Lemmylevni;
namespace P=Telemetry::Presentation;
struct FakeClient
{
    inline static unsigned starts=0,stops=0,polls=0,identifications=0;
    inline static bool identityOk=true,launchOk=true;
    inline static void(*duringIdentify)()=nullptr;
    bool active=false,stop=false;P::ClientStatus status=P::ClientStatus::Disabled;P::SourceIdentity source{};
    static bool IdentifyTarget(std::uint32_t pid,std::uint64_t hwnd,std::uint64_t chain,std::uint64_t epoch,P::SourceIdentity&out){
        ++identifications;if(duringIdentify)duringIdentify();
        if(!identityOk)return false;
        out={pid,0,99,hwnd,chain,epoch};return true;
    }
    bool Start(const std::wstring& path,P::SourceIdentity target){
        ++starts;if(!launchOk||path.empty()){status=P::ClientStatus::MissingExecutable;return false;}
        source=target;active=true;stop=false;status=P::ClientStatus::Starting;return true;
    }
    void RequestStop()noexcept{++stops;stop=true;}
    bool Poll(P::Snapshot&out){
        ++polls;out={};if(stop){active=false;stop=false;status=P::ClientStatus::Stopped;return false;}
        if(!active)return false;
        out.source=source;out.source.swapChain=1234;
        out.state=P::ObserverState::Running;out.producedAtQpc=10;out.qpcFrequency=1000;
        out.displayedFps={120,240,1,0};status=P::ClientStatus::Running;return true;
    }
    bool Active()const{return active;}P::ClientStatus Status()const{return status;}
    std::uint32_t LastError()const{return 0;}
};
UI::PresentationController<FakeClient>* interruptedController=nullptr;
void ConcurrentDisable(){interruptedController->RequestStop();}
int main(){
    UI::PresentationController<FakeClient> c;c.SetExecutable(L"C:\\Oyun [Türkçe]\\LemmylevniPresentationObserver.exe");
    Telemetry::DisplayTarget a{42,100,7},b{42,101,8};
    auto v=c.Read(a,true);assert(v.targetAvailable&&!v.active&&!v.hasSnapshot&&FakeClient::starts==0&&FakeClient::identifications==0);
    c.Apply(UI::PresentationAction::Start,a);assert(FakeClient::starts==1);
    v=c.Read(a,true);assert(v.active&&v.hasSnapshot&&v.snapshot.source.processId==42);
    const auto stops=FakeClient::stops;v=c.Read(a,true);assert(v.hasSnapshot&&FakeClient::stops==stops);
    v=c.Read(b,true);assert(!v.active&&!v.hasSnapshot&&FakeClient::stops>stops);
    c.Apply(UI::PresentationAction::Start,b);v=c.Read(b,true);assert(v.hasSnapshot);
    ++b.epoch;v=c.Read(b,true);assert(!v.active&&!v.hasSnapshot);
    c.Apply(UI::PresentationAction::Start,b);v=c.Read({},true);assert(!v.targetAvailable&&!v.hasSnapshot&&!v.active);
    c.Read(a,true);c.Apply(UI::PresentationAction::Start,a);v=c.Read(a,false);assert(!v.active&&!v.hasSnapshot&&!v.targetAvailable);
    const auto count=FakeClient::starts;c.Apply(UI::PresentationAction::Start,a);assert(FakeClient::starts==count);
    c.Read(a,true);FakeClient::identityOk=false;c.Apply(UI::PresentationAction::Start,a);v=c.Read(a,true);
    assert(!v.active&&!v.hasSnapshot&&std::string(v.statusText)==P::ClientStatusText(P::ClientStatus::InvalidSource));
    FakeClient::identityOk=true;FakeClient::launchOk=false;c.Apply(UI::PresentationAction::Start,a);v=c.Read(a,true);
    assert(!v.active&&std::string(v.statusText)==P::ClientStatusText(P::ClientStatus::MissingExecutable));
    FakeClient::launchOk=true;c.Apply(UI::PresentationAction::Start,a);c.RequestStop();v=c.Read(a,true);assert(!v.active&&!v.hasSnapshot);
    c.Apply(UI::PresentationAction::Start,a);c.Apply(UI::PresentationAction::Stop,a);v=c.Read(a,true);assert(!v.active&&!v.hasSnapshot);
    interruptedController=&c;FakeClient::duringIdentify=ConcurrentDisable;
    c.Apply(UI::PresentationAction::Start,a);v=c.Read(a,true);
    assert(!v.active&&!v.hasSnapshot); // disable/re-enable around Identify/Start must not swallow stop
    FakeClient::duringIdentify=nullptr;c.Apply(UI::PresentationAction::Start,a);v=c.Read(a,true);assert(v.active&&v.hasSnapshot);
    std::cout<<"PASS production presentation controller: explicit start, target/epoch/disable invalidation, missing process/helper, stop; fake process/ETW boundary, CPU only\n";
}
