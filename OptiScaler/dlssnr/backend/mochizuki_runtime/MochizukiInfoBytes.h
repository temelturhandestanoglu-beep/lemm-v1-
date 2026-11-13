#pragma once
#include "MochizukiNrControls.h"
#include <cstddef>
namespace MochizukiInfo {
inline size_t Bytes(size_t size)
{
    constexpr size_t ends[] = {
        offsetof(MochizukiNrInfo, interleaved_flags) + sizeof(MochizukiNrInfo::interleaved_flags),
        offsetof(MochizukiNrInfo, interleaved_preset) + sizeof(MochizukiNrInfo::interleaved_preset),
        offsetof(MochizukiNrInfo, interleaved_requested_passes) + sizeof(MochizukiNrInfo::interleaved_requested_passes),
        offsetof(MochizukiNrInfo, interleaved_state) + sizeof(MochizukiNrInfo::interleaved_state),
        offsetof(MochizukiNrInfo, reserved_completion) + sizeof(MochizukiNrInfo::reserved_completion),
        offsetof(MochizukiNrInfo, completed_reset_mask) + sizeof(MochizukiNrInfo::completed_reset_mask),
        offsetof(MochizukiNrInfo, completed_settings_generation) + sizeof(MochizukiNrInfo::completed_settings_generation),
        offsetof(MochizukiNrInfo, completed_model_generation) + sizeof(MochizukiNrInfo::completed_model_generation),
        offsetof(MochizukiNrInfo, completed_observed_tick) + sizeof(MochizukiNrInfo::completed_observed_tick),
        offsetof(MochizukiNrInfo, completed_serial) + sizeof(MochizukiNrInfo::completed_serial),
        offsetof(MochizukiNrInfo, completed_frame) + sizeof(MochizukiNrInfo::completed_frame),
        offsetof(MochizukiNrInfo, completed_job) + sizeof(MochizukiNrInfo::completed_job),
        offsetof(MochizukiNrInfo, completed_session) + sizeof(MochizukiNrInfo::completed_session),
        offsetof(MochizukiNrInfo, prepared_settings_generation) + sizeof(MochizukiNrInfo::prepared_settings_generation),
        offsetof(MochizukiNrInfo, prepared_model_generation) + sizeof(MochizukiNrInfo::prepared_model_generation),
        offsetof(MochizukiNrInfo, prepared_frame) + sizeof(MochizukiNrInfo::prepared_frame),
        offsetof(MochizukiNrInfo, prepared_job) + sizeof(MochizukiNrInfo::prepared_job),
        offsetof(MochizukiNrInfo, prepared_session) + sizeof(MochizukiNrInfo::prepared_session),
        offsetof(MochizukiNrInfo, prepared_reset_mask) + sizeof(MochizukiNrInfo::prepared_reset_mask),
        offsetof(MochizukiNrInfo, completion_flags) + sizeof(MochizukiNrInfo::completion_flags),

        offsetof(MochizukiNrInfo, timing_bridge_ms) + sizeof(MochizukiNrInfo::timing_bridge_ms),
        offsetof(MochizukiNrInfo, timing_stage_ms) + sizeof(MochizukiNrInfo::timing_stage_ms),
        offsetof(MochizukiNrInfo, timing_completed_serial) + sizeof(MochizukiNrInfo::timing_completed_serial),
        offsetof(MochizukiNrInfo, timing_height) + sizeof(MochizukiNrInfo::timing_height),
        offsetof(MochizukiNrInfo, timing_width) + sizeof(MochizukiNrInfo::timing_width),
        offsetof(MochizukiNrInfo, timing_settings_generation) + sizeof(MochizukiNrInfo::timing_settings_generation),
        offsetof(MochizukiNrInfo, timing_model_generation) + sizeof(MochizukiNrInfo::timing_model_generation),
        offsetof(MochizukiNrInfo, timing_frame) + sizeof(MochizukiNrInfo::timing_frame),
        offsetof(MochizukiNrInfo, timing_job) + sizeof(MochizukiNrInfo::timing_job),
        offsetof(MochizukiNrInfo, timing_session) + sizeof(MochizukiNrInfo::timing_session),
        offsetof(MochizukiNrInfo, bridge_ms_p95) + sizeof(MochizukiNrInfo::bridge_ms_p95),
        offsetof(MochizukiNrInfo, bridge_ms_median) + sizeof(MochizukiNrInfo::bridge_ms_median),
        offsetof(MochizukiNrInfo, stage_ms_p95) + sizeof(MochizukiNrInfo::stage_ms_p95),
        offsetof(MochizukiNrInfo, stage_ms_median) + sizeof(MochizukiNrInfo::stage_ms_median),
        offsetof(MochizukiNrInfo, timing_class) + sizeof(MochizukiNrInfo::timing_class),
        offsetof(MochizukiNrInfo, timing_dispatches) + sizeof(MochizukiNrInfo::timing_dispatches),
        offsetof(MochizukiNrInfo, timing_passes) + sizeof(MochizukiNrInfo::timing_passes),
        offsetof(MochizukiNrInfo, bridge_samples) + sizeof(MochizukiNrInfo::bridge_samples),
        offsetof(MochizukiNrInfo, stage_samples) + sizeof(MochizukiNrInfo::stage_samples),
        offsetof(MochizukiNrInfo, timing_flags) + sizeof(MochizukiNrInfo::timing_flags),

        offsetof(MochizukiNrInfo, reserved_colour) + sizeof(MochizukiNrInfo::reserved_colour),
        offsetof(MochizukiNrInfo, prepared_colour_flags) + sizeof(MochizukiNrInfo::prepared_colour_flags),
        offsetof(MochizukiNrInfo, model_settings_generation) + sizeof(MochizukiNrInfo::model_settings_generation),
        offsetof(MochizukiNrInfo, memory_retry_tick) + sizeof(MochizukiNrInfo::memory_retry_tick),
        offsetof(MochizukiNrInfo, memory_retry_tick),
        offsetof(MochizukiNrInfo, memory_observed_tick),
        offsetof(MochizukiNrInfo, memory_required_bytes),
        offsetof(MochizukiNrInfo, memory_budget_bytes),
        offsetof(MochizukiNrInfo, memory_usage_bytes),
        offsetof(MochizukiNrInfo, memory_reason),
        offsetof(MochizukiNrInfo, memory_flags),
        offsetof(MochizukiNrInfo, auxiliary_sha256),
        offsetof(MochizukiNrInfo, model_sha256),
        offsetof(MochizukiNrInfo, auxiliary_bytes),
        offsetof(MochizukiNrInfo, model_bytes),
        offsetof(MochizukiNrInfo, model_generation),
        offsetof(MochizukiNrInfo, model_identity_flags),
        offsetof(MochizukiNrInfo, fast_observed_tick) + sizeof(MochizukiNrInfo::fast_observed_tick),
        offsetof(MochizukiNrInfo, fast_observed_tick),
        offsetof(MochizukiNrInfo, fast_frame_id),
        offsetof(MochizukiNrInfo, fast_settings_key),
        offsetof(MochizukiNrInfo, fast_real_passes),
        offsetof(MochizukiNrInfo, fast_requested_passes),
        offsetof(MochizukiNrInfo, fast_reason),
        offsetof(MochizukiNrInfo, network) + sizeof(MochizukiNrInfo::network), // the last field
        offsetof(MochizukiNrInfo, network),
        offsetof(MochizukiNrInfo, renodx_effective),
        offsetof(MochizukiNrInfo, build_stage),
        offsetof(MochizukiNrInfo, white_point) + sizeof(MochizukiNrInfo::white_point),
        offsetof(MochizukiNrInfo, white_point),
        offsetof(MochizukiNrInfo, preprocess_ev),
        offsetof(MochizukiNrInfo, network_dispatches),
        offsetof(MochizukiNrInfo, last_error),
        offsetof(MochizukiNrInfo, failed),
        offsetof(MochizukiNrInfo, history_consumed_pct),
        offsetof(MochizukiNrInfo, frames),
    };
    for (const size_t end : ends)
        if (size >= end)
            return end;
    return size & ~size_t(3); // below frames every field is 4 bytes
}

}
