#include "pch.h"
#include "LegacyLatency.h"
#include "LegacyFrameClock.h"
#include "input/input_common.h"
#include <framegen/IFGFeature.h>
#include <wrl/client.h>
#include <mutex>

namespace LegacyLatency {
namespace {
std::mutex mutex;
FrameClock clock;
Microsoft::WRL::ComPtr<ID3D12Device> device;
IFGFeature* owner=nullptr; // verified against State::currentFG under the timeline mutex
bool active=false;
DWORD thread=0;
// The producer is selected only while running. It must remain local so its
// calls never register a permanent input or acquire the game's frame-ID ownership.
const InputContext context{ .caller=LowLatencyInput::OptiScaler, .localContext=true,
    .noFrameId=false, .markerMode=InputMarkerMode::FullMarkers, .api=API::DX12 };
bool CompatibleInputs() {
    return InputCommon::legacy_inputs_compatible(false);
}
bool OurThread() {return thread==0 || thread==GetCurrentThreadId();}
bool Wanted() {
    const auto c=Config::Instance();const auto& s=State::Instance();
    const auto input=c->LowLatencyInput.value_or_default();
    return CheckTimelineOwner() && (c->LegacyLowLatency.value_or_default()) &&
        (c->DlssNrPresent.value_or_default()) &&
        c->FGEnabled.value_or_default() && !s.isShuttingDown && s.currentFeature==nullptr &&
        s.activeFgOutput==FGOutput::XeFG && s.activeFgInput==FGInput::Upscaler && s.currentFG!=nullptr &&
        CompatibleInputs() &&
        c->FN_ForceReflex.value_or_default()!=ForceReflex::ForceDisable &&
        (input==LowLatencyInput::Auto || input==LowLatencyInput::None || input==LowLatencyInput::OptiScaler);
}
void Stop() {
    clock.Stop();active=false;InputCommon::set_legacy_input_running(false);

    device.Reset();owner=nullptr;thread=0;
}
struct Sink {
    bool ok=true;
    // 1.1.8: OpenNR's XeFG shares no frame-id ledger with this producer; no id, so the producer stays off.
    uint32_t ReserveId() { return 0; }
    void Emit(Event event,uint32_t id) {
        if(!ok) return;
        InputResult result;
        if(event==Event::Sleep) result=InputCommon::sleep(context,device.Get(),id);
        else {
            constexpr MarkerType types[]={MarkerType::SIMULATION_START,MarkerType::SIMULATION_END,
                MarkerType::RENDERSUBMIT_START,MarkerType::RENDERSUBMIT_END,MarkerType::PRESENT_START,MarkerType::PRESENT_END};
            result=InputCommon::set_marker(context,device.Get(),{id,types[static_cast<int>(event)-1]});
        }
        ok=result==InputResult::Ok;
    }
};

}
bool CheckTimelineOwner() {
    const auto& s=State::Instance();
    if(s.currentFeature!=nullptr || (s.currentFG!=nullptr && s.activeFgInput!=FGInput::Upscaler) || !CompatibleInputs())
        ProcessTimeline().ExternalOwner();
    if(ProcessTimeline().Blocked()) {
        static std::atomic_bool warned=false;
        if(!warned.exchange(true)) LOG_WARN("Legacy latency: frame-ID ownership changed or ID range exhausted; restart the game before using XeFG with a game SDK input");
        return false;
    }
    return true;
}
void Prepare(ID3D12Device* sourceDevice) {
    std::lock_guard lock(mutex);
    // The verified FG owner/device can change across swapchain rebuilds.
    // The game's render-worker and presentation threads need not match.
    if(owner!=State::Instance().currentFG || (sourceDevice && device.Get()!=sourceDevice)) Stop();
    if(!OurThread()) return;
    if(!Wanted() || !sourceDevice) { Stop();return; }
    device=sourceDevice;owner=State::Instance().currentFG;thread=GetCurrentThreadId();

    InputCommon::set_legacy_input_running(true);
    SleepMode mode{};mode.low_latency_enabled=true;
    // Approximate Present boundaries must not be presented as engine timings.
    mode.use_markers_to_optimize=false;mode.use_min_queue_time=false;
    if(InputCommon::set_sleep_mode(context,device.Get(),&mode)!=InputResult::Ok) { Stop();return; }
    Sink sink;clock.Prepare(sink);
    if(!sink.ok || clock.Id()==0) { Stop();return; }
    if(!active) LOG_INFO("Legacy latency: Present timing producer active; approximate markers, shared XeFG frame IDs");
    active=true;
}
void PresentStart() {
    std::lock_guard lock(mutex);
    if(!OurThread()) return;
    if(!Wanted() || owner!=State::Instance().currentFG) { Stop();return; }
    if(!active) return;
    Sink sink;clock.PresentStart(sink);if(!sink.ok) Stop();
}
void PresentEnd(bool success) {
    std::lock_guard lock(mutex);
    if(!OurThread() || !active) return;
    if(!Wanted() || owner!=State::Instance().currentFG) { Stop();return; }
    Sink sink;clock.PresentEnd(sink,success);if(!sink.ok || !success) Stop();
}
uint32_t FrameId() {
    std::lock_guard lock(mutex);
    return active && OurThread() && Wanted() ? clock.Id() : 0;
}
bool Running() {
    std::lock_guard lock(mutex);return active && OurThread() && Wanted();
}
}
