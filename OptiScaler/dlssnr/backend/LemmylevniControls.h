#pragma once
#include "LemmylevniModelChoice.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_fast.hpp"

namespace DlssNr::LemmylevniControls
{
struct Options
{
    nr::fast::Settings fast;
    int model = 0; // Small, EXPERIMENTAL, original 310.8, original INT4 Mixed
    int warmup = 0;
};
Options Read();
bool Write(const Options& options);
bool WriteChanges(const Options& options, const Options& baseline);
bool OriginalModelInstalled();
bool Int4ModelInstalled();
} // namespace DlssNr::LemmylevniControls
