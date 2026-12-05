#pragma once
#include <string_view>

namespace DlssNr::Backend
{
enum class Kind
{
    Daniel,
    Lmxxf,
    Mochizuki,
    Off,
    // Lemmylevni 2.0: the user's NeuralHub v0.10.0-pre.1, NR without upscaling only (dlssnr/daniel010).
    Daniel010,
};

// Case-insensitive. Missing, empty, "auto", and unknown values are Daniel here; ActiveKindFromConfig
// resolves "auto" against the runtimes present.
inline Kind ParseKind(std::string_view raw)
{
    auto eq = [](std::string_view a, std::string_view b)
    {
        if (a.size() != b.size())
            return false;
        for (size_t i = 0; i < a.size(); ++i)
        {
            const unsigned char ca = static_cast<unsigned char>(a[i]);
            const unsigned char cb = static_cast<unsigned char>(b[i]);
            const auto lo = [](unsigned char c)
            { return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : static_cast<char>(c); };
            if (lo(ca) != lo(cb))
                return false;
        }
        return true;
    };
    if (raw.empty() || eq(raw, "auto") || eq(raw, "daniel"))
        return Kind::Daniel;
    if (eq(raw, "off") || eq(raw, "none"))
        return Kind::Off;
    // rdna2 / hexneural: Rdna2NrRuntime.dll, the lmxxf C ABI for RX 6000 (LmxxfRuntimeFile picks the file).
    if (eq(raw, "lmxxf") || eq(raw, "rdna2") || eq(raw, "hexneural"))
        return Kind::Lmxxf;
    if (eq(raw, "mochizuki"))
        return Kind::Mochizuki;
    if (eq(raw, "daniel010") || eq(raw, "neuralhub010"))
        return Kind::Daniel010;
    return Kind::Daniel;
}

// lmxxf is available whenever NrBackend asks for it.
inline bool LmxxfWired() { return true; }

inline Kind ActiveKind(Kind requested)
{
    if (requested == Kind::Off)
        return Kind::Off;
    if (requested == Kind::Lmxxf && LmxxfWired())
        return Kind::Lmxxf;
    if (requested == Kind::Mochizuki)
        return Kind::Mochizuki;
    if (requested == Kind::Daniel010)
        return Kind::Daniel010;
    return Kind::Daniel;
}
} // namespace DlssNr::Backend
