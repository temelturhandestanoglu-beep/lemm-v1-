#pragma once
#include "DanielFastBytecode.h"
#include "DanielFastPolicy.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>

namespace DlssNr::Backend::DanielFast
{
// Called only by the serialized Daniel RecordOwned path. All objects are
// retained in its Impl through the covering queue fence (also on signal failure).
class Dx12
{
    template<class T> using ComPtr = Microsoft::WRL::ComPtr<T>;
    static constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    static constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    static constexpr auto fp16 = DXGI_FORMAT_R16G16B16A16_FLOAT;
    static constexpr auto rg16 = DXGI_FORMAT_R16G16_FLOAT;
    static constexpr auto fp32 = DXGI_FORMAT_R32G32B32A32_FLOAT;
    static constexpr unsigned descriptorsPerStage = 6;
    ComPtr<ID3D12RootSignature> root;
    std::array<ComPtr<ID3D12PipelineState>,4> pipelines;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> fine, moments, coefficients, output;
    UINT stride = 0;

    bool Build(ID3D12Device* device)
    {
        if (heap) return true;
        for(auto format : {fp16, rg16, fp32}) {
            D3D12_FEATURE_DATA_FORMAT_SUPPORT support{format};
            if (FAILED(device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT,&support,sizeof(support))) ||
                !(support.Support1 & D3D12_FORMAT_SUPPORT1_SHADER_LOAD) ||
                !(support.Support2 & D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE)) return false;
        }
        D3D12_DESCRIPTOR_RANGE ranges[]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,4,0,0,0},
                                         {D3D12_DESCRIPTOR_RANGE_TYPE_UAV,2,0,0,4}};
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable={2,ranges};
        params[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants={0,0,5};
        D3D12_ROOT_SIGNATURE_DESC layout{};
        layout.NumParameters=2; layout.pParameters=params;
        ComPtr<ID3DBlob> blob,errors;
        if(FAILED(D3D12SerializeRootSignature(&layout,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&errors)) ||
           FAILED(device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),
                                               IID_PPV_ARGS(root.ReleaseAndGetAddressOf())))) return false;
        const D3D12_SHADER_BYTECODE code[] = {
            {Bytecode::Prep,sizeof(Bytecode::Prep)}, {Bytecode::Coefficients,sizeof(Bytecode::Coefficients)},
            {Bytecode::Mean,sizeof(Bytecode::Mean)}, {Bytecode::Apply,sizeof(Bytecode::Apply)}
        };
        for(unsigned i=0;i<pipelines.size();++i) {
            D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
            desc.pRootSignature=root.Get();
            desc.CS=code[i];
            if(FAILED(device->CreateComputePipelineState(&desc,IID_PPV_ARGS(pipelines[i].ReleaseAndGetAddressOf()))))
                return false;
        }
        D3D12_DESCRIPTOR_HEAP_DESC desc{};
        desc.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        desc.NumDescriptors=descriptorsPerStage*4; desc.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        stride=device->GetDescriptorHandleIncrementSize(desc.Type);
        return SUCCEEDED(device->CreateDescriptorHeap(&desc,IID_PPV_ARGS(&heap)));
    }
    static bool Fit(ID3D12Device* device,ComPtr<ID3D12Resource>& image,UINT width,UINT height,DXGI_FORMAT format)
    {
        if(image && image->GetDesc().Width==width && image->GetDesc().Height==height) return true;
        D3D12_HEAP_PROPERTIES memory{};
        memory.Type=D3D12_HEAP_TYPE_DEFAULT; memory.VisibleNodeMask=memory.CreationNodeMask=1;
        D3D12_RESOURCE_DESC d{};
        d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D; d.Width=width; d.Height=height;
        d.Format=format; d.MipLevels=d.DepthOrArraySize=1; d.SampleDesc.Count=1;
        d.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        return SUCCEEDED(device->CreateCommittedResource(&memory,D3D12_HEAP_FLAG_NONE,&d,read,nullptr,
                                                         IID_PPV_ARGS(image.ReleaseAndGetAddressOf())));
    }
    void Table(ID3D12Device* device,UINT stage,const std::array<ID3D12Resource*,4>& inputs,
               ID3D12Resource* first, ID3D12Resource* second=nullptr)
    {
        auto cpu=heap->GetCPUDescriptorHandleForHeapStart();
        cpu.ptr+=stage*descriptorsPerStage*stride;
        for(auto* image : inputs) {
            D3D12_SHADER_RESOURCE_VIEW_DESC srv{};
            srv.Format=image ? image->GetDesc().Format : fp16;
            srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;
            srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; srv.Texture2D.MipLevels=1;
            device->CreateShaderResourceView(image,&srv,cpu); cpu.ptr+=stride;
        }
        for(auto* image : {first,second}) {
            D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};
            uav.Format=image ? image->GetDesc().Format : rg16;
            uav.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;
            device->CreateUnorderedAccessView(image,nullptr,&uav,cpu); cpu.ptr+=stride;
        }
    }
    static void Barrier(ID3D12GraphicsCommandList* cmd,ID3D12Resource* image,D3D12_RESOURCE_STATES from,
                        D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER b{};
        b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={image,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to}; cmd->ResourceBarrier(1,&b);
    }
  public:
    bool Prepare(ID3D12Device* device, UINT w, UINT h)
    {
        const UINT qw=nr::fast::low(w), qh=nr::fast::low(h);
        return Build(device) && Fit(device,fine,w,h,rg16) && Fit(device,moments,qw,qh,fp32) &&
            Fit(device,coefficients,qw,qh,fp32) && Fit(device,output,w,h,fp16);
    }
    std::uint64_t AllocationBytes(ID3D12Device* device) const {
        std::uint64_t total=0;
        for(auto* image:{fine.Get(),moments.Get(),coefficients.Get(),output.Get()}) if(image){
            auto desc=image->GetDesc();
            const auto bytes=device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes;
            if(bytes>UINT64_MAX-total)return UINT64_MAX;
            total+=bytes;
        }
        return total;
    }
    ID3D12Resource* Target() const { return output.Get(); }
    void Release()
    {
        // The caller has drained or discarded the previous owned recording.
        if (root || heap) *this = {};
    }
    ID3D12Resource* Record(ID3D12Device* device,ID3D12GraphicsCommandList* cmd,ID3D12Resource* source,
                          ID3D12Resource* model,UINT w,UINT h,float strength)
    {
        // A caller can hand back an image returned by an earlier frame.
        if(!source || !model || source==model || output.Get()==source || output.Get()==model) return nullptr;
        for(auto* image : {source,model}) {
            auto d=image->GetDesc();
            if(d.Format!=fp16 || d.Width!=w || d.Height!=h || (d.Flags&D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE))
                return nullptr;
        }
        const UINT qw=nr::fast::low(w),qh=nr::fast::low(h);
        if(!Prepare(device,w,h)) return nullptr;
        // Separate immutable per-dispatch tables. Reuse the moments texture for
        // averaged coefficients after its last read on this same command list.
        Table(device,0,{source,model,nullptr,nullptr},moments.Get(),fine.Get());
        Table(device,1,{moments.Get(),nullptr,nullptr,nullptr},coefficients.Get());
        Table(device,2,{coefficients.Get(),nullptr,nullptr,nullptr},moments.Get());
        Table(device,3,{source,model,fine.Get(),moments.Get()},output.Get());
        const struct {UINT w,h,qw,qh;float gain;} constants{w,h,qw,qh,Gain(strength)};
        auto* heaps=heap.Get();
        cmd->SetDescriptorHeaps(1,&heaps); cmd->SetComputeRootSignature(root.Get());
        cmd->SetComputeRoot32BitConstants(1,5,&constants,0);
        auto gpu=heap->GetGPUDescriptorHandleForHeapStart();
        auto dispatch=[&](unsigned i,UINT width,UINT height,ID3D12Resource* dst) {
            Barrier(cmd,dst,read,write);
            cmd->SetPipelineState(pipelines[i].Get()); cmd->SetComputeRootDescriptorTable(0,gpu);
            cmd->Dispatch(nr::fast::groups(width),nr::fast::groups(height),1);
            Barrier(cmd,dst,write,read);
            gpu.ptr+=descriptorsPerStage*stride;
        };
        Barrier(cmd,fine.Get(),read,write);
        dispatch(0,w,h,moments.Get());
        Barrier(cmd,fine.Get(),write,read);
        dispatch(1,qw,qh,coefficients.Get());
        dispatch(2,qw,qh,moments.Get());
        dispatch(3,w,h,output.Get());
        return output.Get();
    }
};
}
