#pragma once
#include <nvsdk_ngx.h>
namespace DanielFgCapabilityPolicy
{
inline void Unavailable(NVSDK_NGX_Parameter* p, NVSDK_NGX_Result result)
{
    if (!p) return;
    p->Set("FrameGeneration.Available", 0);
    p->Set("FrameInterpolation.Available", 0);
    p->Set("FrameGeneration.FeatureInitResult", static_cast<int>(result));
    p->Set("FrameInterpolation.FeatureInitResult", static_cast<int>(result));
    p->Set("DLSSG.MultiFrameCountMax", 0);
    p->Set("DLSSG.GetCurrentSettingsCallback", static_cast<void*>(nullptr));
    p->Set("DLSSG.EstimateVRAMCallback", static_cast<void*>(nullptr));
}
// Existing SR/RR fields stay owned by Opti. Never let the generic replacement
// defaults advertise 2x when Daniel/model/bootstrap is unavailable.
template<class Populate> NVSDK_NGX_Result Publish(NVSDK_NGX_Parameter* p, bool dx12, Populate populate)
{
    if (!p) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    if (!dx12)
    {
        Unavailable(p, NVSDK_NGX_Result_FAIL_FeatureNotSupported);
        return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
    }
    const auto result = populate(p);
    if (result != NVSDK_NGX_Result_Success) Unavailable(p, result);
    else
        // Pre3 reports FrameInterpolation.FeatureInitResult but omits this
        // alias. This describes successful adapter initialization, not GPU
        // completion; an earlier unavailable query must not remain cached.
        p->Set("FrameGeneration.FeatureInitResult", static_cast<int>(result));
    return result;
}
}

