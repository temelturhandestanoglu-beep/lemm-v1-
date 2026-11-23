#pragma once
#include "NrSourceDetailLifetime.h"
#include "NrLayersShader.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <memory>
#include <initializer_list>

namespace AmdPreSr::NrLayers
{
using AmdPreSr::NrSourceDetail::Lease;
using AmdPreSr::NrSourceDetail::FrameIdentity;
// A single owned consumer recording, serialized by PresentExperimental::Context.
// Inputs and output are NON_PIXEL_SHADER_RESOURCE on entry and exit. The real
// Context fence is signaled after both producer/runtime/consumer work. This pass
// does not infer submission from the provider's model-admission return value.
class Dx12 final
{
    template<class T> using ComPtr = Microsoft::WRL::ComPtr<T>;
    struct Slot
    {
        Lease lease;
        ComPtr<ID3D12Device> device;
        ComPtr<ID3D12Fence> fence;
        ComPtr<ID3D12CommandQueue> queue;
        ComPtr<IUnknown> queueIdentity;
        ComPtr<ID3D12GraphicsCommandList> recording;
        ComPtr<ID3D12Resource> source, hudless, model, output;
        ComPtr<ID3D12DescriptorHeap> heap;
        ComPtr<ID3D12RootSignature> root;
        ComPtr<ID3D12PipelineState> pipeline;
    };
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12Fence> ownerFence;
    ComPtr<IUnknown> deviceIdentity, fenceIdentity;
    std::uintptr_t owner;
    std::unique_ptr<Slot> slot;
    struct Constants { UINT width, height; float strength; UINT reserved; };
    static_assert(sizeof(Constants) == 16);

    template<class T> static std::uintptr_t Key(T* p) { return reinterpret_cast<std::uintptr_t>(p); }
    bool SameDevice(ID3D12DeviceChild* child) const
    {
        ComPtr<IUnknown> observed;
        return child && deviceIdentity && SUCCEEDED(child->GetDevice(IID_PPV_ARGS(&observed))) &&
               observed.Get() == deviceIdentity.Get();
    }
    static bool Texture(const D3D12_RESOURCE_DESC& d, UINT width, UINT height)
    {
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.Width == width && d.Height == height &&
               d.DepthOrArraySize == 1 && d.SampleDesc.Count == 1 && d.MipLevels >= 1 &&
               !(d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE);
    }
    static bool ReadFormat(DXGI_FORMAT f)
    {
        return f == DXGI_FORMAT_R8G8B8A8_UNORM || f == DXGI_FORMAT_B8G8R8A8_UNORM ||
               f == DXGI_FORMAT_R10G10B10A2_UNORM || f == DXGI_FORMAT_R16G16B16A16_FLOAT ||
               f == DXGI_FORMAT_R32G32B32A32_FLOAT;
    }
    bool FormatSupported(DXGI_FORMAT format, bool write) const
    {
        D3D12_FEATURE_DATA_FORMAT_SUPPORT support{};
        support.Format = format;
        if (FAILED(device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT, &support, sizeof(support)))) return false;
        return (support.Support1 & D3D12_FORMAT_SUPPORT1_TEXTURE2D) &&
               (write ? (support.Support2 & D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE) != 0 :
                        (support.Support1 & D3D12_FORMAT_SUPPORT1_SHADER_LOAD) != 0);
    }
    bool Build(Slot& s)
    {
        if (s.pipeline) return true;
        D3D12_DESCRIPTOR_RANGE ranges[2] = {{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,3,0,0,0},
                                          {D3D12_DESCRIPTOR_RANGE_TYPE_UAV,1,0,0,3}};
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = {2,ranges};
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = {0,0,4};
        D3D12_ROOT_SIGNATURE_DESC desc{};
        desc.NumParameters = 2;
        desc.pParameters = params;
        ComPtr<ID3DBlob> blob, errors;
        ComPtr<ID3D12RootSignature> root;
        ComPtr<ID3D12PipelineState> pipeline;
        if (FAILED(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&errors)) ||
            FAILED(device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&root))))
            return false;
        D3D12_COMPUTE_PIPELINE_STATE_DESC pso{};
        pso.pRootSignature = root.Get();
        pso.CS = {NrLayersShader::Bytecode,NrLayersShader::Size};
        if (FAILED(device->CreateComputePipelineState(&pso,IID_PPV_ARGS(&pipeline)))) return false;
        s.root = std::move(root);
        s.pipeline = std::move(pipeline);
        return true;
    }
    static void Barrier(ID3D12GraphicsCommandList* cmd, ID3D12Resource* resource,
                        D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {resource,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};
        cmd->ResourceBarrier(1,&barrier);
    }
    bool Matches(ID3D12CommandList* list) const
    {
        return slot && slot->lease.recorded && !slot->lease.reset && slot->recording.Get() == list;
    }
  public:
    Dx12(ID3D12Device* d, ID3D12Fence* fence, std::uintptr_t context) : device(d), ownerFence(fence), owner(context)
    {
        if (d) d->QueryInterface(IID_PPV_ARGS(&deviceIdentity));
        if (fence) fence->QueryInterface(IID_PPV_ARGS(&fenceIdentity));
    }
    ~Dx12()
    {
        // Contexts normally live for the process. If a future caller destroys one,
        // an executable/unconfirmed recording still owns every COM reference.
        if (slot && !slot->lease.CanReuse(ownerFence ? ownerFence->GetCompletedValue() : UINT64_MAX))
            (void)slot.release();
    }
    Dx12(const Dx12&) = delete;
    Dx12& operator=(const Dx12&) = delete;

    ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd, ID3D12Resource* source, ID3D12Resource* hudless, ID3D12Resource* model,
                          UINT width, UINT height, float strength, const FrameIdentity& identity)
    {
        if (!cmd || !source || !hudless || !model || !device || !ownerFence || !deviceIdentity || !fenceIdentity ||
            !width || !height || width > D3D12_REQ_TEXTURE2D_U_OR_V_DIMENSION ||
            height > D3D12_REQ_TEXTURE2D_U_OR_V_DIMENSION || (!std::isfinite(strength) || strength!=1.f) || !identity.Valid(owner) ||
            !SameDevice(cmd) || !SameDevice(source) || !SameDevice(hudless) || !SameDevice(model)) return model;
        const auto sourceDesc = source->GetDesc(), modelDesc = model->GetDesc();
        if (!Texture(sourceDesc,width,height) || !Texture(hudless->GetDesc(),width,height) || !Texture(modelDesc,width,height) ||
            !ReadFormat(sourceDesc.Format) || sourceDesc.Format!=hudless->GetDesc().Format || !ReadFormat(modelDesc.Format)) return model;
        const auto outputFormat = modelDesc.Format == DXGI_FORMAT_R16G16B16A16_FLOAT ?
                                  DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R32G32B32A32_FLOAT;
        if (!FormatSupported(sourceDesc.Format,false) || !FormatSupported(modelDesc.Format,false) ||
            !FormatSupported(outputFormat,true)) return model;
        const auto completed = ownerFence->GetCompletedValue();
        if (completed == UINT64_MAX || (slot && !slot->lease.CanReuse(completed))) return model;
        if (!slot) slot = std::make_unique<Slot>();
        auto& s = *slot;
        // All fallible GPU allocations happen before any command is added. The
        // old slot is replaced only after its own completed fence AND native Reset.
        if (!Build(s)) return model;
        if (!s.heap)
        {
            D3D12_DESCRIPTOR_HEAP_DESC desc{};
            desc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            desc.NumDescriptors = 4;
            desc.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            if (FAILED(device->CreateDescriptorHeap(&desc,IID_PPV_ARGS(&s.heap)))) return model;
        }
        if (!s.output || s.output->GetDesc().Width != width || s.output->GetDesc().Height != height ||
            s.output->GetDesc().Format != outputFormat)
        {
            D3D12_RESOURCE_DESC desc{};
            desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
            desc.Width = width;desc.Height = height;desc.DepthOrArraySize = 1;desc.MipLevels = 1;
            desc.Format = outputFormat;desc.SampleDesc.Count = 1;
            desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            D3D12_HEAP_PROPERTIES heap{};heap.Type = D3D12_HEAP_TYPE_DEFAULT;
            ComPtr<ID3D12Resource> output;
            if (FAILED(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&output)))) return model;
            s.output = std::move(output);
        }
        if (!s.lease.Record(owner,Key(cmd),identity,completed)) return model;
        s.device = device;s.fence = ownerFence;s.recording = cmd;s.source = source;s.hudless = hudless;s.model = model;
        s.queue.Reset();s.queueIdentity.Reset();
        auto cpu = s.heap->GetCPUDescriptorHandleForHeapStart();
        const auto stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        for (auto* resource : {source,hudless,model})
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC view{};
            view.Format = resource->GetDesc().Format;
            view.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            view.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            view.Texture2D.MipLevels = 1;
            device->CreateShaderResourceView(resource,&view,cpu);cpu.ptr += stride;
        }
        D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};uav.Format = outputFormat;uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(s.output.Get(),nullptr,&uav,cpu);
        const Constants constants{width,height,strength,0};
        Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        ID3D12DescriptorHeap* heaps[] = {s.heap.Get()};
        cmd->SetDescriptorHeaps(1,heaps);
        cmd->SetComputeRootSignature(s.root.Get());cmd->SetPipelineState(s.pipeline.Get());
        cmd->SetComputeRootDescriptorTable(0,s.heap->GetGPUDescriptorHandleForHeapStart());
        cmd->SetComputeRoot32BitConstants(1,4,&constants,0);
        cmd->Dispatch((width+7)/8,(height+7)/8,1);
        Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        return s.output.Get();
    }
    void Reset(ID3D12GraphicsCommandList* list, bool succeeded)
    {
        if (slot) slot->lease.Reset(owner,Key(list),succeeded);
    }
    void DiscardUnsubmitted(ID3D12GraphicsCommandList* list)
    {
        if(slot)slot->lease.DiscardUnsubmitted(owner,Key(list));
    }
    bool SubmissionPossible(ID3D12CommandQueue* actualQueue, ID3D12GraphicsCommandList* list)
    {
        if (!Matches(list)) return true;
        ComPtr<IUnknown> identity;
        if (!actualQueue || !SameDevice(actualQueue) || FAILED(actualQueue->QueryInterface(IID_PPV_ARGS(&identity))))
        {slot->lease.Poison();return false;}
        if (!slot->lease.BeginSubmit(owner,Key(list),Key(identity.Get()),Key(fenceIdentity.Get()))) return false;
        slot->queue = actualQueue;slot->queueIdentity = std::move(identity);
        return true;
    }
    bool Submitted(ID3D12CommandQueue* actualQueue, ID3D12GraphicsCommandList* list,
                   std::uint64_t value, bool succeeded)
    {
        if (!Matches(list)) return true;
        ComPtr<IUnknown> identity;
        if (!actualQueue || FAILED(actualQueue->QueryInterface(IID_PPV_ARGS(&identity))))
        {slot->lease.Poison();return false;}
        return slot->lease.Signal(owner,Key(identity.Get()),Key(fenceIdentity.Get()),value,succeeded);
    }
};
} // namespace AmdPreSr::NrLayers
