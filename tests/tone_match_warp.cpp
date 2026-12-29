// The tone and colour match (dlssnr/amd/ToneMatch.h) inside the image guard, on D3D12 WARP with the debug layer:
//   order    with other guards on, the output is what those guards give on the matched picture, bit for bit;
//   routes   a late frame reference bound after recording gives the directly bound output, a missing one NR's answer;
//   extent   other sizes and a smaller active area give a fresh instance's output; idle frames release and come back;
//   faults   each program, the root signature, the heap and each texture failing once: NR's answer from that frame on,
//            the other guards as if the match were off, nothing thrown, never tried again;
//   off      strength 0 records nothing and returns NR's own texture.
// The pictures themselves are compared with the CPU reference in arastirma/renk/ton-esleme/warp.py.
// Built twice: shaders compiled at run time, and LEMMY_GUARD_DXBC + LEMMY_VERIFY_GUARD_DXBC, where every program also
// has to equal the bytecode tools/gen_nr_guard.ps1 embedded. Exit code 0 only if every check holds.
#include "warp214.h"
#include "../OptiScaler/dlssnr/amd/GoruntuKoruma.h"

using Warp214::ComPtr;
using Warp214::Fail;
using Guard = AmdPreSr::GoruntuKoruma;
using AmdPreSr::ToneMatch;

namespace Fault
{
bool active = false; // inside the injected guard's Record only
int at = 0, calls = 0;
bool Hit() { return active && ++calls == at; }
} // namespace Fault

// Slots of ID3D12Device's table: IUnknown 0-2, ID3D12Object 3-6, then in the order of d3d12.h.
enum Slot
{
    kPipeline = 11,
    kHeap = 14,
    kRoot = 16,
    kTexture = 27
};
static void* real[64] {};
static HRESULT STDMETHODCALLTYPE Pipeline(ID3D12Device* d, const D3D12_COMPUTE_PIPELINE_STATE_DESC* p, REFIID id,
                                          void** o)
{
    if (Fault::Hit())
        return E_OUTOFMEMORY;
    return reinterpret_cast<decltype(&Pipeline)>(real[kPipeline])(d, p, id, o);
}
static HRESULT STDMETHODCALLTYPE Heap(ID3D12Device* d, const D3D12_DESCRIPTOR_HEAP_DESC* p, REFIID id, void** o)
{
    if (Fault::Hit())
        return E_OUTOFMEMORY;
    return reinterpret_cast<decltype(&Heap)>(real[kHeap])(d, p, id, o);
}
static HRESULT STDMETHODCALLTYPE Root(ID3D12Device* d, UINT node, const void* p, SIZE_T n, REFIID id, void** o)
{
    if (Fault::Hit())
        return E_OUTOFMEMORY;
    return reinterpret_cast<decltype(&Root)>(real[kRoot])(d, node, p, n, id, o);
}
static HRESULT STDMETHODCALLTYPE Texture(ID3D12Device* d, const D3D12_HEAP_PROPERTIES* hp, D3D12_HEAP_FLAGS hf,
                                         const D3D12_RESOURCE_DESC* p, D3D12_RESOURCE_STATES s,
                                         const D3D12_CLEAR_VALUE* cv, REFIID id, void** o)
{
    if (Fault::Hit())
        return E_OUTOFMEMORY;
    return reinterpret_cast<decltype(&Texture)>(real[kTexture])(d, hp, hf, p, s, cv, id, o);
}
static void Hook(ID3D12Device* device)
{
    void** table = *reinterpret_cast<void***>(device);
    const auto set = [&](Slot slot, void* to)
    {
        DWORD old = 0;
        if (!VirtualProtect(&table[slot], sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
            Fail("VirtualProtect on the device's table");
        real[slot] = table[slot];
        table[slot] = to;
        VirtualProtect(&table[slot], sizeof(void*), old, &old);
    };
    set(kPipeline, reinterpret_cast<void*>(&Pipeline));
    set(kHeap, reinterpret_cast<void*>(&Heap));
    set(kRoot, reinterpret_cast<void*>(&Root));
    set(kTexture, reinterpret_cast<void*>(&Texture));
}

constexpr auto readable = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
const auto shown = readable | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;

// NR's answer with the common shift the match is for: darker, less colour, a little sharper. Alpha varies.
static void Answer(const std::vector<unsigned char>& f, std::vector<unsigned char>& n)
{
    n.resize(f.size());
    for (size_t p = 0; p < f.size(); p += 4)
    {
        const float y = .2126f * f[p] + .7152f * f[p + 1] + .0722f * f[p + 2];
        for (int c = 0; c < 3; ++c)
        {
            const float left = p >= 4 ? f[p - 4 + c] : f[p + c];
            const float v = .8f * (y + .7f * (f[p + c] - y)) + .2f * (f[p + c] - left) - 6.f;
            n[p + c] = static_cast<unsigned char>(std::lround(v < 0 ? 0 : v > 255 ? 255 : v));
        }
        n[p + 3] = static_cast<unsigned char>(p / 4 * 7 + 3);
    }
}

struct Pair
{
    ComPtr<ID3D12Resource> frame, answer;
    std::vector<unsigned char> f, n;
    UINT w, h;
    Pair(Warp214::Gpu& g, UINT width, UINT height, DXGI_FORMAT format = DXGI_FORMAT_R8G8B8A8_UNORM)
        : w(width), h(height)
    {
        frame = g.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, readable);
        answer = g.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, readable);
    }
    void Load(Warp214::Gpu& g, UINT i, uint32_t seed = 11)
    {
        Warp214::Scene(w, h, seed).Make(i, f, n);
        Answer(f, n);
        g.Upload(g.cmd.Get(), frame.Get(), readable, f.data());
        g.Upload(g.cmd.Get(), answer.Get(), readable, n.data());
    }
};

static std::vector<unsigned char> Run(Warp214::Gpu& g, ID3D12Resource* image, D3D12_RESOURCE_STATES state)
{
    Warp214::Readback rb;
    g.Record(g.cmd.Get(), image, state, rb);
    g.Run();
    return g.Bytes(rb);
}
static void Same(const std::vector<unsigned char>& a, const std::vector<unsigned char>& b, UINT w,
                 const std::string& what)
{
    const auto diff = Warp214::Diff(a, b, w, 8);
    if (!diff.empty())
        Fail(what + ": " + diff);
}
static Guard::Settings Others(UINT mask)
{
    Guard::Settings s;
    s.halo = (mask & 1) != 0;
    s.temporal = (mask & 2) != 0;
    s.hud = mask & 4 ? 1.f : 0.f;
    s.dither = (mask & 8) != 0;
    return s;
}

static UINT Order(Warp214::Gpu& g)
{
    UINT frames = 0;
    Pair p(g, 323, 193);
    for (UINT mask : { 1u, 3u, 4u, 7u, 8u, 15u })
    {
        Guard together(g.device.Get()), after(g.device.Get());
        ToneMatch match(g.device.Get());
        for (UINT i = 0; i < 12; ++i)
        {
            p.Load(g, i);
            auto s = Others(mask);
            const float strength = i < 8 ? 1.f : .4f;
            auto* matched = match.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, strength, false);
            if (matched == p.answer.Get())
                Fail("the match did not run: " + match.Error());
            // A change of strength starts the histories again, so the second guard hears of it too.
            const bool reset = i == 0 || i == 8;
            auto* expected = after.Record(g.cmd.Get(), p.frame.Get(), matched, p.w, p.h, s, reset, false);
            s.levelMatch = strength;
            auto* got = together.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, reset, false);
            if (together.MatchUnavailable() || got == p.answer.Get() || expected == matched)
                Fail("a guard did not run");
            Warp214::Readback a, b;
            g.Record(g.cmd.Get(), expected, shown, a);
            g.Record(g.cmd.Get(), got, shown, b);
            g.Run();
            Same(g.Bytes(a), g.Bytes(b), p.w, "order, guards " + std::to_string(mask) + ", frame " + std::to_string(i));
            ++frames;
        }
    }
    return frames;
}

// A direct reference must finish before the independent replay starts. In particular, a
// descriptor rewritten after Close must only belong to the replay. Order above still records
// the real match and the following guards together in a single command list.
static std::vector<unsigned char> Capture(Warp214::Gpu& g, ID3D12Resource* image, UINT width, UINT height,
                                          Guard* late = nullptr, ID3D12Resource* verified = nullptr)
{
    if (!image || image->GetDesc().Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
        image->GetDesc().Width != width || image->GetDesc().Height != height)
        Fail("missing FP16 tone output or wrong extent");
    ComPtr<ID3D12DebugCommandList> debug;
    Warp214::Check(g.cmd.As(&debug), "tone debug list");
    if (!debug->AssertResourceState(image, 0, shown))
        Fail("tone output was not returned to both shader-read states");
    Warp214::Readback rb;
    g.Record(g.cmd.Get(), image, shown, rb);
    if (!debug->AssertResourceState(image, 0, shown))
        Fail("tone readback did not restore both shader-read states");

    const auto ticket = g.value + 1;
    if (late)
    {
        Warp214::Check(g.cmd->Close(), "Close late tone list");
        late->RebindFrame(verified);
        ID3D12CommandList* lists[] = { g.cmd.Get() };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        ++g.validated;
        g.Messages();
        g.uploads.clear();
        Warp214::Check(g.allocator->Reset(), "late tone allocator reset");
        Warp214::Check(g.cmd->Reset(g.allocator.Get(), nullptr), "late tone list reset");
    }
    else
        g.Run();
    if (g.value != ticket || g.fence->GetCompletedValue() != ticket)
        Fail("tone capture crossed its submission boundary");
    return g.Bytes(rb);
}

static UINT Routes(Warp214::Gpu& g)
{
    UINT frames = 0;
    const auto start = g.validated;
    for (auto format : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM })
    {
        Pair p(g, 259, 131, format), other(g, 259, 131, format);
        Guard direct(g.device.Get()), late(g.device.Get());
        for (UINT i = 0; i < 10; ++i)
        {
            std::printf("tone routes format=%u frame=%u reference ticket=%llu\n", UINT(format), i, g.value + 1);
            std::fflush(stdout);
            p.Load(g, i);
            Guard::Settings s;
            s.levelMatch = .75f;
            auto* a = direct.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, false, false);
            const auto reference = Capture(g, a, p.w, p.h);
            std::printf("tone routes format=%u frame=%u late ticket=%llu\n", UINT(format), i, g.value + 1);
            std::fflush(stdout);
            other.Load(g, i + 5, 91); // the frame of another moment, bound while the list is recorded
            s.lateReference = true;
            auto* b = late.Record(g.cmd.Get(), other.frame.Get(), p.answer.Get(), p.w, p.h, s, false, false);
            const bool missing = i % 3 == 2;
            const auto bytes = Capture(g, b, p.w, p.h, &late, missing ? nullptr : p.frame.Get());
            if (!missing)
                Same(reference, bytes, p.w, "late reference, frame " + std::to_string(i));
            else
                for (size_t q = 0; q < p.n.size(); ++q)
                {
                    uint16_t half;
                    std::memcpy(&half, &bytes[q * 2], 2);
                    const float v = half ? std::ldexp(half >> 10 ? 1024.f + (half & 1023) : 2.f * (half & 1023),
                                                      int(half >> 10) - 25)
                                         : 0.f;
                    // BGRA rows are stored blue first; the output is always RGBA.
                    const size_t k = format == DXGI_FORMAT_B8G8R8A8_UNORM && q % 4 != 3 ? q - q % 4 + (2 - q % 4) : q;
                    if (std::lround(v * 255.f) != p.n[k])
                        Fail("a frame without a reference must show NR's answer");
                }
            ++frames;
        }
    }
    if (frames != 20 || g.validated - start != 2 * frames)
        Fail("expected 20 independently fenced direct and late pairs");
    return frames;
}

static UINT Extent(Warp214::Gpu& g)
{
    UINT frames = 0;
    const auto start = g.validated;
    ToneMatch kept(g.device.Get());
    const struct
    {
        UINT w, h, cutX, cutY, idle;
    } steps[] = { { 256, 144, 0, 0, 0 },  { 256, 144, 5, 3, 0 },   { 256, 144, 0, 0, 3 },   { 1, 1, 0, 0, 0 },
                  { 7, 9, 0, 0, 0 },      { 64, 64, 0, 0, 0 },     { 65, 63, 0, 0, 12 },    { 129, 257, 0, 0, 0 },
                  { 1282, 722, 0, 0, 0 }, { 256, 144, 64, 80, 0 }, { 256, 144, 64, 80, 9 }, { 256, 144, 0, 0, 0 } };
    for (UINT i = 0; i < std::size(steps); ++i)
    {
        const auto& st = steps[i];
        Pair p(g, st.w, st.h);
        p.Load(g, i);
        for (UINT k = 0; k < st.idle; ++k)
            kept.Idle();
        ToneMatch fresh(g.device.Get());
        const UINT w = st.w - st.cutX, h = st.h - st.cutY;
        std::printf("tone extent step=%u %ux%u kept ticket=%llu\n", i, w, h, g.value + 1);
        std::fflush(stdout);
        auto* a = kept.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), w, h, 1.f, false);
        const auto keptBytes = Capture(g, a, w, h);
        std::printf("tone extent step=%u %ux%u fresh ticket=%llu\n", i, w, h, g.value + 1);
        std::fflush(stdout);
        auto* b = fresh.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), w, h, 1.f, false);
        if (a == p.answer.Get() || b == p.answer.Get() || a->GetDesc().Width != w || a->GetDesc().Height != h)
            Fail("wrong output size " + kept.Error() + fresh.Error());
        Same(keptBytes, Capture(g, b, w, h), w, "extent step " + std::to_string(i));
        ++frames;
    }
    if (frames != 12 || g.validated - start != 2 * frames)
        Fail("expected 12 independently fenced kept and fresh pairs");
    return frames;
}

static UINT Faults(Warp214::Gpu& g)
{
    Pair p(g, 203, 117);
    // Count what a working match makes: the root signature, seven programs, the heap and twelve textures.
    int total = 0;
    {
        Guard works(g.device.Get());
        p.Load(g, 0);
        Guard::Settings s;
        s.levelMatch = 1;
        Fault::at = 0;
        Fault::calls = 0;
        Fault::active = true;
        auto* out = works.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, true, false);
        Fault::active = false;
        total = Fault::calls;
        if (out == p.answer.Get() || works.MatchUnavailable())
            Fail("the match did not run: " + works.MatchError());
        g.Run();
    }
    if (total != 1 + 7 + 1 + 12)
        Fail("expected 21 device objects, saw " + std::to_string(total));
    UINT cases = 0;
    for (int at = 1; at <= total; ++at)
        for (UINT mask : { 0u, 7u })
        {
            Guard injected(g.device.Get()), without(g.device.Get());
            for (UINT i = 0; i < 4; ++i)
            {
                p.Load(g, i);
                auto s = Others(mask);
                auto* expected = without.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, i == 0, false);
                s.levelMatch = 1;
                Fault::at = at;
                Fault::calls = 0;
                Fault::active = true;
                auto* got = injected.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, i == 0, false);
                Fault::active = false;
                if (i == 0 && Fault::calls < at)
                    Fail("the fault was not reached");
                if (!mask && i && Fault::calls)
                    Fail("a failed match was tried again");
                if (!injected.MatchUnavailable() || injected.MatchError().empty())
                    Fail("the failure was not reported");
                if (!mask)
                {
                    if (got != p.answer.Get())
                        Fail("a failed match must leave NR's answer");
                    g.Run();
                    continue;
                }
                Warp214::Readback a, b;
                g.Record(g.cmd.Get(), expected, shown, a);
                g.Record(g.cmd.Get(), got, shown, b);
                g.Run();
                Same(g.Bytes(a), g.Bytes(b), p.w, "guards after a failed match, fault " + std::to_string(at));
            }
            ++cases;
        }
    return cases;
}

static void Off(Warp214::Gpu& g)
{
    Pair p(g, 97, 65);
    p.Load(g, 0);
    Guard guard(g.device.Get());
    Guard::Settings s;
    if (s.Any() || guard.Record(g.cmd.Get(), p.frame.Get(), p.answer.Get(), p.w, p.h, s, true, false) != p.answer.Get())
        Fail("everything off must return NR's own texture");
    // The game's frame as NR's answer: nothing to take back, in every pixel.
    ToneMatch match(g.device.Get());
    auto* out = match.Record(g.cmd.Get(), p.frame.Get(), p.frame.Get(), p.w, p.h, 1.f, false);
    const auto bytes = Run(g, out, shown);
    for (size_t q = 0; q < p.f.size(); ++q)
    {
        uint16_t half;
        std::memcpy(&half, &bytes[q * 2], 2);
        const float v =
            half ? std::ldexp(half >> 10 ? 1024.f + (half & 1023) : 2.f * (half & 1023), int(half >> 10) - 25) : 0.f;
        if (std::lround(v * 255.f) != p.f[q])
            Fail("an unchanged picture must stay as it is");
    }
}

int main()
{
    Warp214::Gpu g;
    g.Init(true, true);
    if (!g.debugLayer || !g.gpuBased || !g.info)
        Fail("tone comparison requires the debug layer and verified GPU validation");
    Off(g);
    const UINT order = Order(g), routes = Routes(g), extent = Extent(g);
    Hook(g.device.Get()); // only fault injection needs the test device callbacks
    const UINT faults = Faults(g);
    g.Messages();
    if (order != 72 || faults != 42 || g.validated != 306)
        Fail("incomplete tone validation coverage");
    std::printf("PASS tone match WARP: %u frames with other guards, %u late or missing references, %u sizes and idle "
                "spans, %u failures, %s\n",
                order, routes, extent, faults, g.Mode());
}
