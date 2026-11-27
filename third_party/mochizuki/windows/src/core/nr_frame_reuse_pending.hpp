#pragma once
#include "nr_gpu_completion.hpp"

namespace nr::frame_reuse {
// Only the tail's owner may call this, after admission has stopped and recording callbacks have left.
// A tail not inserted into any primary may be reset. Its ticket remains parent-dependent: cancelling the
// second half is not completion of the first half, and an inherited submission receipt is not discarded.
template<class Reset>
bool discard_unexecuted_tail(bool& executed, const nr::gpu::Ticket& ticket, Reset reset) {
    if (executed || !ticket || !reset()) return false;
    ticket->seal();
    executed = true;
    return true;
}
}
