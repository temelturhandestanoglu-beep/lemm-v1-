#include "sdk_dispatch_dx12_141.hpp"
#include "../../../external/fsr-sdk-2.4.0-recording/api/include/dx12/ffx_api_dx12.h"
#include <limits>

namespace lemmylevni::legacy {
namespace {
bool sameDevice(ID3D12DeviceChild* child,ID3D12Device* expected){
    if(!child || !expected)return false;
    ID3D12Device* actual=nullptr;
    if(FAILED(child->GetDevice(IID_PPV_ARGS(&actual))) || !actual)return false;
    IUnknown* actualIdentity=nullptr;IUnknown* expectedIdentity=nullptr;
    const auto a=actual->QueryInterface(IID_PPV_ARGS(&actualIdentity));
    const auto b=expected->QueryInterface(IID_PPV_ARGS(&expectedIdentity));
    const bool same=SUCCEEDED(a) && SUCCEEDED(b) && actualIdentity && actualIdentity==expectedIdentity;
    if(actualIdentity)actualIdentity->Release();
    if(expectedIdentity)expectedIdentity->Release();
    actual->Release();return same;
}
bool bind(const Dx12View141& v,ID3D12Device* device,bool output,FfxApiResource& out){
    if(!sameDevice(v.resource,device))return false;
    const auto d=v.resource->GetDesc();
    if(d.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || d.DepthOrArraySize!=1
        || d.MipLevels!=1 || d.SampleDesc.Count!=1 || d.SampleDesc.Quality!=0
        || d.Width>(std::numeric_limits<std::uint32_t>::max)()
        || (d.Flags&D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE))return false;
    if(output){
        if(v.state!=D3D12_RESOURCE_STATE_UNORDERED_ACCESS || !(d.Flags&D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS))return false;
        out=ffxApiGetResourceDX12(v.resource,FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
    }else{
        if(v.state!=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE
            && v.state!=(D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE|D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE))return false;
        out=ffxApiGetResourceDX12(v.resource,v.state==D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE
            ?FFX_API_RESOURCE_STATE_COMPUTE_READ:FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ);
    }
    return true;
}
}
RecordResult141 RecordUpscaleDx12_141(Controller& controller,const NativeUpscalerGuard& guard,
    const LegacyPermit& permit,const Frame& frame,const SdkContext141& context,
    const Dx12Resources141& resources,const SdkApi141& api,bool requested,SrInputContract contract){
    if(!requested)return {RecordStatus141::NotRequested,0,std::nullopt};
    if(!guard.can_submit(permit) || frame.ownership!=UpscalerOwnership::LegacyConfirmed)
        return {RecordStatus141::OwnershipBlocked,0,std::nullopt};
    auto* device=static_cast<ID3D12Device*>(context.device);
    if(!resources.commandList || !resources.queue || context.queue!=resources.queue
        || !sameDevice(resources.commandList,device) || !sameDevice(resources.queue,device)
        || resources.commandList->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT
        || resources.queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT)
        return {RecordStatus141::ContextMismatch,0,std::nullopt};
    SdkResources141 bound{};bound.commandList=resources.commandList;bound.queue=resources.queue;bound.device=device;
    if(!bind(resources.color,device,false,bound.color) || !bind(resources.depth,device,false,bound.depth)
        || !bind(resources.motion,device,false,bound.motion) || !bind(resources.output,device,true,bound.output))
        return {RecordStatus141::ResourceMismatch,0,std::nullopt};
    return RecordUpscale141(controller,guard,permit,frame,context,bound,api,true,contract);
}
}
