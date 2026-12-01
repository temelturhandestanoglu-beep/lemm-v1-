#pragma once
// Lemmylevni 1.1.6 G4: where the presenting thread is when the STALL watchdog fires. Reads only atomics: the
// in-process phase from HostProgress scopes and the D3D11 bridge snapshot. Diagnostics only; it fixes no stall.
#include "BridgeStall116.h"
#include "HostProgress.h"
#include <cstdint>
#include <format>
#include <string>

namespace Lemmylevni::Diagnostics::StallPhase
{
// " phase=<name> phaseAge=<s> thread=<id>", then " bridgeFallbacks=.. lastBridgeStep=.. copyPoisoned=.." when a
// D3D11 bridge exists. nowMs is on HostProgress::Now()'s clock.
inline std::string Suffix(std::uint64_t nowMs)
{
    namespace HP = Lemmylevni::Diagnostics::HostProgress;
    const auto phase = static_cast<HP::Phase>(HP::localPhase.load(std::memory_order_acquire));
    const auto at = HP::localPhaseAtMs.load(std::memory_order_relaxed);
    const auto thread = HP::localThread.load(std::memory_order_relaxed);
    const std::string age =
        at && nowMs >= at ? std::format("{:.1f}", static_cast<double>(nowMs - at) / 1000.0) : std::string("n/a");
    return std::format(" phase={} phaseAge={} thread={}", HP::Name(phase), age, thread) +
           Lemmylevni::BridgeStall::Suffix();
}
} // namespace Lemmylevni::Diagnostics::StallPhase
