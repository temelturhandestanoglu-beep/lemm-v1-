#pragma once
#include "NativeDebugCapture103.h"
#include "NativeDebugMaintenance103.h"
#include "MotionViewPass.h"
#include "../FlowDebugViews.h"
#include <dxgi1_4.h>
#include <d3dcompiler.h>
#include <cstring>

namespace native::motion_debug {
inline constexpr char PreviewVertex103[]=R"(
float4 main(uint id:SV_VertexID):SV_Position {
    float2 p=float2((id<<1)&2,id&2);
    return float4(p*float2(2,-2)+float2(-1,1),0,1);
})";
inline constexpr char PreviewPixel103[]=R"(
Texture2D<float4> src:register(t0);
float4 main(float4 p:SV_Position):SV_Target {return src.Load(int3(p.xy,0));}
)";

// Each slot owns every mutable descriptor, allocator, PSO and output through
// its actual consumer fence. Failed signals quarantine the slot permanently.
class NativeRenderer103 {
    struct Slot {
        ComPtr<ID3D12Device> device;
        ComPtr<ID3D12CommandQueue> queue;
        ComPtr<ID3D12CommandAllocator> allocator;
        ComPtr<ID3D12GraphicsCommandList> list;
        ComPtr<ID3D12DescriptorHeap> srv,rtv;
        ComPtr<ID3D12RootSignature> root;
        ComPtr<ID3D12PipelineState> pipeline;
        ComPtr<ID3D12Resource> backbuffer;
        std::uintptr_t native=0;
        Pass pass;
        SlotFence103 retirement;
        DXGI_FORMAT format=DXGI_FORMAT_UNKNOWN;
        bool Ready()const{return retirement.Ready();}
        bool Init(ID3D12Device* d,ID3D12CommandQueue* q,DXGI_FORMAT f) {
            if(device.Get()!=d || queue.Get()!=q){*this={};device=d;queue=q;}
            pass.RetireInputs();
            if(!allocator && FAILED(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator))))return false;
            if(!list){
                if(FAILED(d->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),nullptr,IID_PPV_ARGS(&list))))return false;
                if(FAILED(list->Close()))return false;
            }
            if(!srv){
                D3D12_DESCRIPTOR_HEAP_DESC h{};h.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
                h.NumDescriptors=1;h.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
                if(FAILED(d->CreateDescriptorHeap(&h,IID_PPV_ARGS(&srv))))return false;
                h.Type=D3D12_DESCRIPTOR_HEAP_TYPE_RTV;h.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
                if(FAILED(d->CreateDescriptorHeap(&h,IID_PPV_ARGS(&rtv))))return false;
            }
            if(!rtv)return false;
            if(!root){
                D3D12_DESCRIPTOR_RANGE range{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,1,0,0,0};
                D3D12_ROOT_PARAMETER parameter{};parameter.ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
                parameter.DescriptorTable={1,&range};parameter.ShaderVisibility=D3D12_SHADER_VISIBILITY_PIXEL;
                D3D12_ROOT_SIGNATURE_DESC desc{};desc.NumParameters=1;desc.pParameters=&parameter;
                ComPtr<ID3DBlob> blob;
                if(FAILED(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&blob,nullptr)) ||
                   FAILED(d->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&root))))return false;
            }
            if(!pipeline || format!=f){
                ComPtr<ID3DBlob> vertex,pixel;
                if(FAILED(D3DCompile(PreviewVertex103,strlen(PreviewVertex103),"native debug vertex",nullptr,nullptr,"main","vs_5_0",
                    D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&vertex,nullptr)) ||
                   FAILED(D3DCompile(PreviewPixel103,strlen(PreviewPixel103),"native debug pixel",nullptr,nullptr,"main","ps_5_0",
                    D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&pixel,nullptr)))return false;
                D3D12_GRAPHICS_PIPELINE_STATE_DESC p{};p.pRootSignature=root.Get();
                p.VS={vertex->GetBufferPointer(),vertex->GetBufferSize()};p.PS={pixel->GetBufferPointer(),pixel->GetBufferSize()};
                p.BlendState.RenderTarget[0].RenderTargetWriteMask=D3D12_COLOR_WRITE_ENABLE_ALL;
                p.RasterizerState.FillMode=D3D12_FILL_MODE_SOLID;p.RasterizerState.CullMode=D3D12_CULL_MODE_NONE;
                p.RasterizerState.DepthClipEnable=TRUE;p.SampleMask=UINT_MAX;
                p.PrimitiveTopologyType=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;p.NumRenderTargets=1;
                p.RTVFormats[0]=f;p.SampleDesc.Count=1;
                ComPtr<ID3D12PipelineState> created;
                if(FAILED(d->CreateGraphicsPipelineState(&p,IID_PPV_ARGS(&created))))return false;
                pipeline=std::move(created);format=f;
            }
            return SUCCEEDED(allocator->Reset()) && SUCCEEDED(list->Reset(allocator.Get(),nullptr));
        }
    };
    std::array<Slot,8> slots;
    std::mutex mutex;
public:
    bool BeforeResize(IUnknown* chain) {
        if(!chain)return false;
        const auto owner=FrameLifecycle::Dx12::OwnerOf(chain);
        const auto native=owner?owner->native:FrameLifecycle::Dx12::Identity(chain);
        if(!native)return false;
        // Destruction is after the metadata lock: a COM Release may reenter.
        // Retire the recorded list/RTV/allocator with the backbuffer, so no
        // completed slot keeps an indirect reference across native Resize.
        std::array<Slot,8> retired;
        std::unique_lock lock(mutex,std::try_to_lock);if(!lock.owns_lock())return false;
        for(const auto& slot:slots)if(slot.native==native && !slot.Ready())return false;
        for(std::size_t i=0;i<slots.size();++i)if(slots[i].native==native){
            retired[i]=std::move(slots[i]);slots[i]={};
        }
        return true;
    }
    bool Render(IDXGISwapChain* chain,ID3D12CommandQueue* queue,const Frame103& frame) {
        const int selected=Selected();
        if(selected<0 || !chain || !queue || queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT)return false;
        // Both replaced and unsubmitted backbuffer references leave only after
        // unlocking. Completed-slot reuse keeps its expensive PSOs normally.
        std::optional<Slot> retiredSlot;
        ComPtr<ID3D12Resource> previousBack,back;
        ComPtr<IDXGISwapChain3> swap;ComPtr<ID3D12Device> device,backDevice;
        std::unique_lock lock(mutex,std::try_to_lock);if(!lock.owns_lock())return false;
        const auto scope=FrameLifecycle::Dx12::OwnerOf(chain);
        if(!scope || !scope->PresentActive() || scope->maintenance)return false;
        if(frame.identity.Valid() && (frame.identity.sessionGeneration!=scope->session ||
            frame.identity.swapchainGeneration!=scope->generation))return false;
        if(FAILED(chain->QueryInterface(IID_PPV_ARGS(&swap))) || FAILED(queue->GetDevice(IID_PPV_ARGS(&device))) ||
           FAILED(swap->GetBuffer(swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&back))) ||
           FAILED(back->GetDevice(IID_PPV_ARGS(&backDevice))) || backDevice.Get()!=device.Get())return false;
        const auto desc=back->GetDesc();
        if(desc.Width>UINT_MAX || !desc.Width || !desc.Height || desc.SampleDesc.Count!=1 ||
           desc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || desc.DepthOrArraySize!=1 ||
           !(desc.Flags&D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET))return false;
        Slot* slot=nullptr;for(auto& candidate:slots)if(candidate.Ready()){slot=&candidate;break;}
        if(!slot)return false;
        if(slot->device.Get()!=device.Get() || slot->queue.Get()!=queue){
            retiredSlot.emplace(std::move(*slot));*slot={};
        }
        FrameLifecycle::Dx12::ResourceLease lease;
        if(!lease.Admitted() || !slot->Init(device.Get(),queue,desc.Format)){
            lease.CancelUnsubmitted();return false;
        }
        previousBack=std::move(slot->backbuffer);slot->native=0;
        struct Cancel {
            FrameLifecycle::Dx12::ResourceLease& lease;bool submitted=false;
            ~Cancel(){if(!submitted)lease.CancelUnsubmitted();}
        } cancel{lease};
        Inputs input{};input.view=static_cast<View>(selected);input.identity=frame.identity;
        input.width=static_cast<UINT>(desc.Width);input.height=desc.Height;
        input.motionScaleX=frame.motionScaleX;input.motionScaleY=frame.motionScaleY;
        input.cutKnown=frame.identity.Valid() && frame.cutKnown;input.cutValue=frame.cutValue;
        const auto copyFor=[&](const Field103& field)->std::shared_ptr<Capture103> {
            if(!FieldReady103(field,frame.identity,queue))return {};
            auto* resource=field.captured?field.captured->texture.Get():field.borrowed.Get();
            ComPtr<ID3D12Device> sourceDevice;
            if(!resource || FAILED(resource->GetDevice(IID_PPV_ARGS(&sourceDevice))) || sourceDevice.Get()!=device.Get())return {};
            if(field.captured)return field.captured;
            auto copy=AllocateCapture103(field.borrowed.Get(),field.receipt,field.rect,field.depth);
            if(!copy || (field.borrowed.Get()!=back.Get() && !lease.Keep(field.borrowed.Get())) ||
               !lease.Keep(copy->texture.Get()))return {};
            RecordCapture103(slot->list.Get(),field.borrowed.Get(),*copy);return copy;
        };
        if(input.view==View::Depth || (input.view==View::NativeMotion && frame.motionKnown)){
            const auto copy=copyFor(frame.fields[input.view==View::Depth?0:1]);
            if(copy){input.field=copy->texture.Get();input.fieldFormat=copy->format;
                input.fieldLeft=copy->rect.left;input.fieldTop=copy->rect.top;
                input.fieldWidth=copy->rect.width;input.fieldHeight=copy->rect.height;
                if(!lease.Keep(input.field))return false;
            }
        }else if(input.view==View::Identity && frame.identity.Valid()){
            FrameLifecycle::ResourceReceipt receipt{};receipt.identity=frame.identity;
            receipt.resource=reinterpret_cast<uintptr_t>(back.Get());receipt.stateKnown=true;
            receipt.trackedState=D3D12_RESOURCE_STATE_PRESENT;
            auto copy=AllocateCapture103(back.Get(),receipt,{0,0,input.width,input.height},false);
            if(copy && lease.Keep(copy->texture.Get())){
                RecordCapture103(slot->list.Get(),back.Get(),*copy);input.picture=copy->texture.Get();input.pictureFormat=copy->format;
            }
        }
        auto* preview=slot->pass.Record(device.Get(),slot->list.Get(),input);
        if(!preview)return false;
        D3D12_SHADER_RESOURCE_VIEW_DESC srv{};srv.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
        srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        srv.Texture2D.MipLevels=1;device->CreateShaderResourceView(preview,&srv,slot->srv->GetCPUDescriptorHandleForHeapStart());
        const auto rtv=slot->rtv->GetCPUDescriptorHandleForHeapStart();device->CreateRenderTargetView(back.Get(),nullptr,rtv);
        auto* list=slot->list.Get();Transition103(list,back.Get(),D3D12_RESOURCE_STATE_PRESENT,D3D12_RESOURCE_STATE_RENDER_TARGET);
        auto* heap=slot->srv.Get();list->SetDescriptorHeaps(1,&heap);list->SetGraphicsRootSignature(slot->root.Get());
        list->SetPipelineState(slot->pipeline.Get());list->SetGraphicsRootDescriptorTable(0,heap->GetGPUDescriptorHandleForHeapStart());
        D3D12_VIEWPORT viewport{0,0,static_cast<float>(input.width),static_cast<float>(input.height),0,1};
        D3D12_RECT rect{0,0,static_cast<LONG>(input.width),static_cast<LONG>(input.height)};
        list->RSSetViewports(1,&viewport);list->RSSetScissorRects(1,&rect);list->OMSetRenderTargets(1,&rtv,FALSE,nullptr);
        list->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);list->DrawInstanced(3,1,0,0);
        Transition103(list,back.Get(),D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_PRESENT);
        if(FAILED(list->Close()))return false;
        // The slot, rather than the generic deferred collector, owns the real
        // swapchain reference. Resize can now retire it without another Present.
        slot->backbuffer=std::move(back);slot->native=scope->native;
        slot->retirement.BeginSubmission();
        cancel.submitted=true;
        ID3D12CommandList* lists[]={list};queue->ExecuteCommandLists(1,lists);
        const auto consumer=FrameLifecycle::Dx12::Timelines().Signal(queue);
        if(!consumer){lease.Seal({});return false;}
        slot->retirement.Submitted(consumer);lease.Seal(consumer);return true;
    }
};
inline NativeRenderer103& Renderer103() {
    // Process-owned slots survive shutdown when completion is unknown.
    static auto* renderer=new NativeRenderer103;return *renderer;
}
inline bool RenderNative103(IDXGISwapChain* chain,ID3D12CommandQueue* queue,const Frame103& frame) {
    return Renderer103().Render(chain,queue,frame);
}
}
