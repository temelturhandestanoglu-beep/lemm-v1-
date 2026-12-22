// D3D12 software-adapter test. The source colour and the NR motion texture must never be edited.
// The same observations are checked on the unmodified (pass-through) baseline and the candidate.
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <utility>
#include <vector>

#if __has_include("../OptiScaler/dlssnr/amd/StayMask217.h")
#include "../OptiScaler/dlssnr/amd/StayMask217.h"
#else
struct StayMask217
{
    ID3D12Resource* Record(ID3D12GraphicsCommandList*, ID3D12Resource*, ID3D12Resource* motion, bool)
    {
        return motion;
    }
};
#endif

namespace
{
using Microsoft::WRL::ComPtr;
using Plane = std::vector<uint32_t>;
constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;

void check(HRESULT hr, const char* operation)
{
    if (FAILED(hr))
    {
        std::fprintf(stderr, "%s failed (0x%08lx)\n", operation, static_cast<unsigned long>(hr));
        std::exit(2);
    }
}

void require(bool ok, const char* observation)
{
    if (!ok)
    {
        std::fprintf(stderr, "FAIL %s\n", observation);
        std::exit(2);
    }
}

void barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* texture, D3D12_RESOURCE_STATES before,
             D3D12_RESOURCE_STATES after)
{
    D3D12_RESOURCE_BARRIER b {};
    b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    b.Transition = { texture, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after };
    list->ResourceBarrier(1, &b);
}

struct Adapter
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> alloc;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    HANDLE event = nullptr;
    UINT64 serial = 0;

    Adapter()
    {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDXGIAdapter> warp;
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "DXGI");
        check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "EnumWarpAdapter");
        check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "WARP device");
        D3D12_COMMAND_QUEUE_DESC desc {};
        desc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        check(device->CreateCommandQueue(&desc, IID_PPV_ARGS(&queue)), "queue");
        check(device->CreateCommandAllocator(desc.Type, IID_PPV_ARGS(&alloc)), "allocator");
        check(device->CreateCommandList(0, desc.Type, alloc.Get(), nullptr, IID_PPV_ARGS(&list)), "list");
        check(list->Close(), "initial close");
        check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "fence");
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        require(event != nullptr, "completion event");
    }
    ~Adapter() { CloseHandle(event); }

    void begin()
    {
        check(alloc->Reset(), "allocator reset");
        check(list->Reset(alloc.Get(), nullptr), "command list reset");
    }

    void finish()
    {
        check(list->Close(), "close");
        ID3D12CommandList* lists[] = { list.Get() };
        queue->ExecuteCommandLists(1, lists);
        check(queue->Signal(fence.Get(), ++serial), "signal");
        check(fence->SetEventOnCompletion(serial, event), "completion");
        require(WaitForSingleObject(event, 30000) == WAIT_OBJECT_0, "WARP timeout");
        check(device->GetDeviceRemovedReason(), "device lost");
    }

    ComPtr<ID3D12Resource> resource(D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state, UINT64 width,
                                   UINT height = 1, DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN)
    {
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = type;
        D3D12_RESOURCE_DESC desc {};
        desc.Width = width;
        desc.Height = height;
        desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        desc.Format = format;
        desc.Dimension = format == DXGI_FORMAT_UNKNOWN ? D3D12_RESOURCE_DIMENSION_BUFFER
                                                       : D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Layout = format == DXGI_FORMAT_UNKNOWN ? D3D12_TEXTURE_LAYOUT_ROW_MAJOR : D3D12_TEXTURE_LAYOUT_UNKNOWN;
        if (format == DXGI_FORMAT_R16G16_FLOAT)
            desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        ComPtr<ID3D12Resource> out;
        check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr, IID_PPV_ARGS(&out)),
              "create test resource");
        return out;
    }
};

struct Image
{
    UINT w, h;
    ComPtr<ID3D12Resource> texture, upload, readback;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT layout {};

    Image(Adapter& gpu, UINT width, UINT height, DXGI_FORMAT format) : w(width), h(height)
    {
        texture = gpu.resource(D3D12_HEAP_TYPE_DEFAULT, read, w, h, format);
        auto desc = texture->GetDesc();
        UINT64 bytes = 0;
        gpu.device->GetCopyableFootprints(&desc, 0, 1, 0, &layout, nullptr, nullptr, &bytes);
        upload = gpu.resource(D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, bytes);
        readback = gpu.resource(D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, bytes);
    }

    void copy(ID3D12GraphicsCommandList* list, ID3D12Resource* tex, const Plane* input)
    {
        D3D12_TEXTURE_COPY_LOCATION a {}, b {};
        a.pResource = tex;
        a.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        b.pResource = input ? upload.Get() : readback.Get();
        b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        b.PlacedFootprint = layout;
        if (input)
        {
            void* ptr = nullptr;
            const D3D12_RANGE empty {};
            check(upload->Map(0, &empty, &ptr), "map upload");
            for (size_t y = 0; y < h; ++y)
                std::memcpy(static_cast<uint8_t*>(ptr) + layout.Offset + y * layout.Footprint.RowPitch,
                            input->data() + y * w, w * sizeof(uint32_t));
            upload->Unmap(0, nullptr);
        }
        auto state = input ? D3D12_RESOURCE_STATE_COPY_DEST : D3D12_RESOURCE_STATE_COPY_SOURCE;
        barrier(list, tex, read, state);
        list->CopyTextureRegion(input ? &a : &b, 0, 0, 0, input ? &b : &a, nullptr);
        barrier(list, tex, state, read);
    }

    Plane get()
    {
        void* ptr = nullptr;
        check(readback->Map(0, nullptr, &ptr), "map readback");
        Plane out(size_t(w) * h);
        for (size_t y = 0; y < h; ++y)
            std::memcpy(out.data() + y * w,
                        static_cast<uint8_t*>(ptr) + layout.Offset + y * layout.Footprint.RowPitch, w * sizeof(uint32_t));
        const D3D12_RANGE empty {};
        readback->Unmap(0, &empty);
        return out;
    }
};

enum Region : unsigned { World, Weapon, Crosshair, Subtitles, Count };
constexpr const char* labels[] = { "world", "weapon", "crosshair", "subtitles" };
enum class Scene { Pan, Replacement, Menu, Wall, Slow };
constexpr uint32_t plusSix = 0x4600, plusOne = 0x3c00; // RG16F, previous position minus current
struct Fixture
{
    Plane colour, motion;
    std::vector<Region> region;
    Fixture(unsigned w, unsigned h, unsigned t, Scene scene) : colour(w * h), motion(w * h, plusSix), region(w * h)
    {
        for (unsigned y = 0; y < h; ++y)
        {
            for (unsigned x = 0; x < w; ++x)
            {
                const auto i = y * w + x;
                const auto u = x + 6 * t;
                // The world pans left six pixels. The three sharp foreground shapes stay on screen.
                unsigned value = 45 + ((u * (11 + (y / 4) % 4 * 2) + y * 31) % 161);
                if (scene == Scene::Wall)
                    value = y < h / 2 ? 110 : 96 + (u / 12) % 15;
                else if (scene == Scene::Slow)
                {
                    value = ((x + t) / 11) % 2 ? 204 : 42;
                    motion[i] = plusOne;
                }
                else if (scene == Scene::Menu)
                    value = (x > 34 && x < 220 && y > 18 && y < 130) ? 223 : 12;
                else if (x >= 146 && x < 234 && y >= 93 && y < h - 4 && x + y >= 258)
                {
                    // Metal ridges and a diagonal boundary.
                    region[i] = Weapon;
                    value = ((x / 4) ^ (y / 5)) & 1 ? 247 : 23;
                    if (scene == Scene::Replacement)
                        value = 255 - value;
                }
                else if (x >= 109 && x <= 147 && y >= 53 && y <= 91)
                {
                    const auto dx = std::abs(int(x) - 128), dy = std::abs(int(y) - 72);
                    if (std::min(dx, dy) <= 4 && std::max(dx, dy) <= 17)
                    {
                        region[i] = Crosshair;
                        value = std::min(dx, dy) <= 1 ? 251 : 4;
                    }
                }
                else if (x >= 25 && x < 135 && y >= 110 && y < 134)
                {
                    region[i] = Subtitles;
                    value = ((x % 10 >= 3 && x % 10 < 7) || y % 13 < 3) ? 252 : 3;
                }
                colour[i] = 0xff000000u | (0x010101u * value);
            }
        }
    }
};

int exercise(Adapter& gpu, UINT w, UINT h)
{
    Image colour(gpu, w, h, DXGI_FORMAT_R8G8B8A8_UNORM);
    Image motion(gpu, w, h, DXGI_FORMAT_R16G16_FLOAT);
    Image result(gpu, w, h, DXGI_FORMAT_R16G16_FLOAT);
    StayMask217 mask;
    int failures = 0;
    unsigned frames = 0;
    auto frame = [&](Scene scene, unsigned t, bool enabled, bool reset)
    {
        Fixture f(w, h, t, scene);
        gpu.begin();
        auto list = gpu.list.Get();
        colour.copy(list, colour.texture.Get(), &f.colour);
        motion.copy(list, motion.texture.Get(), &f.motion);
        auto out = enabled ? mask.Record(list, colour.texture.Get(), motion.texture.Get(), reset) : motion.texture.Get();
        require(out != nullptr, "Record returned null for valid SDR input");
        const auto desc = out->GetDesc();
        require(desc.Width == w && desc.Height == h && desc.Format == DXGI_FORMAT_R16G16_FLOAT, "output shape");
        colour.copy(list, colour.texture.Get(), nullptr);
        motion.copy(list, motion.texture.Get(), nullptr);
        result.copy(list, out, nullptr);
        gpu.finish();
        require(colour.get() == f.colour, "mutated input colour");
        require(motion.get() == f.motion, "mutated input motion");
        auto data = result.get();
        ++frames;
        unsigned total[Count] {}, zeroed[Count] {};
        for (size_t i = 0; i < data.size(); ++i)
        {
            ++total[f.region[i]];
            if (data[i] == f.motion[i])
                continue;
            require(enabled && !reset, "off/reset changed a vector");
            require((data[i] & 0x7fff7fffu) == 0, "unexpected non-zero vector");
            ++zeroed[f.region[i]];
        }
        require(zeroed[World] == 0, "world, wall, slow motion or menu was frozen");
        if (scene == Scene::Replacement)
            require(zeroed[Weapon] == 0, "weapon history leaked into replacement");
        return std::pair { data, std::pair { std::vector<unsigned>(zeroed, zeroed + Count),
                                            std::vector<unsigned>(total, total + Count) } };
    };
    auto positive = [&]()
    {
        for (unsigned t = 0; t < 10; ++t)
            frame(Scene::Pan, t, true, t == 0);
        auto [data, counts] = frame(Scene::Pan, 10, true, false);
        for (unsigned region = Weapon; region < Count; ++region)
        {
            auto hits = counts.first[region], n = counts.second[region];
            std::printf("%ux%u %s: %u/%u corrected\n", w, h, labels[region], hits, n);
            if (!n || hits * 20 < n)
            {
                std::fprintf(stderr, "FAIL no meaningful correction on %s\n", labels[region]);
                ++failures;
            }
        }
        return data;
    };
    frame(Scene::Pan, 0, false, false);
    const auto first = positive();
    frame(Scene::Replacement, 11, true, false);
    frame(Scene::Menu, 12, true, false);
    frame(Scene::Pan, 13, true, true);
    for (unsigned t = 0; t < 12; ++t)
        frame(Scene::Wall, t, true, t == 0);
    for (unsigned t = 0; t < 12; ++t)
        frame(Scene::Slow, t, true, t == 0);
    require(first == positive(), "identical replay differs after reset");
    frame(Scene::Menu, 11, false, false);
    frame(Scene::Pan, 12, true, true);
    std::printf("%ux%u: %u frames checked; raw motion and colour byte-identical\n", w, h, frames);
    return failures;
}
} // namespace

int main()
{
    Adapter gpu;
    int failures = exercise(gpu, 256, 144);
    failures += exercise(gpu, 257, 151);
    std::printf("StayMask217 WARP: %s (%d failed regions)\n", failures ? "FAIL" : "PASS", failures);
    return failures ? 1 : 0;
}
