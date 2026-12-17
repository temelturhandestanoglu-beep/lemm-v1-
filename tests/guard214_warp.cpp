// Lemmylevni 2.1.14 (P0): GoruntuKoruma of 2.1.13 (b78b5356) against 2.1.14 on D3D12 WARP, both guards in one process
// on the same frames. After every frame each buffer the guard keeps is read back and compared on its own, bit for bit:
//   output        RGBA16F, what the compose shows
//   HUD mask      R16F, the mask the next frame reads (both guards must have one, or neither)
//   previous      RGBA8, the frame the HUD test compares the next one with
//   history       RGBA16F, temporal history (when it is on)
//   share         R32F, the share of changed blocks
//   blockFrame/blockAnswer  per-block means. With tone or colour on both guards run Blocks: compared whole. Without them
//                 2.1.14 runs Changes, which writes the same changed share (blockFrame.w) and pixel count
//                 (blockAnswer.w) but zero OKLab means: only .w is compared then. The means are read only by Apply with
//                 tone or colour, and Blocks writes them again in the same frame first; the outputs of the frames
//                 after a switch confirm it.
// On a frame where the guard makes its HUD history textures anew (the first one, after a size change or a long idle
// spell) the changed test reads a previous-frame texture nothing has written yet, in both versions alike: that frame's
// changed share (share, blockFrame.w) follows whatever the new allocation holds, and the frame resets the mask so its
// output does not use it. There only those two are left out; the output, mask, previous frame, history, the block
// means' xyz and blockAnswer are compared on every frame.
// The guard has no motion or depth inputs; frame generation's guides are compared by tests/lemmylevni2/guides214_warp.py.
// tests/lemmylevni2/guard214.py writes the two headers (namespaces Guard213 and Guard214, members public) and runs:
//   guard214_warp <w> <h> <frames> [--timing] <tone>/<colour>/<hud>/<dither>/<mode> ...
// mode bits: 2 temporal, 8 halo, 16 reset at frame 3, 32 cycles of temporal toggles, invalidation, idle frames and a
// smaller active extent; 512/1024 the scene SDR options, allowed on this path unless 8192 (an explicit Present).
#include "warp214.h"
#include "SceneSdr.h"
#include "guard_before.h"
#include "guard_after.h"
#include <chrono>
#include <string>
#include <vector>

using Warp214::Fail;

struct Case
{
    float tone = 0, colour = 0, hud = 0;
    bool dither = false;
    int mode = 0;
    std::string text;
};

static Case Parse(const char* arg)
{
    Case k;
    k.text = arg;
    int dither = 0;
    if (std::sscanf(arg, "%f/%f/%f/%d/%d", &k.tone, &k.colour, &k.hud, &dither, &k.mode) != 5)
        Fail(std::string("case ") + arg);
    k.dither = dither != 0;
    return k;
}

// One guard's buffers after a frame, recorded into the frame's list.
struct Probe
{
    Warp214::Readback output, mask, previous, history, share, blockFrame, blockAnswer;
    bool hasMask = false, hasHistory = false;
    template <class G>
    void Record(Warp214::Gpu& g, G& guard, ID3D12Resource* shown, bool temporal, bool hudOn)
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

// Only the .w float of each RGBA32F texel.
static std::vector<unsigned char> W(const std::vector<unsigned char>& texels)
{
    std::vector<unsigned char> out(texels.size() / 4);
    for (size_t i = 0, j = 0; i + 16 <= texels.size(); i += 16, j += 4)
        std::memcpy(out.data() + j, texels.data() + i + 12, 4);
    return out;
}
// The .xyz floats of each RGBA32F texel.
static std::vector<unsigned char> XYZ(const std::vector<unsigned char>& texels)
{
    std::vector<unsigned char> out(texels.size() / 16 * 12);
    for (size_t i = 0, j = 0; i + 16 <= texels.size(); i += 16, j += 12)
        std::memcpy(out.data() + j, texels.data() + i, 12);
    return out;
}

struct Totals
{
    UINT frames = 0, output = 0, mask = 0, previous = 0, history = 0, share = 0, blocksWhole = 0, blocksW = 0, off = 0;
    UINT fresh = 0; // frames that made the HUD history anew (share and blockFrame.w left out)
    double before = 0, after = 0;
    UINT timed = 0;
};

template <class S>
static S MakeSettings(const Case& k, bool temporal)
{
    S s;
    s.tone = k.tone;
    s.colour = k.colour;
    s.hud = k.hud;
    s.dither = k.dither;
    s.temporal = temporal;
    s.halo = (k.mode & 8) != 0;
    // As the product's path decides it (arastirma/renk/sahne/warp.py).
    const LemmySdr::ScenePath path { true, bool(k.mode & 2048), bool(k.mode & 8192), true, bool(k.mode & 4096),
                                     true, 0, 0, 0 };
    if (path.Allowed())
    {
        s.adaptiveBlack = (k.mode & 512) != 0;
        s.lightColour = (k.mode & 1024) != 0;
    }
    return s;
}

static void Compare(const char* what, const std::vector<unsigned char>& a, const std::vector<unsigned char>& b, UINT w,
                    UINT texel, const std::string& where)
{
    const auto d = Warp214::Diff(a, b, w, texel);
    if (!d.empty())
        Fail(where + ": " + what + " differs from 2.1.13, " + d);
}

static void RunCase(Warp214::Gpu& g, const Warp214::Scene& scene, UINT w, UINT h, UINT frames, const Case& k,
                    bool timing, Totals& total)
{
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    auto answer = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    Guard213::GoruntuKoruma before(g.device.Get());
    Guard214::GoruntuKoruma after(g.device.Get());
    Probe pa, pb;
    std::vector<unsigned char> f, n;
    ID3D12Resource *priorA = nullptr, *priorB = nullptr;
    Totals t;
    for (UINT i = 0; i < frames; ++i)
    {
        const std::string where =
            std::to_string(w) + "x" + std::to_string(h) + " case " + k.text + " frame " + std::to_string(i);
        scene.Make(i, f, n);
        g.Upload(g.cmd.Get(), frame.Get(), read, f.data());
        g.Upload(g.cmd.Get(), answer.Get(), read, n.data());
        g.Run();
        bool temporal = (k.mode & 2) != 0;
        const UINT phase = i % 8;
        UINT aw = w, ah = h;
        if (k.mode & 32)
        {
            temporal = temporal && phase != 5;
            if (phase == 2 || phase == 3)
            {
                before.Invalidate();
                after.Invalidate();
            }
            if (phase == 4)
            {
                before.Idle();
                after.Idle();
            }
            if (phase == 6)
            {
                aw -= 5;
                ah -= 3;
            }
            if (phase == 7)
                for (int j = 0; j < 9; ++j)
                {
                    before.Idle();
                    after.Idle();
                }
        }
        const auto sa = MakeSettings<Guard213::GoruntuKoruma::Settings>(k, temporal);
        const auto sb = MakeSettings<Guard214::GoruntuKoruma::Settings>(k, temporal);
        const bool reset = i == 0 || ((k.mode & 16) && i == 3);
        const bool hudOn = sb.hud > 0 || sb.temporal;
        const bool toneColour = sb.tone > 0 || sb.colour > 0;
        // The HUD history made anew in this Record (EnsureHud after a first use, ReleaseTextures or a new extent).
        const bool freshA = hudOn && (!before.mask[0] || before.width != aw || before.height != ah);
        const bool freshB = hudOn && (!after.mask[0] || after.width != aw || after.height != ah);
        if (freshA != freshB)
            Fail(where + ": the guards make their HUD history at different frames");
        ID3D12Resource *ra = nullptr, *rb = nullptr;
        auto start = std::chrono::steady_clock::now();
        try
        {
            ra = before.Record(g.cmd.Get(), frame.Get(), answer.Get(), aw, ah, sa, reset, false);
        }
        catch (const std::exception& e)
        {
            Fail(where + ": 2.1.13 guard threw: " + e.what());
        }
        if (ra != answer.Get())
            pa.Record(g, before, ra, sa.temporal, hudOn);
        g.Run();
        const double ta = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        start = std::chrono::steady_clock::now();
        try
        {
            rb = after.Record(g.cmd.Get(), frame.Get(), answer.Get(), aw, ah, sb, reset, false);
        }
        catch (const std::exception& e)
        {
            Fail(where + ": 2.1.14 guard threw: " + e.what());
        }
        if (rb != answer.Get())
            pb.Record(g, after, rb, sb.temporal, hudOn);
        g.Run();
        const double tb = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        if (i > 0)
        {
            t.before += ta;
            t.after += tb;
            ++t.timed;
        }
        if ((ra == answer.Get()) != (rb == answer.Get()))
            Fail(where + ": one guard changed the frame, the other not");
        if (rb == answer.Get())
        {
            if (sb.Any())
                Fail(where + ": the guard did not run with a setting on");
            ++t.off;
            continue;
        }
        if ((k.mode & 32) && phase == 2 && (ra != priorA || rb != priorB))
            Fail(where + ": full-size output replaced on a block switch");
        priorA = ra;
        priorB = rb;
        ++t.frames;
        Compare("output", g.Bytes(pa.output), g.Bytes(pb.output), pa.output.width, 8, where);
        ++t.output;
        if (pa.hasMask != pb.hasMask || pa.hasHistory != pb.hasHistory)
            Fail(where + ": the guards keep different buffers");
        if (pa.hasMask)
        {
            Compare("HUD mask", g.Bytes(pa.mask), g.Bytes(pb.mask), pa.mask.width, 2, where);
            Compare("previous frame", g.Bytes(pa.previous), g.Bytes(pb.previous), pa.previous.width, 4, where);
            ++t.mask;
            ++t.previous;
        }
        if (pa.hasHistory)
        {
            Compare("temporal history", g.Bytes(pa.history), g.Bytes(pb.history), pa.history.width, 8, where);
            ++t.history;
        }
        const bool fresh = freshA;
        t.fresh += fresh;
        if (!fresh)
        {
            Compare("changed share", g.Bytes(pa.share), g.Bytes(pb.share), 1, 4, where);
            ++t.share;
        }
        const auto fa = g.Bytes(pa.blockFrame), fb = g.Bytes(pb.blockFrame);
        const auto aa = g.Bytes(pa.blockAnswer), ab = g.Bytes(pb.blockAnswer);
        if (toneColour)
        {
            Compare("blockFrame.xyz (OKLab means)", XYZ(fa), XYZ(fb), pa.blockFrame.width, 12, where);
            if (!fresh)
                Compare("blockFrame.w (changed share per block)", W(fa), W(fb), pa.blockFrame.width, 4, where);
            Compare("blockAnswer", aa, ab, pa.blockAnswer.width, 16, where);
            ++t.blocksWhole;
        }
        else if (hudOn)
        {
            if (!fresh)
                Compare("blockFrame.w (changed share per block)", W(fa), W(fb), pa.blockFrame.width, 4, where);
            Compare("blockAnswer.w (pixels per block)", W(aa), W(ab), pa.blockAnswer.width, 4, where);
            ++t.blocksW;
        }
    }
    // Everything off: the result itself, nothing recorded.
    const Guard213::GoruntuKoruma::Settings offA {};
    const Guard214::GoruntuKoruma::Settings offB {};
    if (before.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, offA, false, false) != answer.Get() ||
        after.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, offB, false, false) != answer.Get())
        Fail("a guard with everything off changed the frame");
    g.Run();
    std::printf("PASS %ux%u %s: %u frames compared (%u passed through, %u made the HUD history anew); output %u, "
                "HUD mask %u, previous %u, history %u, share %u, block means whole %u / .w %u",
                w, h, k.text.c_str(), t.frames, t.off, t.fresh, t.output, t.mask, t.previous, t.history, t.share,
                t.blocksWhole, t.blocksW);
    if (timing && t.timed)
        std::printf("; WARP software ms/frame %.2f -> %.2f (record, submit, readback, wait; not GPU time)",
                    t.before / t.timed, t.after / t.timed);
    std::printf("\n");
    std::fflush(stdout);
    total.frames += t.frames;
    total.output += t.output;
    total.mask += t.mask;
    total.previous += t.previous;
    total.history += t.history;
    total.share += t.share;
    total.blocksWhole += t.blocksWhole;
    total.blocksW += t.blocksW;
    total.off += t.off;
    total.fresh += t.fresh;
}

int main(int argc, char** argv)
{
    if (argc < 5)
        Fail("usage: guard214_warp <w> <h> <frames> [--timing] <tone>/<colour>/<hud>/<dither>/<mode> ...");
    const UINT w = UINT(std::atoi(argv[1])), h = UINT(std::atoi(argv[2])), frames = UINT(std::atoi(argv[3]));
    bool timing = false;
    std::vector<Case> cases;
    for (int i = 4; i < argc; ++i)
        if (!std::strcmp(argv[i], "--timing"))
            timing = true;
        else
            cases.push_back(Parse(argv[i]));
    Warp214::Gpu g;
    g.Init(true, false);
    Warp214::Scene scene(w, h, w * 31 + h);
    Totals total;
    for (const auto& k : cases)
        RunCase(g, scene, w, h, frames, k, timing, total);
    std::printf("TOTAL %ux%u: %u frames; output %u, HUD mask %u, previous %u, history %u, share %u, block means whole "
                "%u / .w %u; %s, %llu submissions validated\n",
                w, h, total.frames, total.output, total.mask, total.previous, total.history, total.share,
                total.blocksWhole, total.blocksW, g.Mode(), static_cast<unsigned long long>(g.validated));
    return 0;
}
