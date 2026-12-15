#pragma once
#include "states.h"

// Each group has distinct VS/PS programs in each bank. The root, layout
// and four fixed-function permutations are identical across banks.
inline void make_paired(Case& out, unsigned index, unsigned slot, ID3D12Device* device) {
#if defined(LAB_TRIO) || defined(LAB_PHASE5)
    constexpr unsigned limit=96;
#else
    constexpr unsigned limit=64;
#endif
    if (index>=limit || slot>=4) throw std::runtime_error("paired index");
    constexpr unsigned states[]{0,5,10,15};
    make_state(out,static_cast<int>(index%8),states[slot],device);
    const std::string suffix="6_ext"+std::to_string(index)+".bin";
    out.vs=load_shader_blob("vs"+suffix);
    out.ps=load_shader_blob("ps"+suffix);
    out.g.VS={out.vs.data(),out.vs.size()};
    out.g.PS={out.ps.data(),out.ps.size()};
}
