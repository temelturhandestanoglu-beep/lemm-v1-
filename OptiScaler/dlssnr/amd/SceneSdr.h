#pragma once

namespace LemmySdr
{
// A native DX12 Present can run after an upscaler. Never infer eligibility from the graphics API.
struct ScenePath
{
    bool withoutUpscaler, hasUpscaler, explicitPresent, sdr8, terminal, reuse;
    unsigned mode, passes, method;

    constexpr bool OldGameSdr() const { return withoutUpscaler && !hasUpscaler && !explicitPresent && sdr8; }

    constexpr bool Aligned() const
    {
        // Match bridge_allows. Bidirectional reuse can show an older frame only at terminal Present.
        // Interleaved (menu index 4) excludes reuse. Unknown modes fail closed.
        const bool interleaved = passes == 1 && method == 4;
        return !terminal || !reuse || interleaved || mode == 1 || mode == 2;
    }

    constexpr bool Allowed() const { return OldGameSdr() && Aligned(); }

    // A delayed NR answer and the current game frame are not a valid colour reference pair.
    // Only edit this frame's local settings, never the saved profile or the reuse decision.
    constexpr void CheckReference(float& tone, float& colour, bool& halo) const
    {
        if (OldGameSdr() && !Aligned())
        {
            tone = colour = 0.f;
            halo = false;
        }
    }
};
} // namespace LemmySdr
