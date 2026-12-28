// The same, fence-covered Present copy as the product. Run beside warp214's debug runtime.
#include "warp214.h"
#include "../OptiScaler/dlssnr/amd/DividerCopy222.h"

int main()
{
    using namespace Warp214;
    Gpu g;
    g.Init(true, true);
    Divider222::Copy pass;
    ComPtr<ID3D12CommandAllocator> allocator;
    Check(g.device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "divider allocator");
    constexpr auto common = D3D12_RESOURCE_STATE_COMMON;
    unsigned cases = 0;
    for (auto format : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM })
        for (UINT width : { 643u, 2560u, 193u })
        {
            const UINT height = width == 2560 ? 1440 : 117;
            auto input = g.Texture(width, height, format, D3D12_RESOURCE_FLAG_NONE);
            auto output = g.Texture(width, height, format, D3D12_RESOURCE_FLAG_NONE);
            std::vector<unsigned> before(width * height), after(before.size());
            for (unsigned i = 0; i < before.size(); ++i)
            {
                before[i] = i * 10737u + 0x17e08fa1;
                after[i] = ~before[i];
            }
            Readback out, original;
            for (int position : { -1, 0, 5000, 10000, -1 })
            {
                g.Upload(g.cmd.Get(), input.Get(), common, before.data());
                g.Upload(g.cmd.Get(), output.Get(), common, after.data());
                g.Run();
                Check(allocator->Reset(), "reset after last readback");
                auto submit = [&](unsigned w) {
                    return pass.Submit(g.device.Get(), allocator.Get(), g.queue.Get(), input.Get(), output.Get(),
                                       common, w, height, unsigned(position));
                };
                if (submit(width - 1) || (position >= 0 && !submit(width)))
                    Fail("divider rectangle");
                g.Record(g.cmd.Get(), input.Get(), common, original);
                g.Record(g.cmd.Get(), output.Get(), common, out);
                g.Run();
                const auto frame = g.Bytes(out);
                const auto src = g.Bytes(original);
                if (std::memcmp(src.data(), before.data(), src.size()))
                    Fail("original modified");
                const unsigned cut = position < 0 ? 0 : (width * unsigned(position) + 5000) / 10000;
                for (unsigned y = 0; y < height; ++y)
                {
                    const size_t i = size_t(y) * width;
                    if (std::memcmp(frame.data() + 4 * i, before.data() + i, 4 * cut) ||
                        std::memcmp(frame.data() + 4 * (i + cut), after.data() + i + cut, 4 * (width - cut)))
                        Fail("wrong pixel in divided or restored frame");
                }
                ++cases;
            }
        }
    std::printf("PASS %u before/after WARP copies, RGBA/BGRA/10-bit, off/on/off and resize, %s, %llu warnings\n",
                cases, g.Mode(), g.warnings);
}
