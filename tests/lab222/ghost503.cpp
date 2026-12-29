// Synthetic FP16 answers, real post-NR compute passes. No game, model inference or hardware timing.
#include "../warp214.h"
#include <DirectXPackedVector.h>
#include <limits>
#include "../../OptiScaler/dlssnr/amd/BoilFilter.h"

using namespace DirectX::PackedVector;
using namespace Warp214;
using Pixels = std::vector<HALF>;

int main()
{
    Gpu gpu;
    gpu.Init(true, true);
    if (!gpu.gpuBased)
        Fail("GPU validation unavailable");
    constexpr UINT w = 128, h = 48;
    constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto texture = [&](DXGI_FORMAT fmt) { return gpu.Texture(w, h, fmt, D3D12_RESOURCE_FLAG_NONE, read); };
    auto colour = texture(DXGI_FORMAT_R16G16B16A16_FLOAT), nr = texture(DXGI_FORMAT_R16G16B16A16_FLOAT);
    auto depth = texture(DXGI_FORMAT_R32_FLOAT), motion = texture(DXGI_FORMAT_R16G16_FLOAT);
    Pixels src(w*h*4), answer(w*h*4), mv(w*h*2);
    std::vector<float> z(w*h);
    AmdPreSr::Frame f;
    f.width = w;
    f.height = h;
    f.colour = colour.Get();
    f.depth = depth.Get();
    f.motion = motion.Get();
    unsigned scenes = 0, truth = 0, hits = 0;
    for (bool tracked : {false, true})
    {
        AmdPreSr::BoilFilter pass(gpu.device.Get(), tracked);
        Readback rb;
        auto run = [&](bool ghost, float boil, bool continuous) {
            auto list = gpu.cmd.Get();
            gpu.Upload(list, colour.Get(), read, src.data());
            gpu.Upload(list, nr.Get(), read, answer.data());
            gpu.Upload(list, depth.Get(), read, z.data());
            gpu.Upload(list, motion.Get(), read, mv.data());
            auto out = pass.Record(list, f, nr.Get(), continuous, boil, ghost);
            if (pass.GhostFailed())
                Fail("Silver 503 shader or D3D12 setup failed");
            if (!ghost && !boil && out != nr.Get())
                Fail("disabled effects replaced the NR texture");
            gpu.Record(list, out, read, rb);
            gpu.Run();
            if (tracked && out != nr.Get())
            {
                ID3D12CommandList* lists[] { list };
                pass.Submitted(gpu.queue.Get(), 1, lists);
                gpu.Wait();
            }
            auto bytes = gpu.Bytes(rb);
            Pixels image(answer.size());
            if (bytes.size() != image.size() * sizeof(HALF))
                Fail("unexpected output format");
            std::memcpy(image.data(), bytes.data(), bytes.size());
            if ((!continuous || f.reset) && image != answer)
                Fail("history affected first frame or cut");
            for (UINT i=0; i<w*h*4; ++i)
                if (!std::isfinite(XMConvertHalfToFloat(image[i])) || (i%4==3 && image[i]!=answer[i]))
                    Fail("nonfinite output or alpha changed");
            return image;
        };
        // Fixed subject. The road advances to the right. Only its first 'step' pixels past x=64 were covered.
        auto road = [&](bool inverted, float ground, UINT step) {
            f.depthInverted = inverted;
            for (UINT i=0; i<w*h; ++i)
            {
                const UINT x = i%w;
                const bool box = x>=32 && x<64;
                const float nearZ = box ? .2f : ground;
                z[i] = inverted ? nearZ : 1.f-nearZ;
                mv[i*2] = XMConvertFloatToHalf(box ? 0.f : -float(step));
                for (UINT c=0; c<3; ++c)
                {
                    const float value = box ? .6f : .2f;
                    src[i*4+c] = XMConvertFloatToHalf(value);
                    answer[i*4+c] = XMConvertFloatToHalf(value + .2f);
                }
                src[i*4+3] = XMConvertFloatToHalf(1.f);
                answer[i*4+3] = XMConvertFloatToHalf(.75f);
            }
        };
        // Reset a real closed but unexecuted list. The first usable recording on the same address
        // must seed both histories afresh, then classify the identical moving edge again.
        if (tracked)
        {
            road(true, .2f, 4);
            run(true, .2f, false);
            if (run(true, .2f, true) == answer || !pass.GhostHistory())
                Fail("pre-discard history");
            auto* list = gpu.cmd.Get();
            if (pass.Record(list, f, nr.Get(), true, .2f, true) == nr.Get() || !pass.GhostHistory())
                Fail("discard setup");
            Warp214::Check(list->Close(), "close discarded list");
            Warp214::Check(gpu.allocator->Reset(), "reset discarded allocator");
            Warp214::Check(list->Reset(gpu.allocator.Get(), nullptr), "reset discarded list");
            pass.DiscardRecording(list);
            if (run(true, .2f, true) != answer || !pass.GhostActive() || pass.GhostHistory())
                Fail("cancelled recording seeded history");
            if (run(true, .2f, true) == answer || !pass.GhostHistory())
                Fail("filter failed to recover after discard");
        }
        for (bool inverted : {false, true})
            for (float ground : {.1f, .2f, .3f})
                for (UINT step : {4u, 16u})
                {
                    if ((step==16) != tracked)
                        continue;
                    road(inverted, ground, step);
                    for (float boil : {0.f, .2f})
                    {
                        run(false, boil, false);
                        const auto reference = run(false, boil, true);
                        run(true, boil, false);
                        const auto filtered = run(true, boil, true);
                        ++scenes;
                        for (UINT i=0; i<w*h; ++i)
                        {
                            const UINT x = i%w;
                            const bool exposed = x>=64 && x<64+step;
                            if (exposed) ++truth;
                            for (UINT c=0; c<3; ++c)
                            {
                                const UINT p = i*4+c;
                                const float before = XMConvertHalfToFloat(reference[p]);
                                const float after = XMConvertHalfToFloat(filtered[p]);
                                if (std::abs(before-XMConvertHalfToFloat(answer[p]))>.002f)
                                    Fail("unexpected correction in the reference");
                                if (exposed ? !(after<=before-.04f && after>=XMConvertHalfToFloat(src[p])-.001f)
                                            : filtered[p]!=reference[p])
                                {
                                    std::printf("x=%u y=%u inverted=%d ground=%.1f step=%u boil=%.1f before=%g after=%g\n",
                                                x, i/w, int(inverted), ground, step, boil, before, after);
                                    Fail(exposed ? "missed reveal" : "changed unexposed control");
                                }
                            }
                            if (exposed) ++hits;
                        }
                    }
                }
        // With constant velocity a marked sample should travel, fade, and expire without spreading.
        road(true, .2f, 4);
        run(true, 0, false);
        for (UINT t=0; t<=4; ++t)
        {
            const auto image = run(true, 0, true);
            const UINT p = 4*(64+t*4);
            const float base = XMConvertHalfToFloat(answer[p]);
            const float expected = base + (XMConvertHalfToFloat(src[p])-base)*(.15625f*(4-t));
            if (std::abs(XMConvertHalfToFloat(image[p])-expected)>.0005f ||
                (t==4 && image[p]!=answer[p]) || image[p+16]!=answer[p+16])
                Fail("wrong timer, fading strength or trailing edge");
        }
        // Equal-depth motion starting from rest lacks a same-screen witness.
        road(true, .2f, 0);
        run(true, 0, false);
        road(true, .2f, 4);
        if (run(true, 0, true)!=answer)
            Fail("first movement seeded an unsupported correction");
        if (run(true, 0, true)==answer || run(false, 0, true)!=answer || run(true, 0, true)!=answer)
            Fail("history crossed disabled frame");
        // At x=64 the old sample is x=48. An unreadable midpoint (x=56) must veto the correction.
        road(true, .2f, 16);
        run(true, 0, false);
        for (UINT y=0; y<h; ++y)
            z[y*w+56] = std::numeric_limits<float>::quiet_NaN();
        auto invalid = run(true, 0, true);
        if (invalid[64*4]!=answer[64*4] || invalid[70*4]==answer[70*4])
            Fail("invalid midpoint leaked or masked an independent valid span");
        road(true, .2f, 16);
        f.reset = true;
        run(true, 0, true);
        f.reset = false;
        for (auto slot : {&f.motion, &f.depth})
        {
            auto saved = *slot;
            *slot = nullptr;
            if (run(true, 0, true)!=answer)
                Fail("missing guide");
            *slot = saved;
            if (run(true, 0, true)!=answer)
                Fail("history crossed a guide gap");
            if (run(true, 0, true)==answer)
                Fail("recovery did not resume");
        }
        // One affine road. A large relative displacement at x=80 has an exactly linear midpoint at x=72.
        for (UINT i=0; i<w*h; ++i)
        {
            z[i] = .1f + float(i%w)/1024.f;
            mv[i*2] = 0;
        }
        run(true, 0, false);
        for (UINT i=0; i<w*h; ++i)
            mv[i*2] = XMConvertFloatToHalf((64.f-float(i%w)));
        if (run(true, 0, true)[80*4]!=answer[80*4])
            Fail("seeded a smooth plane");

        // An independent test that both switches are live. Boiling still reduces temporal noise with #503 on.
        road(false, .2f, 0);
        Pixels previous[2];
        double delta[2] {};
        for (int t=0; t<5; ++t)
        {
            for (UINT i=0; i<w*h; ++i)
                for (int c=0; c<3; ++c)
                {
                    src[i*4+c] = XMConvertFloatToHalf(.035f);
                    answer[i*4+c] = XMConvertFloatToHalf(.035f+.003f*((int(i)*7+t*11+c)%5-2));
                }
            auto combined = run(true, .2f, t!=0);
            if (t)
                for (UINT i=0; i<w*h*4; ++i)
                {
                    delta[0] += std::abs(XMConvertHalfToFloat(answer[i])-XMConvertHalfToFloat(previous[0][i]));
                    delta[1] += std::abs(XMConvertHalfToFloat(combined[i])-XMConvertHalfToFloat(previous[1][i]));
                }
            previous[0] = answer;
            previous[1] = combined;
        }
        if (!(delta[1] > 0 && delta[1] < delta[0]))
            Fail("boiling disabled by #503");
        std::printf("Ghost503 tracked=%d wall mean absolute RGB delta %.7f -> %.7f\n",
                    int(tracked), delta[0]/(w*h*3*4), delta[1]/(w*h*3*4));
    }
    gpu.Messages();
    if (scenes!=24 || hits!=truth || !truth || gpu.warnings)
        Fail("matrix incomplete or validation warning");
    std::printf("PASS product Ghost503: 12 scenes x 4 modes, %u/%u reveal pixels, no stray corrections, %s, %llu warnings\n",
                hits, truth, gpu.Mode(), gpu.warnings);
}
