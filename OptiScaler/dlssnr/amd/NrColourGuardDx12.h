#pragma once
#include "NrSourceDetailLifetime.h"
#include "NrColourGuardState.h"
#include "../backend/mochizuki_runtime/MochizukiColourActivity.h"
#include "NrColourGuardTilesShader.h"
#include "NrColourGuardReduceShader.h"
#include "NrColourGuardApplyShader.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <memory>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <initializer_list>

namespace AmdPreSr::NrColourGuard
{
using NrSourceDetail::Lease;
using NrSourceDetail::FrameIdentity;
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
        ComPtr<ID3D12Resource> source, model, output, state, statistics, readback, admission;
        uint32_t* admissionWord=nullptr;
        bool admitted=false;
        bool initialized=false;
        uint32_t recordedCapture=0,recordedEpoch=0,readbackToken=0,readbackEpoch=0;
        uint64_t readbackFence=0;
        bool recordedReadback=false;
        ComPtr<ID3D12DescriptorHeap> heap;
        ComPtr<ID3D12RootSignature> root;
        ComPtr<ID3D12PipelineState> tiles,reduce,apply;
    };
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12Fence> ownerFence;
    ComPtr<IUnknown> deviceIdentity, fenceIdentity;
    std::uintptr_t owner;
    std::unique_ptr<Slot> slot;
    struct Constants { UINT width,height,tilesX,captureToken,epoch,resetReference;float correctionLimit,elapsed,chromaFidelity; };
    static_assert(sizeof(Constants) == 36);
    FrameIdentity referenceIdentity{};
    ReferenceMode mode;
    uint32_t lastRequest=0;
    bool referenceReady=false;
    uint64_t lastFrameTick=0,lastStatusTick=0;
    AllocationBackoff allocationBackoff;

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
        if(s.apply)return true;
        D3D12_DESCRIPTOR_RANGE ranges[2]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,2,0,0,0},
                                         {D3D12_DESCRIPTOR_RANGE_TYPE_UAV,3,0,0,2}};
        D3D12_ROOT_PARAMETER params[3]{};
        params[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable={2,ranges};
        params[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;params[1].Constants={0,0,9};
        params[2].ParameterType=D3D12_ROOT_PARAMETER_TYPE_CBV;params[2].Descriptor={1,0};
        D3D12_ROOT_SIGNATURE_DESC desc{};desc.NumParameters=3;desc.pParameters=params;
        ComPtr<ID3DBlob> blob,errors;ComPtr<ID3D12RootSignature> root;
        if(FAILED(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&errors))||
            FAILED(device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&root))))return false;
        ComPtr<ID3D12PipelineState> pipelines[3];
        const D3D12_SHADER_BYTECODE shaders[]={{NrColourGuardTilesShader::Bytecode,NrColourGuardTilesShader::Size},
            {NrColourGuardReduceShader::Bytecode,NrColourGuardReduceShader::Size},
            {NrColourGuardApplyShader::Bytecode,NrColourGuardApplyShader::Size}};
        for(int i=0;i<3;++i){D3D12_COMPUTE_PIPELINE_STATE_DESC pso{};pso.pRootSignature=root.Get();pso.CS=shaders[i];
            if(FAILED(device->CreateComputePipelineState(&pso,IID_PPV_ARGS(&pipelines[i]))))return false;}
        s.root=std::move(root);s.tiles=std::move(pipelines[0]);s.reduce=std::move(pipelines[1]);s.apply=std::move(pipelines[2]);
        return true;
    }
    bool Buffer(ComPtr<ID3D12Resource>& out,UINT64 bytes,bool readback=false)
    {
        if(out&&out->GetDesc().Width==bytes)return true;
        D3D12_RESOURCE_DESC desc{};desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;desc.Width=bytes;
        desc.Height=1;desc.DepthOrArraySize=1;desc.MipLevels=1;desc.SampleDesc.Count=1;desc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        desc.Flags=readback?D3D12_RESOURCE_FLAG_NONE:D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        D3D12_HEAP_PROPERTIES heap{};heap.Type=readback?D3D12_HEAP_TYPE_READBACK:D3D12_HEAP_TYPE_DEFAULT;
        ComPtr<ID3D12Resource> resource;
        if(FAILED(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,
            readback?D3D12_RESOURCE_STATE_COPY_DEST:D3D12_RESOURCE_STATE_UNORDERED_ACCESS,nullptr,IID_PPV_ARGS(&resource))))return false;
        out=std::move(resource);return true;
    }
    static void Uav(ID3D12GraphicsCommandList* cmd,ID3D12Resource* resource)
    {D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;b.UAV.pResource=resource;cmd->ResourceBarrier(1,&b);}
    void PollCapture(UINT64 completed)
    {
        if(!slot||!slot->readbackFence||completed==UINT64_MAX||completed<slot->readbackFence)return;
        auto& s=*slot;
        if(s.readbackEpoch==mode.epoch&&(!s.readbackToken||s.readbackToken==CaptureRequest.load())&&mode.enabled){
            void* memory=nullptr;D3D12_RANGE read{0,16};
            if(SUCCEEDED(s.readback->Map(0,&read,&memory))){
                uint32_t words[4];std::memcpy(words,memory,sizeof words);D3D12_RANGE wrote{0,0};s.readback->Unmap(0,&wrote);
                referenceReady=words[0]==mode.epoch&&(!s.readbackToken||words[1]==s.readbackToken)&&words[3]>0;
                PublishedStatus.store(s.readbackToken&&words[2]==2?Status::Rejected:referenceReady?Status::Ready:Status::NeedReference);
            }else PublishedStatus.store(Status::Failed);
        }
        s.readbackFence=0;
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
        if(PublishedStatus.load()!=Status::Requested)lastRequest=CaptureRequest.load();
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

    void InvalidateReference()
    {
        mode.Invalidate();
        referenceReady = false;
        referenceIdentity = {};
        lastFrameTick = lastStatusTick = 0;
        allocationBackoff.Reset();
        if (mode.enabled && PublishedStatus.load() != Status::Requested)
            PublishedStatus.store(Status::NeedReference);
    }
    void Observe(bool active)
    {
        if(!mode.Observe(active))return;
        referenceReady=false;referenceIdentity={};lastFrameTick=0;lastStatusTick=0;allocationBackoff.Reset();
        if(!active){lastRequest=CaptureRequest.load();PublishedStatus.store(Status::Off);}
        else if(PublishedStatus.load()!=Status::Requested)PublishedStatus.store(Status::NeedReference);
    }
    ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd, ID3D12Resource* source, ID3D12Resource* model,
                          UINT width, UINT height, float strength, const FrameIdentity& identity,bool manualLock=false,float chromaFidelity=0.f)
    {
        if(!std::isfinite(chromaFidelity)||chromaFidelity<0.f||chromaFidelity>1.f)chromaFidelity=0.f;
        if(mode.SelectManual(manualLock)){
            referenceReady=false;referenceIdentity={};lastFrameTick=lastStatusTick=0;
            if(PublishedStatus.load()!=Status::Requested)PublishedStatus.store(Status::NeedReference);
        }
        const auto failedAllocation=[&]() -> ID3D12Resource* {allocationBackoff.Failed(GetTickCount64());PublishedStatus.store(Status::Failed);return model;};
        if(!allocationBackoff.Ready(GetTickCount64()))return model;
        if (!cmd || !source || !model || !device || !ownerFence || !deviceIdentity || !fenceIdentity ||
            !width || !height || width > D3D12_REQ_TEXTURE2D_U_OR_V_DIMENSION ||
            height > D3D12_REQ_TEXTURE2D_U_OR_V_DIMENSION || ((std::bit_cast<uint32_t>(strength)&0x7f800000u)==0x7f800000u||strength<.25f||strength>2.f)||!mode.enabled||mode.epoch==UINT32_MAX || !identity.Valid(owner) ||
            !SameDevice(cmd) || !SameDevice(source) || !SameDevice(model)) return model;
        const auto sourceDesc = source->GetDesc(), modelDesc = model->GetDesc();
        if (!Texture(sourceDesc,width,height) || !Texture(modelDesc,width,height) ||
            !ReadFormat(sourceDesc.Format) || !ReadFormat(modelDesc.Format)) return model;
        // Encoded 8/10-bit SDR round-trips through half without changing a code;
        // corrected pixels trade bounded half rounding for half the VRAM/bandwidth.
        const auto outputFormat = modelDesc.Format == DXGI_FORMAT_R32G32B32A32_FLOAT ?
                                  DXGI_FORMAT_R32G32B32A32_FLOAT : DXGI_FORMAT_R16G16B16A16_FLOAT;
        if (!FormatSupported(sourceDesc.Format,false) || !FormatSupported(modelDesc.Format,false) ||
            !FormatSupported(outputFormat,true)) return model;
        if(referenceIdentity.contextGeneration!=identity.contextGeneration||referenceIdentity.modelGeneration!=identity.modelGeneration||
           referenceIdentity.settingsGeneration!=identity.settingsGeneration){
            if (referenceIdentity.context) InvalidateReference();
            if (mode.epoch == UINT32_MAX) return model;
            referenceIdentity = identity;
        }
        const auto completed = ownerFence->GetCompletedValue();
        PollCapture(completed);
        if (completed == UINT64_MAX || (slot && !slot->lease.CanReuse(completed))) return model;
        if (!slot) slot = std::make_unique<Slot>();
        auto& s = *slot;
        // All fallible GPU allocations happen before any command is added. The
        // old slot is replaced only after its own completed fence AND native Reset.
        if (!Build(s)) return failedAllocation();
        if (!s.heap)
        {
            D3D12_DESCRIPTOR_HEAP_DESC desc{};
            desc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            desc.NumDescriptors = 5;
            desc.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            if (FAILED(device->CreateDescriptorHeap(&desc,IID_PPV_ARGS(&s.heap)))) return failedAllocation();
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
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&output)))) return failedAllocation();
            s.output = std::move(output);
        }
        const UINT tilesX=(width+31)/32,tilesY=(height+31)/32;
        const UINT statsCount=tilesX*tilesY*50;
        const uint32_t request=CaptureRequest.load(),capture=request!=lastRequest?request:0;
        const uint64_t tick=GetTickCount64();
        const bool statusReadback=capture||(!referenceReady&&(!lastStatusTick||tick-lastStatusTick>=500));
        if(!Buffer(s.state,274*16)||!Buffer(s.statistics,UINT64(statsCount)*16)||
           (statusReadback&&!Buffer(s.readback,16,true)))return failedAllocation();
        if(!s.admission){
            D3D12_RESOURCE_DESC desc{};desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;desc.Width=256;
            desc.Height=1;desc.DepthOrArraySize=1;desc.MipLevels=1;desc.SampleDesc.Count=1;desc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
            D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_UPLOAD;
            ComPtr<ID3D12Resource> upload;void* mapped=nullptr;D3D12_RANGE read{0,0};
            if(FAILED(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_GENERIC_READ,
                nullptr,IID_PPV_ARGS(&upload)))||FAILED(upload->Map(0,&read,&mapped)))return failedAllocation();
            s.admission=std::move(upload);s.admissionWord=static_cast<uint32_t*>(mapped);
        }
        if (!s.lease.Record(owner,Key(cmd),identity,completed)) return model;
        *s.admissionWord=0;s.admitted=false;
        s.recordedCapture=capture;s.recordedEpoch=mode.epoch;s.recordedReadback=statusReadback;
        s.device = device;s.fence = ownerFence;s.recording = cmd;s.source = source;s.model = model;
        s.queue.Reset();s.queueIdentity.Reset();
        auto cpu = s.heap->GetCPUDescriptorHandleForHeapStart();
        const auto stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        for (auto* resource : {source,model})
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
        cpu.ptr+=stride;
        for(auto* buffer:{s.state.Get(),s.statistics.Get()}){
            D3D12_UNORDERED_ACCESS_VIEW_DESC view{};view.ViewDimension=D3D12_UAV_DIMENSION_BUFFER;
            view.Buffer.NumElements=UINT(buffer->GetDesc().Width/16);view.Buffer.StructureByteStride=16;
            device->CreateUnorderedAccessView(buffer,nullptr,&view,cpu);cpu.ptr+=stride;
        }
        const float dt=lastFrameTick?std::min(.1f,float(tick-lastFrameTick)*.001f):0.f;
        lastFrameTick=tick;
        // bit 0 resets storage; bit 1 forbids automatic reference learning/replacement.
        const Constants constants{width,height,tilesX,capture,mode.epoch,(s.initialized?0u:1u)|(manualLock?2u:0u),strength,dt,chromaFidelity};
        Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        ID3D12DescriptorHeap* heaps[] = {s.heap.Get()};
        cmd->SetDescriptorHeaps(1,heaps);
        cmd->SetComputeRootSignature(s.root.Get());
        cmd->SetComputeRootDescriptorTable(0,s.heap->GetGPUDescriptorHandleForHeapStart());
        cmd->SetComputeRoot32BitConstants(1,9,&constants,0);
        cmd->SetComputeRootConstantBufferView(2,s.admission->GetGPUVirtualAddress());
        cmd->SetPipelineState(s.tiles.Get());cmd->Dispatch(tilesX,tilesY,1);Uav(cmd,s.statistics.Get());
        cmd->SetPipelineState(s.reduce.Get());cmd->Dispatch(1,1,1);Uav(cmd,s.state.Get());
        if(statusReadback){
            Barrier(cmd,s.state.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_SOURCE);
            cmd->CopyBufferRegion(s.readback.Get(),0,s.state.Get(),254*16,16);
            Barrier(cmd,s.state.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            lastStatusTick=tick;
            if(capture)PublishedStatus.store(Status::Requested);
        }
        cmd->SetPipelineState(s.apply.Get());cmd->Dispatch((width+7)/8,(height+7)/8,1);
        Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        return s.output.Get();
    }
    bool WantsAdmission(ID3D12CommandList* list) const noexcept {return mode.enabled&&Matches(list);}
    void Admission(ID3D12CommandList* list,const MochizukiNrInfo* proof) noexcept
    {
        if(!Matches(list)||!slot->admissionWord)return;
        const auto& id=slot->lease.identity;
        slot->admitted=MochizukiColour::Admitted(proof,id.frame,id.modelGeneration,id.settingsGeneration);
        *slot->admissionWord=slot->admitted?1u:0u;
        std::atomic_thread_fence(std::memory_order_release);
    }
    void AdmissionTransport(ID3D12CommandList* list,const FrameIdentity& identity,bool accepted) noexcept
    {
        if(!Matches(list)||!slot->admissionWord)return;
        slot->admitted=accepted&&identity.Valid(owner)&&slot->lease.identity==identity;
        *slot->admissionWord=slot->admitted?1u:0u;
        std::atomic_thread_fence(std::memory_order_release);
    }
    void Reset(ID3D12GraphicsCommandList* list, bool succeeded)
    {
        if (slot) slot->lease.Reset(owner,Key(list),succeeded);
    }
    void DiscardUnsubmitted(ID3D12GraphicsCommandList* list)
    {
        if(slot && slot->lease.DiscardUnsubmitted(owner,Key(list))) {
            slot->initialized=false;
            slot->recordedReadback=false;
            slot->readbackFence=0;
            InvalidateReference();
        }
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
        const bool ok=slot->lease.Signal(owner,Key(identity.Get()),Key(fenceIdentity.Get()),value,succeeded);
        if(ok&&!slot->admitted){
            // Fence success retires resources but cannot certify neural work or
            // palette initialization. Fallback/no consumer must not publish capture.
            slot->initialized=false;slot->readbackFence=0;referenceReady=false;
            mode.Invalidate();PublishedStatus.store(Status::NeedReference);
        }
        if(ok&&slot->admitted){slot->initialized=true;
            if(slot->recordedCapture)lastRequest=slot->recordedCapture;
            if(slot->recordedReadback){slot->readbackToken=slot->recordedCapture;
                slot->readbackEpoch=slot->recordedEpoch;slot->readbackFence=value;}}
        return ok;
    }
};
} // namespace AmdPreSr::NrColourGuard
