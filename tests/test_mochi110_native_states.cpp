#include "../OptiScaler/dlssnr/backend/MochizukiNativeStates.h"
#include <cassert>
using namespace DlssNr::Backend::MochiStates;
int main()
{
    Input input;
    assert((Resolve(input) == std::array<std::uint32_t,5>{0x40,0x40,0x40,0x40,0x8}));
    input.unreal = true;
    assert((Resolve(input) == std::array<std::uint32_t,5>{0x4,0x40,0x8,0x40,0x8}));
    // Explicit FSR dispatch states and per-game overrides supersede engine
    // defaults, including COMMON (0): zero is a state, not "unspecified".
    input.explicitStates = {0u,0x20u,0x80u,0x800u,0x400u};
    assert((Resolve(input) == std::array<std::uint32_t,5>{0,0x20,0x80,0x800,0x400}));
    input.replacedColour = true;
    auto result = Resolve(input);
    assert(result[0] == NonPixelShaderResource && result[2] == 0x80);
}
