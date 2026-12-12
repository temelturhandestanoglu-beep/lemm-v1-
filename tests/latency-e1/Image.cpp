// Reuse the existing D3D12 fixture and the actual 2.1.2 image guard. No disk I/O per frame.
#define main ShortWarpFixture
#include "../goruntu_koruma_warp.cpp"
#undef main
#include <DirectXPackedVector.h>
#include "Monitor.h"
int main()
{
    constexpr UINT w = 131, h = 83, mode = 36;
    AmdPreSr::GoruntuKoruma::Settings s;
    s.shadow = true;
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
    std::vector<unsigned char> gi(w*h*4,102), nr(w*h*4);
    unsigned i=0;
    unsigned long long pixels=0;
    Monitor monitor;
    do
    {
        std::fill(nr.begin(),nr.end(),static_cast<unsigned char>(100+4*(i%2)));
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
            // the same source allocation, and verify the output can be reused across grid changes.
            const UINT phase = i % 8;
            UINT activeW = w, activeH = h;
            if (mode & 32)
            {
                s.temporal = phase != 5;
                s.fine = phase >= 2 && phase <= 4;
                if (phase == 3)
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
        float expected = 100.f + 4.f*(i%2);
        if (i%8==1) expected = i==1 ? 100.6f : 103.49f;
        if (i && i%8==0) expected = 103.4f;
        for (UINT y=0;y<activeH;y++)
        {
            const auto row = reinterpret_cast<const unsigned short*>(data+out.Offset+size_t(y)*out.Footprint.RowPitch);
            for (UINT x=0;x<activeW;x++)
                for (UINT k=0;k<3;k++)
                {
                    float actual=DirectX::PackedVector::XMConvertHalfToFloat(row[4*x+k])*255;
                    if (!(std::abs(actual-expected)<.25f))
                    {
                        printf("mismatch i=%u x=%u y=%u c=%u got=%f expected=%f\n",i,x,y,k,actual,expected);
                        return 2;
                    }
                }
        }
        pixels += activeW*activeH;
        D3D12_RANGE none {0,0};
        readback->Unmap(0,&none);
        i++;
        monitor.sample(GetCurrentProcess(),i,"WARP");
    } while (GetTickCount64()-monitor.begin<600000 || i%8);
    monitor.sample(GetCurrentProcess(),i,"WARP",true);
    printf("WARP_PASS frames=%u pixels=%llu cycles=%u completed=%llu\n",i,pixels,i/8,g.fence->GetCompletedValue());
    assert(i>=4096 && g.fence->GetCompletedValue()==i);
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
    std::printf("tamam: %u kare, %ux%u, WARP\n", i, w, h);
    return 0;
}
