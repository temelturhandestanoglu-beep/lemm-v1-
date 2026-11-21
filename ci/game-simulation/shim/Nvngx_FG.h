#pragma once
#include <nvsdk_ngx.h>
namespace Nvngx_FG {
inline NVSDK_NGX_Result D3D12_GetCurrentSettings(NVSDK_NGX_Handle*, NVSDK_NGX_Parameter*) {
    return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
}
}
