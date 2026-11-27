#include "../OptiScaler/dlssnr/backend/MochizukiRouteGate.h"
#include "../OptiScaler/dlssnr/backend/MochizukiRouteController.h"
#include "../OptiScaler/dlssnr/backend/MochizukiNativeControl.h"
#include "../OptiScaler/dlssnr/backend/MochizukiNativeGate.h"
#include <atomic>
#include <cassert>
#include <thread>

using namespace DlssNr::Backend::MochiRoute;
static Gate* boundary=nullptr;
namespace DlssNr::Backend {
std::uint64_t MochizukiFrameEnter(std::uintptr_t owner) noexcept {return boundary->EnterFrame(owner);}
void MochizukiFrameExit(std::uintptr_t owner,std::uint64_t call,bool retired) noexcept {boundary->ExitFrame(owner,call,retired);}
}
static mochi::native::AdmissionGate* nativeBoundary=nullptr;
static int NativeSnapshot(MochizukiNativeSnapshot* out)
{
    auto state=nativeBoundary->snapshot();out->epoch=state.epoch;out->state=std::uint32_t(state.state);
    return state.state==mochi::native::State::Draining?MOCHI_NATIVE_PENDING:MOCHI_NATIVE_OK;
}
static int NativeStop(std::uint64_t epoch)
{
    return nativeBoundary->stop(epoch)?MOCHI_NATIVE_OK:MOCHI_NATIVE_INVALID;
}
int main()
{
    Gate gate;
    auto first = gate.Request(Adapter::Compatibility, 1);
    assert(gate.Publish(first, true, true));
    assert(gate.AcquireCompatibility());
    auto next = gate.Request(Adapter::Native, 2);
    assert(!gate.AcquireCompatibility());

    // Actual native/host gates: settings changes allocate a NEW host epoch.
    // Passing that epoch to Stop leaves Active forever; the controller helper
    // must stop the native snapshot's OLD epoch, even with work in flight.
    mochi::native::AdmissionGate native;
    nativeBoundary=&native;assert(native.initialize());assert(native.resume(3));
    MochizukiNativeApi api{};api.GetSnapshot=NativeSnapshot;api.StopAdmission=NativeStop;
    {
        auto accepted=native.acquire();assert(accepted);
        assert(!native.stop(4));
        assert(native.snapshot().state==mochi::native::State::Active);
        assert(StopActiveNative(api));
        // Nested continuation belongs to the accepted callback; a NEW thread
        // must be refused after Stop instead.
        std::thread fresh([&]{assert(!native.acquire());});fresh.join();
        assert(!native.finish_drain(0,0,0));
        assert(StopActiveNative(api)); // a pending GetSnapshot is valid
    }
    assert(native.finish_drain(0,0,0));assert(native.resume(7));
    assert(!native.stop(3)); // a stale stop cannot close the next activation
    assert(StopActiveNative(api));assert(native.finish_drain(0,0,0));

    // A real existing Live::Owner may publish Off while its Daniel resources
    // are still in Drain/Retire. Native must wait for the stronger final ack.
    namespace B=DlssNr::Backend;
    Gate handoff;boundary=&handoff;
    B::Live::Owner oldOwner;bool retiring=false;
    oldOwner.Follow({1,1});
    assert(oldOwner.Advance({B::Kind::Daniel,1},true,[](auto){return true;}));
    assert(oldOwner.SubmittedOutput(oldOwner.Epoch(),{B::Kind::Daniel,1}));
    {B::MochizukiFrameOwnerScope scope(oldOwner,retiring);}
    auto nativeEpoch=handoff.Request(Adapter::Native,2);
    assert(!handoff.Publish(nativeEpoch,true,true));
    {
        B::MochizukiFrameOwnerScope scope(oldOwner,retiring);
        assert(!oldOwner.Advance({B::Kind::Off,2},false,[](auto){return true;}));
        assert(oldOwner.PublishedKind()==B::Kind::Off);
    }
    assert(!handoff.Publish(nativeEpoch,true,true));
    {
        B::MochizukiFrameOwnerScope scope(oldOwner,retiring);
        assert(!oldOwner.Advance({B::Kind::Off,2},true,[](auto){return true;},[](auto){return false;}));
    }
    assert(!handoff.FrameOwnersRetired());
    {
        B::MochizukiFrameOwnerScope scope(oldOwner,retiring);
        assert(oldOwner.Advance({B::Kind::Off,2},true,[](auto){return true;},[](auto){return true;}));
        assert(!handoff.Publish(nativeEpoch,true,true)); // frame callback still owns its scope
    }
    assert(handoff.FrameOwnersRetired());assert(handoff.Publish(nativeEpoch,true,true));
    // Exact source cancellation needs the explicit GPU/runtime retirement flag.
    auto later=handoff.Request(Adapter::Native,3);
    oldOwner.Follow({2,1});
    {B::MochizukiFrameOwnerScope scope(oldOwner,retiring);oldOwner.Cancel({2,1});retiring=true;}
    assert(!handoff.Publish(later,true,true));
    {B::MochizukiFrameOwnerScope scope(oldOwner,retiring);retiring=false;}
    assert(handoff.Publish(later,true,true));
    auto newer=handoff.Request(Adapter::Native,4);
    auto a=handoff.EnterFrame(99),b=handoff.EnterFrame(99);
    handoff.ExitFrame(99,b,false);handoff.ExitFrame(99,a,true);
    assert(!handoff.Publish(newer,true,true)); // delayed old retirement cannot replace newer work
    auto c=handoff.EnterFrame(99);handoff.ExitFrame(99,c,true);
    assert(handoff.Publish(newer,true,true));
    assert(!gate.Publish(next, true, true)); // admission already in flight
    gate.ReleaseCompatibility();
    assert(!gate.Publish(next, false, true)); // custom GPU lifetime remains
    assert(!gate.Publish(next, true, false)); // native delayed tail remains
    assert(!gate.Publish(first, true, true)); // stale initialization completion
    assert(gate.Publish(next, true, true));
    assert(!gate.AcquireCompatibility());

    auto settingChange = gate.Request(Adapter::Native, 3);
    assert(settingChange != next);
    assert(!gate.Published(Adapter::Native, next));
    assert(!gate.Publish(settingChange, true, false));
    assert(gate.Publish(settingChange, true, true));
    assert(gate.Published(Adapter::Native, settingChange));

    auto stop = gate.Request(Adapter::Off, 4);
    assert(!gate.Publish(stop, true, false));
    assert(gate.Publish(stop, true, true));
    assert(!gate.AcquireCompatibility());

    // Race a real admission with a transition. If admission wins, its lease
    // must block publication; if stop wins, admission must fail.
    for (unsigned i=0; i<100; ++i) {
        Gate race;
        auto old = race.Request(Adapter::Compatibility, 1);
        assert(race.Publish(old, true, true));
        std::atomic<bool> acquired{false}, inspected{false};
        std::thread worker([&] {
            bool held = race.AcquireCompatibility();
            acquired.store(held, std::memory_order_release);
            while (!inspected.load(std::memory_order_acquire)) std::this_thread::yield();
            if (held) race.ReleaseCompatibility();
        });
        auto target = race.Request(Adapter::Native, 2);
        bool published = race.Publish(target, true, true);
        if (published) assert(race.CompatibilityLeases() == 0);
        inspected.store(true, std::memory_order_release);
        worker.join();
        assert(race.Publish(target, true, true));
        assert(race.CompatibilityLeases() == 0);
    }
}
