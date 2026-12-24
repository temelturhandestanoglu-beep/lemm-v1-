#include <chrono>
// Lemmylevni 2.1: GoruntuKoruma.h's shaders run on WARP (D3D12's software device), frame by frame, as Context::Frame
// records them. Inputs and outputs are raw files; arastirma/renk/warp_karsilastir.py makes the inputs and checks the
// outputs against the CPU reference (koruma_ref.py).
//   goruntu_koruma_warp <dir> <w> <h> <frames> <tone> <colour> <hud> <dither>
//   reads <dir>/giris-NNN.rgba and nr-NNN.rgba (RGBA8), writes <dir>/cikis-NNN.f16 (RGBA16F rows, w*8 bytes each).
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>
#include "../OptiScaler/dlssnr/amd/GoruntuKoruma.h"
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
        WaitForSingleObject(e, INFINITE);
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
    if (argc < 9)
    {
        std::fprintf(stderr, "kullanım: dir w h frames tone colour hud dither\n");
        return 2;
    }
    const std::string dir = argv[1];
    const UINT w = std::atoi(argv[2]), h = std::atoi(argv[3]), frames = std::atoi(argv[4]);
    AmdPreSr::GoruntuKoruma::Settings s;
    s.tone = float(std::atof(argv[5]));
    s.colour = float(std::atof(argv[6]));
    s.hud = float(std::atof(argv[7]));
    s.dither = std::atoi(argv[8]) != 0;
    const int mode = argc > 9 ? std::atoi(argv[9]) : 0;
    // The comparison harness also compiles historical headers with the retired flags.
    const auto legacy = [](auto& settings, int mask)
    {
        if constexpr (requires { settings.fine; settings.shadow; })
        {
            settings.fine = (mask & 1) != 0;
            settings.shadow = (mask & 4) != 0;
            return true;
        }
        return (mask & 5) == 0;
    };
    if (!legacy(s, mode))
        return 40;
    s.temporal = (mode & 2) != 0;
    s.halo = (mode & 8) != 0;
    // Mode 262144: Sade composes the passes (its own edge rule). Older headers have no such setting.
    const auto own = [](auto& settings, bool on)
    {
        if constexpr (requires { settings.sade; })
        {
            settings.sade = on;
            return true;
        }
        return !on;
    };
    if (!own(s, (mode & 262144) != 0))
        return 43;
    // The tone and colour match (arastirma/renk/ton-esleme/warp.py): its strength as an optional tenth
    // argument; mode 65536 also asks for both retired scene steps, which the match must replace.
    const auto match = [](auto& settings, float strength, bool retired)
    {
        if constexpr (requires { settings.levelMatch; })
        {
            settings.levelMatch = strength;
            if (retired)
                settings.adaptiveBlack = settings.lightColour = true;
            return true;
        }
        return strength <= 0.f && !retired;
    };
    if (!match(s, argc > 10 ? float(std::atof(argv[10])) : 0.f, (mode & 65536) != 0))
        return 41;
    double elapsed = 0;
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
    auto answer = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT in {}, out {};
    UINT64 inBytes = 0, outBytes = 0;
    auto desc = frame->GetDesc();
    g.device->GetCopyableFootprints(&desc, 0, 1, 0, &in, nullptr, nullptr, &inBytes);
    // The last row has no trailing padding. The second placed footprint needs its own aligned start.
    constexpr UINT64 alignment = D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT;
    inBytes = (inBytes + alignment - 1) & ~(alignment - 1);
    auto upload = g.Buffer(inBytes * 2, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    D3D12_RESOURCE_DESC f16 = desc;
    f16.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    g.device->GetCopyableFootprints(&f16, 0, 1, 0, &out, nullptr, nullptr, &outBytes);
    auto readback = g.Buffer(outBytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
    const auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_STATES frameState = D3D12_RESOURCE_STATE_COPY_DEST;
    AmdPreSr::GoruntuKoruma guard(g.device.Get());
    ID3D12Resource* priorOutput = nullptr;
    for (UINT i = 0; i < frames; ++i)
    {
        char name[64];
        std::snprintf(name, sizeof name, "%03u", i);
        const auto gi = Read(dir + "/giris-" + name + ".rgba", size_t(w) * h * 4);
        const auto nr = Read(dir + "/nr-" + name + ".rgba", size_t(w) * h * 4);
        unsigned char* map = nullptr;
        Check(upload->Map(0, nullptr, reinterpret_cast<void**>(&map)), "Map upload");
        for (UINT y = 0; y < h; ++y)
        {
            std::memcpy(map + in.Offset + size_t(y) * in.Footprint.RowPitch, gi.data() + size_t(y) * w * 4, w * 4);
            std::memcpy(map + inBytes + size_t(y) * in.Footprint.RowPitch, nr.data() + size_t(y) * w * 4, w * 4);
        }
        upload->Unmap(0, nullptr);
        Check(g.allocator->Reset(), "Allocator reset");
        Check(g.cmd->Reset(g.allocator.Get(), nullptr), "List reset");
        if (frameState != D3D12_RESOURCE_STATE_COPY_DEST)
        {
            Barrier(g.cmd.Get(), frame.Get(), frameState, D3D12_RESOURCE_STATE_COPY_DEST);
            Barrier(g.cmd.Get(), answer.Get(), frameState, D3D12_RESOURCE_STATE_COPY_DEST);
        }
        for (int k = 0; k < 2; ++k)
        {
            D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
            dst.pResource = k ? answer.Get() : frame.Get();
            dst.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            src.pResource = upload.Get();
            src.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            src.PlacedFootprint = in;
            src.PlacedFootprint.Offset = k ? inBytes : in.Offset;
            g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        }
        Barrier(g.cmd.Get(), frame.Get(), D3D12_RESOURCE_STATE_COPY_DEST, readState);
        Barrier(g.cmd.Get(), answer.Get(), D3D12_RESOURCE_STATE_COPY_DEST, readState);
        frameState = readState;
        ID3D12Resource* result = nullptr;
        try
        {
            // Each previous submission has completed at g.Wait(). Vary the active extent inside
            // the same source allocation, and verify the output can be reused while the extent is stable.
            const UINT phase = i % 8;
            UINT activeW = w, activeH = h;
            // 2.1.16: NR still runs, but all guards are switched off briefly. No dispatch or history
            // should survive into the re-enabled frame. Mode 16 supplies an independent scene cut on i=3.
            if (mode & 131072)
            {
                constexpr UINT gaps[] = { 0, 0, 1, 0, 0, 8, 9, 0 };
                const UINT gap = gaps[phase];
                const AmdPreSr::GoruntuKoruma::Settings blank {};
                for (UINT j = 0; j < gap; ++j)
                {
                    if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, blank, false, false) != answer.Get())
                        return 42;
                }
                if (phase == 7)
                    guard.Invalidate();
                std::printf("match-gap %u %u\n", i, gap);
            }
            if (mode & 32)
            {
                s.temporal = phase != 5;
                if (phase == 2 || phase == 3)
                    guard.Invalidate();
                if (phase == 4)
                    guard.Idle();
                if (phase == 6)
                {
                    activeW -= 5;
                    activeH -= 3;
                }
                if (phase == 7)
                    for (int j = 0; j < 9; ++j)
                        guard.Idle();
                std::printf("match-extent %u %u %u\n", i, activeW, activeH);
            }
            result = guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), activeW, activeH, s,
                                  i == 0 || ((mode & 16) && i == 3), false);
            if ((mode & 32) && phase == 2 && result != priorOutput)
            {
                std::fprintf(stderr, "Full-size output replaced on block switch\n");
                return 1;
            }
            priorOutput = result;
        }
        catch (const std::exception& e)
        {
            std::fprintf(stderr, "HATA Record: %s\n", e.what());
            return 1;
        }
        if (result == answer.Get())
        {
            std::fprintf(stderr, "HATA: bir ayar açıkken koruma sonucu değiştirmedi\n");
            return 1;
        }
        const auto resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        Barrier(g.cmd.Get(), result, resultState, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
        dst.pResource = readback.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint = out;
        src.pResource = result;
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(g.cmd.Get(), result, D3D12_RESOURCE_STATE_COPY_SOURCE, resultState);
        Check(g.cmd->Close(), "Close");
        ID3D12CommandList* lists[] = { g.cmd.Get() };
        const auto start = std::chrono::steady_clock::now();
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        if (i > 0)
            elapsed += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        Check(g.device->GetDeviceRemovedReason(), "device removed");
        unsigned char* data = nullptr;
        Check(readback->Map(0, nullptr, reinterpret_cast<void**>(&data)), "Map readback");
        std::ofstream o(dir + "/cikis-" + name + ".f16", std::ios::binary);
        for (UINT y = 0; y < h; ++y)
            o.write(reinterpret_cast<const char*>(data + out.Offset + size_t(y) * out.Footprint.RowPitch), w * 8);
        const D3D12_RANGE none { 0, 0 };
        readback->Unmap(0, &none);
    }
    if (frames > 1)
        std::printf("WARP submit+copies+wait mode=%d mean_ms=%.4f\n", mode, elapsed / (frames - 1));
    // Everything off: the result itself, nothing recorded.
    Check(g.allocator->Reset(), "Allocator reset");
    Check(g.cmd->Reset(g.allocator.Get(), nullptr), "List reset");
    AmdPreSr::GoruntuKoruma::Settings off;
    if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, off, false, false) != answer.Get())
    {
        std::fprintf(stderr, "HATA: her şey kapalıyken koruma sonucu değiştirdi\n");
        return 1;
    }
    Check(g.cmd->Close(), "Close");
    std::printf("tamam: %u kare, %ux%u, WARP\n", frames, w, h);
    return 0;
}
