#pragma once
#include <cstdint>
#include <cstddef>
#include "MochizukiNrControls.h"
namespace MochizukiColour {
// Only the prepared job's actually served pass count is relevant. RenoDX has
// independent strengths; the generic native slider cannot disable this route.
inline bool Active(bool applied,bool renodx,std::uint32_t passes,float nativeStrength,
                   float first,const float later[3]) {
    if(!applied)return false;
    if(!renodx)return nativeStrength>0.f;
    if(passes&&first>0.f)return true;
    for(std::uint32_t p=1;p<passes;++p)if(later[p<3?p-1:2]>0.f)return true;
    return false;
}
inline bool Admitted(const MochizukiNrInfo* info,std::uint64_t frame,std::uint64_t model,std::uint64_t settings) {
    return info&&info->struct_size>=offsetof(MochizukiNrInfo,prepared_colour_flags)+sizeof(info->prepared_colour_flags)&&
        !info->failed&&info->fast_frame_id==frame&&frame&&info->fast_real_passes>0&&
        info->model_generation==model&&model&&info->model_settings_generation==settings&&settings&&
        (info->prepared_colour_flags&1u)!=0;
}
}
