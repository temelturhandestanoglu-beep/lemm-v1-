#pragma once
#include "NrSourceDetailLifetime.h"
#include "../backend/mochizuki_runtime/MochizukiNrControls.h"
#include <cstddef>

namespace AmdPresentExperimental {
using AmdPreSr::NrSourceDetail::FrameIdentity;

inline FrameIdentity PreparedIdentity(const MochizukiNrInfo& info, std::uintptr_t owner,
                                      std::uint64_t epoch, std::uint64_t previousFrame)
{
    if (info.struct_size < offsetof(MochizukiNrInfo, model_settings_generation) + sizeof(info.model_settings_generation) ||
        info.failed || !(info.model_identity_flags & MOCHIZUKI_NR_MODEL_RESOLVED) ||
        info.fast_frame_id <= previousFrame)
        return {};
    return {owner, epoch, info.model_generation, info.model_settings_generation, info.fast_frame_id};
}

// The caller supplies proof only after successful enqueue with OBSERVED_WORK.
inline bool AdmittedModel(const FrameIdentity& prepared,const MochizukiNrInfo* proof,std::uint64_t inputAt)
{
    return proof && proof->struct_size >= MOCHIZUKI_NR_INFO_COLOUR_BYTES && !proof->building && !proof->failed &&
        prepared.Valid(prepared.context) && PreparedIdentity(*proof,prepared.context,prepared.contextGeneration,0)==prepared &&
        proof->fast_observed_tick >= inputAt && proof->fast_real_passes > 0;
}

struct ResidualContinuity
{
    FrameIdentity accepted{};
    std::uint64_t at = 0;
    std::uint32_t passes = 0;

    bool CanBlend(const FrameIdentity& prepared, std::uint64_t now, bool guideValid, bool reset) const
    {
        return passes && guideValid && !reset && now >= at && now - at < 250 &&
               prepared.Valid(accepted.context) && prepared.contextGeneration == accepted.contextGeneration &&
               prepared.modelGeneration == accepted.modelGeneration && prepared.settingsGeneration == accepted.settingsGeneration &&
               prepared.frame > accepted.frame && prepared.frame - accepted.frame == 1;
    }

    void Commit(const FrameIdentity& prepared, const MochizukiNrInfo* proof, std::uint64_t inputAt)
    {
        *this = {};
        if (!proof || !prepared.Valid(prepared.context) ||
            PreparedIdentity(*proof, prepared.context, prepared.contextGeneration, 0) != prepared ||
            !proof->fast_real_passes || proof->fast_observed_tick < inputAt)
            return;
        accepted = prepared;
        passes = proof->fast_real_passes;
        at = inputAt;
    }
};
}
