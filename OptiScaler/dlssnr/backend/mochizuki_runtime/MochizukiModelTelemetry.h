#pragma once
#include "MochizukiNrControls.h"
#include "../../../../third_party/mochizuki/windows/src/core/nr_model_identity.hpp"
#include <atomic>
#include <cstring>
#include <mutex>

namespace DlssNr::MochizukiModel {
struct FrameSettings {
    uint64_t fastKey=0;
    uint32_t warmup=0,flags=0,passes=0,detailBits=0,colourBits=0,networkChoice=0;
    uint32_t interleavedPasses=0,interleavedPreset=0;
    bool operator==(const FrameSettings&) const = default;
};
class Telemetry {
    std::mutex mutex;
    MochizukiNrInfo value{};
    inline static std::atomic<uint64_t> nextGeneration{0};
    uint64_t controlsGeneration=0,preparedControlsGeneration=0;
    FrameSettings preparedSettings{};
    bool settingsPrepared=false;
    static void Hash(char (&out)[68],const std::string& text) {
        std::memset(out,0,sizeof out);
        if(text.size()==64) std::memcpy(out,text.data(),64);
    }
public:
    void Install(const nr::identity::LoadedModel& model,uint32_t fw,uint32_t fh,uint32_t mw,uint32_t mh,uint32_t passes) {
        std::lock_guard lock(mutex);
        value.active_model=model.kind;
        value.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED |
            (model.basePinned?uint32_t(MOCHIZUKI_NR_MODEL_BASE_PINNED):0u) |
            (model.auxiliaryPinned?uint32_t(MOCHIZUKI_NR_MODEL_AUX_PINNED):0u);
        value.model_generation=++nextGeneration;
        value.model_bytes=model.baseBytes;value.auxiliary_bytes=model.auxiliaryBytes;
        Hash(value.model_sha256,model.baseSha);Hash(value.auxiliary_sha256,model.auxiliarySha);
        value.frame_w=fw;value.frame_h=fh;value.model_w=mw;value.model_h=mh;value.max_passes=passes;
    }
    void Clear() {
        std::lock_guard lock(mutex);
        value.active_model=value.model_identity_flags=0;value.model_generation=0;value.prepared_colour_flags=0;
        value.model_bytes=value.auxiliary_bytes=0;Hash(value.model_sha256,{});Hash(value.auxiliary_sha256,{});
    }
    void Memory(uint64_t usage,uint64_t budget,uint64_t required,uint64_t tick,uint32_t flags,uint32_t reason) {
        std::lock_guard lock(mutex);
        value.memory_usage_bytes=usage;value.memory_budget_bytes=budget;value.memory_required_bytes=required;
        value.memory_observed_tick=tick;value.memory_flags=flags;value.memory_reason=reason;value.memory_retry_tick=0;
    }
    void Retry(uint64_t until,uint32_t reason) {
        std::lock_guard lock(mutex);value.memory_retry_tick=until;value.memory_reason=reason;
    }
    // SetControls takes effect on the next PrepareFrame. A later request must
    // not relabel the current job while it is waiting for GPU submission.
    void SettingsChanged() {std::lock_guard lock(mutex);++controlsGeneration;}
    void PrepareSettings(const FrameSettings& settings) {
        std::lock_guard lock(mutex);
        value.prepared_colour_flags=0; // Not valid until the exact prepared job is published.
        if(!settingsPrepared || preparedControlsGeneration!=controlsGeneration || !(settings==preparedSettings)) {
            ++value.model_settings_generation;
            preparedControlsGeneration=controlsGeneration;preparedSettings=settings;settingsPrepared=true;
        }
    }
    void PreparedColour(bool active) {
        std::lock_guard lock(mutex);value.prepared_colour_flags=active?1u:0u;
    }
    void CopyTo(MochizukiNrInfo& out) {
        std::lock_guard lock(mutex);
        // Copy only the append-only extension. Runtime frame/statistics/error
        // fields keep their existing owners; active geometry is one snapshot.
        constexpr auto start=offsetof(MochizukiNrInfo,active_model);
        std::memcpy(reinterpret_cast<char*>(&out)+start,reinterpret_cast<const char*>(&value)+start,offsetof(MochizukiNrInfo,reserved_colour)+sizeof(value.reserved_colour)-start);
        if(value.model_generation) {
            out.frame_w=value.frame_w;out.frame_h=value.frame_h;out.model_w=value.model_w;
            out.model_h=value.model_h;out.max_passes=value.max_passes;
        }
    }
};
}
