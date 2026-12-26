#pragma once
#include "nr_renodx.hpp"
// Lab only. For an explicit request at precisely 1.00, run pass 1 each frame.
// A change into or out of this path is a method change. Never edit saved settings.
namespace study {
using nr::renodx::Settings;
inline Settings direct(Settings s, bool requested){
    if(requested && s.nr_enabled && s.passes_mode==1 && s.fast_method==0 &&
       s.fast_interleaved_passes==2 && s.fast_interleaved_preset==2 &&
       s.fast_sade==3 && s.fast_strength==1.f){
        s.passes_mode=0; s.passes=1; s.fast_sade=0;
        s.frame_reuse=false;
    }
    return s;
}
}
