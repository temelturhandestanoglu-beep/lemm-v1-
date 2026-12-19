#pragma once
#include "../../../third_party/mochizuki/windows/src/core/nr_frame_reuse_policy.hpp"

namespace DlssNr::Continuity
{
// Match RenoDX stack_passes and the menu numbering (Interleaved is remapped to zero by the runtime).
// Pre-SR never has delayed guides. The runtime separately requires a matching, already-live stage.
template <class Policy> bool ReuseAllowed(Policy& policy)
{
    if (!policy.MochizukiFrameReuse.value_or_default())
        return true;
    const bool fast = policy.MochizukiRenoPassesMode.value_or_default() == 1;
    return ::nr::frame_reuse::bridge_allows(policy.MochizukiFrameReuseMode.value_or_default(), false,
                                            fast ? 1u : policy.MochizukiRenoPasses.value_or_default(),
                                            fast && policy.MochizukiRenoFastMethod.value_or_default() == 4, false);
}
} // namespace DlssNr::Continuity
