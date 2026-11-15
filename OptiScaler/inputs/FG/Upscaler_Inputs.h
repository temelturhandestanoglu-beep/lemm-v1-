#pragma once
#include "SysUtils.h"
#include <NVNGX_Parameter.h>
#include <upscalers/IFeature.h>
#include <framegen/IFGFeature.h>

namespace UpscalerInputs
{
struct CameraValues
{
    float cameraNear = 0.0f;
    float cameraFar = 0.0f;
    float cameraVFov = 0.0f;
    float meterFactor = 0.0f;
};

// Also updates State::lastFsrCameraNear/Far
CameraValues GetCameraValues(const NVSDK_NGX_Parameter& parameters, IFeature* feature);
FG_Constants GetFGConstants(IFeature* feature);

// UpscaleStart precedes Evaluate. The NGX subrects describe the current frame
// even when the feature still holds the previous frame's render dimensions.
template<class Resource>
bool ReadCurrentFrameRegion(Resource& resource, const NVSDK_NGX_Parameter& parameters, IFeature* feature, bool depth)
{
    const bool lowResolution = depth || feature->LowResMV();
    resource.width = lowResolution ? feature->RenderWidth() : feature->TargetWidth();
    resource.height = lowResolution ? feature->RenderHeight() : feature->TargetHeight();
    if (lowResolution)
    {
        unsigned int width = 0, height = 0;
        const bool haveWidth = parameters.Get(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width, &width) == NVSDK_NGX_Result_Success;
        const bool haveHeight = parameters.Get(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height, &height) == NVSDK_NGX_Result_Success;
        if (haveWidth != haveHeight || (haveWidth && (width == 0 || height == 0)))
            return false;
        if (haveWidth)
        {
            resource.width = width;
            resource.height = height;
        }
    }
    parameters.Get(depth ? NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X
                         : NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X, &resource.left);
    parameters.Get(depth ? NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y
                         : NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y, &resource.top);
    return true;
}
} // namespace UpscalerInputs
