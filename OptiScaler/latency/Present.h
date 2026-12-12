#pragma once
#include "Trace.h"
#include <dxgi1_6.h>

namespace LemmyTrace
{
// Sample the DXGI counters sparsely. They do not describe the driver's internal GPU queue.
inline void sample(IDXGISwapChain* chain)
{
    static thread_local unsigned turn = 0;
    if ((turn++ & 31u) != 0)
        return;
    DXGI_FRAME_STATISTICS stats {};
    UINT submitted = 0;
    if (chain->GetFrameStatistics(&stats) == S_OK && chain->GetLastPresentCount(&submitted) == S_OK &&
        stats.PresentCount && submitted >= stats.PresentCount)
        event(30, submitted, stats.PresentCount);
    else
        event(30);
}

inline bool requestVrr(UINT interval, UINT flags, bool forced, bool tearing, bool exclusive,
                       const DXGI_SWAP_CHAIN_DESC& desc)
{
    return (mode.load() & 4u) && interval == 1 && !forced && tearing && !exclusive && desc.Windowed &&
           (desc.Flags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) && !(flags & DXGI_PRESENT_TEST);
}

inline void presented(HRESULT result, bool requested)
{
    if (requested && FAILED(result))
    {
        event(31, static_cast<UINT>(result));
        mode.store(endpoint()(90, 1, 0) ? 0u : 1u);
    }
}
} // namespace LemmyTrace
