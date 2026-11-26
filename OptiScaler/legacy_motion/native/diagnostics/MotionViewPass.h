#pragma once
#include "MotionViewsBytecode.h"
#include "../../../framegen/lifecycle/FrameBundle.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <array>
#include <cstdint>
#include <bit>

namespace native::motion_debug {

enum class View : unsigned { NativeMotion, EstimatedMotion, Confidence, Rejection, Depth, SceneCut, Identity };

struct Inputs {
    View view{};
    FrameLifecycle::FrameIdentity identity{};
    UINT width=0,height=0;
    // All three SRVs must be in NON_PIXEL_SHADER_RESOURCE (possibly combined with PIXEL).
    ID3D12Resource* field=nullptr;
    DXGI_FORMAT fieldFormat=DXGI_FORMAT_UNKNOWN;
    ID3D12Resource* picture=nullptr;
    DXGI_FORMAT pictureFormat=DXGI_FORMAT_UNKNOWN;
    ID3D12Resource* cut=nullptr;
    UINT cutTexel=0,cutBit=1;
    // Zero extent means the whole field (the existing FFX/F5 contract).
    UINT fieldLeft=0,fieldTop=0,fieldWidth=0,fieldHeight=0;
    float motionScaleX=1.f,motionScaleY=1.f;
    bool cutKnown=false,cutValue=false;
};

// One instance per in-flight owner slot. Record exactly once after the owner has checked
// its preceding frame and post/consumer fences. The owner retains the pass through signal
// failure and teardown, just as it retains its allocator. No visible descriptor is shared
// with the estimator, UI, or the following composition pass.
class Pass {
    template<class T> using ComPtr=Microsoft::WRL::ComPtr<T>;
    ComPtr<ID3D12DescriptorHeap> heap_;
    ComPtr<ID3D12RootSignature> root_;
    ComPtr<ID3D12PipelineState> pipeline_;
    ComPtr<ID3D12Resource> texture_;
    std::array<ComPtr<ID3D12Resource>,3> retained_;
    static constexpr auto readState=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |
                                     D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;

    bool Init(ID3D12Device* device) {
        if(pipeline_)return true;
        D3D12_DESCRIPTOR_HEAP_DESC hd{};
        hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;hd.NumDescriptors=4;
        hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        ComPtr<ID3D12DescriptorHeap> heap;
        if(FAILED(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap))))return false;
        D3D12_DESCRIPTOR_RANGE ranges[]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,3,0,0,0},
                                         {D3D12_DESCRIPTOR_RANGE_TYPE_UAV,1,0,0,3}};
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable={2,ranges};
        params[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants={0,0,24};
        D3D12_ROOT_SIGNATURE_DESC rd{};rd.NumParameters=2;rd.pParameters=params;
        ComPtr<ID3DBlob> sig;
        ComPtr<ID3D12RootSignature> root;
        if(FAILED(D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&sig,nullptr)) ||
           FAILED(device->CreateRootSignature(0,sig->GetBufferPointer(),sig->GetBufferSize(),IID_PPV_ARGS(&root))))return false;
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};
        pd.pRootSignature=root.Get();pd.CS={Bytecode,sizeof(Bytecode)};
        if(FAILED(device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&pipeline_))))return false;
        heap_=std::move(heap);root_=std::move(root);return true;
    }
public:
    static bool Available(const Inputs& in) {
        if(in.view==View::SceneCut)return in.cut!=nullptr || in.cutKnown;
        if(in.view==View::Identity)return in.picture && in.pictureFormat!=DXGI_FORMAT_UNKNOWN && in.identity.Valid();
        return in.field && in.fieldFormat!=DXGI_FORMAT_UNKNOWN;
    }
    // At an owner-confirmed retirement point, release every transient input including a borrowed game texture.
    void RetireInputs(){ for(auto& resource:retained_)resource.Reset(); }
    ID3D12Resource* Record(ID3D12Device* device,ID3D12GraphicsCommandList* list,const Inputs& in) {
        if(!device || !list || !in.width || !in.height || !Init(device))return nullptr;
        const auto fmt=DXGI_FORMAT_R16G16B16A16_FLOAT;
        if(!texture_ || texture_->GetDesc().Width!=in.width || texture_->GetDesc().Height!=in.height) {
            D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_DEFAULT;
            D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
            d.Width=in.width;d.Height=in.height;d.MipLevels=d.DepthOrArraySize=d.SampleDesc.Count=1;
            d.Format=fmt;d.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            ComPtr<ID3D12Resource> texture;
            if(FAILED(device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,readState,nullptr,IID_PPV_ARGS(&texture))))return nullptr;
            texture_=std::move(texture);
        }
        auto cpu=heap_->GetCPUDescriptorHandleForHeapStart();
        const auto stride=device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        ID3D12Resource* resources[]={in.fieldFormat!=DXGI_FORMAT_UNKNOWN?in.field:nullptr,
                                    in.pictureFormat!=DXGI_FORMAT_UNKNOWN?in.picture:nullptr,in.cut};
        DXGI_FORMAT formats[]={resources[0]?in.fieldFormat:fmt,resources[1]?in.pictureFormat:fmt,DXGI_FORMAT_R32_UINT};
        for(unsigned i=0;i<3;++i) {
            retained_[i]=resources[i];
            D3D12_SHADER_RESOURCE_VIEW_DESC srv{};
            srv.Format=formats[i];srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;
            srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;srv.Texture2D.MipLevels=1;
            device->CreateShaderResourceView(resources[i],&srv,cpu);cpu.ptr+=stride;
        }
        D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};uav.Format=fmt;uav.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(texture_.Get(),nullptr,&uav,cpu);
        const auto& f=in.identity;
        const auto lo=[](std::uint64_t x){return static_cast<UINT>(x);};
        const auto hi=[](std::uint64_t x){return static_cast<UINT>(x>>32);};
        UINT constants[]={in.width,in.height,static_cast<UINT>(in.view),Available(in)?1u:0u,
            lo(f.sessionGeneration),hi(f.sessionGeneration),lo(f.renderFrameId),hi(f.renderFrameId),
            lo(f.presentId),hi(f.presentId),lo(f.swapchainGeneration),hi(f.swapchainGeneration),f.viewportId,in.cutTexel,in.cutBit,0,
            in.fieldLeft,in.fieldTop,in.fieldWidth,in.fieldHeight,std::bit_cast<UINT>(in.motionScaleX),
            std::bit_cast<UINT>(in.motionScaleY),in.cutKnown?1u:0u,in.cutValue?1u:0u};
        D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={texture_.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,readState,D3D12_RESOURCE_STATE_UNORDERED_ACCESS};
        list->ResourceBarrier(1,&b);
        auto* heap=heap_.Get();list->SetDescriptorHeaps(1,&heap);list->SetComputeRootSignature(root_.Get());
        list->SetPipelineState(pipeline_.Get());list->SetComputeRootDescriptorTable(0,heap_->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRoot32BitConstants(1,24,constants,0);list->Dispatch((in.width+7)/8,(in.height+7)/8,1);
        std::swap(b.Transition.StateBefore,b.Transition.StateAfter);list->ResourceBarrier(1,&b);
        return texture_.Get();
    }
};
}
