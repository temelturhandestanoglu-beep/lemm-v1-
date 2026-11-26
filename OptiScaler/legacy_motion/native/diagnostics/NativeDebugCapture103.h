#pragma once
#include "../../../framegen/lifecycle/FrameLifecycleDx12.h"
#include "../../../inputs/FG/StreamlineXeFGFrame.h"
#include <memory>

namespace native::motion_debug {
using Microsoft::WRL::ComPtr;
inline constexpr auto ReadState103=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |
                                    D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;

inline void Transition103(ID3D12GraphicsCommandList* list,ID3D12Resource* resource,
                          D3D12_RESOURCE_STATES before,D3D12_RESOURCE_STATES after) {
    if(before==after)return;
    D3D12_RESOURCE_BARRIER barrier{};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition={resource,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,before,after};
    list->ResourceBarrier(1,&barrier);
}
struct Formats103 {DXGI_FORMAT allocation=DXGI_FORMAT_UNKNOWN,srv=DXGI_FORMAT_UNKNOWN;};
inline Formats103 DebugFormats103(DXGI_FORMAT format,bool depth) {
    if(depth) {
        if(format==DXGI_FORMAT_R32_FLOAT || format==DXGI_FORMAT_R32_TYPELESS || format==DXGI_FORMAT_D32_FLOAT)
            return {DXGI_FORMAT_R32_TYPELESS,DXGI_FORMAT_R32_FLOAT};
        if(format==DXGI_FORMAT_R16_UNORM || format==DXGI_FORMAT_D16_UNORM)
            return {DXGI_FORMAT_R16_TYPELESS,DXGI_FORMAT_R16_UNORM};
        // Packed depth/stencil needs a separately proved plane-copy contract.
        return {};
    }
    switch(format) {
    case DXGI_FORMAT_R16G16_FLOAT: case DXGI_FORMAT_R32G32_FLOAT: case DXGI_FORMAT_R16G16_SNORM:
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM:
    case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R16G16B16A16_FLOAT:return {format,format};
    default:return {};
    }
}

// The texture is immutable after its one recorded copy. The original game resource
// is only an identity here; ONLY_NOW never leaves a late source accessor behind.
struct Capture103 {
    ComPtr<ID3D12Resource> texture;
    FrameLifecycle::ResourceReceipt source{};
    slxefg::RecordingStamp recording{};
    slxefg::Rect rect{};
    DXGI_FORMAT format=DXGI_FORMAT_UNKNOWN;
};
inline std::shared_ptr<Capture103> AllocateCapture103(ID3D12Resource* source,
    const FrameLifecycle::ResourceReceipt& receipt,slxefg::Rect rect,bool depth) {
    if(!source || receipt.resource!=reinterpret_cast<uintptr_t>(source) || !receipt.stateKnown)return {};
    const auto desc=source->GetDesc();
    const auto formats=DebugFormats103(desc.Format,depth);
    if(formats.srv==DXGI_FORMAT_UNKNOWN || desc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
       desc.SampleDesc.Count!=1 || desc.DepthOrArraySize!=1 || desc.MipLevels!=1 ||
       !slxefg::ValidRect(rect,desc.Width,desc.Height))return {};
    ComPtr<ID3D12Device> device;
    if(FAILED(source->GetDevice(IID_PPV_ARGS(&device))) || !device)return {};
    auto result=std::make_shared<Capture103>();
    auto copy=desc;copy.Format=formats.allocation;copy.Flags=D3D12_RESOURCE_FLAG_NONE;
    copy.Alignment=0;copy.Layout=D3D12_TEXTURE_LAYOUT_UNKNOWN;
    D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_DEFAULT;
    if(FAILED(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&copy,D3D12_RESOURCE_STATE_COPY_DEST,
        nullptr,IID_PPV_ARGS(&result->texture))))return {};
    result->source=receipt;result->rect=rect;result->format=formats.srv;return result;
}
inline void RecordCapture103(ID3D12GraphicsCommandList* list,ID3D12Resource* source,Capture103& capture) {
    const auto state=static_cast<D3D12_RESOURCE_STATES>(capture.source.trackedState);
    Transition103(list,source,state,D3D12_RESOURCE_STATE_COPY_SOURCE);
    D3D12_TEXTURE_COPY_LOCATION from{},to{};
    from.pResource=source;from.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    to.pResource=capture.texture.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    // Copy the whole subresource, including depth. The logical SL crop is sampled
    // later; no illegal partial depth-stencil CopyTextureRegion is recorded.
    list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
    Transition103(list,source,D3D12_RESOURCE_STATE_COPY_SOURCE,state);
    Transition103(list,capture.texture.Get(),D3D12_RESOURCE_STATE_COPY_DEST,ReadState103);
}
inline std::shared_ptr<Capture103> CaptureOnlyNow103(ID3D12GraphicsCommandList* list,ID3D12Resource* source,
    const FrameLifecycle::ResourceReceipt& receipt,slxefg::Rect rect,bool depth,
    const slxefg::RecordingStamp& recording) try {
    if(!list || list->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT || recording.listIdentity!=reinterpret_cast<uintptr_t>(list) ||
       !slxefg::Recordings().Current(recording))return {};
    ComPtr<ID3D12Device> listDevice,sourceDevice;
    if(!source || FAILED(list->GetDevice(IID_PPV_ARGS(&listDevice))) ||
       FAILED(source->GetDevice(IID_PPV_ARGS(&sourceDevice))) || listDevice.Get()!=sourceDevice.Get())return {};
    auto capture=AllocateCapture103(source,receipt,rect,depth);
    if(!capture)return {};
    // Both references must be admitted BEFORE recording a copy. Reset cancels
    // unsubmitted commands; an executed recording keeps both until its real fence.
    auto& archive=FrameLifecycle::Dx12::Recordings();
    if(!archive.Keep(recording.listIdentity,recording.recordingGeneration,source) ||
       !archive.Keep(recording.listIdentity,recording.recordingGeneration,capture->texture.Get()))return {};
    RecordCapture103(list,source,*capture);
    capture->recording=recording;
    return slxefg::Recordings().Current(recording)?capture:nullptr;
}catch(...){return {};}

struct SlotFence103 {
    FrameLifecycle::Dx12::FencePoint consumer;
    bool unproved=false;
    bool Ready()const{return !unproved && (!consumer || consumer.Complete());}
    void BeginSubmission(){unproved=true;}
    void Submitted(const FrameLifecycle::Dx12::FencePoint& point){if(point){consumer=point;unproved=false;}}
};

struct Field103 {
    std::shared_ptr<Capture103> captured;
    ComPtr<ID3D12Resource> borrowed;
    FrameLifecycle::ResourceReceipt receipt{};
    FrameLifecycle::Dx12::FencePoint producer;
    slxefg::Rect rect{};
    bool depth=false;
};
struct Frame103 {
    FrameLifecycle::FrameIdentity identity{};
    std::array<Field103,2> fields{}; // depth, motion
    float motionScaleX=1.f,motionScaleY=1.f;
    bool motionKnown=false,cutKnown=false,cutValue=false;
};
inline bool FieldReady103(const Field103& field,const FrameLifecycle::FrameIdentity& identity,
                          ID3D12CommandQueue* queue) {
    if(!field.producer || field.producer.Queue()!=queue || field.producer.Completed()==UINT64_MAX ||
       field.receipt.identity!=identity || !field.receipt.nativeGameSource ||
       FrameLifecycle::Validate(identity,field.receipt,{reinterpret_cast<uintptr_t>(queue),field.producer.Completed(),
           identity.swapchainGeneration,field.receipt.descriptorGeneration,false})!=FrameLifecycle::Rejection::None)return false;
    if(field.borrowed)return field.receipt.lifetime==FrameLifecycle::ResourceLifetime::BorrowedUntilPresent &&
        field.receipt.resource==reinterpret_cast<uintptr_t>(field.borrowed.Get());
    const auto& copy=field.captured;
    return copy && copy->texture && copy->source.identity.SameRender(identity) &&
        copy->source.resource==field.receipt.resource && copy->rect==field.rect &&
        copy->recording.listIdentity==field.receipt.commandList &&
        copy->recording.recordingGeneration==field.receipt.recordingGeneration;
}
}
