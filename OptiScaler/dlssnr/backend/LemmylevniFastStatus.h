#pragma once
#include "mochizuki_runtime/MochizukiNrControls.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_fast_frame_plan.hpp"
#include <cstddef>

namespace DlssNr::LemmylevniFastStatus {
enum class Kind { Off, Neutral, NrDisabled, ModelDisabled, Waiting, LegacyRuntime, SettingsPending, Unavailable, Submitted };
struct View { Kind kind; uint32_t reason = MOCHIZUKI_NR_FAST_NONE; };
inline bool HasTelemetry(const MochizukiNrInfo& info) {
    return info.struct_size >= offsetof(MochizukiNrInfo, fast_observed_tick) + sizeof info.fast_observed_tick;
}
inline View Evaluate(const nr::lemmy_fast::Settings& requested, const MochizukiNrInfo* info,
                     bool nrEnabled, bool modelApplied, uint64_t now) {
    if (!requested.on) return {Kind::Off};
    if (!nr::lemmy_fast::active(requested)) return {Kind::Neutral};
    if (!nrEnabled) return {Kind::NrDisabled};
    if (!modelApplied) return {Kind::ModelDisabled};
    if (!info) return {Kind::Waiting, MOCHIZUKI_NR_FAST_WAITING_FRAME};
    if (info->failed) return {Kind::Unavailable, MOCHIZUKI_NR_FAST_SESSION_FAILED};
    if (!HasTelemetry(*info)) return {Kind::LegacyRuntime};
    if (info->building) return {Kind::Waiting, MOCHIZUKI_NR_FAST_NETWORK_BUILDING};
    if (!info->fast_observed_tick || now < info->fast_observed_tick || now - info->fast_observed_tick > 1500)
        return {Kind::Waiting, MOCHIZUKI_NR_FAST_STALE};
    if (!info->fast_settings_key) {
        if (info->fast_state == MOCHIZUKI_NR_FAST_UNAVAILABLE) return {Kind::Unavailable, info->fast_reason};
        return {info->fast_reason == MOCHIZUKI_NR_FAST_SETTINGS_CHANGED ? Kind::SettingsPending : Kind::Waiting,
                info->fast_reason};
    }
    if (info->fast_settings_key != nr::lemmy_fast::settings_key(requested))
        return {Kind::SettingsPending, MOCHIZUKI_NR_FAST_SETTINGS_CHANGED};
    if (info->fast_state == MOCHIZUKI_NR_FAST_SUBMITTED && info->fast_real_passes && info->fast_requested_passes)
        return {Kind::Submitted};
    if (info->fast_state == MOCHIZUKI_NR_FAST_UNAVAILABLE) return {Kind::Unavailable, info->fast_reason};
    return {Kind::Waiting, info->fast_reason};
}
} // namespace DlssNr::LemmylevniFastStatus
