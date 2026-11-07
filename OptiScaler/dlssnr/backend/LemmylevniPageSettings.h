#pragma once
#include "LemmylevniControls.h"

namespace DlssNr::LemmylevniControls
{
inline Options PageDefaults()
{
    Options options;
    options.model = 1;
    options.fast.on = true;
    options.fast.passes = 2.f;
    options.fast.match = true;
    options.fast.halo_guard = 1.f;
    options.fast.glow_guard = 1.f;
    options.warmup = 0;
    return options;
}
// Keep the host's model flags unchanged if saving the runtime settings fails.
// The existing settings adapter owns the file operations; this orders the two
// adapters and only updates the local preview after both have been reset.
template<class Persist, class ResetHost>
bool ResetPage(Options& options, Persist persist, ResetHost resetHost)
{
    const auto defaults = PageDefaults();
    if (!persist(defaults)) return false;
    resetHost();
    options = defaults;
    return true;
}
} // namespace DlssNr::LemmylevniControls
