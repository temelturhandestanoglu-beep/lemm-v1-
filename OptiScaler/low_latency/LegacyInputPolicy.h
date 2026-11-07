#pragma once
namespace LegacyLatency {
// A local producer is never a game SDK registration. Only the native FFX
// bridge may coexist with AntiLag2 calls that explicitly carry no frame IDs.
// A real OptiScaler/Streamline, Reflex, XeLL or UE registration still owns IDs.
inline bool OwnsTimeline(bool nativeFfx, bool localContext,
                         bool antiLag2, bool noFrameId) {
    return !localContext && !(nativeFfx && antiLag2 && noFrameId);
}
}
