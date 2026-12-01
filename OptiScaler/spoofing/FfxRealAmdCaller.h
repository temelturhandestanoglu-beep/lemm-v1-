#pragma once
// Lemmylevni 1.1.6 H5: callers that must see the real AMD adapter while GPU spoofing is on.
// The AMD driver's FFX module and the FidelityFX upscaler / frame-generation modules pick their code path from the
// adapter vendor; spoofed to NVIDIA they fail to start or fall back. The game itself keeps the spoofed identity.
#include <string_view>

namespace Lemmylevni::Spoofing
{
inline bool KeepsRealAmdIdentity(std::string_view caller)
{
    return caller.starts_with("amdxcffx64") || caller.starts_with("amd_fidelityfx_upscaler_dx12") ||
           caller.starts_with("amd_fidelityfx_framegeneration_dx12");
}
} // namespace Lemmylevni::Spoofing
