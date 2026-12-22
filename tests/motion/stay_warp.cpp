// GPL-3.0. Test only. The stay mask (OptiScaler/dlssnr/amd/StayMask.h) or the guide repair (GuideRepair.h) on the D3D12
// software device, over frames from stay_trial.py, after the motion engine asked for:
//   f5     the product's F5 (F5Flow.cpp), as the Context records it
//   ffx    the product's FidelityFX path cut from PresentExperimental.h (arastirma/akis/build.py; STAY_WITH_FFX only)
//   given  the motion in given.bin
// stay_warp DIR WIDTH HEIGHT FRAMES ENGINE mask|repair|plain [FROM TO]    (FROM TO: it runs on these frames only)
// Writes motion.bin (what NR reads, after everything), fixed.bin (what frame generation reads), marks.bin (half size)
// and, for f5, age.bin (its still age, half size).
#include <memory>
#include <stdexcept>
#include <format>
#ifdef STAY_WITH_FFX
#define LOG_WARN(...) std::fprintf(stderr, "%s\n", std::format(__VA_ARGS__).c_str())
#include "product.h"
#undef LOG_WARN
#else
#define main warp_main
#include "warp.cpp"
#undef main
#endif
#include "../../OptiScaler/dlssnr/amd/StayMask.h"
#include "../../OptiScaler/dlssnr/amd/GuideRepair.h"

namespace
{
struct Dump
{
    ComPtr<ID3D12Resource> buffer;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT print {};
    UINT pixel = 4;
    std::ofstream out;
    void Init(Gpu& g, ID3D12Resource* like, UINT bytesPerPixel, const std::string& file)
    {
        UINT64 bytes = 0;
        const auto desc = like->GetDesc();
        g.device->GetCopyableFootprints(&desc, 0, 1, 0, &print, nullptr, nullptr, &bytes);
        buffer = g.Buffer(bytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        pixel = bytesPerPixel;
        out.open(file, std::ios::binary);
    }
    void Copy(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES state)
    {
        Barrier(c, r, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION to {}, from {};
        to.pResource = buffer.Get();
        to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        to.PlacedFootprint = print;
        from.pResource = r;
        from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        c->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(c, r, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
    }
    void Write()
    {
        unsigned char* p = nullptr;
        Check(buffer->Map(0, nullptr, reinterpret_cast<void**>(&p)), "map");
        for (UINT y = 0; y < print.Footprint.Height; ++y)
            out.write(reinterpret_cast<const char*>(p + size_t(y) * print.Footprint.RowPitch),
                      std::streamsize(print.Footprint.Width) * pixel);
        buffer->Unmap(0, nullptr);
        if (!out)
            throw std::runtime_error("output");
    }
};
void Upload(Gpu& g, ID3D12Resource* to, ID3D12Resource* staging, const D3D12_PLACED_SUBRESOURCE_FOOTPRINT& print,
            const std::vector<unsigned char>& data)
{
    unsigned char* p = nullptr;
    Check(staging->Map(0, nullptr, reinterpret_cast<void**>(&p)), "map");
    const size_t row = size_t(print.Footprint.Width) * 4;
    for (UINT y = 0; y < print.Footprint.Height; ++y)
        std::memcpy(p + size_t(y) * print.Footprint.RowPitch, data.data() + y * row, row);
    staging->Unmap(0, nullptr);
    D3D12_TEXTURE_COPY_LOCATION a {}, b {};
    a.pResource = to;
    b.pResource = staging;
    b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    b.PlacedFootprint = print;
    g.cmd->CopyTextureRegion(&a, 0, 0, 0, &b, nullptr);
}
} // namespace

int main(int argc, char** argv)
try
{
    if (argc != 7 && argc != 9)
        return 2;
    const std::string dir = argv[1], engine = argv[5];
    const UINT w = std::atoi(argv[2]), h = std::atoi(argv[3]), count = std::atoi(argv[4]);
    const bool repair = std::string(argv[6]) == "repair", mask = repair || std::string(argv[6]) == "mask";
    const bool f5 = engine == "f5", given = engine == "given";
    const UINT from = argc == 9 ? std::atoi(argv[7]) : 0, to = argc == 9 ? std::atoi(argv[8]) : count;
    Gpu g;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
#ifdef STAY_DEBUG_LAYER
    ComPtr<ID3D12Debug> debug;
    Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "debug layer");
    debug->EnableDebugLayer();
#endif
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "factory");
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "warp");
#ifdef STAY_WITH_FFX
    const auto level = D3D_FEATURE_LEVEL_12_0;
#else
    const auto level = D3D_FEATURE_LEVEL_11_0;
#endif
    Check(D3D12CreateDevice(warp.Get(), level, IID_PPV_ARGS(&g.device)), "device");
    D3D12_COMMAND_QUEUE_DESC qd {};
    qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    Check(g.device->CreateCommandQueue(&qd, IID_PPV_ARGS(&g.queue)), "queue");
    Check(g.device->CreateCommandAllocator(qd.Type, IID_PPV_ARGS(&g.allocator)), "allocator");
    Check(g.device->CreateCommandList(0, qd.Type, g.allocator.Get(), nullptr, IID_PPV_ARGS(&g.cmd)), "list");
    Check(g.cmd->Close(), "close");
    Check(g.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&g.fence)), "fence");

    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, dest = D3D12_RESOURCE_STATE_COPY_DEST;
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    auto motion = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT), corrected = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT);
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT print {}, motionPrint {};
    UINT64 bytes = 0, motionBytes = 0;
    const auto fd = frame->GetDesc(), md = motion->GetDesc();
    g.device->GetCopyableFootprints(&fd, 0, 1, 0, &print, nullptr, nullptr, &bytes);
    g.device->GetCopyableFootprints(&md, 0, 1, 0, &motionPrint, nullptr, nullptr, &motionBytes);
    auto upload = g.Buffer(bytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto motionUpload = g.Buffer(motionBytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    Dump raw, fixed, marks, age;
    raw.Init(g, motion.Get(), 4, dir + "/motion.bin");
    fixed.Init(g, corrected.Get(), 4, dir + "/fixed.bin");

    AmdPresentExperimental::F5Flow other;
#ifdef STAY_WITH_FFX
    auto product = std::make_unique<Extracted::Flow>();
    auto& fx = *product;
#endif
    if (f5)
    {
        if (!other.Init(g.device.Get()))
            throw std::runtime_error(other.Error());
    }
    else if (!given)
    {
#ifdef STAY_WITH_FFX
        fx.width = w;
        fx.height = h;
        fx.input = frame;
        fx.motion = motion;
        fx.device = g.device;
        fx.cmd = g.cmd;
        fx.Setup(g.device.Get());
        fx.depth = fx.Texture(DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_NONE);
        if (!fx.FlowReady())
            throw std::runtime_error("FidelityFX failed to start");
#else
        throw std::runtime_error("built without FidelityFX");
#endif
    }
    AmdPresentExperimental::StayMask stay;
    AmdPresentExperimental::GuideRepair ring;
    std::ifstream pictures(dir + "/input.bin", std::ios::binary), vectors(dir + "/given.bin", std::ios::binary);
    std::vector<unsigned char> rgba(size_t(w) * h * 4), flow(size_t(w) * h * 4);
    const UINT warm = given ? 0 : 6; // FidelityFX gives nothing for its first six frames; the first picture is repeated
    for (UINT i = 0; i < count + warm; ++i)
    {
        const UINT number = i < warm ? 0 : i - warm;
        if ((!i || i > warm) && !pictures.read(reinterpret_cast<char*>(rgba.data()), std::streamsize(rgba.size())))
            throw std::runtime_error("input.bin");
        if (given && !vectors.read(reinterpret_cast<char*>(flow.data()), std::streamsize(flow.size())))
            throw std::runtime_error("given.bin");
        Check(g.allocator->Reset(), "allocator");
        Check(g.cmd->Reset(g.allocator.Get(), nullptr), "list");
        if (i)
            Barrier(g.cmd.Get(), frame.Get(), read, dest);
        else
            Barrier(g.cmd.Get(), corrected.Get(), dest, D3D12_RESOURCE_STATE_COMMON);
        Upload(g, frame.Get(), upload.Get(), print, rgba);
        Barrier(g.cmd.Get(), frame.Get(), dest, read);
        if (i && given)
            Barrier(g.cmd.Get(), motion.Get(), read, dest);
        if (given)
            Upload(g, motion.Get(), motionUpload.Get(), motionPrint, flow);
        if (!i || given)
            Barrier(g.cmd.Get(), motion.Get(), dest, read);
        bool valid = true, cut = false;
        if (f5)
        {
            cut = other.ReadSceneCut();
            valid = other.Record(g.cmd.Get(), frame.Get(), fd.Format, nullptr, false, motion.Get(), w, h, {});
            if (other.Failed())
                throw std::runtime_error(other.Error());
        }
#ifdef STAY_WITH_FFX
        else if (!given)
        {
            if (!i)
                Barrier(g.cmd.Get(), fx.depth.Get(), D3D12_RESOURCE_STATE_COMMON, read);
            valid = fx.RecordFlow(false);
            cut = fx.ReadSceneCut();
            fx.QueueSceneCut();
        }
#endif
        if (i >= warm && !valid)
            throw std::runtime_error("no motion after the warm-up");
        // As the Context does: the marks start over after a cut, and only frames with guides are recorded.
        const bool on = mask && number >= from && number < to && valid;
        const auto record = [&](auto& pass)
        {
            return pass.Record(g.device.Get(), g.cmd.Get(), frame.Get(), fd.Format, motion.Get(), corrected.Get(), w, h, cut);
        };
        if (on && !(repair ? record(ring) : record(stay)))
            throw std::runtime_error("the pass failed");
        if (!on)
        {
            stay.Forget();
            ring.Forget();
        }
        if (i >= warm)
        {
            raw.Copy(g.cmd.Get(), motion.Get(), read);
            // Without the mask frame generation reads the guide itself.
            fixed.Copy(g.cmd.Get(), on ? corrected.Get() : motion.Get(), on ? D3D12_RESOURCE_STATE_COMMON : read);
            if (on && !repair)
            {
                if (!marks.buffer)
                    marks.Init(g, stay.Marks(), 1, dir + "/marks.bin");
                marks.Copy(g.cmd.Get(), stay.Marks(), read);
            }
            if (f5 && other.StillAge())
            {
                if (!age.buffer)
                    age.Init(g, other.StillAge(), 1, dir + "/age.bin");
                age.Copy(g.cmd.Get(), other.StillAge(), read);
            }
        }
        Check(g.cmd->Close(), "close");
        ID3D12CommandList* lists[] = { g.cmd.Get() };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        Check(g.device->GetDeviceRemovedReason(), "device lost");
        if (i < warm)
            continue;
        raw.Write();
        fixed.Write();
        if (on && !repair)
            marks.Write();
        if (f5 && age.buffer)
            age.Write();
        std::printf("%s %u cut=%d mask=%d age=%d\n", engine.c_str(), number, int(cut), int(on), int(f5 && age.buffer));
    }
#ifdef STAY_DEBUG_LAYER
    ComPtr<ID3D12InfoQueue> info;
    Check(g.device.As(&info), "info queue");
    const auto messages = info->GetNumStoredMessages();
    for (UINT64 i = 0; i < messages; ++i)
    {
        SIZE_T size = 0;
        info->GetMessage(i, nullptr, &size);
        std::vector<char> data(size);
        auto* m = reinterpret_cast<D3D12_MESSAGE*>(data.data());
        info->GetMessage(i, m, &size);
        if (m->Severity <= D3D12_MESSAGE_SEVERITY_WARNING)
        {
            std::fprintf(stderr, "D3D12: %.*s\n", int(m->DescriptionByteLength), m->pDescription);
            return 11;
        }
    }
#endif
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "stay_warp: %s\n", e.what());
    return 10;
}
