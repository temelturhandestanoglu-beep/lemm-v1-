#pragma once
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <locale>
#include <sstream>
#include <string>
#include <string_view>

namespace DanielRuntime::Shared
{
struct Selection { bool nr = false, fg = false; };
struct NrSettings
{
    unsigned passes = 1;
    std::string quality = "fast";
    float structure = 1, tone = 0;
    bool operator==(const NrSettings&) const = default;
};
inline Selection Enable(Selection requested, bool hostSupportsNr, bool nrAsset, bool fgAsset)
{
    return { requested.nr && hostSupportsNr && nrAsset, requested.fg && fgAsset };
}
inline NrSettings Normalize(NrSettings settings)
{
    settings.passes = std::clamp(settings.passes, 1u, 3u);
    for (auto& c : settings.quality) if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (settings.quality != "reference" && settings.quality != "fast" && settings.quality != "superfast")
        settings.quality = "fast";
    settings.structure = std::isfinite(settings.structure) ? std::clamp(settings.structure, 0.f, 2.f) : 1.f;
    settings.tone = std::isfinite(settings.tone) ? std::clamp(settings.tone, 0.f, 2.f) : 0.f;
    return settings;
}
inline std::string GameSettings(Selection enabled, NrSettings raw)
{
    const auto nr = Normalize(std::move(raw));
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << "[Enhancement]\r\nProvider=" << (enabled.nr ? "DLSS-NR" : "Off") << "\r\n";
    if (enabled.nr) out << "Position=Pre-upscale\r\n";
    out << "[Upscaling]\r\nProvider=Passthrough\r\n"
           "[RayReconstruction]\r\nProvider=Passthrough\r\n"
           "[FrameGeneration]\r\nProvider=" << (enabled.fg ? "DLSS-FG" : "Passthrough") << "\r\n"
           "MultiplierMode=Game\r\n[Compatibility]\r\nGpuSpoof=Off\r\n";
    if (enabled.nr)
        out << "[DLSS-NR]\r\nModel=Auto\r\nQuality="
            << (nr.quality == "reference" ? "Reference" : nr.quality == "superfast" ? "Superfast" : "Fast")
            << "\r\nPasses=" << nr.passes << "\r\nStructureIntensity=" << std::setprecision(6)
            << nr.structure << "\r\nToneIntensity=" << nr.tone << "\r\n";
    return out.str();
}
} // namespace DanielRuntime::Shared
