#pragma once

#include <telemetry/PresentationObservation.h>

namespace Lemmylevni::Telemetry::Presentation::Adapter
{
// These values are from PresentData/PresentEventEnums.hpp at PresentMonRevision,
// NOT Provider/PresentMonProvider.h's different wire enum. The Windows target
// static_asserts them against the real dependency. A template also permits CPU
// tests of this exact adapter without counterfeit Windows/ETW libraries.
inline FrameKind Kind(std::uint32_t value)
{
    switch (value)
    {
    case 2: return FrameKind::Original;
    case 3: return FrameKind::Repeated;
    case 50: return FrameKind::XeFG;
    case 100: return FrameKind::OtherGenerated;
    default: return FrameKind::Unknown; // Includes both NotSet and Unspecified.
    }
}

template<class PresentEvent>
bool Convert(const PresentEvent& p, const SourceIdentity& selected, Observation& out)
{
    if (!ValidSource(selected, true) || p.ProcessId != selected.processId ||
        p.SwapChainAddress != selected.swapChain || (selected.hwnd && p.Hwnd && p.Hwnd != selected.hwnd)) return false;
    // Only DXGI's Runtime=1 uses DXGI_PRESENT_TEST=1. Do not apply that meaning
    // to a D3D9/other runtime's flags.
    if (static_cast<std::uint32_t>(p.Runtime) == 1 && (p.PresentFlags & 1u)) return false;
    out = {};
    out.source = selected; out.presentStartQpc = p.PresentStartTime;
    out.threadId = p.ThreadId; out.frameId = p.FrameId;
    out.failed = p.PresentFailed ? 1u : 0u; out.lost = p.IsLost ? 1u : 0u;
    const auto result = static_cast<std::uint32_t>(p.FinalState);
    out.finalState = result == 1 ? FinalState::Presented : result == 2 ? FinalState::Discarded : FinalState::Unknown;
    out.inputSampleQpc = p.AppInputSample.first;
    out.instrumentedStartQpc = p.AppSleepEndTime ? p.AppSleepEndTime : p.AppSimStartTime;
    out.truncated = p.Displayed.size() > MaxDisplayPoints ? 1u : 0u;
    out.displayCount = static_cast<std::uint32_t>(std::min(p.Displayed.size(), MaxDisplayPoints));
    for (std::uint32_t i = 0; i < out.displayCount; ++i)
    {
        const auto& point = p.Displayed[i];
        out.displays[i] = { point.second, Kind(static_cast<std::uint32_t>(point.first)), 0 };
        if (!p.DisplayedViaFlipFrameType && out.displays[i].kind != FrameKind::Unknown)
            out.hasFrameId = 1;
    }
    // A logical frame id is correlation metadata, not proof of group closure.
    return true;
}
} // namespace Lemmylevni::Telemetry::Presentation::Adapter
