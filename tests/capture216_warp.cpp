// Exercise the product's single-list triple readback using WARP. No game, screenshot request or local user folder.
#define WARP214_NO_AGILITY
#include "warp214.h"
#include "../OptiScaler/dlssnr/amd/FrameCapture216.h"

int main()
{
    Warp214::Gpu g;
    g.Init(false, false);
    for (auto w : { 643u, 3840u })
    {
        const UINT h = w == 643 ? 367u : 2160u;
        const UINT pad = w == 643 ? 9u : 0u;
        const auto fmt = w == 643 ? DXGI_FORMAT_B8G8R8A8_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
        const auto common = D3D12_RESOURCE_STATE_COMMON;
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        auto input = g.Texture(w, h, fmt, D3D12_RESOURCE_FLAG_NONE);
        auto nr = g.Texture(w + pad, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
        auto output = g.Texture(w, h, fmt, D3D12_RESOURCE_FLAG_NONE);
        auto ten = g.Texture(w, h, DXGI_FORMAT_R10G10B10A2_UNORM, D3D12_RESOURCE_FLAG_NONE);
        auto* list = g.cmd.Get();
        std::vector<uint32_t> src(size_t(w) * h), answer(size_t(w + pad) * h), shown(size_t(w) * h);
        for (UINT y = 0; y < h; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                src[y * w + x] = 0xa5000000u + y * w + x;
                answer[y * (w + pad) + x] = 0xb6000000u + y * w + x;
                shown[y * w + x] = 0xc7000000u + y * w + x;
            }
        g.Upload(list, input.Get(), common, src.data());
        g.Upload(list, nr.Get(), read, answer.data());
        g.Upload(list, output.Get(), common, shown.data());
        LemmyCapture216::Capture c;
        if (c.Record(g.device.Get(), list, w, h, ten.Get(), nr.Get(), output.Get(), common) ||
            c.Record(g.device.Get(), list, w + 1, h, input.Get(), nr.Get(), output.Get(), common))
            Warp214::Fail("unsupported source captured");
        if (!c.Record(g.device.Get(), list, w, h, input.Get(), nr.Get(), output.Get(), common) ||
            c.Record(g.device.Get(), list, w, h, input.Get(), nr.Get(), output.Get(), common))
            Warp214::Fail("capture admission");
        c.job->ticket = g.value + 1;
        c.Collect(g.fence.Get());
        if (!c.job)
            Warp214::Fail("early map");
        // A second readback from the expected states catches accidental writes and state mismatches.
        Warp214::Readback after[3];
        g.Record(list, input.Get(), common, after[0]);
        g.Record(list, nr.Get(), read, after[1]);
        g.Record(list, output.Get(), common, after[2]);
        g.Run();
        const uint32_t* data[] = { src.data(), answer.data(), shown.data() };
        for (unsigned i = 0; i < 3; ++i)
        {
            Warp214::Readback plane { c.job->buffer, c.job->footprint[i], w, h, 4 };
            const auto bytes = g.Bytes(plane);
            if (bytes != g.Bytes(after[i], w, h))
                Warp214::Fail("capture changed the image");
            for (UINT y = 0; y < h; ++y)
                if (std::memcmp(bytes.data() + y * w * 4, data[i] + y * (w + (i == 1 ? pad : 0)), w * 4))
                    Warp214::Fail("row mismatch");
        }
        std::printf("PASS capture216 WARP %ux%u: 3 planes, fence, exact active extent, no source writes\n", w, h);
    }
}
