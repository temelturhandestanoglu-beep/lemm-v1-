// GPL-3.0. Test only. Engine output is sampled after the entire command list has run.
#include <memory>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <stdexcept>
#include <format>
#define LOG_WARN(...) std::fprintf(stderr, "%s\n", std::format(__VA_ARGS__).c_str())
#include "product.h"
#undef LOG_WARN
#ifdef TEST_EDGE_GUIDE
#include "OptiScaler/dlssnr/amd/EdgeGuide.h"
#include "edge_fixture.h"
#include "variants213.h"
#else
#include "GpuCamera.h"
#endif

int main(int argc, char** argv)
try
{
    if (argc != 6 && argc != 7)
        return 2;
    const std::string dir = argv[1];
    const UINT w = std::atoi(argv[2]), h = std::atoi(argv[3]), count = std::atoi(argv[4]);
    const bool f5 = std::string(argv[5]) == "f5";
    const bool series = argc == 7 && std::string(argv[6]) == "series";
    const bool compute = argc == 7 && !series;
    const unsigned flags = !compute || std::string(argv[6]) == "--gpu" ? 16u : std::stoul(argv[6]);
    std::fprintf(stderr,"Engine %s compute=%d\n",argv[5],int(compute));
    Gpu g;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "factory");
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "warp");
    Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_12_0, IID_PPV_ARGS(&g.device)), "device");
    D3D12_FEATURE_DATA_SHADER_MODEL sm {D3D_SHADER_MODEL_6_2};
    Check(g.device->CheckFeatureSupport(D3D12_FEATURE_SHADER_MODEL,&sm,sizeof(sm)),"shader capability");
    std::fprintf(stderr,"Shader model (up to 6.2) %x\n",unsigned(sm.HighestShaderModel));
    if (sm.HighestShaderModel<D3D_SHADER_MODEL_6_2) throw std::runtime_error("Shader model 6.2 required");
    D3D12_FEATURE_DATA_D3D12_OPTIONS1 caps {};
    Check(g.device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS1,&caps,sizeof(caps)),"wave options");
    std::fprintf(stderr,"Wave lanes %u to %u\n",caps.WaveLaneCountMin,caps.WaveLaneCountMax);
    D3D12_COMMAND_QUEUE_DESC qd {};
    qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    Check(g.device->CreateCommandQueue(&qd, IID_PPV_ARGS(&g.queue)), "queue");
    Check(g.device->CreateCommandAllocator(qd.Type, IID_PPV_ARGS(&g.allocator)), "allocator");
    Check(g.device->CreateCommandList(0, qd.Type, g.allocator.Get(), nullptr, IID_PPV_ARGS(&g.cmd)), "list");
    Check(g.cmd->Close(), "init");
    Check(g.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&g.fence)), "fence");
#ifdef TEST_EDGE_GUIDE
    if (std::string(argv[5])=="fixture") return EdgeFixture(g,dir,w,h,count);
#endif
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    auto motion = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT);
    auto desc = frame->GetDesc();
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT in {}, out {};
    UINT64 bytes = 0;
    g.device->GetCopyableFootprints(&desc, 0, 1, 0, &in, nullptr, nullptr, &bytes);
    auto md = motion->GetDesc();
    UINT64 outBytes=0;
    g.device->GetCopyableFootprints(&md,0,1,0,&out,nullptr,nullptr,&outBytes);
    if (!outBytes || outBytes>bytes || out.Footprint.RowPitch!=in.Footprint.RowPitch) return 9;
    std::fprintf(stderr,"Textures ready\n");
    auto upload = g.Buffer(bytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto exportData = g.Buffer(bytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
    const auto sr = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    auto engine = std::make_unique<Extracted::Flow>();
    auto& fx = *engine;
    fx.width = w; fx.height = h;
    fx.input = frame; fx.motion = motion; fx.device = g.device; fx.cmd = g.cmd;
    AmdPresentExperimental::F5Flow other;
    if (f5)
    {
        if (!other.Init(g.device.Get())) throw std::runtime_error(other.Error());
    }
    else
    {
        fx.Setup(g.device.Get());
        fx.depth = fx.Texture(DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_NONE);
        if (!fx.FlowReady()) throw std::runtime_error("FidelityFX failed to initialize");
    }
    std::fprintf(stderr,"Engine ready\n");
#ifdef TEST_EDGE_GUIDE
    std::vector<std::unique_ptr<Variant213>> variants;
    if (series)
    {
        for (unsigned choice : {16u, 4u, 8u, 12u, 14u, 2u})
            if (!f5 || !(choice & LemmyMotion::Expand))
                variants.push_back(std::make_unique<Variant213>(g, dir, bytes, choice));
    }
    LemmyMotion::EdgeGuide camera;
    LemmyMotion::Request request {1, 0, 0, LemmyMotion::NextSession(0, flags), &fx, true, true};
#else
    GpuCamera camera;
#endif
    ComPtr<ID3D12Resource> guideTest, modelTest;
    std::ofstream models, guides;
    if (compute)
    {
#ifndef TEST_EDGE_GUIDE
        camera.Setup(fx,dir);
#endif
        guideTest=g.Buffer(bytes,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        modelTest=g.Buffer(256,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        models.open(dir+"/model.bin",std::ios::binary);
        guides.open(dir+"/guide.bin",std::ios::binary);
    }
    std::ifstream src(dir + "/input.bin", std::ios::binary);
    std::ofstream dst(dir + "/motion.bin", std::ios::binary);
    std::vector<unsigned char> rgba(size_t(w)*h*4);
    std::fprintf(stderr,"Begin commands\n");
    constexpr UINT warm = 6;
    for (UINT i = 0; i < count + warm; ++i)
    {
        if ((!i || i > warm) && !src.read(reinterpret_cast<char*>(rgba.data()), rgba.size()))
            throw std::runtime_error("missing input");
        unsigned char* p = nullptr;
        Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&p)), "upload");
        for (UINT y = 0; y < h; ++y)
            std::memcpy(p + size_t(y)*in.Footprint.RowPitch, rgba.data() + size_t(y)*w*4, w*4);
        upload->Unmap(0, nullptr);
        Check(g.allocator->Reset(), "allocator reset");
        Check(g.cmd->Reset(g.allocator.Get(), nullptr), "list reset");
        if (i)
            Barrier(g.cmd.Get(), frame.Get(), sr, D3D12_RESOURCE_STATE_COPY_DEST);
        else
            Barrier(g.cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_COPY_DEST, sr);
        D3D12_TEXTURE_COPY_LOCATION a {}, b {};
        a.pResource = frame.Get();
        b.pResource = upload.Get();
        b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        b.PlacedFootprint = in;
        g.cmd->CopyTextureRegion(&a, 0, 0, 0, &b, nullptr);
        Barrier(g.cmd.Get(), frame.Get(), D3D12_RESOURCE_STATE_COPY_DEST, sr);
        if (!i && !f5) Barrier(g.cmd.Get(),fx.depth.Get(),D3D12_RESOURCE_STATE_COMMON,sr);
        bool valid, cut;
        if (f5)
        {
            cut = other.ReadSceneCut();
            valid = other.Record(g.cmd.Get(), frame.Get(), desc.Format, nullptr, false, motion.Get(), w, h, {});
            if (other.Failed()) throw std::runtime_error(other.Error());
        }
        else
        {
            valid = fx.RecordFlow(false);
            cut = fx.ReadSceneCut();
            fx.QueueSceneCut();
        }
        if (i >= warm && !valid) throw std::runtime_error("missing motion after warm-up");
#ifdef TEST_EDGE_GUIDE
        if (i >= warm)
            for (auto& variant : variants)
                variant->Record(g, i-warm, w, h, out, frame.Get(), motion.Get(), cut, f5,
                                f5 ? other.CutFlag() : fx.flowScd.Get(), f5 ? other.StillAge() : nullptr,
                                f5 ? nullptr : fx.flowSparse.Get());
        request.ms=33*i;
        request.number=i;
        auto recordGuide=[&]() {
            return camera.Record(g.device.Get(),g.cmd.Get(),frame.Get(),motion.Get(),w,h,request,nullptr,f5,
                                 f5 ? other.CutFlag() : fx.flowScd.Get(), f5 ? other.StillAge() : nullptr, nullptr,
                                 f5 ? nullptr : fx.flowSparse.Get());
        };
        if (i==warm && compute)
        {
            if (recordGuide() || !camera.Ready()) throw std::runtime_error("edge setup failed");
            request.menu=false;
        }
        if (cut) camera.Invalidate();
        const bool applied=compute && i>=warm && !cut && recordGuide();
#else
        const bool applied=camera.Record(fx,compute && i>=warm,cut || i==warm);
#endif
        if (applied)
        {
            // QA exports start only after both compute dispatches. Nothing here feeds the fit or vote.
            Barrier(g.cmd.Get(),camera.output.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_SOURCE);
            a.pResource=camera.output.Get();
            b.pResource=guideTest.Get();
            b.PlacedFootprint=out;
            g.cmd->CopyTextureRegion(&b,0,0,0,&a,nullptr);
            Barrier(g.cmd.Get(),camera.output.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_COMMON);
            Barrier(g.cmd.Get(),camera.model.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_SOURCE);
            g.cmd->CopyBufferRegion(modelTest.Get(),0,camera.model.Get(),0,48);
            Barrier(g.cmd.Get(),camera.model.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        }
        if (i >= warm)
        {
            Barrier(g.cmd.Get(), motion.Get(), sr, D3D12_RESOURCE_STATE_COPY_SOURCE);
            a.pResource = motion.Get();
            b.pResource = exportData.Get();
            b.PlacedFootprint = out;
            g.cmd->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
            Barrier(g.cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, sr);
        }
        Check(g.cmd->Close(), "close");
        ID3D12CommandList* lists[] = {g.cmd.Get()};
        g.queue->ExecuteCommandLists(1, lists);
        if (i==0 || i==warm+1) std::fprintf(stderr,"Submitted %u\n",i);
        g.Wait();
        if (i==0 || i==warm+1) std::fprintf(stderr,"Completed %u\n",i);
        Check(g.device->GetDeviceRemovedReason(), "device lost");
        if (i < warm) continue;
        if (!f5)
        {
            Check(fx.flowScdReadback->Map(0,nullptr,reinterpret_cast<void**>(&p)),"read SCD in test");
            float score;
            unsigned flags;
            std::memcpy(&score,p,4);
            std::memcpy(&flags,p+4,4);
            fx.flowScdReadback->Unmap(0,nullptr);
            std::printf("SCD %u %.6f flag %u\n", i-warm, score, flags);
        }
        Check(exportData->Map(0, nullptr, reinterpret_cast<void**>(&p)), "export");
        for (UINT y = 0; y < h; ++y)
            dst.write(reinterpret_cast<char*>(p + size_t(y)*out.Footprint.RowPitch), w*4);
#ifdef TEST_EDGE_GUIDE
        for (auto& variant : variants)
            variant->Export(w, h, out.Footprint.RowPitch, p);
#endif
        exportData->Unmap(0, nullptr);
        if (compute)
        {
            float coeffs[12] {};
            if (applied)
            {
                Check(modelTest->Map(0,nullptr,reinterpret_cast<void**>(&p)),"model QA");
                std::memcpy(coeffs,p,sizeof(coeffs));
                modelTest->Unmap(0,nullptr);
            }
            models.write(reinterpret_cast<const char*>(coeffs),44);
            std::printf("support=%.5f source=%.0f active=%u\n", coeffs[10],coeffs[11],unsigned(applied));
            auto checkGuide=applied ? guideTest.Get() : exportData.Get();
            Check(checkGuide->Map(0,nullptr,reinterpret_cast<void**>(&p)),"guide QA");
            for (UINT y=0;y<h;++y)
                guides.write(reinterpret_cast<char*>(p+size_t(y)*out.Footprint.RowPitch),w*4);
            checkGuide->Unmap(0,nullptr);
            if (!guides || !models) throw std::runtime_error("QA export failed");
        }
        if (!dst) throw std::runtime_error("output write");
        std::printf("%s %u cut=%d\n", argv[5], i-warm, int(cut));
    }
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "study: %s\n", e.what());
    return 10;
}
