// GPL-3.0. WARP only. The application never waits for or reads back the images used by this test.
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <memory>
#include <xefg_swapchain_d3d12.h>
#include "gpu.inc"
#include <psapi.h>
#include <dlssnr/amd/GameProbe.h>
#include <dlssnr/amd/GoruntuKoruma.h>
#include <dlssnr/amd/SceneSdr.h>
#define LOG_ERROR(msg, arg) std::fprintf(stderr, "%s\n", arg)
#include "hudlayer.inc"
#undef LOG_ERROR
#pragma comment(lib, "psapi.lib")

using Guard = AmdPreSr::GoruntuKoruma;
using Layer = LemmyHud213::Layer;
using Clock = std::chrono::steady_clock;
static constexpr UINT cycle = 120;
static constexpr auto dstState = D3D12_RESOURCE_STATE_COPY_DEST;
static constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
static constexpr auto showState =
    D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
static constexpr auto copyState = D3D12_RESOURCE_STATE_COPY_SOURCE;

static UINT64 PrivateBytes()
{
    PROCESS_MEMORY_COUNTERS_EX mem {};
    assert(GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&mem), sizeof(mem)));
    return mem.PrivateUsage;
}

static int Code(uint16_t half)
{
    assert((half & 0x7c00) != 0x7c00);
    const int exp = (half >> 10) & 31;
    const int frac = (half & 1023) + (exp ? 1024 : 0);
    return int(std::ldexp(float(frac), std::max(1, exp) - 25) * (half >> 15 ? -255.f : 255.f) + .5f);
}

static UINT Grey(UINT y) { return 0xff000000u | (y * 0x10101u); }

// Game, pseudo-NR and known overlay class. The detector only sees game RGB.
struct Pair
{
    UINT game, nr, kind;
};

static Pair Paint(UINT x, UINT y, UINT p)
{
    // Static SDR reference patches across scene changes and switches.
    if (y < 6)
    {
        const UINT lift = p < 12 ? 4 + (p & 1) : 6;
        if (x < 16)
            return { Grey(14), Grey(14 + lift), 0 };
        if (x < 32)
            return { Grey(24), Grey(18), 0 };
        if (x < 48)
            return { Grey(222), Grey(198), 0 };
        return { Grey(90), Grey(90), 0 };
    }
    const UINT wave = p <= 60 ? p : cycle - p;
    const UINT phase = (x + wave * 17) / 6 + y / 9;
    const UINT maxY = p >= 60 && p < 80 ? 28 : 145;
    const UINT base = p >= 60 && p < 80 ? 175 : p >= 80 ? 1 : 35;
    UINT value = base + (phase * 31 + p * 3) % maxY;
    // A screen-stable, periodic world texture. It is intentionally indistinguishable from UI locally.
    if (y >= 12 && y < 30 && x < 64)
        return { Grey((x / 6) % 2 ? 206 : 52), Grey(99), 4 };
    if (x >= 72 && x < 96 && y >= 18 && y < 42)
    {
        const bool bar = (x >= 82 && x <= 85) || (y >= 28 && y <= 31);
        return { Grey(bar ? 244 : 10), Grey(bar ? 196 : 19), 1 };
    }
    if (p >= 6 && p < 38 && y >= 52 && y < 68 && x >= 8 && x < 116)
        return { Grey(((x / 3 + y / 5) & 1) ? 230 : 19), Grey(80), 2 };
    if (y >= 73 && y < 89 && x >= 8 && x < 115)
        return { Grey((value + 202) / 2), Grey(value), 3 };
    const UINT n = value < 46 ? value + 5 : value > 173 ? value - 18 : value;
    const UINT colour = (p & 1) ? 0x00010000 : 0;
    return { Grey(value) + colour, Grey(n) + colour, 0 };
}

static void ReadTexture(Gpu& g, ID3D12Resource* tex, D3D12_RESOURCE_STATES initial, ID3D12Resource* buffer,
                        UINT64 offset)
{
    auto desc = tex->GetDesc();
    D3D12_TEXTURE_COPY_LOCATION a {}, b {};
    a.pResource = tex;
    a.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    b.pResource = buffer;
    g.device->GetCopyableFootprints(&desc, 0, 1, offset, &b.PlacedFootprint, nullptr, nullptr, nullptr);
    assert(b.PlacedFootprint.Footprint.RowPitch == desc.Width * (offset ? 4 : 8));
    Barrier(g.cmd.Get(), tex, initial, copyState);
    g.cmd->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
    Barrier(g.cmd.Get(), tex, copyState, initial);
}

static void Test(Gpu& g, UINT w, UINT h, UINT count, bool bgra)
{
    assert(w % 64 == 0 && h % 2 == 0 && count % cycle == 0 && w >= 128 && h >= 96);
    const auto start = Clock::now();
    auto d = g.device.Get();
    auto c = g.cmd.Get();
    Guard guard(d);
    auto format = bgra ? DXGI_FORMAT_B8G8R8A8_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
    auto image = g.Texture(w, h, format);
    auto nr = g.Texture(w, h, format);
    const UINT64 size = UINT64(w) * h * 4;
    auto upload = g.Buffer(size * 2, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto result = g.Buffer(size * 3, D3D12_HEAP_TYPE_READBACK, dstState);
    std::unique_ptr<Layer> layer;
    std::array<uint64_t, cycle> hashes {};
    std::array<uint64_t, 5> chosen {}, seen {};
    unsigned switches = 0, resets = 0, releases = 0, matches = 0, idle = 0, stale = 0;
    double flickerRaw = 0, flickerOut = 0;
    int prior = 0;
    UINT64 warm = 0, peak = 0;
    ID3D12Resource* previous = nullptr;
    UINT64 sequence = 0, version = 1;
    for (UINT t = 0; t < count; ++t)
    {
        const UINT p = t % cycle;
        if (!p)
        {
            layer = std::make_unique<Layer>();
            assert(layer->Init(d, image->GetDesc()));
        }
        auto& ui = *layer;
        ++sequence;
        if (p == 57)
            ++sequence;
        if (p == 87)
            ++version;
        const bool reset = p == 0 || p == 60;
        const bool clear = reset || p == 57 || p == 87;
        resets += clear;
        Check(g.allocator->Reset(), "allocator");
        Check(c->Reset(g.allocator.Get(), nullptr), "list");
        UINT* pixels = nullptr;
        Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&pixels)), "map");
        for (UINT y = 0; y < h; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                auto v = Paint(x, y, p);
                pixels[y * w + x] = v.game;
                pixels[w * h + y * w + x] = v.nr;
            }
        upload->Unmap(0, nullptr);
        for (auto r : { image.Get(), nr.Get() })
        {
            if (t)
                Barrier(c, r, readState, dstState);
            auto desc = r->GetDesc();
            D3D12_TEXTURE_COPY_LOCATION a {}, b {};
            a.pResource = r;
            a.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            b.pResource = upload.Get();
            b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            d->GetCopyableFootprints(&desc, 0, 1, r == image.Get() ? 0 : size, &b.PlacedFootprint, nullptr, nullptr,
                                     nullptr);
            c->CopyTextureRegion(&a, 0, 0, 0, &b, nullptr);
            Barrier(c, r, dstState, readState);
        }
        Guard::Settings s;
        const bool inactive = p >= 12 && p < 24;
        const bool upscale = p >= 32 && p < 40;
        const LemmySdr::ScenePath path { true, upscale, false, false, true, false, false, 0, 0, 0 };
        s.adaptiveBlack = s.lightColour = !inactive && path.Allowed();
        s.temporal = p >= 24 && p < 60;
        s.dither = p >= 48 && p < 60;
        s.fine = p >= 80 && p < 105;
        s.shadow = p >= 92 && p < 105;
        if (p == 48)
            guard.Invalidate();
        auto shown = guard.Record(c, image.Get(), nr.Get(), w, h, s, reset, false);
        assert((shown == nr.Get()) == inactive);
        if (p == 11)
        {
            previous = shown;
            previous->AddRef();
        }
        if (!inactive)
            ReadTexture(g, shown, showState, result.Get(), 0);
        else
            ++idle;
        Barrier(c, image.Get(), readState, D3D12_RESOURCE_STATE_PRESENT);
        assert(ui.Record(c, image.Get(), sequence, version, reset,
                         [&](auto* cmd, UINT id, auto* tag)
                         {
                             assert(cmd == c && id == sequence && tag->type == XEFG_SWAPCHAIN_RES_UI);
                             ReadTexture(g, tag->pResource, readState, result.Get(), size * 2);
                             return XEFG_SWAPCHAIN_RESULT_SUCCESS;
                         }));
        Barrier(c, image.Get(), D3D12_RESOURCE_STATE_PRESENT, readState);
        Check(c->Close(), "close");
        ID3D12CommandList* lists[] = { c };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        Check(d->GetDeviceRemovedReason(), "device removed");
        if (p == 23)
        {
            assert(previous && previous->Release() == 0);
            previous = nullptr;
            ++releases;
        }
        unsigned char* data = nullptr;
        Check(result->Map(0, nullptr, reinterpret_cast<void**>(&data)), "read");
        const auto rgba = reinterpret_cast<const uint16_t*>(data);
        const auto mask = reinterpret_cast<const UINT*>(data + size * 2);
        uint64_t hash = 14695981039346656037ull;
        const auto words = reinterpret_cast<const uint64_t*>(data);
        for (UINT64 n = inactive ? size / 4 : 0; n < (size * 3) / 8; ++n)
            hash = (hash ^ words[n]) * 1099511628211ull;
        if (t >= cycle)
        {
            if (hash != hashes[p])
                std::cerr << "Unexpected state retained at frame " << t << std::endl;
            assert(hash == hashes[p]);
            ++matches;
        }
        else
            hashes[p] = hash;
        if (!inactive)
        {
            const int lift = Code(rgba[(w * 2 + 6) * 4]);
            if (p < 12)
            {
                if (p)
                {
                    ++flickerRaw;
                    flickerOut += std::abs(lift - prior);
                }
                prior = lift;
            }
            if (!s.dither)
            {
                assert(Code(rgba[(w * 2 + 56) * 4]) == 90);
                if (upscale)
                    assert(lift == 20);
                else
                {
                    assert(lift >= 14 && lift <= 17);
                    assert(Code(rgba[(w * 2 + 24) * 4]) > 18);
                    assert(Code(rgba[(w * 2 + 40) * 4]) > 198);
                }
                switches += p == 32 || p == 40;
            }
        }
        for (UINT y = 0; y < h; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                const auto kind = (y < 90 && x < 120) ? Paint(x, y, p).kind : 0;
                ++seen[kind];
                const auto pixel = mask[y * w + x];
                if (!pixel)
                    continue;
                ++chosen[kind];
                if (clear)
                    ++stale;
                assert((pixel >> 24) == 255);
                if (kind)
                    assert(pixel == Paint(x, y, p).game);
            }
        const D3D12_RANGE none {};
        if (p == 38)
            for (UINT y = 52; y < 68; ++y)
                for (UINT x = 8; x < 116; ++x)
                    assert(mask[y * w + x] == 0);
        result->Unmap(0, &none);
        if (p + 1 == cycle)
        {
            ID3D12Resource* held = ui.ui.Get();
            held->AddRef();
            layer.reset();
            assert(held->Release() == 0);
            ++releases;
            UINT64 mem = PrivateBytes();
            if (!warm || t == 1199)
                warm = mem;
            peak = std::max(peak, mem);
            if (t + 1 == count || (t + 1) % 6000 == 0)
                std::cout << "SOAK n=" << t + 1 << " private_bytes=" << mem << " warm=" << warm << " peak=" << peak
                          << " elapsed_s=" << std::chrono::duration<double>(Clock::now() - start).count() << std::endl;
        }
    }
    assert(!layer && !stale && chosen[1] && chosen[2] && matches == count - cycle && switches == count / 60);
    assert(flickerOut <= flickerRaw);
    if (count >= 72000)
        assert(PrivateBytes() < warm + 256ull * 1024 * 1024);
    std::cout << "PASS SOAK " << w << "x" << h << " frames=" << count << " repeated=" << matches << " idle=" << idle
              << " layer_resets=" << resets << " switches=" << switches << " COM_released=" << releases
              << " drift_before=" << flickerRaw << " drift_after=" << flickerOut << " stale=" << stale << std::endl;
    for (unsigned j = 0; j < chosen.size(); ++j)
        std::cout << "MASK kind=" << j << " selected=" << chosen[j] << " available=" << seen[j] << std::endl;
}

int main(int argc, char** argv)
{
    assert(argc == 5);
#include "adapter.inc"
    Test(g, std::stoul(argv[1]), std::stoul(argv[2]), std::stoul(argv[3]), std::stoul(argv[4]) != 0);
}
