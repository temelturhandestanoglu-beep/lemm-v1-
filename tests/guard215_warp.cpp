// Lemmylevni 2.1.15 · the image guard's P1 candidates on WARP (D3D12 debug layer).
//
// P1-C (product): Record writes the views that do not change (t3 t4 t6 u0 u1 u2 u3 u6) once per descriptor set and
// generation. 2.1.14's guard (Guard214, from its fixed commit) and the working tree's (Guard215) run the same frames;
// every SRV and UAV the device creates is counted through its vtable (slots 18 and 19) and every buffer is compared on
// every frame: output, HUD mask, previous frame, temporal history, changed share, both block textures. From a cold
// start, 1,000 active frames must take 16,000 view writes in 2.1.14 and 8,064 in 2.1.15 (128 for the first eight sets,
// then 8 per frame). Then: 8 and 9 idle frames, sizes A -> B -> A, HUD and history toggles, the Changes failure path,
// tone/colour, and a new device object pair halfway (a device refresh).
//
// P1-A (test variant only, Guard215A): the temporal filter's 5x5 change test is skipped when every 16x16 block the
// window touches has blockFrame.w == 0. Guard215A must equal Guard215 in every buffer on: a single changed pixel at
// every position of small surfaces (RGBA8, the scene SDR variant, RGB10A2 with 1-3 code steps around the 0.5/255
// threshold), sparse random changes, smoke, fast reversal, tone/colour (Blocks) and HUD-only (Changes), each from a
// reset. The share of pixels that still run the full 5x5 test is counted from the block textures; both variants'
// Apply and Scene programs are disassembled to count loads and branches; WARP software time is measured but is not GPU
// time.
//
// tests/lemmylevni2/guard215.py writes the three headers and runs: guard215_warp [--timing]
#include "warp214.h"
#include "SceneSdr.h"
#include "guard_214.h"
#include "guard_215.h"
#include "guard_215a.h"
#include <cctype>
#include <chrono>
#include <random>
#include <string>
#include <vector>

using Warp214::Fail;

// ---- every SRV and UAV the device writes --------------------------------------------------------------------------
static UINT64 g_views = 0;
using SrvFn = void(STDMETHODCALLTYPE*)(ID3D12Device*, ID3D12Resource*, const D3D12_SHADER_RESOURCE_VIEW_DESC*,
                                       D3D12_CPU_DESCRIPTOR_HANDLE);
using UavFn = void(STDMETHODCALLTYPE*)(ID3D12Device*, ID3D12Resource*, ID3D12Resource*,
                                       const D3D12_UNORDERED_ACCESS_VIEW_DESC*, D3D12_CPU_DESCRIPTOR_HANDLE);
static SrvFn realSrv;
static UavFn realUav;
static void STDMETHODCALLTYPE HookedSrv(ID3D12Device* d, ID3D12Resource* r, const D3D12_SHADER_RESOURCE_VIEW_DESC* v,
                                        D3D12_CPU_DESCRIPTOR_HANDLE h)
{
    ++g_views;
    realSrv(d, r, v, h);
}
static void STDMETHODCALLTYPE HookedUav(ID3D12Device* d, ID3D12Resource* r, ID3D12Resource* c,
                                        const D3D12_UNORDERED_ACCESS_VIEW_DESC* v, D3D12_CPU_DESCRIPTOR_HANDLE h)
{
    ++g_views;
    realUav(d, r, c, v, h);
}
static void HookViews(ID3D12Device* device)
{
    // IUnknown 3, ID3D12Object 4, then GetNodeCount ... CreateConstantBufferView (17): SRV 18, UAV 19.
    void** table = *reinterpret_cast<void***>(device);
    DWORD old = 0;
    if (!VirtualProtect(&table[18], 2 * sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
        Fail("VirtualProtect on the device's table");
    realSrv = reinterpret_cast<SrvFn>(table[18]);
    realUav = reinterpret_cast<UavFn>(table[19]);
    table[18] = reinterpret_cast<void*>(&HookedSrv);
    table[19] = reinterpret_cast<void*>(&HookedUav);
    VirtualProtect(&table[18], 2 * sizeof(void*), old, &old);
}

// ---- one guard's buffers after a frame --------------------------------------------------------------------------
struct Probe
{
    Warp214::Readback output, mask, previous, history, share, blockFrame, blockAnswer;
    bool hasMask = false, hasHistory = false;
    template <class G> void Record(Warp214::Gpu& g, G& guard, ID3D12Resource* shown, bool temporal, bool hudOn)
    {
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        g.Record(g.cmd.Get(), shown, read, output);
        hasMask = hudOn && guard.mask[guard.current] && guard.previous[guard.current];
        if (hasMask)
        {
            g.Record(g.cmd.Get(), guard.mask[guard.current].Get(), read, mask);
            g.Record(g.cmd.Get(), guard.previous[guard.current].Get(), read, previous);
        }
        hasHistory = temporal && guard.history[guard.current];
        if (hasHistory)
            g.Record(g.cmd.Get(), guard.history[guard.current].Get(), read, history);
        g.Record(g.cmd.Get(), guard.share.Get(), read, share);
        g.Record(g.cmd.Get(), guard.blockFrame.Get(), read, blockFrame);
        g.Record(g.cmd.Get(), guard.blockAnswer.Get(), read, blockAnswer);
    }
};

static void Same(Warp214::Gpu& g, const char* what, const Warp214::Readback& a, const Warp214::Readback& b,
                 const std::string& where)
{
    const auto x = g.Bytes(a), y = g.Bytes(b);
    if (x != y)
        Fail(where + ": " + what + " differs, " + Warp214::Diff(x, y, a.width, a.texel));
}

static UINT Compare(Warp214::Gpu& g, const Probe& a, const Probe& b, const std::string& where)
{
    if (a.hasMask != b.hasMask || a.hasHistory != b.hasHistory)
        Fail(where + ": the guards keep different histories");
    Same(g, "output", a.output, b.output, where);
    if (a.hasMask)
    {
        Same(g, "HUD mask", a.mask, b.mask, where);
        Same(g, "previous frame", a.previous, b.previous, where);
    }
    if (a.hasHistory)
        Same(g, "temporal history", a.history, b.history, where);
    Same(g, "changed share", a.share, b.share, where);
    Same(g, "blockFrame", a.blockFrame, b.blockFrame, where);
    Same(g, "blockAnswer", a.blockAnswer, b.blockAnswer, where);
    return 1;
}

template <class S> static S Settings(float tone, float colour, float hud, bool temporal, bool dither, bool black)
{
    S s;
    s.tone = tone;
    s.colour = colour;
    s.hud = hud;
    s.temporal = temporal;
    s.dither = dither;
    s.adaptiveBlack = black;
    return s;
}

static double Now()
{
    return std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// ---- P1-C ---------------------------------------------------------------------------------------------------------
struct Step
{
    enum Kind
    {
        Frame,
        Idle,
        Refresh
    } kind = Frame;
    UINT w = 96, h = 64;
    float tone = 0, colour = 0, hud = 1;
    bool temporal = true, dither = false, changesFailed = false;
};

struct Views
{
    UINT64 old = 0, now = 0, own = 0;
    double oldUs = 0, nowUs = 0;
    UINT frames = 0;
};

static Views RunViews(Warp214::Gpu& g, const char* name, const std::vector<Step>& steps, bool compare = true)
{
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto a = std::make_unique<Guard214::GoruntuKoruma>(g.device.Get());
    auto b = std::make_unique<Guard215::GoruntuKoruma>(g.device.Get());
    Views v;
    UINT64 ownBase = 0;
    UINT tw = 0, th = 0, i = 0;
    Warp214::ComPtr<ID3D12Resource> frame, answer;
    std::unique_ptr<Warp214::Scene> scene;
    std::vector<unsigned char> f, n;
    for (const Step& s : steps)
    {
        if (s.kind == Step::Idle)
        {
            a->Idle();
            b->Idle();
            continue;
        }
        if (s.kind == Step::Refresh)
        {
            v.own += b->viewWrites - ownBase;
            a = std::make_unique<Guard214::GoruntuKoruma>(g.device.Get());
            b = std::make_unique<Guard215::GoruntuKoruma>(g.device.Get());
            ownBase = 0;
            continue;
        }
        if (s.w != tw || s.h != th)
        {
            tw = s.w;
            th = s.h;
            frame = g.Texture(tw, th, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
            answer = g.Texture(tw, th, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
            scene = std::make_unique<Warp214::Scene>(tw, th, tw * 7 + th);
        }
        if (s.changesFailed)
            a->changesFailed = b->changesFailed = true;
        scene->Make(i % 16, f, n);
        g.Upload(g.cmd.Get(), frame.Get(), read, f.data());
        g.Upload(g.cmd.Get(), answer.Get(), read, n.data());
        g.Run();
        const auto sa = Settings<Guard214::GoruntuKoruma::Settings>(s.tone, s.colour, s.hud, s.temporal, s.dither,
                                                                     false);
        const auto sb = Settings<Guard215::GoruntuKoruma::Settings>(s.tone, s.colour, s.hud, s.temporal, s.dither,
                                                                     false);
        UINT64 before = g_views;
        double t = Now();
        auto* ra = a->Record(g.cmd.Get(), frame.Get(), answer.Get(), tw, th, sa, i == 0, false);
        v.oldUs += Now() - t;
        v.old += g_views - before;
        before = g_views;
        t = Now();
        auto* rb = b->Record(g.cmd.Get(), frame.Get(), answer.Get(), tw, th, sb, i == 0, false);
        v.nowUs += Now() - t;
        v.now += g_views - before;
        const bool hudOn = s.hud > 0 || s.temporal;
        Probe pa, pb;
        if (compare)
        {
            pa.Record(g, *a, ra, s.temporal, hudOn);
            pb.Record(g, *b, rb, s.temporal, hudOn);
        }
        g.Run();
        if (compare)
            Compare(g, pa, pb, std::string(name) + " frame " + std::to_string(i));
        ++v.frames;
        ++i;
    }
    v.own += b->viewWrites - ownBase;
    if (v.own != v.now)
        Fail(std::string(name) + ": the guard counted " + std::to_string(v.own) + " view writes, the device " +
             std::to_string(v.now));
    return v;
}

static void Expect(const char* name, const Views& v, UINT64 old, UINT64 now)
{
    if (v.old != old || v.now != now)
        Fail(std::string(name) + ": view writes 2.1.14 " + std::to_string(v.old) + " (expected " +
             std::to_string(old) + "), 2.1.15 " + std::to_string(v.now) + " (expected " + std::to_string(now) + ")");
    std::printf("PASS P1-C %s: %u frames identical in every buffer; view writes 2.1.14 %llu, 2.1.15 %llu\n", name,
                v.frames, static_cast<unsigned long long>(v.old), static_cast<unsigned long long>(v.now));
}

static void P1C(Warp214::Gpu& g)
{
    // Cold start, 1,000 active frames, every buffer compared on every frame.
    {
        std::vector<Step> steps(1000);
        const Views v = RunViews(g, "1000 frames", steps);
        Expect("1000 active frames from a cold start (HUD + temporal)", v, 16000, 8064);
        std::printf("  Record CPU time over the 1000 frames (WARP + debug layer, readbacks excluded): 2.1.14 %.1f us, "
                    "2.1.15 %.1f us a frame\n",
                    v.oldUs / v.frames, v.nowUs / v.frames);
    }
    // The same without the comparison, three times, for the CPU time only.
    {
        double oldUs = 0, nowUs = 0;
        UINT frames = 0;
        for (int r = 0; r < 3; ++r)
        {
            const Views v = RunViews(g, "timing", std::vector<Step>(1000), false);
            oldUs += v.oldUs;
            nowUs += v.nowUs;
            frames += v.frames;
        }
        std::printf("  Record CPU time, 3 x 1000 frames without readbacks (WARP + debug layer): 2.1.14 %.2f us, "
                    "2.1.15 %.2f us a frame\n",
                    oldUs / frames, nowUs / frames);
    }
    auto frames = [](UINT n, Step s = {}) { return std::vector<Step>(n, s); };
    auto join = [](std::vector<Step> a, const std::vector<Step>& b)
    {
        a.insert(a.end(), b.begin(), b.end());
        return a;
    };
    Step idle;
    idle.kind = Step::Idle;
    Step refresh;
    refresh.kind = Step::Refresh;
    // 8 idle frames keep the textures (and the sets' views); 9 release them.
    Expect("20 frames, 8 idle, 20 frames", RunViews(g, "idle8", join(join(frames(20), frames(8, idle)), frames(20))),
           640, 128 + 8 * 32);
    Expect("20 frames, 9 idle, 20 frames",
           RunViews(g, "idle9", join(join(frames(20), frames(9, idle)), frames(20))), 640, 2 * (128 + 8 * 12));
    // Sizes A -> B -> A: every size change makes new textures.
    {
        Step b;
        b.w = 80;
        b.h = 48;
        Expect("sizes 96x64 -> 80x48 -> 96x64, 10 frames each",
               RunViews(g, "sizes", join(join(frames(10), frames(10, b)), frames(10))), 480, 3 * (128 + 8 * 2));
    }
    // HUD and history toggles (dither keeps the guard on): the constant views stay.
    {
        std::vector<Step> steps;
        for (int k = 0; k < 6; ++k)
        {
            Step s;
            s.dither = true;
            s.hud = k % 2 ? 0.f : 1.f;
            s.temporal = k % 3 != 1;
            for (int j = 0; j < 5; ++j)
                steps.push_back(s);
        }
        Expect("HUD and temporal history toggled every 5 frames, 30 frames", RunViews(g, "toggles", steps), 480,
               128 + 8 * 22);
    }
    // The Changes failure path (Blocks runs) and tone/colour.
    {
        Step s;
        s.changesFailed = true;
        Expect("Changes unavailable, Blocks in its place, 20 frames", RunViews(g, "changes", frames(20, s)), 320,
               128 + 8 * 12);
        Step t;
        t.tone = .35f;
        t.colour = .25f;
        t.hud = .4f;
        t.dither = true;
        Expect("tone, colour, HUD, temporal, dither, 20 frames", RunViews(g, "tone", frames(20, t)), 320,
               128 + 8 * 12);
    }
    // A new pair of guards halfway, as after a device refresh.
    Expect("a new guard object halfway (device refresh), 2 x 20 frames",
           RunViews(g, "refresh", join(join(frames(20), std::vector<Step> { refresh }), frames(20))), 640,
           2 * (128 + 8 * 12));
}

// ---- P1-A ---------------------------------------------------------------------------------------------------------
struct Fallback
{
    UINT64 pixels = 0, full = 0;
};

// Of the active pixels, how many touch a 16x16 block whose changed share is not zero: those still run the 5x5 test.
static void CountFallback(const std::vector<unsigned char>& blocks, UINT bwTexels, UINT w, UINT h, Fallback& out)
{
    auto moved = [&](int bx, int by)
    {
        float v = 0;
        std::memcpy(&v, blocks.data() + (size_t(by) * bwTexels + bx) * 16 + 12, 4);
        return v != 0.f;
    };
    for (UINT y = 0; y < h; ++y)
        for (UINT x = 0; x < w; ++x)
        {
            const int x0 = std::max(int(x) - 2, 0) / 16, x1 = std::min(int(x) + 2, int(w) - 1) / 16;
            const int y0 = std::max(int(y) - 2, 0) / 16, y1 = std::min(int(y) + 2, int(h) - 1) / 16;
            ++out.pixels;
            out.full += moved(x0, y0) || moved(x1, y0) || moved(x0, y1) || moved(x1, y1);
        }
}

struct Source
{
    // The frames of one sequence: 8-bit RGBA or 10-bit RGB10A2 texels, and the answer next to each.
    std::vector<std::vector<unsigned char>> frames, answers;
};

static unsigned char Clamp8(int v) { return static_cast<unsigned char>(std::clamp(v, 0, 255)); }

static std::vector<unsigned char> Base8(UINT w, UINT h, int seed)
{
    std::vector<unsigned char> f(size_t(w) * h * 4);
    for (UINT y = 0; y < h; ++y)
        for (UINT x = 0; x < w; ++x)
        {
            unsigned char* p = f.data() + (size_t(y) * w + x) * 4;
            p[0] = Clamp8(40 + int(x * 5 + y * 2 + seed) % 170);
            p[1] = Clamp8(60 + int(x * 3 + y * 7 + seed * 3) % 150);
            p[2] = Clamp8(30 + int(x * 11 + y * 5 + seed * 7) % 190);
            p[3] = 255;
        }
    return f;
}

static std::vector<unsigned char> Answer8(const std::vector<unsigned char>& f)
{
    std::vector<unsigned char> n(f);
    for (size_t i = 0; i < n.size(); i += 4)
        for (int c = 0; c < 3; ++c)
            n[i + c] = Clamp8(int(n[i + c]) + 6 + int((i / 4 + c) % 5));
    return n;
}

static uint32_t Pack10(UINT r, UINT g, UINT b) { return (r & 1023) | (g & 1023) << 10 | (b & 1023) << 20 | 3u << 30; }

static std::vector<unsigned char> Base10(UINT w, UINT h, int seed)
{
    std::vector<unsigned char> f(size_t(w) * h * 4);
    for (UINT y = 0; y < h; ++y)
        for (UINT x = 0; x < w; ++x)
        {
            const uint32_t v = Pack10(160 + (x * 21 + y * 9 + seed) % 680, 240 + (x * 13 + y * 29) % 600,
                                      120 + (x * 43 + y * 19 + seed * 5) % 760);
            std::memcpy(f.data() + (size_t(y) * w + x) * 4, &v, 4);
        }
    return f;
}

static std::vector<unsigned char> Answer10(const std::vector<unsigned char>& f)
{
    std::vector<unsigned char> n(f);
    for (size_t i = 0; i < n.size(); i += 4)
    {
        uint32_t v;
        std::memcpy(&v, n.data() + i, 4);
        const UINT r = std::min<UINT>((v & 1023) + 20, 1023), g = std::min<UINT>((v >> 10 & 1023) + 24, 1023),
                   b = std::min<UINT>((v >> 20 & 1023) + 18, 1023);
        v = Pack10(r, g, b);
        std::memcpy(n.data() + i, &v, 4);
    }
    return n;
}

// Base, base again, then every pixel changed alone, each followed by the base frame.
static Source Walk(UINT w, UINT h, bool tenBit)
{
    Source s;
    const auto base = tenBit ? Base10(w, h, 3) : Base8(w, h, 3);
    const auto answer = tenBit ? Answer10(base) : Answer8(base);
    s.frames = { base, base };
    s.answers = { answer, answer };
    for (UINT p = 0; p < w * h; ++p)
    {
        auto f = base;
        unsigned char* t = f.data() + size_t(p) * 4;
        if (tenBit)
        {
            uint32_t v;
            std::memcpy(&v, t, 4);
            const UINT step = 1 + p % 3; // 1, 2 or 3 codes of 1023 around the 0.5/255 threshold
            v = Pack10((v & 1023) + step, v >> 10 & 1023, v >> 20 & 1023);
            std::memcpy(t, &v, 4);
        }
        else
            t[p % 3] = Clamp8(int(t[p % 3]) + (p % 2 ? 1 : 40));
        s.frames.push_back(f);
        s.answers.push_back(tenBit ? Answer10(f) : Answer8(f));
        s.frames.push_back(base);
        s.answers.push_back(answer);
    }
    return s;
}

// Sparse random changes, a moving noisy patch (smoke) and a fast A/B reversal.
static Source Mixed(UINT w, UINT h)
{
    Source s;
    std::mt19937 rng(215);
    auto base = Base8(w, h, 11), other = Base8(w, h, 47);
    for (int i = 0; i < 60; ++i)
    {
        std::vector<unsigned char> f = i >= 40 ? (i % 2 ? other : base) : base;
        if (i < 20)
            for (int k = 0; k < int(w * h / 100); ++k)
            {
                const size_t p = rng() % (size_t(w) * h);
                f[p * 4 + rng() % 3] = Clamp8(int(rng() % 256));
            }
        else if (i < 40)
        {
            const UINT cx = (i * 5) % w, cy = (i * 3) % h;
            for (UINT y = cy; y < std::min(cy + 13, h); ++y)
                for (UINT x = cx; x < std::min(cx + 17, w); ++x)
                    for (int c = 0; c < 3; ++c)
                        f[(size_t(y) * w + x) * 4 + c] = Clamp8(int(f[(size_t(y) * w + x) * 4 + c]) + int(rng() % 9) - 4);
        }
        s.frames.push_back(f);
        s.answers.push_back(Answer8(f));
    }
    return s;
}

struct Variant
{
    const char* name;
    float tone, colour, hud;
    bool black;
};

static void RunVariant(Warp214::Gpu& g, const char* label, const Source& src, UINT w, UINT h, bool tenBit,
                       const Variant& k, Fallback& fb, UINT& frames)
{
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    const DXGI_FORMAT format = tenBit ? DXGI_FORMAT_R10G10B10A2_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
    auto frame = g.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, read);
    auto answer = g.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, read);
    Guard215::GoruntuKoruma a(g.device.Get());
    Guard215A::GoruntuKoruma b(g.device.Get());
    const auto sa = Settings<Guard215::GoruntuKoruma::Settings>(k.tone, k.colour, k.hud, true, false, k.black);
    const auto sb = Settings<Guard215A::GoruntuKoruma::Settings>(k.tone, k.colour, k.hud, true, false, k.black);
    for (size_t i = 0; i < src.frames.size(); ++i)
    {
        g.Upload(g.cmd.Get(), frame.Get(), read, src.frames[i].data());
        g.Upload(g.cmd.Get(), answer.Get(), read, src.answers[i].data());
        g.Run();
        auto* ra = a.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, sa, i == 0, tenBit);
        auto* rb = b.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, sb, i == 0, tenBit);
        Probe pa, pb;
        pa.Record(g, a, ra, true, true);
        pb.Record(g, b, rb, true, true);
        g.Run();
        Compare(g, pa, pb, std::string(label) + " " + k.name + " frame " + std::to_string(i));
        if (i > 0)
            CountFallback(g.Bytes(pa.blockFrame), pa.blockFrame.width, w, h, fb);
        ++frames;
    }
}

static void P1A(Warp214::Gpu& g)
{
    const Variant light { "HUD + temporal (Changes)", 0, 0, 1, false };
    const Variant scene { "HUD + temporal, scene SDR", 0, 0, 1, true };
    const Variant full { "tone/colour + HUD + temporal (Blocks)", .35f, .25f, .4f, false };
    struct Run
    {
        const char* label;
        UINT w, h;
        bool tenBit;
        std::vector<Variant> variants;
        int source; // 0 walk, 1 mixed
    } runs[] = {
        { "walk 40x36 RGBA8", 40, 36, false, { light, full }, 0 },
        { "walk 23x19 RGBA8", 23, 19, false, { scene }, 0 },
        { "walk 21x17 RGB10A2", 21, 17, true, { light }, 0 },
        { "mixed 97x61 RGBA8", 97, 61, false, { light, scene, full }, 1 },
    };
    UINT total = 0;
    Fallback all;
    for (const Run& r : runs)
    {
        const Source src = r.source == 0 ? Walk(r.w, r.h, r.tenBit) : Mixed(r.w, r.h);
        for (const Variant& k : r.variants)
        {
            Fallback fb;
            UINT frames = 0;
            RunVariant(g, r.label, src, r.w, r.h, r.tenBit, k, fb, frames);
            total += frames;
            all.pixels += fb.pixels;
            all.full += fb.full;
            std::printf("PASS P1-A %s, %s: %u frames identical in every buffer; %.2f%% of pixels still run the full "
                        "5x5 test\n",
                        r.label, k.name, frames, 100.0 * fb.full / std::max<UINT64>(fb.pixels, 1));
        }
    }
    std::printf("PASS P1-A: %u frames, the test variant equals 2.1.15 in output, HUD mask, previous frame, temporal "
                "history, changed share and block textures; %.2f%% of pixels fall back to the full 5x5 test\n",
                total, 100.0 * all.full / std::max<UINT64>(all.pixels, 1));
}

// Loads and branches in each variant's Apply and Scene programs.
static void Disassemble()
{
    auto count = [](const char* src, size_t size, bool sceneSdr, const char* label)
    {
        const D3D_SHADER_MACRO defines[] = { { "LEMMY_SCENE_SDR", "1" }, { nullptr, nullptr } };
        Warp214::ComPtr<ID3DBlob> b, e, text;
        if (FAILED(D3DCompile(src, size, label, sceneSdr ? defines : nullptr, nullptr, "Apply", "cs_5_0", 0, 0, &b,
                              &e)))
            Fail(std::string(label) + ": " + (e ? static_cast<const char*>(e->GetBufferPointer()) : "compile"));
        if (FAILED(D3DDisassemble(b->GetBufferPointer(), b->GetBufferSize(), 0, nullptr, &text)))
            Fail("D3DDisassemble");
        const std::string t(static_cast<const char*>(text->GetBufferPointer()), text->GetBufferSize());
        UINT lines = 0, loads = 0, branches = 0;
        size_t at = 0;
        while ((at = t.find('\n', at)) != std::string::npos)
        {
            ++at;
            const size_t end = t.find('\n', at);
            const std::string line = t.substr(at, end == std::string::npos ? std::string::npos : end - at);
            const size_t c = line.find_first_not_of(' ');
            if (c == std::string::npos || line[c] == '/' || !std::isalpha(static_cast<unsigned char>(line[c])))
                continue;
            ++lines;
            const std::string op = line.substr(c, line.find(' ', c) - c);
            loads += op.rfind("ld", 0) == 0;
            branches += op == "if_nz" || op == "if_z" || op == "loop" || op == "breakc_nz" || op == "breakc_z" ||
                        op == "else";
        }
        std::printf("  %s: %u instructions, %u loads, %u branch instructions, %zu bytes\n", label, lines, loads,
                    branches, b->GetBufferSize());
    };
    count(Guard215::GoruntuKorumaShader, sizeof(Guard215::GoruntuKorumaShader), false, "2.1.15 Apply");
    count(Guard215A::GoruntuKorumaShader, sizeof(Guard215A::GoruntuKorumaShader), false, "P1-A Apply");
    count(Guard215::GoruntuKorumaShader, sizeof(Guard215::GoruntuKorumaShader), true, "2.1.15 Scene");
    count(Guard215A::GoruntuKorumaShader, sizeof(Guard215A::GoruntuKorumaShader), true, "P1-A Scene");
}

// WARP software time of whole frames (record, submit, wait) at 1080p: static, panning and sparse particles.
static void Timing(Warp214::Gpu& g)
{
    const UINT w = 1920, h = 1080;
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    auto answer = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    Warp214::Scene pan(w, h, 1080);
    const auto base = Base8(w, h, 5);
    for (int kind = 0; kind < 3; ++kind)
    {
        Guard215::GoruntuKoruma a(g.device.Get());
        Guard215A::GoruntuKoruma b(g.device.Get());
        const auto sa = Settings<Guard215::GoruntuKoruma::Settings>(0, 0, 1, true, false, false);
        const auto sb = Settings<Guard215A::GoruntuKoruma::Settings>(0, 0, 1, true, false, false);
        double ta = 0, tb = 0;
        std::mt19937 rng(7);
        std::vector<unsigned char> f, n;
        for (int i = 0; i < 6; ++i)
        {
            if (kind == 1)
                pan.Make(UINT(i), f, n);
            else
            {
                f = base;
                if (kind == 2)
                    for (int k = 0; k < 600; ++k)
                        f[(rng() % (size_t(w) * h)) * 4] = Clamp8(int(rng() % 256));
                n = Answer8(f);
            }
            g.Upload(g.cmd.Get(), frame.Get(), read, f.data());
            g.Upload(g.cmd.Get(), answer.Get(), read, n.data());
            g.Run();
            double t = Now();
            a.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, sa, i == 0, false);
            g.Run();
            if (i > 1)
                ta += Now() - t;
            t = Now();
            b.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, sb, i == 0, false);
            g.Run();
            if (i > 1)
                tb += Now() - t;
        }
        std::printf("  WARP software time, 1080p %s, HUD + temporal: 2.1.15 %.2f ms, P1-A %.2f ms a frame (not GPU "
                    "time)\n",
                    kind == 0 ? "static" : kind == 1 ? "panning scene" : "600 sparse particles", ta / 4000,
                    tb / 4000);
    }
}

// P1-B (analysis): what Context::output (the compose shader's target, unused while Compose copies) costs: the
// allocation the device reports for it and the time of a first CreateCommittedResource on WARP (not a driver's).
static void P1B(Warp214::Gpu& g)
{
    struct Size
    {
        UINT w, h;
        DXGI_FORMAT f;
        const char* name;
    } sizes[] = { { 2560, 1440, DXGI_FORMAT_R8G8B8A8_UNORM, "1440p RGBA8" },
                  { 2560, 1440, DXGI_FORMAT_R10G10B10A2_UNORM, "1440p RGB10A2" },
                  { 3840, 2160, DXGI_FORMAT_R8G8B8A8_UNORM, "4K RGBA8" },
                  { 3840, 2160, DXGI_FORMAT_R10G10B10A2_UNORM, "4K RGB10A2" } };
    for (const Size& z : sizes)
    {
        D3D12_RESOURCE_DESC r {};
        r.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        r.Width = z.w;
        r.Height = z.h;
        r.DepthOrArraySize = 1;
        r.MipLevels = 1;
        r.Format = z.f;
        r.SampleDesc.Count = 1;
        r.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        const auto info = g.device->GetResourceAllocationInfo(0, 1, &r);
        const double t = Now();
        auto tex = g.Texture(z.w, z.h, z.f, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        const double us = Now() - t;
        std::printf("  P1-B Context::output %s: %.2f MiB of pixels, the device reserves %.2f MiB (alignment %llu); "
                    "first CreateCommittedResource on WARP %.0f us\n",
                    z.name, double(z.w) * z.h * 4 / 1048576.0, double(info.SizeInBytes) / 1048576.0,
                    static_cast<unsigned long long>(info.Alignment), us);
    }
}

int main(int argc, char** argv)
{
    const bool timing = argc > 1 && !std::strcmp(argv[1], "--timing");
    Warp214::Gpu g;
    g.Init(true, false);
    HookViews(g.device.Get());
    P1C(g);
    P1A(g);
    Disassemble();
    P1B(g);
    if (timing)
        Timing(g);
    std::printf("TOTAL guard215: %s, %llu submissions validated\n", g.Mode(),
                static_cast<unsigned long long>(g.validated));
    return 0;
}
