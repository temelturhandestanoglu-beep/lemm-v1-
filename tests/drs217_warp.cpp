// WARP regression: the frozen 2.1.16 runtime-compiled stabilizer vs 2.1.17's embedded shader.
// /I<base216> must supply OptiScaler/dlssnr/amd/{AmdPreSr,ResidualStabilizer}.h from 1a44bfe.
#include "warp214.h"
#include <array>
#include <string_view>
#define AmdPreSr AmdPreSr216
#include <OptiScaler/dlssnr/amd/ResidualStabilizer.h>
#undef AmdPreSr
#include "../OptiScaler/dlssnr/amd/ResidualStabilizer.h"

namespace
{
using namespace Warp214;
constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr auto rgba = DXGI_FORMAT_R16G16B16A16_FLOAT;
static_assert(std::string_view(AmdPreSr216::ResidualStabilizerShader) !=
              std::string_view(AmdPreSr::ResidualStabilizerShader));

void CheckShader()
{
    ComPtr<ID3DBlob> code, errors;
    Check(D3DCompile(AmdPreSr::ResidualStabilizerShader, sizeof(AmdPreSr::ResidualStabilizerShader), "AMD stabilizer",
                     nullptr, nullptr, "main", "cs_5_0", 0, 0, &code, &errors),
          "runtime compile");
    if (code->GetBufferSize() != sizeof(LemmyGuardDxbc::ResidualStabilizer) ||
        std::memcmp(code->GetBufferPointer(), LemmyGuardDxbc::ResidualStabilizer, code->GetBufferSize()))
        Fail("embedded and runtime shader bytes differ");
}

struct Probe
{
    Readback oldOutput, output;
    UINT w, h;
    bool reset;
    std::vector<uint16_t> answer;
};

void Test()
{
    CheckShader();
    Gpu g;
    g.Init(true, false);
    AmdPreSr216::ResidualStabilizer old(g.device.Get());
    AmdPreSr::ResidualStabilizer candidate(g.device.Get());
    auto* cmd = g.cmd.Get();
    std::array<Probe, 8> probes {};
    UINT lastW = 0, lastH = 0, frames = 0, changedFrames = 0;
    // Eight records before submitting. Every old pair and descriptor must survive the whole batch.
    for (UINT batch = 0; batch < 12; ++batch)
    {
        const UINT ow = batch < 6 ? 97 : batch < 9 ? 131 : 79;
        const UINT oh = batch < 6 ? 65 : batch < 9 ? 83 : 53;
        const UINT count = ow * oh;
        auto colour = g.Texture(ow, oh, rgba, D3D12_RESOURCE_FLAG_NONE, readState);
        auto result = g.Texture(ow, oh, rgba, D3D12_RESOURCE_FLAG_NONE, readState);
        auto depth = g.Texture(ow, oh, DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_NONE, readState);
        auto motion = g.Texture(ow, oh, DXGI_FORMAT_R16G16_FLOAT, D3D12_RESOURCE_FLAG_NONE, readState);
        std::vector<uint16_t> rgb(count * 4), mv(count * 2);
        std::vector<float> z(count);
        if (batch == 8)
        {
            for (UINT i = 0; i < 9; ++i)
            {
                candidate.Idle();
                old.Idle();
            }
            lastW = lastH = 0;
        }
        for (UINT i = 0; i < probes.size(); ++i)
        {
            auto& p = probes[i];
            const UINT n = frames++;
            const UINT widths[] = { ow, ow - 17, 1, ow - 1, ow / 2, 29, ow, ow };
            const UINT heights[] = { oh, oh - 9, 1, oh - 1, oh / 2, 21, oh, oh };
            p.w = widths[(n / 3) % 8];
            p.h = heights[(n / 3) % 8];
            const bool reset = n % 19 == 0, invalid = n % 17 == 0;
            if (invalid)
            {
                candidate.Invalidate();
                old.Invalidate();
            }
            const bool continuous = lastW && !reset;
            p.reset = !continuous || invalid || p.w != lastW || p.h != lastH;
            lastW = p.w;
            lastH = p.h;
            p.answer.resize(count * 4);
            for (UINT j = 0; j < count; ++j)
            {
                // Finite half values, changing alpha, large motion at individual pixels, depth edges.
                z[j] = (j / 9) % 3 ? .25f : .875f;
                mv[2 * j] = j % 23 == 0 ? 0x5800 : 0xb400;
                mv[2 * j + 1] = j % 7 ? 0x3000 : 0x0000;
                for (UINT c = 0; c < 4; ++c)
                {
                    const UINT k = 4 * j + c;
                    rgb[k] = uint16_t(0x2500 + (k * 73 + n * 29) % 5100);
                    p.answer[k] = uint16_t(rgb[k] + ((n + c) % 2 ? 133 : -97));
                }
            }
            g.Upload(cmd, colour.Get(), readState, rgb.data());
            g.Upload(cmd, result.Get(), readState, p.answer.data());
            g.Upload(cmd, depth.Get(), readState, z.data());
            g.Upload(cmd, motion.Get(), readState, mv.data());
            auto run = [&](auto& pass, auto f, Readback& rb)
            {
                f.width = p.w;
                f.height = p.h;
                f.colour = colour.Get();
                f.motion = motion.Get();
                f.depth = depth.Get();
                f.motionWidth = n % 2 ? ow : 0;
                f.motionHeight = n % 2 ? oh : 0;
                f.jitterX = n % 2 ? .25f : -.25f;
                f.jitterY = n % 3 ? .125f : -.125f;
                f.preExposure = n % 4 ? 1.f : .5f;
                f.depthInverted = (n / 6) % 2 == 1;
                f.reset = reset;
                auto* tex = pass.Record(cmd, f, result.Get(), continuous, .6f, 2.f);
                if (tex == result.Get() || tex->GetDesc().Width != ow || tex->GetDesc().Height != oh)
                    Fail("missing or incorrectly sized stabilizer output");
                g.Record(cmd, tex, readState, rb);
            };
            run(old, AmdPreSr216::Frame {}, p.oldOutput);
            run(candidate, AmdPreSr::Frame {}, p.output);
        }
        g.Run();
        for (const auto& p : probes)
        {
            const auto a = g.Bytes(p.oldOutput), b = g.Bytes(p.output);
            if (a != b)
                Fail("stabilizer " + std::to_string(batch) + " " + Warp214::Diff(a, b, ow, 8));
            bool changed = false;
            for (UINT j = 0; j < count; ++j)
            {
                const bool passthrough = p.reset || j % ow >= p.w || j / ow >= p.h;
                const auto* pixel = b.data() + j * 8;
                const auto* original = p.answer.data() + j * 4;
                if (std::memcmp(pixel + 6, original + 3, 2) || (passthrough && std::memcmp(pixel, original, 8)))
                    Fail("reset, alpha or padding modified");
                changed |= std::memcmp(pixel, original, 8) != 0;
            }
            changedFrames += changed;
        }
    }
    if (!changedFrames || g.errors || g.warnings)
        Fail("missing stabilized pixels or D3D12 diagnostic");
    std::printf("PASS DRS217 %u frames, %u stabilized, exact FP16 + DXBC, %s\n", frames, changedFrames, g.Mode());
}
} // namespace

int main()
{
    try
    {
        Test();
        return 0;
    }
    catch (const std::exception& e)
    {
        Warp214::Fail(e.what());
    }
}
