#pragma once
#include <algorithm>
#include <atomic>
#include <bit>
#include <cstdint>
#include <iomanip>
#include <locale>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>

namespace DanielRuntime::Shared
{
// Recording status only. Both placements publish into the same Daniel session.
inline std::atomic<const char*> lastFastRecording {"Hızlı filtre için doğrulanmış kare bekleniyor."};
struct FastRequest
{
    float strength = 1.f;
    std::uint32_t generation = 0;
    bool operator==(const FastRequest&) const = default;
    bool Covers(const FastRequest& start) const { return strength > 1.f && *this == start; }
};
static_assert(sizeof(FastRequest) == 8 && std::atomic<FastRequest>::is_always_lock_free);
struct Selection { bool nr = false, fg = false; };
struct NrSettings
{
    unsigned passes = 1;
    std::string quality = "fast";
    float structure = 1, tone = 0;
    std::string model = "Auto";
    bool fast = false;
    float strength = 2.f;
    float FastStrength() const { return fast ? strength : 1.f; }
    unsigned NetworkPasses() const { return FastStrength() > 1.f ? 1u : passes; }
    bool operator==(const NrSettings&) const = default;
};
inline Selection Enable(Selection requested, bool hostSupportsNr, bool nrAsset, bool fgAsset)
{
    return { requested.nr && hostSupportsNr && nrAsset, requested.fg && fgAsset };
}
// The live menu translation unit may use /fp:fast, including for malformed INI input.
inline bool Finite(float value)
{
    return (std::bit_cast<std::uint32_t>(value) & 0x7f800000u) != 0x7f800000u;
}
inline NrSettings Normalize(NrSettings settings)
{
    settings.passes = std::clamp(settings.passes, 1u, 3u);
    for (auto& c : settings.quality) if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (settings.quality != "reference" && settings.quality != "fast" && settings.quality != "superfast")
        settings.quality = "fast";
    settings.structure = Finite(settings.structure) ? std::clamp(settings.structure, 0.f, 2.f) : 1.f;
    settings.tone = Finite(settings.tone) ? std::clamp(settings.tone, 0.f, 2.f) : 0.f;
    for (auto& c : settings.model) if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
    if (settings.model != "HT" && settings.model != "CC") settings.model = "Auto";
    settings.strength = Finite(settings.strength) ? std::clamp(settings.strength, 1.f, 8.f) : 1.f;
    return settings;
}
template<class ConfigType> inline NrSettings FromConfig(const ConfigType& cfg)
{
    return Normalize({cfg.DanielNrPasses.value_or_default(), cfg.DanielNrQuality.value_or_default(),
                      cfg.DanielNrStructure.value_or_default(), cfg.DanielNrTone.value_or_default(),
                      cfg.DanielNrModel.value_or_default(), cfg.DanielNrFastEnabled.value_or_default(),
                      cfg.DanielNrFastStrength.value_or_default()});
}
inline bool SameHostRequest(const NrSettings& a, const NrSettings& b)
{
    return a.NetworkPasses() == b.NetworkPasses() && a.model == b.model && a.quality == b.quality &&
           a.structure == b.structure && a.tone == b.tone;
}
inline std::string GameSettings(Selection enabled, NrSettings raw, bool nrCapacity = false)
{
    const auto nr = Normalize(std::move(raw));
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << "[Enhancement]\r\nProvider=" << (enabled.nr ? "DLSS-NR" : "Off") << "\r\n";
    if (enabled.nr || nrCapacity) out << "Position=Pre-upscale\r\n";
    out << "[Upscaling]\r\nProvider=Passthrough\r\n"
           "[RayReconstruction]\r\nProvider=Passthrough\r\n"
           "[FrameGeneration]\r\nProvider=" << (enabled.fg ? "DLSS-FG" : "Passthrough") << "\r\n"
           "MultiplierMode=Game\r\n[Compatibility]\r\nGpuSpoof=Off\r\n";
    if (enabled.nr || nrCapacity)
        out << "[DLSS-NR]\r\nModel=" << nr.model << "\r\nQuality="
            << (nr.quality == "reference" ? "Reference" : nr.quality == "superfast" ? "Superfast" : "Fast")
            << "\r\nPasses=" << nr.NetworkPasses() << "\r\nStructureIntensity=" << std::setprecision(6)
            << nr.structure << "\r\nToneIntensity=" << nr.tone << "\r\n";
    return out.str();
}
} // namespace DanielRuntime::Shared
