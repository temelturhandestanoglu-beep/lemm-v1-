#pragma once

#include <algorithm>
#include <cstdint>

// Provider-independent, SDR UNORM8. Each row contains eight adjacent RGBA/BGRA
// pixels. The same order must be used on all planes. No alpha is reconstructed.
namespace Hud22
{
constexpr unsigned Columns = 8, Rows = 5, Patches = Columns * Rows, Pixels = 8;
constexpr unsigned Interval = 7;
enum class Finding
{
    DarkOrFlat,
    EmptyCandidate,
    Scene,
    InconsistentUI,
    Translucent
};

inline const char* Name(Finding f)
{
    switch (f)
    {
    case Finding::DarkOrFlat:
        return "inconclusive";
    case Finding::EmptyCandidate:
        return "suspect-empty";
    case Finding::Scene:
        return "scene";
    case Finding::InconsistentUI:
        return "ui-mismatch";
    case Finding::Translucent:
        return "alpha-verified";
    }
    return "unknown";
}

inline Finding Inspect(const uint8_t* finalColor, const uint8_t* clean, const uint8_t* ui, unsigned pitch, bool premul)
{
    unsigned bright = 0, visible = 0, translucent = 0, low = 255, high = 0, peak = 0;
    bool mismatch = false;
    for (unsigned i = 0; i < Patches; ++i)
    {
        unsigned lit = 0, scene = 0, mixed = 0;
        for (unsigned j = 0; j < Pixels; ++j)
        {
            const unsigned at = i * pitch + 4 * j;
            unsigned finalMax = 0, cleanMax = 0, difference = 0;
            for (unsigned k = at; k < at + 3; ++k)
            {
                const unsigned f = finalColor[k], h = clean[k];
                finalMax = std::max(finalMax, f);
                cleanMax = std::max(cleanMax, h);
                difference = std::max(difference, (f > h) ? f - h : h - f);
                if (ui)
                {
                    const unsigned a = ui[at + 3], u = ui[k];
                    // Straight vs premultiplied must agree with the SDK init flags.
                    const unsigned expected = ((premul ? 255 : a) * u + (255 - a) * h + 127) / 255;
                    if ((premul && u > a + 2) || f > expected + 3 || expected > f + 3)
                        mismatch = true;
                }
            }
            peak = std::max(peak, cleanMax);
            low = std::min(low, finalMax);
            high = std::max(high, finalMax);
            lit += finalMax >= 36;
            scene += cleanMax >= 20;
            mixed += ui && ui[at + 3] >= 12 && ui[at + 3] <= 243 && difference >= 8;
        }
        bright += lit >= Pixels / 2;
        visible += scene >= Pixels / 2;
        translucent += mixed >= 2;
    }
    // No verdict for black/fade, a small loading logo, sparse stars, or a flat fill.
    if (bright < Patches / 2 || high - low < 28)
        return Finding::DarkOrFlat;
    if (peak <= 1)
        return Finding::EmptyCandidate;
    // A full-screen translucent menu is not evidence of a local HUD.
    if (visible < Patches / 2 || translucent > Patches / 2)
        return Finding::DarkOrFlat;
    if (ui && mismatch)
        return Finding::InconsistentUI;
    return translucent >= 2 ? Finding::Translucent : Finding::Scene;
}

struct Pair
{
    // Identity only. Never retain, dereference or tag a past frame's resource.
    uintptr_t clean = 0, ui = 0;
    bool operator==(const Pair&) const = default;
};

struct History
{
    struct Proof
    {
        Pair pair;
        uint64_t frame = 0;
    } proofs[4] {};
    unsigned next = 0, positives = 0;
    uint64_t last = 0;
    bool suspect = false, confirmed = false;

    void Observe(uint64_t frame, Pair pair, Finding finding)
    {
        if (!last || frame <= last || frame - last > 2 * Interval)
            *this = {};
        last = frame;
        confirmed = suspect && finding == Finding::EmptyCandidate;
        suspect = finding == Finding::EmptyCandidate;
        if (finding != Finding::Translucent || !pair.ui || !pair.clean || pair.clean == pair.ui)
        {
            positives = next = 0;
            return;
        }
        proofs[next] = { pair, frame };
        next = (next + 1) % 4;
        positives = std::min(4u, positives + 1);
    }

    bool Supports(uint64_t frame, Pair pair) const
    {
        if (positives < 2 || frame <= last || frame - last > 2 * Interval)
            return false;
        for (unsigned i = 0; i < positives; ++i)
            if (proofs[i].pair == pair && frame - proofs[i].frame <= 5 * Interval)
                return true;
        return false;
    }
};
} // namespace Hud22
