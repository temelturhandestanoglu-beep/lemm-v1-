// GPL-3.0. Real WARP dispatches, synthetic gameplay clock. Waits and uploads are fixture-only.
#include <memory>
#include <chrono>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <iostream>
#include <xefg_swapchain_d3d12.h>
#include "gpu.inc"
#include <dlssnr/amd/GameProbe.h>
#include <dlssnr/amd/EdgeGuide.h>
#define LOG_ERROR(msg, arg) std::fprintf(stderr, "%s\n", arg)
#include "hudlayer.inc"
#undef LOG_ERROR

using Clock = std::chrono::steady_clock;
static double Us(Clock::time_point t) { return std::chrono::duration<double, std::micro>(Clock::now() - t).count(); }
int main()
{
#include "adapter.inc"
    using namespace Game213;
    using LemmyHud213::Layer;
    auto d = g.device.Get();
    auto c = g.cmd.Get();
    auto q = g.queue.Get();
    constexpr UINT w = 320, h = 192;
    constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    constexpr auto dst = D3D12_RESOURCE_STATE_COPY_DEST;
    constexpr auto present = D3D12_RESOURCE_STATE_PRESENT;
    auto image = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    auto field = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT);
    auto cut = g.Texture(2, 1, DXGI_FORMAT_R32_UINT);
    auto upload = g.Buffer(w * h * 12, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    std::unique_ptr<Layer> layer;
    LemmyMotion::EdgeGuide edge;
    Probe probe;
    std::ofstream log("warp.log");
    unsigned summaries = 0, retired = 0, armed = 0, edgeOk = 0, probes = 0;
    auto emit = [&](const std::string& row)
    {
        log << row << std::endl;
        if (row.starts_with("LemmyTest summary"))
        {
            std::ifstream f("warp.log");
            std::string line, last;
            while (std::getline(f, line))
                last = line;
            assert(last == row);
            ++summaries;
        }
    };
    trial.Start(213111, "synthetic_clock=1", emit);
    Frame f;
    f.shown = 3;
    f.generated = true;
    f.context = 100;
    f.motion = { true, true, 0, 0 };
    double cpu = 0, peak = 0;
    unsigned id = 0, tracked = 0;
    for (int block = 0; block < 8; ++block)
    {
        const auto mode = trial.Mode();
        const bool hud = trial.Hud();
        const bool repair = trial.Edge() && LemmyMotion::EligibleEdge(true, true, false, f.shown - 1, std::nullopt);
        assert(repair == trial.Edge());
        assert(trial.On());
        if (hud && !layer)
        {
            layer = std::make_unique<Layer>();
            assert(layer->Init(d, image->GetDesc()) && layer->EnableStats(d, q));
            layer->enabled = true;
        }
        auto step = [&]()
        {
            f.now += 20;
            trial.Tick(f, emit);
        };
        while (!trial.sampling)
            step();
        const unsigned part = trial.part;
        unsigned active = 0;
        for (int i = 0; i < 16; ++i, ++id)
        {
            Check(g.allocator->Reset(), "allocator");
            Check(c->Reset(g.allocator.Get(), nullptr), "list");
            unsigned char* ptr = nullptr;
            Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&ptr)), "map");
            UINT64 offset = 0;
            for (auto r : { image.Get(), field.Get(), cut.Get() })
            {
                auto desc = r->GetDesc();
                D3D12_TEXTURE_COPY_LOCATION a {}, b {};
                a.pResource = r;
                b.pResource = upload.Get();
                b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
                d->GetCopyableFootprints(&desc, 0, 1, offset, &b.PlacedFootprint, nullptr, nullptr, nullptr);
                for (UINT y = 0; y < desc.Height; ++y)
                {
                    auto row = reinterpret_cast<unsigned*>(ptr + offset + y * b.PlacedFootprint.Footprint.RowPitch);
                    for (UINT x = 0; x < desc.Width; ++x)
                        row[x] = r == image.Get() ? (x < 50 && y < 50 ? ((x / 3 % 2) ? 0xffffffff : 0xff000000)
                                                                      : (id % 2 ? 0xffbb9966 : 0xff445588))
                                                  : (r == field.Get() && i % 4 < 2 ? 0x3c00 : 0);
                }
                offset += (UINT64(b.PlacedFootprint.Footprint.RowPitch) * desc.Height + 511) & ~511ull;
                if (id)
                    Barrier(c, r, read, dst);
                c->CopyTextureRegion(&a, 0, 0, 0, &b, nullptr);
                Barrier(c, r, dst, read);
            }
            upload->Unmap(0, nullptr);
            // Short pairs keep edge samples observable under WARP's software-only timing limit.
            LemmyMotion::Request req { f.shown - 1, id,
                                       33ull * id,  LemmyMotion::NextSession(32ull * (id / 2), LemmyMotion::Camera),
                                       &g,          !edge.Ready(),
                                       true };
            auto record = [&]()
            { return edge.Record(d, c, image.Get(), field.Get(), w, h, req, q, false, cut.Get(), nullptr, nullptr); };
            if (repair && req.menu)
            {
                assert(!record() && edge.Ready());
                req.menu = false;
            }
            f.edge = repair && record();
            active += f.edge;
            auto t = Clock::now();
            assert(probe.Record(d, c, image.Get(), field.Get(), g.value + 1, false));
            double cost = Us(t);
            f.hud = hud;
            if (layer)
            {
                Barrier(c, image.Get(), read, present);
                t = Clock::now();
                layer->Arm(g.value + 1);
                cost += Us(t);
                assert(!layer->Retired(g.value));
                assert(layer->Record(c, image.Get(), id, part, !i,
                                     [](auto*, UINT, auto* tag)
                                     {
                                         assert(tag->type == XEFG_SWAPCHAIN_RES_UI && tag->pResource);
                                         return XEFG_SWAPCHAIN_RESULT_SUCCESS;
                                     }));
                Barrier(c, image.Get(), present, read);
            }
            Check(c->Close(), "close");
            ID3D12CommandList* lists[] = { c };
            q->ExecuteCommandLists(1, lists);
            g.Wait();
            t = Clock::now();
            auto motion = probe.Collect(g.fence.Get());
            cost += Us(t);
            if (id)
            {
                assert(motion.valid && motion.live);
                ++probes;
                f.motion = motion;
            }
            t = Clock::now();
            if (layer)
                layer->Poll(g.value);
            if (repair && edge.Finished())
                trial.stats.Edge(edge.lastPixels, edge.lastMs);
            step();
            cost += Us(t);
            if (i > 0)
            {
                cpu += cost;
                peak = (std::max) (peak, cost);
                ++tracked;
            }
        }
        if (hud)
        {
            assert(trial.stats.hudFrames >= 12 && trial.stats.hudPixels[0] + trial.stats.hudPixels[1] > 0 &&
                   trial.stats.memory);
            armed += trial.stats.hudFrames;
        }
        if (repair)
        {
            assert(active > 0 && trial.stats.edgeFrames > 0);
            edgeOk += active;
        }
        while (trial.On() && trial.part == part)
            step();
        if (layer && !trial.Hud())
        {
            layer->enabled = false;
            assert(!layer->Retired(g.value - 1) && layer->Retired(g.value));
            std::vector<IUnknown*> refs;
            auto track = [&](IUnknown* p)
            {
                p->AddRef();
                refs.push_back(p);
            };
            for (auto& ticket : layer->tickets)
                track(ticket.data.Get());
            for (auto* r : { layer->source.Get(), layer->history.Get(), layer->mask.Get(), layer->ui.Get(),
                             layer->counter.Get() })
                track(r);
            track(layer->heap.Get());
            track(layer->queries.Get());
            layer.reset();
            for (auto* r : refs)
            {
                assert(r->Release() == 0);
                ++retired;
            }
        }
        std::cout << "part " << part << " mode " << mode << " edge=" << active << " released=" << retired << std::endl;
    }
    assert(!layer && summaries == 8 && trial.done && trial.Mode() == 'A' && retired >= 22);
    std::ifstream f2("warp.log");
    std::string first;
    std::getline(f2, first);
    assert(first.find("order=" + trial.order) != std::string::npos);
    std::cout << "PASS WARP order=" << trial.order << " summaries=" << summaries << " probes=" << probes
              << " HUD=" << armed << " edge=" << edgeOk << " COM_released=" << retired << " n=" << tracked
              << " cpu_mean_us=" << cpu / tracked << " cpu_max_us=" << peak << std::endl;
}
