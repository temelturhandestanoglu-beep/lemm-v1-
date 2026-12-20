// GPL-3.0. D3D12 harness adapted from tests/goruntu_koruma_warp.cpp. Readbacks are test only.
// Lemmylevni 2.1.3: runs the product F5 engine on WARP over frames from f5_warp.py and writes its motion.
// arastirma/akis/f5_probe.cpp reuses the helpers above main().
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>
#include <wrl/client.h>
#include <d3dcompiler.h>
#include "../../OptiScaler/dlssnr/amd/F5Flow.h"
#include "../../OptiScaler/dlssnr/amd/F5Warm222.h"
#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")
#pragma comment(lib, "ole32.lib")
using Microsoft::WRL::ComPtr;

static void Check(HRESULT hr, const char* what)
{
    if (FAILED(hr))
    {
        std::fprintf(stderr, "HATA %s: 0x%08lx\n", what, static_cast<unsigned long>(hr));
        std::exit(2);
    }
}

static std::vector<unsigned char> Read(const std::string& path, size_t bytes)
{
    std::vector<unsigned char> v(bytes);
    std::ifstream f(path, std::ios::binary);
    if (!f.read(reinterpret_cast<char*>(v.data()), bytes))
    {
        std::fprintf(stderr, "HATA okunamadı: %s\n", path.c_str());
        std::exit(2);
    }
    return v;
}

struct Gpu
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    UINT64 value = 0;
    void Wait()
    {
        Check(queue->Signal(fence.Get(), ++value), "Signal");
        HANDLE e = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        Check(fence->SetEventOnCompletion(value, e), "SetEventOnCompletion");
        if (!e || WaitForSingleObject(e, 30000) != WAIT_OBJECT_0)
        {
            std::fprintf(stderr, "WARP fence timeout\n");
            std::exit(10);
        }
        CloseHandle(e);
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = type;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr, IID_PPV_ARGS(&r)),
              "Buffer");
        return r;
    }
    ComPtr<ID3D12Resource> Texture(UINT w, UINT h, DXGI_FORMAT f)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w;
        rd.Height = h;
        rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.Format = f;
        if (f == DXGI_FORMAT_R16G16_FLOAT)
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        rd.SampleDesc.Count = 1;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
                                              IID_PPV_ARGS(&r)),
              "Texture");
        return r;
    }
};

static void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
{
    D3D12_RESOURCE_BARRIER v {};
    v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
    c->ResourceBarrier(1, &v);
}


int main(int argc, char** argv)
{
    const bool prepared = argc == 6 && !std::strcmp(argv[5], "--prepared");
    if (argc != 5 && !prepared)
        return 2;
    const std::string dir = argv[1];
    const UINT w = std::atoi(argv[2]), h = std::atoi(argv[3]), frames = std::atoi(argv[4]);
    Gpu g;
    ComPtr<IDXGIFactory4> factory;
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "CreateDXGIFactory1");
    ComPtr<IDXGIAdapter> warp;
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "EnumWarpAdapter");
    Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&g.device)), "D3D12CreateDevice (WARP)");
    D3D12_COMMAND_QUEUE_DESC qd {};
    qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    Check(g.device->CreateCommandQueue(&qd, IID_PPV_ARGS(&g.queue)), "CreateCommandQueue");
    Check(g.device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&g.allocator)), "Allocator");
    Check(g.device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, g.allocator.Get(), nullptr,
                                      IID_PPV_ARGS(&g.cmd)),
          "CommandList");
    Check(g.cmd->Close(), "Close");
    Check(g.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&g.fence)), "Fence");

    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    auto answer = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT);
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT in {}, out {};
    UINT64 inBytes = 0, outBytes = 0;
    auto desc = frame->GetDesc();
    g.device->GetCopyableFootprints(&desc, 0, 1, 0, &in, nullptr, nullptr, &inBytes);
    auto f16 = answer->GetDesc();
    g.device->GetCopyableFootprints(&f16, 0, 1, 0, &out, nullptr, nullptr, &outBytes);
    auto upload = g.Buffer(inBytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    auto readback = g.Buffer(outBytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
    // Test only. A missing store anywhere in a valid motion guide must leave an FP16 NaN.
    auto poison = g.Buffer(outBytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    void* bytes = nullptr;
    Check(poison->Map(0, nullptr, &bytes), "Map poison");
    std::memset(bytes, prepared ? 0xff : 0, size_t(outBytes));
    poison->Unmap(0, nullptr);
    const auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_STATES frameState = D3D12_RESOURCE_STATE_COPY_DEST;

    std::unique_ptr<AmdPresentExperimental::F5Flow> ready;
    if (prepared)
    {
        AmdPresentExperimental::F5Warm222 warm;
        bool cold = false;
        const auto started = GetTickCount64();
        // Test harness only. Present continues rendering while the callback runs.
        while (!warm.Poll(g.device.Get(), ready, cold))
        {
            if (GetTickCount64() - started > 60000)
                return 20;
            Sleep(1);
        }
        if (!ready)
            return 21;
    }
    else
    {
        ready = std::make_unique<AmdPresentExperimental::F5Flow>();
        ready->Init(g.device.Get());
    }
    auto& engine = *ready;
    if (!engine.Ready())
    {
        std::fprintf(stderr, "F5 init: %s\n", engine.Error().c_str());
        return 3;
    }
    for (UINT i = 0; i < frames; ++i)
    {
        char name[64];
        std::snprintf(name, sizeof name, "%03u", i);
        const auto gi = Read(dir + "/giris-" + name + ".rgba", size_t(w) * h * 4);
        unsigned char* map = nullptr;
        Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&map)), "Map upload");
        for (UINT y = 0; y < h; ++y)
            std::memcpy(map + in.Offset + size_t(y) * in.Footprint.RowPitch, gi.data() + size_t(y) * w * 4, w * 4);
        upload->Unmap(0, nullptr);
        Check(g.allocator->Reset(), "Allocator reset");
        Check(g.cmd->Reset(g.allocator.Get(), nullptr), "List reset");
        if (frameState != D3D12_RESOURCE_STATE_COPY_DEST)
        {
            Barrier(g.cmd.Get(), frame.Get(), frameState, D3D12_RESOURCE_STATE_COPY_DEST);
            Barrier(g.cmd.Get(), answer.Get(), frameState, D3D12_RESOURCE_STATE_COPY_DEST);
        }
        D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
        dst.pResource = frame.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        src.pResource = upload.Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        src.PlacedFootprint = in;
        g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        dst.pResource = answer.Get();
        src.pResource = poison.Get();
        src.PlacedFootprint = out;
        g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(g.cmd.Get(), frame.Get(), D3D12_RESOURCE_STATE_COPY_DEST, readState);
        Barrier(g.cmd.Get(), answer.Get(), D3D12_RESOURCE_STATE_COPY_DEST, readState);
        frameState = readState;
        const bool cut = engine.ReadSceneCut();
        const bool valid = engine.Record(g.cmd.Get(), frame.Get(), desc.Format, nullptr, false, answer.Get(), w, h, {});
        if (engine.Failed())
        {
            std::fprintf(stderr, "F5 record: %s\n", engine.Error().c_str());
            return 6;
        }
        Barrier(g.cmd.Get(), answer.Get(), readState, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION rdst {}, rsrc {};
        rdst.pResource = readback.Get();
        rdst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        rdst.PlacedFootprint = out;
        rsrc.pResource = answer.Get();
        rsrc.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        g.cmd->CopyTextureRegion(&rdst, 0, 0, 0, &rsrc, nullptr);
        Barrier(g.cmd.Get(), answer.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, readState);
        Check(g.cmd->Close(), "Close");
        ID3D12CommandList* lists[] = { g.cmd.Get() };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        Check(g.device->GetDeviceRemovedReason(), "device removed");
        unsigned char* data = nullptr;
        Check(readback->Map(0, nullptr, reinterpret_cast<void**>(&data)), "Map readback");
        std::ofstream o(dir + "/f5-" + name + ".f16", std::ios::binary);
        for (UINT y = 0; y < h; ++y)
            o.write(reinterpret_cast<const char*>(data + size_t(y) * out.Footprint.RowPitch), w * 4);
        const D3D12_RANGE none { 0, 0 };
        readback->Unmap(0, &none);
        if (!o)
            return 8;
        std::printf("Frame %u F5 valid=%d cut=%d\n", i, valid, cut);
    }
}
