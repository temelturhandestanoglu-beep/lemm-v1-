// GPL-3.0. Experimental XeFG-only guide, recorded on the existing graphics list.
#pragma once
#include "MotionRepair.h"
#include <algorithm>
#include <EdgeFit.h>
#include <EdgeSearch.h>
#include <EdgeRefit.h>
#include <EdgeVote.h>
#include <EdgeSelect.h>

namespace LemmyMotion
{
class EdgeGuide
{
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> fit, search, refit, vote, select;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> previous, votes, counter, heldHud;
    Window window;
    Timer timer;
    Budget budget;
    uint64_t epoch = 0;
    bool failed = false, initial = true, warm = false;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;

    static void Move(ID3D12GraphicsCommandList* list, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                     D3D12_RESOURCE_STATES b)
    {
        D3D12_RESOURCE_BARRIER barrier {};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        list->ResourceBarrier(1, &barrier);
    }

    bool Init(ID3D12Device* device, ID3D12Resource* colour, UINT w, UINT h)
    {
        D3D12_DESCRIPTOR_RANGE ranges[] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 8, 0, 0, 0 },
                                            { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 2, 0, 8 } };
        D3D12_ROOT_PARAMETER args[4] {};
        args[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        args[0].DescriptorTable = { 2, ranges };
        args[1].ParameterType = args[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        args[1].Descriptor = { 0, 0 };
        args[2].Descriptor = { 1, 0 };
        args[3].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        args[3].Constants = { 0, 0, 9 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.ComparisonFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        sampler.MaxAnisotropy = 1;
        D3D12_ROOT_SIGNATURE_DESC desc { 4, args, 1, &sampler, D3D12_ROOT_SIGNATURE_FLAG_NONE };
        ComPtr<ID3DBlob> sig;
        if (FAILED(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &sig, nullptr)) ||
            FAILED(device->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), IID_PPV_ARGS(&root))))
            return false;
        auto make = [&](const auto& bytes, ComPtr<ID3D12PipelineState>& pso) {
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = root.Get();
            pd.CS = { bytes, sizeof(bytes) };
            return SUCCEEDED(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pso)));
        };
        D3D12_DESCRIPTOR_HEAP_DESC hd { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, 10,
                                        D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE, 0 };
        if (!make(g_edgeFit, fit) || !make(g_edgeSearch, search) || !make(g_edgeRefit, refit) ||
            !make(g_edgeVote, vote) || !make(g_edgeSelect, select) ||
            FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap))))
            return false;
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.MipLevels = rd.DepthOrArraySize = rd.SampleDesc.Count = 1;
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        rd.Width = 32768;
        rd.Height = 1;
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        auto alloc = [&](ComPtr<ID3D12Resource>& target, D3D12_RESOURCE_STATES state) {
            return SUCCEEDED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr,
                                                             IID_PPV_ARGS(&target)));
        };
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        constexpr auto common = D3D12_RESOURCE_STATE_COMMON;
        if (!alloc(model, write))
            return false;
        rd.Width = 256;
        if (!alloc(counter, write))
            return false;
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN;
        rd.Width = width = w;
        rd.Height = height = h;
        rd.Format = DXGI_FORMAT_R8_UINT;
        if (!alloc(votes, common))
            return false;
        rd.Format = DXGI_FORMAT_R16G16_FLOAT;
        if (!alloc(output, common))
            return false;
        rd.Format = format = colour->GetDesc().Format;
        rd.Flags = D3D12_RESOURCE_FLAG_NONE;
        return alloc(previous, common);
    }

  public:
    ComPtr<ID3D12Resource> output, model;
    uint64_t frames = 0, changed = 0;
    double totalMs = 0, maxMs = 0;
    double lastMs = 0;
    unsigned lastPixels = 0;
    unsigned ActiveOptions() const { return Options(epoch); }
    bool Failed() const { return failed; }
    bool Suspended() const { return budget.suspended; }
    bool Ready() const { return output && previous && !failed; }
    void Invalidate() { window.Clear(); initial = true; }

    // Only called after the owner's normal submission fence. No extra signal, poll or wait.
    bool Finished()
    {
        heldHud.Reset();
        if (!timer.Pending())
            return false;
        double ms = 0;
        UINT pixels = 0;
        timer.Consume(budget, &ms, warm ? nullptr : &pixels);
        if (!warm && timer.Valid())
        {
            ++frames;
            lastMs = ms;
            lastPixels = pixels;
            changed += pixels;
            totalMs += ms;
            maxMs = (std::max)(maxMs, ms);
            return true;
        }
        return false;
    }

    bool Record(ID3D12Device* device, ID3D12GraphicsCommandList* list, ID3D12Resource* colour, ID3D12Resource* motion,
                UINT w, UINT h, Request request, ID3D12CommandQueue* queue, bool f5, ID3D12Resource* scene,
                ID3D12Resource* age, ID3D12Resource* hud, ID3D12Resource* sparse = nullptr)
    {
        const unsigned flags = Options(request.epoch) & (f5 || !sparse ? ~Expand : ~0u);
        if (!flags || failed || !request.edge || !request.Allowed() || !scene || w < 64 || h < 36)
        {
            Invalidate();
            return false;
        }
        if (epoch != request.epoch)
        {
            Invalidate();
            epoch = request.epoch;
            budget = {};
            frames = changed = 0;
            totalMs = maxMs = 0;
        }
        if (request.menu)
        {
            Invalidate();
            if (!Ready() && (!Init(device, colour, w, h) || (queue && !timer.Init(device, queue))))
            {
                *this = EdgeGuide {};
                failed = true;
            }
            return false;
        }
        if (!Ready() || w != width || h != height || format != colour->GetDesc().Format ||
            (queue && !timer.Ready()) || Suspended())
        {
            Invalidate();
            return false;
        }
        constexpr auto common = D3D12_RESOURCE_STATE_COMMON;
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        constexpr auto src = D3D12_RESOURCE_STATE_COPY_SOURCE;
        constexpr auto dst = D3D12_RESOURCE_STATE_COPY_DEST;
        warm = !window.Advance(request);
        if (queue)
            timer.Begin(list);
        if (!warm)
        {
            auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
            const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
            auto srv = [&](ID3D12Resource* r, DXGI_FORMAT fmt) {
                D3D12_SHADER_RESOURCE_VIEW_DESC sd {};
                sd.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
                sd.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
                sd.Texture2D.MipLevels = 1;
                sd.Format = fmt;
                device->CreateShaderResourceView(r, r ? nullptr : &sd, cpu);
                cpu.ptr += stride;
            };
            srv(motion, DXGI_FORMAT_R16G16_FLOAT);
            srv(colour, format);
            srv(previous.Get(), format);
            srv(age, DXGI_FORMAT_R8_UINT);
            srv(scene, DXGI_FORMAT_R32_UINT);
            heldHud = hud;
            srv(hud, DXGI_FORMAT_R16_FLOAT);
            srv(votes.Get(), DXGI_FORMAT_R8_UINT);
            if (!(flags & Expand))
                sparse = nullptr;
            srv(sparse, DXGI_FORMAT_R16G16_SINT);
            device->CreateUnorderedAccessView(output.Get(), nullptr, nullptr, cpu);
            cpu.ptr += stride;
            device->CreateUnorderedAccessView(votes.Get(), nullptr, nullptr, cpu);
            Move(list, previous.Get(), common, read);
            Move(list, output.Get(), common, write);
            Move(list, votes.Get(), common, write);
            if (sparse)
                Move(list, sparse, common, read);
            if (!f5)
                Move(list, scene, common, read);
            ID3D12DescriptorHeap* heaps[] = { heap.Get() };
            list->SetDescriptorHeaps(1, heaps);
            list->SetComputeRootSignature(root.Get());
            list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
            list->SetComputeRootUnorderedAccessView(1, model->GetGPUVirtualAddress());
            list->SetComputeRootUnorderedAccessView(2, counter->GetGPUVirtualAddress());
            struct Params
            {
                UINT w, h, reset;
                float focal;
                UINT engine, age, mask, pad, flags;
            };
            const Params params {
                w, h, UINT(initial), .8211851f * w, UINT(f5), UINT(age != nullptr), UINT(hud != nullptr), 0, flags
            };
            list->SetComputeRoot32BitConstants(3, 9, &params, 0);
            D3D12_RESOURCE_BARRIER sync {};
            sync.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV;
            auto run = [&](ID3D12PipelineState* pso, UINT groups) {
                list->SetPipelineState(pso);
                list->Dispatch(groups, 1, 1);
                list->ResourceBarrier(1, &sync);
            };
            run(fit.Get(), 1);
            if (flags & ~Expand)
            {
                run(search.Get(), 161 * 13 * 2);
                run(refit.Get(), 1);
                list->SetComputeRoot32BitConstant(3, 1, 7);
                run(search.Get(), 25 * 13);
                run(refit.Get(), 1);
                list->SetPipelineState(vote.Get());
                list->Dispatch((w + 15) / 16, (h + 15) / 16, 1);
            }
            Move(list, votes.Get(), write, read);
            list->SetPipelineState(select.Get());
            list->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
            Move(list, votes.Get(), read, common);
            Move(list, output.Get(), write, common);
            if (sparse)
                Move(list, sparse, read, common);
            if (!f5)
                Move(list, scene, read, common);
            Move(list, previous.Get(), read, common);
            list->ResourceBarrier(1, &sync);
        }
        initial = warm;
        Move(list, colour, read, src);
        Move(list, previous.Get(), common, dst);
        list->CopyResource(previous.Get(), colour);
        Move(list, previous.Get(), dst, common);
        Move(list, colour, src, read);
        if (queue)
        {
            Move(list, counter.Get(), write, src);
            timer.End(list, warm ? nullptr : counter.Get());
            Move(list, counter.Get(), src, write);
        }
        return !warm;
    }
};
} // namespace LemmyMotion
