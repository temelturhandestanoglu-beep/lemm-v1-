#pragma once
#include "../telemetry/LemmylevniMeasure.h"

namespace Lemmylevni::StatusLine {
struct State {
    bool initialized=false;
    double previousMs=0;
    std::uint64_t previousLate=0,previousNrSkipped=0;
    std::uint64_t latePerSecond=0,nrSkippedPerSecond=0;
};

// The caller owns one sampling state; formatting has no ImGui dependency.
inline std::string Format(State& state,bool enabled,double nowMs,bool hasSnapshot,
                          bool usingF5,bool legacyEngine,bool mfgEligible) {
    if(!enabled){state={};return {};}
    const auto total=[](Measure::Counter counter){
        return Measure::Totals[static_cast<std::size_t>(counter)].load(std::memory_order_relaxed);
    };
    const auto late=total(Measure::Counter::F5CutLate);
    const auto skipped=total(Measure::Counter::NrCapSkip)+total(Measure::Counter::NrQueueBusy);
    if(!state.initialized || nowMs<state.previousMs){
        state={true,nowMs,late,skipped,0,0};
    } else if(nowMs-state.previousMs>=1000.0){
        state.latePerSecond=late-state.previousLate;
        state.nrSkippedPerSecond=skipped-state.previousNrSkipped;
        state.previousMs=nowMs;
        state.previousLate=late;
        state.previousNrSkipped=skipped;
    }
    const char* motion=!hasSnapshot?"Oyun":usingF5?"F5":legacyEngine?"Legacy":"Oyun";
    return std::string("Hareket: ")+motion+" | MFG uygun: "+(hasSnapshot&&mfgEligible?"evet":"hayır")+
        " | Geç kesme/sn: "+std::to_string(state.latePerSecond)+
        " | NR atlanan/sn: "+std::to_string(state.nrSkippedPerSecond);
}
}
