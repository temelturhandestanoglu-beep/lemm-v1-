// Isolated #503 replay. WARP is for image checks only. Hardware timestamps cover
// one dispatch per frame, excluding transfers, barriers, model inference and FG.
// cl /nologo /std:c++20 /O2 /EHsc /utf-8 dx12.cpp
#ifndef BLOCKS503_AGILITY
#define WARP214_NO_AGILITY
#endif
#include "../../warp214.h"
#include <dxgi1_6.h>
#include <filesystem>
#include <fstream>
#include <string_view>

using namespace Warp214;

static void Init(Gpu& gpu, bool hardware)
{
    ComPtr<IDXGIFactory6> factory;
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "factory");
    ComPtr<IDXGIAdapter1> adapter;
    DXGI_ADAPTER_DESC1 desc {};
    if (!hardware)
    {
        const bool gbv = Required("WARP214_REQUIRE_GBV");
        gpu.Init(true, gbv);
        if (gbv && !gpu.gpuBased)
            Fail("GPU-based validation unavailable");
        Check(factory->EnumAdapterByLuid(gpu.device->GetAdapterLuid(), IID_PPV_ARGS(&adapter)), "WARP adapter");
        Check(adapter->GetDesc1(&desc), "WARP description");
    }
    else
    {
        Check(factory->EnumAdapterByGpuPreference(0, DXGI_GPU_PREFERENCE_HIGH_PERFORMANCE, IID_PPV_ARGS(&adapter)),
              "high performance adapter");
        Check(adapter->GetDesc1(&desc), "adapter description");
        if (desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)
            Fail("refusing software adapter for hardware timing");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&gpu.device)), "hardware device");
        D3D12_COMMAND_QUEUE_DESC queue {};
        queue.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(gpu.device->CreateCommandQueue(&queue, IID_PPV_ARGS(&gpu.queue)), "direct queue");
        Check(gpu.device->CreateCommandAllocator(queue.Type, IID_PPV_ARGS(&gpu.allocator)), "allocator");
        Check(gpu.device->CreateCommandList(0, queue.Type, gpu.allocator.Get(), nullptr, IID_PPV_ARGS(&gpu.cmd)), "list");
        Check(gpu.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&gpu.fence)), "fence");
    }
    std::printf("device=%ls vendor=%04x id=%04x mode=%s validation=%s\n", desc.Description, desc.VendorId,
                desc.DeviceId, hardware ? "hardware" : "WARP", gpu.Mode());
}

int wmain(int argc, wchar_t** argv)
{
    const bool hardware = argc == 6 && std::wstring_view(argv[5]) == L"hardware";
    if (argc != 5 && !hardware)
        Fail("dx12.exe shader.hlsl input.bin output.bin step [hardware]");
    const std::wstring_view arg{argv[4]};
    if (arg != L"1" && arg != L"2" && arg != L"4")
        Fail("step must be 1, 2 or 4");
    const UINT step = UINT(arg[0] - L'0');
    const std::filesystem::path shader(argv[1]), input(argv[2]), output(argv[3]);
    if (std::filesystem::exists(output) &&
        (std::filesystem::equivalent(input, output) || std::filesystem::equivalent(shader, output)))
        Fail("output aliases an input");
    std::ifstream in(input, std::ios::binary);
    auto take = [&](void* dest, size_t n) {
        if (!in.read(static_cast<char*>(dest), std::streamsize(n)))
            Fail("missing or truncated input");
    };
    UINT header[3];
    take(header, sizeof header);
    const auto [w, h, frames] = header;
    if (!w || !h || !frames || w > 16384 || h > 16384)
        Fail("invalid dimensions");
    const size_t pixels = size_t(w) * h;
    const uintmax_t frameBytes = 8 + 24 * pixels, payload = std::filesystem::file_size(input) - sizeof header;
    if (payload % frameBytes || payload / frameBytes != frames)
        Fail("input size does not match dimensions and frame count");

    ComPtr<ID3DBlob> code, errors;
    HRESULT hr = D3DCompileFromFile(shader.c_str(), nullptr, nullptr, "ReduceGhost503", "cs_5_0", 0, 0, &code, &errors);
    if (errors)
        std::fwrite(errors->GetBufferPointer(), 1, errors->GetBufferSize(), stderr);
    Check(hr, "compile shader");
    Gpu gpu;
    Init(gpu, hardware);
    const auto device = gpu.device.Get();
    D3D12_DESCRIPTOR_RANGE ranges[] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 5, 0, 0, 0 },
                                       { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 5 } };
    D3D12_ROOT_PARAMETER params[2] {};
    params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    params[0].DescriptorTable = { 2, ranges };
    params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
    params[1].Constants = { 0, 0, 12 };
    auto root = gpu.RootSignature({ 2, params, 0, nullptr, D3D12_ROOT_SIGNATURE_FLAG_NONE });
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
    pd.pRootSignature = root.Get();
    pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
    ComPtr<ID3D12PipelineState> pipeline;
    Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)), "pipeline");
    D3D12_DESCRIPTOR_HEAP_DESC hd { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, 7,
                                    D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE, 0 };
    ComPtr<ID3D12DescriptorHeap> heap;
    Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "descriptor heap");
    const UINT stride = device->GetDescriptorHandleIncrementSize(hd.Type);
    constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    constexpr auto writeState = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    constexpr auto rgba = DXGI_FORMAT_R16G16B16A16_FLOAT, guide = DXGI_FORMAT_R32G32_UINT;
    constexpr DXGI_FORMAT formats[] = { rgba, rgba, DXGI_FORMAT_R16G16_FLOAT, DXGI_FORMAT_R32_FLOAT };
    ComPtr<ID3D12Resource> tex[7];
    for (UINT i = 0; i < 4; ++i)
        tex[i] = gpu.Texture(w, h, formats[i], D3D12_RESOURCE_FLAG_NONE, readState);
    const auto uav = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
    for (UINT i : { 4u, 6u })
        tex[i] = gpu.Texture((w + step - 1) / step, (h + step - 1) / step, guide, uav, readState);
    tex[5] = gpu.Texture(w, h, rgba, uav, readState);
    ComPtr<ID3D12QueryHeap> queries;
    ComPtr<ID3D12Resource> ticks;
    UINT64 frequency = 0;
    if (hardware)
    {
        D3D12_QUERY_HEAP_DESC qd { D3D12_QUERY_HEAP_TYPE_TIMESTAMP, 2, 0 };
        Check(device->CreateQueryHeap(&qd, IID_PPV_ARGS(&queries)), "timestamp query heap");
        Check(gpu.queue->GetTimestampFrequency(&frequency), "timestamp frequency");
        if (!frequency)
            Fail("zero timestamp frequency");
        ticks = gpu.Buffer(16, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
    }

    std::ofstream out(output, std::ios::binary);
    if (!out)
        Fail("cannot open output");
    std::vector<unsigned char> source(pixels * 8);
    Readback rb;
    for (UINT frame = 0; frame < frames; ++frame)
    {
        UINT flags[2];
        take(flags, sizeof flags);
        if (flags[0] > 1 || flags[1] > 1 || (!frame && flags[0]))
            Fail("invalid history or depth flags");
        auto cmd = gpu.cmd.Get();
        for (UINT i = 0; i < 4; ++i)
        {
            take(source.data(), pixels * TexelBytes(formats[i]));
            gpu.Upload(cmd, tex[i].Get(), readState, source.data());
        }
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        // Each texture is typed with a single mip. Default views match the production descriptors.
        for (UINT i = 0; i < 7; ++i)
        {
            if (i < 5)
                device->CreateShaderResourceView(tex[i].Get(), nullptr, cpu);
            else
                device->CreateUnorderedAccessView(tex[i].Get(), nullptr, nullptr, cpu);
            cpu.ptr += stride;
        }
        const struct
        {
            UINT width, height, mvWidth, mvHeight;
            float sx, sy, jx, jy;
            UINT depthWidth, depthHeight, history, inverted;
        } constants { w, h, w, h, 1, 1, 0, 0, w, h, 2u | flags[0], flags[1] };
        static_assert(sizeof constants == 12 * sizeof(UINT));
        for (UINT i : { 5u, 6u })
            Barrier(cmd, tex[i].Get(), readState, writeState);
        auto table = heap.Get();
        cmd->SetDescriptorHeaps(1, &table);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        cmd->SetComputeRoot32BitConstants(1, 12, &constants, 0);
        cmd->SetPipelineState(pipeline.Get());
        if (hardware)
            cmd->EndQuery(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 0);
        cmd->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        if (hardware)
        {
            cmd->EndQuery(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 1);
            cmd->ResolveQueryData(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 0, 2, ticks.Get(), 0);
        }
        for (UINT i : { 5u, 6u })
            Barrier(cmd, tex[i].Get(), writeState, readState);
        gpu.Record(cmd, tex[5].Get(), readState, rb);
        gpu.Run(); // Fence checked before reading results or reusing the descriptor heap.
        if (hardware)
        {
            void* map = nullptr;
            Check(ticks->Map(0, nullptr, &map), "map timestamps");
            UINT64 t[2];
            std::memcpy(t, map, sizeof t);
            const D3D12_RANGE none { 0, 0 };
            ticks->Unmap(0, &none);
            if (t[1] < t[0])
                Fail("non-monotonic timestamps");
            std::printf("step=%u frame=%u continuous=%u dispatch_us=%.6f\n", step, frame, flags[0],
                        1e6 * double(t[1] - t[0]) / double(frequency));
        }
        const auto image = gpu.Bytes(rb);
        if (!out.write(reinterpret_cast<const char*>(image.data()), std::streamsize(image.size())))
            Fail("output write failed");
        tex[4].Swap(tex[6]);
    }
    out.close();
    if (!out || gpu.validated != frames)
        Fail("incomplete replay");
    std::printf("step=%u width=%u height=%u frames=%u complete\n", step, w, h, frames);
}
