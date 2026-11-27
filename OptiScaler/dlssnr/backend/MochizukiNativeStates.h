#pragma once
#include <array>
#include <cstdint>
#include <optional>

namespace DlssNr::Backend::MochiStates
{
// D3D12 constants are stable API values; keeping this helper independent of the
// Windows SDK lets the same boundary decisions run in the CPU regression suite.
inline constexpr std::uint32_t RenderTarget = 0x4, UnorderedAccess = 0x8,
    NonPixelShaderResource = 0x40;
struct Input
{
    std::array<std::optional<std::uint32_t>,5> explicitStates{};
    bool unreal = false;
    bool replacedColour = false;
};
inline std::array<std::uint32_t,5> Resolve(const Input& input)
{
    std::array<std::uint32_t,5> result{
        input.unreal ? RenderTarget : NonPixelShaderResource,
        NonPixelShaderResource,
        input.unreal ? UnorderedAccess : NonPixelShaderResource,
        NonPixelShaderResource, UnorderedAccess};
    for (std::size_t i=0; i<result.size(); ++i)
        if (input.explicitStates[i]) result[i] = *input.explicitStates[i];
    if (input.replacedColour) result[0] = NonPixelShaderResource;
    return result;
}
}
