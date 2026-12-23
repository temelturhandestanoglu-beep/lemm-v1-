// Exercise the real Present guard on WARP. A closed consumer list must see the original named
// after recording, including a missing origin, regardless of the game's alpha or the backbuffer format.
#include "warp214.h"
#include "FrameReferences216.h"
#include "GoruntuKoruma.h"

namespace
{
using namespace Warp214;
using Guard = AmdPreSr::GoruntuKoruma;
using Texture = ComPtr<ID3D12Resource>;
constexpr UINT width = 97, height = 65; // partial tiles
constexpr auto common = D3D12_RESOURCE_STATE_COMMON;
constexpr auto readable = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
const auto both = readable | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;

struct Origin
{
    uint64_t currentId, sourceId;
    uint32_t age;
    bool valid;
};

UINT Code(UINT id, bool ten) { return (80 + id * 13 % 100) * (ten ? 4 : 1); }

void Upload(Gpu& g, ID3D12Resource* texture, D3D12_RESOURCE_STATES state, UINT code, bool alpha, bool ten)
{
    const uint32_t pixel =
        ten ? code | code << 10 | code << 20 | (alpha ? 0xc0000000u : 0) : code * 0x010101u | (alpha ? 0xff000000u : 0);
    const std::vector<uint32_t> pixels(width * height, pixel);
    g.Upload(g.cmd.Get(), texture, state, pixels.data());
}

void CheckOutput(const std::vector<unsigned char>& bytes, UINT target, bool alpha, bool ten, UINT id)
{
    if (bytes.size() != width * height * 8)
        Fail("expected RGBA16_FLOAT");
    for (size_t p = 0; p < bytes.size(); p += 2)
    {
        uint16_t h;
        std::memcpy(&h, &bytes[p], sizeof(h));
        if (h > 0x3c00)
            Fail("FP16 channel outside [0, 1]");
        if (p % 8 == 6)
        {
            if (h != (alpha ? 0x3c00 : 0))
                Fail("guard changed answer alpha");
            continue;
        }
        const float value = std::ldexp(float(1024 + (h & 1023)), int(h >> 10) - 25);
        if (UINT(std::lround(value * (ten ? 1023 : 255))) != target)
            Fail("wrong reference or bypass at frame " + std::to_string(id) + ", " + (ten ? "RGB10" : "RGB8") +
                 ", texel " + std::to_string(p / 8) + ": " + std::to_string(value * (ten ? 1023 : 255)) +
                 " instead of " + std::to_string(target));
    }
}

void CheckFormat(Gpu& g, DXGI_FORMAT format, bool hud)
{
    const bool ten = format == DXGI_FORMAT_R10G10B10A2_UNORM;
    auto make = [&] { return g.Texture(width, height, format, D3D12_RESOURCE_FLAG_NONE); };
    auto input = make();
    auto reference = g.Texture(width, height, format, D3D12_RESOURCE_FLAG_NONE, readable);
    auto answer = g.Texture(width, height, format, D3D12_RESOURCE_FLAG_NONE, readable);
    LemmySdr::FrameReferences<Texture> ring;
    if (!ring.Prepare([] { return uint64_t(width) * height * 4; }, make))
        Fail("missing source textures");
    Guard direct(g.device.Get()), late(g.device.Get());
    Readback before, after;
    UINT id = 0;
    for (UINT age : { 0u, 1u, 2u, 0u, 1u, 2u, 2u, 1u, 0u, 1u, 2u, 2u, 2u, 0u, 1u, 2u })
    {
        ++id;
        if (id == 11)
            ring.Invalidate(); // an old answer cannot be paired after history was lost
        ring.Rotate(input);
        const bool warmup = id == 1 || id == 7;
        const bool missing = warmup || id == 11 || id == 12;
        const UINT source = id - age;
        const UINT code = Code(source, ten);
        const bool alpha = (id % 3) != 0;
        Upload(g, input.Get(), common, Code(id, ten), (id & 1) != 0, ten);
        Upload(g, reference.Get(), readable, code, (source & 1) != 0, ten);
        Upload(g, answer.Get(), readable, code - 10, alpha, ten);
        auto* cmd = g.cmd.Get();
        const auto transition = [&](D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to)
        {
            Barrier(cmd, input.Get(), from, to);
            for (unsigned i = 0; i < 2; ++i)
                if (ring.ids[i])
                    Barrier(cmd, ring.previous[i].Get(), from, to);
        };
        transition(common, readable);
        Guard::Settings s {};
        s.levelMatch = 1.f;
        // A flat frame has no HUD edges. The second run exercises both descriptor heaps and
        // verifies that an unknown origin cannot publish the first pass's HUD history.
        s.hud = hud ? 1.f : 0.f;
        if (!missing)
        {
            auto* out = direct.Record(cmd, reference.Get(), answer.Get(), width, height, s, false, ten);
            if (out == answer.Get() || direct.MatchUnavailable())
                Fail("direct match unavailable");
            g.Record(cmd, out, both, before);
        }
        else
            direct.Invalidate();
        s.lateReference = true;
        auto* out = late.Record(cmd, input.Get(), answer.Get(), width, height, s, false, ten);
        if (out == answer.Get() || late.MatchUnavailable())
            Fail("delayed match unavailable");
        g.Record(cmd, out, both, after);
        transition(readable, common);
        Check(cmd->Close(), "Close");
        const Origin origin { id, warmup ? 0u : source, age, !warmup };
        auto* chosen = ring.Resolve(input, origin);
        if (bool(chosen) == missing)
            Fail("unexpected reference availability");
        late.RebindFrame(chosen);
        if (bool(late.HudMask(width, height)) != (hud && !missing))
            Fail("HUD history survived missing origin or was lost on a verified frame");
        ID3D12CommandList* lists[] = { cmd };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        g.Messages();
        g.uploads.clear();
        Check(g.allocator->Reset(), "allocator reset");
        Check(cmd->Reset(g.allocator.Get(), nullptr), "list reset");
        const auto pixels = g.Bytes(after);
        if (!missing && pixels != g.Bytes(before))
            Fail("rebound output differs from directly bound reference");
        CheckOutput(pixels, missing ? code - 10 : code, alpha, ten, id);
    }
}
} // namespace

int main()
{
    Warp214::Gpu g;
    g.Init(true, true);
    for (auto format : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM })
        for (bool hud : { false, true })
            CheckFormat(g, format, hud);
    g.Messages();
    std::printf("PASS references216 WARP: 96 frames, direct and late, warm-up, reset and HUD (%s)\n", g.Mode());
}
