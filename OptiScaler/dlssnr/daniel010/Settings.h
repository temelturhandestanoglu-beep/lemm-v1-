#pragma once
// Lemmylevni 2.0 (GPL-3.0): the NR settings handed to NeuralHub v0.10.0-pre.1 through its game INI.
// Taken from Lemmylevni 1.1.x (framegen/nvngx/DanielSharedSettings.h), NR only, without Lemmylevni's own Fast filter.
// The host reads this INI at start and again while it runs NR, so a rewrite applies without a restart.
#include <algorithm>
#include <bit>
#include <cstdint>
#include <iomanip>
#include <locale>
#include <sstream>
#include <string>

namespace Daniel010
{
struct NrSettings
{
    unsigned passes = 1;
    std::string quality = "fast"; // reference, fast or superfast
    float structure = 1, tone = 0;
    std::string model = "Auto"; // Auto, HT or CC
    bool operator==(const NrSettings&) const = default;
};

inline bool Finite(float value) { return (std::bit_cast<std::uint32_t>(value) & 0x7f800000u) != 0x7f800000u; }

inline NrSettings Normalize(NrSettings s)
{
    s.passes = std::clamp(s.passes, 1u, 3u);
    for (auto& c : s.quality)
        if (c >= 'A' && c <= 'Z')
            c += 'a' - 'A';
    if (s.quality != "reference" && s.quality != "fast" && s.quality != "superfast")
        s.quality = "fast";
    s.structure = Finite(s.structure) ? std::clamp(s.structure, 0.f, 2.f) : 1.f;
    s.tone = Finite(s.tone) ? std::clamp(s.tone, 0.f, 2.f) : 0.f;
    for (auto& c : s.model)
        if (c >= 'a' && c <= 'z')
            c -= 'a' - 'A';
    if (s.model != "HT" && s.model != "CC")
        s.model = "Auto";
    return s;
}

// NR is the host's only job here: its upscaling and ray reconstruction pass through, its frame generation and GPU
// spoofing stay off (OptiScaler's own frame generation runs on the result).
inline std::string GameSettings(NrSettings raw)
{
    const auto nr = Normalize(std::move(raw));
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << "[Enhancement]\r\nProvider=DLSS-NR\r\nPosition=Pre-upscale\r\n"
           "[Upscaling]\r\nProvider=Passthrough\r\n"
           "[RayReconstruction]\r\nProvider=Passthrough\r\n"
           "[FrameGeneration]\r\nProvider=Passthrough\r\nMultiplierMode=Game\r\n"
           "[Compatibility]\r\nGpuSpoof=Off\r\n"
           "[DLSS-NR]\r\nModel="
        << nr.model << "\r\nQuality="
        << (nr.quality == "reference"   ? "Reference"
            : nr.quality == "superfast" ? "Superfast"
                                        : "Fast")
        << "\r\nPasses=" << nr.passes << "\r\nStructureIntensity=" << std::setprecision(6) << nr.structure
        << "\r\nToneIntensity=" << nr.tone << "\r\n";
    return out.str();
}
} // namespace Daniel010
