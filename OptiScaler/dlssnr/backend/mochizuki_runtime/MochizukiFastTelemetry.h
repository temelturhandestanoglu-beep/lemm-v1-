#pragma once
#include "MochizukiNrControls.h"
#include "../../../../third_party/mochizuki/windows/src/core/nr_fast_frame_plan.hpp"
#include <mutex>

namespace DlssNr::MochizukiFast {
// One instance per session. Generation checks reject late callbacks from an
// earlier PrepareFrame, cancelled job or invalidated session. No global status
// participates in recording or in this snapshot.
class Telemetry {
    struct Snapshot {
        uint32_t state = MOCHIZUKI_NR_FAST_UNKNOWN, reason = MOCHIZUKI_NR_FAST_WAITING_FRAME;
        uint32_t requested = 0, real = 0;
        uint64_t key = 0, frame = 0, tick = 0;
    } value;
    std::mutex mutex;
    uint64_t generation = 0;
    static uint32_t RequestState(const nr::fast::Settings& s) {
        return !s.on ? MOCHIZUKI_NR_FAST_DISABLED : !nr::fast::active(s) ? MOCHIZUKI_NR_FAST_NEUTRAL
                                                                                  : MOCHIZUKI_NR_FAST_WAITING;
    }
public:
    uint64_t Begin(uint64_t tick, uint64_t frame) {
        std::lock_guard lock(mutex);
        value = {}; value.state = MOCHIZUKI_NR_FAST_WAITING; value.reason = MOCHIZUKI_NR_FAST_PREPARING;
        value.tick = tick; value.frame = frame;
        return ++generation;
    }
    void Request(uint64_t attempt, const nr::fast::Settings& settings) {
        std::lock_guard lock(mutex); if (attempt != generation) return;
        value.key = nr::fast::settings_key(settings); value.state = RequestState(settings);
    }
    void Prepared(uint64_t attempt, const nr::fast::FramePlan& plan, uint64_t tick) {
        std::lock_guard lock(mutex); if (attempt != generation) return;
        value.key = nr::fast::settings_key(plan.requested); value.requested = plan.requested_passes;
        value.real = 0; value.tick = tick; value.state = RequestState(plan.requested);
        value.reason = MOCHIZUKI_NR_FAST_NOT_SUBMITTED;
        if (nr::fast::active(plan.requested) && !plan.admitted) {
            value.state = MOCHIZUKI_NR_FAST_UNAVAILABLE; value.reason = MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE;
        }
    }
    void Wait(uint64_t attempt, uint32_t reason, uint64_t tick) {
        std::lock_guard lock(mutex); if (attempt != generation) return;
        value.real = 0; value.tick = tick; value.reason = reason;
        if (value.state != MOCHIZUKI_NR_FAST_DISABLED && value.state != MOCHIZUKI_NR_FAST_NEUTRAL)
            value.state = MOCHIZUKI_NR_FAST_WAITING;
    }
    void Block(uint64_t attempt, uint32_t reason, uint64_t tick) {
        std::lock_guard lock(mutex); if (attempt != generation) return;
        value.real = 0; value.tick = tick; value.reason = reason;
        if (value.state != MOCHIZUKI_NR_FAST_DISABLED && value.state != MOCHIZUKI_NR_FAST_NEUTRAL)
            value.state = MOCHIZUKI_NR_FAST_UNAVAILABLE;
    }
    // observedPasses is the applied output's actual network-loop count, never
    // FramePlan/Controls passes or warmup dispatches. submitted is successful
    // vkQueueSubmit plus the ordered consumer wait, not completion.
    void Submitted(uint64_t attempt, const nr::fast::FramePlan& plan, uint32_t observedPasses, uint64_t tick, bool submitted) {
        std::lock_guard lock(mutex); if (attempt != generation) return;
        value.key = nr::fast::settings_key(plan.requested); value.requested = plan.requested_passes;
        value.tick = tick; value.real = submitted ? observedPasses : 0; value.state = RequestState(plan.requested);
        value.reason = MOCHIZUKI_NR_FAST_NONE;
        if (!nr::fast::active(plan.requested)) return;
        if (submitted && observedPasses && plan.recorded()) value.state = MOCHIZUKI_NR_FAST_SUBMITTED;
        else {
            value.state = MOCHIZUKI_NR_FAST_UNAVAILABLE;
            value.reason = !submitted ? MOCHIZUKI_NR_FAST_NOT_SUBMITTED :
                           !plan.admitted ? MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE : MOCHIZUKI_NR_FAST_NOT_RECORDED;
        }
    }
    void Invalidate(uint32_t reason, uint64_t tick) {
        std::lock_guard lock(mutex); ++generation; value = {};
        value.state = reason == MOCHIZUKI_NR_FAST_SETTINGS_CHANGED || reason == MOCHIZUKI_NR_FAST_WAITING_FRAME
            ? MOCHIZUKI_NR_FAST_WAITING : MOCHIZUKI_NR_FAST_UNAVAILABLE;
        value.reason = reason; value.tick = tick;
    }
    // A failed PrepareFrame may already have a precise reason (build/format/
    // resources). Only replace the generic "preparing" marker on an early exit.
    void PreparationFailed(uint64_t attempt, uint32_t reason, uint64_t tick) {
        std::lock_guard lock(mutex); if (attempt != generation || value.reason != MOCHIZUKI_NR_FAST_PREPARING) return;
        value.real = 0; value.tick = tick; value.reason = reason;
        if (value.state != MOCHIZUKI_NR_FAST_DISABLED && value.state != MOCHIZUKI_NR_FAST_NEUTRAL)
            value.state = MOCHIZUKI_NR_FAST_UNAVAILABLE;
    }
    void CopyTo(MochizukiNrInfo& info) {
        std::lock_guard lock(mutex);
        info.fast_state = value.state; info.fast_reason = value.reason;
        info.fast_requested_passes = value.requested; info.fast_real_passes = value.real;
        info.fast_settings_key = value.key; info.fast_frame_id = value.frame; info.fast_observed_tick = value.tick;
    }
};
} // namespace DlssNr::MochizukiFast
