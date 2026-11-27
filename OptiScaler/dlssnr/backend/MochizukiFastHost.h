#pragma once
#include "mochizuki_runtime/MochizukiNrControls.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_lemmy_fast.hpp"
#include <atomic>
namespace DlssNr::MochizukiFastHost {
// Host loader's exact selected DLL features. Unknown before the first runtime load.
inline std::atomic<uint32_t> features{0};
inline std::atomic<bool> known{false};
inline bool Unsupported(const nr::lemmy_fast::Settings& s, uint32_t value) {
    return nr::lemmy_fast::single_result(s) && !(value & MOCHIZUKI_NR_FEATURE_FAST_SINGLE);
}
}
