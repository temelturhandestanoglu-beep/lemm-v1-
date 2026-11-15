#pragma once
#include <telemetry/MfgTelemetry.h>
#include <cstdio>
#include <string>
namespace Lemmylevni::UI
{
inline std::string XeFgRateText(const Telemetry::Snapshot& snapshot, Telemetry::Route route)
{
    if (!snapshot.enabled) return "XeFG FPS: Ölçülemedi (telemetri kapalı)";
    const auto value=[](Telemetry::Metric metric) {
        if (!metric.known) return std::string("Ölçülemedi");
        char buffer[64];std::snprintf(buffer,sizeof buffer,"%.1f FPS",metric.value);
        return std::string(buffer);
    };
    // No reference to requested/accepted/capacity: these are not frame counts.
    // Child/host counters see only source frames admitted into the SDK route.
    // Bypassed game frames are absent, so this is not the game's true FPS.
    const char* source = route == Telemetry::Route::Native ? "Oyun FPS: " : "SDK giriş hızı: ";
    return source + value(snapshot.gameFps) + " | SDK kuyruğu: " + value(snapshot.sdkQueuedFps);
}
} // namespace Lemmylevni::UI
