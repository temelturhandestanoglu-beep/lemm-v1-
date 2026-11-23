#pragma once
#include <atomic>
#include <cstdint>
namespace AmdPreSr::NrColourGuard {
// CPU eligibility changes invalidate the GPU epoch without retiring resources.
// Repeated unsupported frames do not advance it; returning SDR must reacquire.
struct ReferenceMode {
    std::uint32_t epoch=1;
    bool enabled=false,manual=false;
    void Invalidate() { if (epoch != UINT32_MAX) ++epoch; }
    bool Observe(bool active) {
        if(active==enabled)return false;
        enabled=active;Invalidate();return true;
    }
    bool SelectManual(bool selected) {
        if(selected==manual)return false;
        manual=selected;Invalidate();return true;
    }
};
struct AllocationBackoff {
    std::uint64_t until=0;
    bool Ready(std::uint64_t now) const {return !until||now>=until;}
    void Failed(std::uint64_t now){until=now>UINT64_MAX-1000?UINT64_MAX:now+1000;}
    void Reset(){until=0;}
};
enum class Status : unsigned { Off, NeedReference, Requested, Ready, Rejected, Unsupported, Failed };
// Route eligibility and GPU palette state are distinct. Neither is evidence
// that a correction changed pixels. Old runtimes must not imply colour=zero.
enum class Gate : unsigned { Off, WaitingForModel, UnverifiedColour, ColourInactive, Unsupported, Eligible, ModelNotApplied, WaitingForPublicOutput, PublicOutputEligible };
struct GateInput {
    bool neural=false,requested=false,supported=true,modelRecorded=false;
    bool identityValid=false,colourKnown=false,colourActive=false;
    bool applyModel=true,modelAdmitted=false;
    // A public transport receipt admits an image consumer, not model activity.
    bool publicOutput=false,publicOutputAdmitted=false;
};
inline Gate Classify(const GateInput& in) {
    if(!in.requested)return Gate::Off;
    if(!in.supported)return Gate::Unsupported;
    if(!in.applyModel)return Gate::ModelNotApplied;
    if(in.publicOutput)return in.neural&&in.identityValid&&in.publicOutputAdmitted
        ? Gate::PublicOutputEligible : Gate::WaitingForPublicOutput;
    if(!in.neural||!in.modelRecorded||!in.identityValid||!in.modelAdmitted)return Gate::WaitingForModel;
    if(!in.colourKnown)return Gate::UnverifiedColour;
    if(!in.colourActive)return Gate::ColourInactive;
    return Gate::Eligible;
}
inline const char* GateName(Gate gate) {
    switch(gate) {
    case Gate::Off:return "off";
    case Gate::WaitingForModel:return "waiting-current-model";
    case Gate::UnverifiedColour:return "colour-activity-unverified";
    case Gate::ColourInactive:return "nr-colour-inactive";
    case Gate::Unsupported:return "unsupported-path-or-encoding";
    case Gate::Eligible:return "eligible-not-proof-of-pixel-correction";
    case Gate::ModelNotApplied:return "model-application-disabled";
    case Gate::WaitingForPublicOutput:return "waiting-current-public-output";
    case Gate::PublicOutputEligible:return "public-output-eligible-model-activity-unmeasured";
    }
    return "unknown";
}
inline std::atomic<Gate> PublishedGate{Gate::WaitingForModel};
inline std::atomic<std::uint64_t> PublishedGateAt{0};
inline Gate MenuGate(Gate gate,std::uint64_t at,std::uint64_t now,bool neural,bool applyModel) {
    if(!neural)return Gate::WaitingForModel;
    if(!applyModel)return Gate::ModelNotApplied;
    return !at||now<at||now-at>2000?Gate::WaitingForModel:gate;
}
// Menu request only; neither this token nor a recorded dispatch proves capture.
// Ready is published solely after the covering queue fence and tiny on-demand
// capture-result readback. There is no recurring/per-frame CPU image readback.
inline std::atomic<std::uint32_t> CaptureRequest{0};
inline std::atomic<Status> PublishedStatus{Status::Off};
inline void RequestCapture(){CaptureRequest.fetch_add(1,std::memory_order_relaxed);PublishedStatus.store(Status::Requested);}
}
