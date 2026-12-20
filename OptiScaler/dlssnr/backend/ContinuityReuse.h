#pragma once
#include "../../../third_party/mochizuki/windows/src/core/nr_frame_reuse_policy.hpp"

namespace DlssNr::Continuity
{
// Pre-SR never has delayed guides. The single Fast option owns its own two slots:
// a saved forward reuse preference can be dormant, but no FR stage may run with it.
// PrepareFrame verifies the actual pair, its last input and the absence of a reuse stage.
template <class Policy> bool ReuseAllowed(Policy& policy)
{
    if (!policy.MochizukiFrameReuse.value_or_default())
        return true;
    const auto mode = policy.MochizukiFrameReuseMode.value_or_default();
    if (policy.MochizukiRenoPassesMode.value_or_default() == 1)
        return ::nr::frame_reuse::mode_uni(mode);
    return ::nr::frame_reuse::bridge_allows(mode, false, policy.MochizukiRenoPasses.value_or_default(), false, false);
}
} // namespace DlssNr::Continuity
