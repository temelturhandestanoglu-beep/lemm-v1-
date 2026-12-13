#pragma once

namespace LemmySdr
{
// A native DX12 Present can run after an upscaler. Never infer eligibility from the graphics API.
struct ScenePath
{
    bool withoutUpscaler, hasUpscaler, explicitPresent, trial, sdr8, terminal, reuse;
    unsigned mode, passes, method;

    constexpr bool Allowed() const
    {
        if (!withoutUpscaler || hasUpscaler || explicitPresent || trial || !sdr8)
            return false;
        // Match bridge_allows. Bidirectional reuse can show an older frame only at terminal Present.
        // Interleaved (menu index 4) excludes reuse. Unknown modes fail closed.
        const bool interleaved = passes == 1 && method == 4;
        return !terminal || !reuse || interleaved || mode == 1 || mode == 2;
    }
};
} // namespace LemmySdr
