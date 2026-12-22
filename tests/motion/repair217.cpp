// GPL-3.0. Test only. Frame generation's copy of the guide motion (OptiScaler/dlssnr/amd/GuideRepair.h) after the
// product's F5 engine on the D3D12 software device, driven as PresentExperimental.h drives it. Pictures: repair217.py.
//   repair217 DIR WIDTH HEIGHT FRAMES on|off   writes guide.bin (what NR reads, after everything) and read.bin (what
//                                              frame generation reads), R16G16_FLOAT, every frame
//   repair217 resize                           sizes that change while frame generation still reads the last copy
#define main warp_main
#include "warp.cpp"
#undef main
#include "../../OptiScaler/dlssnr/amd/GuideRepair.h"
#include <stdexcept>
#ifdef REPAIR_DEBUG // resize under the debug layer and GPU-based validation, from the D3D12 folder beside the test
#include <d3d12sdklayers.h>
extern "C"
{
    __declspec(dllexport) extern const UINT D3D12SDKVersion = 615;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}
#endif

namespace
{
constexpr auto Readable = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, Copied = D3D12_RESOURCE_STATE_COPY_DEST;
void Require(bool ok, const char* what)
{
    if (!ok)
        throw std::runtime_error(what);
}
void Open(Gpu& g)
{
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
#ifdef REPAIR_DEBUG
    ComPtr<ID3D12Debug1> debug;
    Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "debug layer");
    debug->EnableDebugLayer();
    debug->SetEnableGPUBasedValidation(TRUE);
#endif
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "factory");
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "warp");
    Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&g.device)), "device");
    D3D12_COMMAND_QUEUE_DESC qd {};
    qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    Check(g.device->CreateCommandQueue(&qd, IID_PPV_ARGS(&g.queue)), "queue");
    Check(g.device->CreateCommandAllocator(qd.Type, IID_PPV_ARGS(&g.allocator)), "allocator");
    Check(g.device->CreateCommandList(0, qd.Type, g.allocator.Get(), nullptr, IID_PPV_ARGS(&g.cmd)), "list");
    Check(g.cmd->Close(), "close");
    Check(g.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&g.fence)), "fence");
}
void Begin(Gpu& g)
{
    Check(g.allocator->Reset(), "allocator");
    Check(g.cmd->Reset(g.allocator.Get(), nullptr), "list");
}
void Submit(Gpu& g)
{
    Check(g.cmd->Close(), "close");
    ID3D12CommandList* lists[] = { g.cmd.Get() };
    g.queue->ExecuteCommandLists(1, lists);
    g.Wait();
    Check(g.device->GetDeviceRemovedReason(), "device lost");
}
struct Out
{
    ComPtr<ID3D12Resource> buffer;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT print {};
    std::ofstream file;
    void Copy(Gpu& g, ID3D12Resource* r, D3D12_RESOURCE_STATES state)
    {
        if (!buffer)
        {
            UINT64 bytes = 0;
            const auto d = r->GetDesc();
            g.device->GetCopyableFootprints(&d, 0, 1, 0, &print, nullptr, nullptr, &bytes);
            buffer = g.Buffer(bytes, D3D12_HEAP_TYPE_READBACK, Copied);
        }
        Barrier(g.cmd.Get(), r, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION to {}, from {};
        to.pResource = buffer.Get();
        to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        to.PlacedFootprint = print;
        from.pResource = r;
        from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        g.cmd->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(g.cmd.Get(), r, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
    }
    void Write()
    {
        unsigned char* p = nullptr;
        Check(buffer->Map(0, nullptr, reinterpret_cast<void**>(&p)), "map");
        for (UINT y = 0; y < print.Footprint.Height; ++y)
            file.write(reinterpret_cast<const char*>(p + size_t(y) * print.Footprint.RowPitch),
                       std::streamsize(print.Footprint.Width) * 4);
        buffer->Unmap(0, nullptr);
        Require(bool(file), "output");
    }
};
ULONG References(ID3D12Resource* r)
{
    r->AddRef();
    return r->Release();
}
int Resize()
{
    Gpu g;
    Open(g);
    AmdPresentExperimental::RepairedGuide repair;
    UINT64 serial = 0;
    struct Size
    {
        ComPtr<ID3D12Resource> picture, motion;
        bool made = false;
    } sizes[3];
    const UINT w[] = { 640, 503, 320 }, h[] = { 360, 281, 200 };
    for (int i = 0; i < 3; ++i)
    {
        sizes[i].picture = g.Texture(w[i], h[i], DXGI_FORMAT_R8G8B8A8_UNORM);
        sizes[i].motion = g.Texture(w[i], h[i], DXGI_FORMAT_R16G16_FLOAT);
    }
    const auto frame = [&](int i, bool on)
    {
        Begin(g);
        if (!sizes[i].made)
            for (auto* r : { sizes[i].picture.Get(), sizes[i].motion.Get() })
                Barrier(g.cmd.Get(), r, Copied, Readable);
        sizes[i].made = true;
        Require(repair.Frame(g.device.Get(), g.cmd.Get(), sizes[i].picture.Get(), DXGI_FORMAT_R8G8B8A8_UNORM,
                             sizes[i].motion.Get(), w[i], h[i], serial, on, false),
                "the repair failed");
        Submit(g);
        ++serial;
        return repair.Of(sizes[i].motion);
    };
    Require(frame(0, false) == sizes[0].motion, "off: frame generation must read the guide itself");
    ComPtr<ID3D12Resource> read[3];
    // Two sizes later, each after a single frame: both older copies are still held for the frames that read them.
    for (int i = 0; i < 3; ++i)
    {
        read[i] = frame(i, true);
        const auto d = read[i]->GetDesc();
        Require(read[i] != sizes[i].motion && d.Width == w[i] && d.Height == h[i], "a copy of the wrong size");
    }
    Require(References(read[0].Get()) == 2 && References(read[1].Get()) == 2, "a copy was let go too early");
    Require(frame(2, false) == sizes[2].motion, "switched off: the guide itself from this frame on");
    Require(References(read[0].Get()) == 1, "the first copy is held too long");
    Require(frame(2, true) == read[2], "the same size keeps its copy");
    Require(References(read[1].Get()) == 1, "the second copy is held too long");
#ifdef REPAIR_DEBUG
    ComPtr<ID3D12InfoQueue> info;
    Check(g.device.As(&info), "info queue");
    for (UINT64 i = 0, n = info->GetNumStoredMessages(); i < n; ++i)
    {
        SIZE_T size = 0;
        info->GetMessage(i, nullptr, &size);
        std::vector<char> data(size);
        auto* m = reinterpret_cast<D3D12_MESSAGE*>(data.data());
        info->GetMessage(i, m, &size);
        std::printf("D3D12 %d: %.*s\n", int(m->Severity), int(m->DescriptionByteLength), m->pDescription);
        Require(m->Severity > D3D12_MESSAGE_SEVERITY_WARNING, "the debug layer objects");
    }
    std::puts("PASS the D3D12 debug layer and GPU-based validation have nothing to say");
#endif
    std::puts("PASS sizes: copies live two frames longer, off reads the guide itself");
    return 0;
}
} // namespace

int main(int argc, char** argv)
try
{
    if (argc == 2 && std::string(argv[1]) == "resize")
        return Resize();
    if (argc != 6)
        return 2;
    const std::string dir = argv[1];
    const UINT w = std::atoi(argv[2]), h = std::atoi(argv[3]), count = std::atoi(argv[4]);
    const bool on = std::string(argv[5]) == "on";
    Gpu g;
    Open(g);
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM), motion = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT);
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT print {};
    UINT64 bytes = 0;
    const auto fd = frame->GetDesc();
    g.device->GetCopyableFootprints(&fd, 0, 1, 0, &print, nullptr, nullptr, &bytes);
    auto upload = g.Buffer(bytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    Out guide, read;
    guide.file.open(dir + "/guide.bin", std::ios::binary);
    read.file.open(dir + "/read.bin", std::ios::binary);
    AmdPresentExperimental::F5Flow f5;
    Require(f5.Init(g.device.Get()), "F5");
    AmdPresentExperimental::RepairedGuide repair;
    std::ifstream pictures(dir + "/input.bin", std::ios::binary);
    std::vector<unsigned char> rgba(size_t(w) * h * 4);
    bool wasValid = false;
    for (UINT i = 0; i < count; ++i)
    {
        Require(bool(pictures.read(reinterpret_cast<char*>(rgba.data()), std::streamsize(rgba.size()))), "input.bin");
        unsigned char* p = nullptr;
        Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&p)), "map");
        for (UINT y = 0; y < h; ++y)
            std::memcpy(p + size_t(y) * print.Footprint.RowPitch, rgba.data() + size_t(y) * w * 4, size_t(w) * 4);
        upload->Unmap(0, nullptr);
        Begin(g);
        if (i)
            Barrier(g.cmd.Get(), frame.Get(), Readable, Copied);
        else
            Barrier(g.cmd.Get(), motion.Get(), Copied, Readable);
        D3D12_TEXTURE_COPY_LOCATION to {}, from {};
        to.pResource = frame.Get();
        from.pResource = upload.Get();
        from.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        from.PlacedFootprint = print;
        g.cmd->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(g.cmd.Get(), frame.Get(), Copied, Readable);
        const bool cut = f5.ReadSceneCut();
        const bool valid = f5.Record(g.cmd.Get(), frame.Get(), fd.Format, nullptr, false, motion.Get(), w, h, {});
        Require(!f5.Failed(), "F5");
        Require(repair.Frame(g.device.Get(), g.cmd.Get(), frame.Get(), fd.Format, motion.Get(), w, h, i, on && valid,
                             cut || !wasValid),
                "the repair failed");
        wasValid = valid;
        const auto given = repair.Of(motion);
        Require((given != motion) == (on && valid), "frame generation reads the wrong texture");
        guide.Copy(g, motion.Get(), Readable);
        read.Copy(g, given.Get(), given == motion ? Readable : D3D12_RESOURCE_STATE_COMMON);
        Submit(g);
        guide.Write();
        read.Write();
    }
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "repair217: %s\n", e.what());
    return 10;
}
