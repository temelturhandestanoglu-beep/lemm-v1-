#include "sdk_dispatch141.hpp"
#include <cmath>
#include <cstring>
#include <limits>
#include <utility>
namespace lemmylevni::legacy {
namespace {
std::uint64_t id(const void* p){return static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(p));}
bool same(Size a,Size b){return a.width==b.width && a.height==b.height;}
bool positiveFloat(double x){return std::isfinite(x) && x>0 && x<=std::numeric_limits<float>::max()
    && static_cast<float>(x)>0;}
bool colorFormat(std::uint32_t v){return v==FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT
    || v==FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM || v==FFX_API_SURFACE_FORMAT_B8G8R8A8_UNORM
    || v==FFX_API_SURFACE_FORMAT_R10G10B10A2_UNORM;}
bool shape(const FfxApiResource& r,Size s){return r.resource
    && r.description.type==FFX_API_RESOURCE_TYPE_TEXTURE2D
    && r.description.width==s.width && r.description.height==s.height
    && r.description.depth==1 && r.description.mipCount==1
    && r.description.flags==FFX_API_RESOURCE_FLAGS_NONE;}
// An input may be larger than the frame's render size: the SDK reads its top-left render-size region
// (the same contract as dynamic resolution). Never smaller.
bool inputShape(const FfxApiResource& r,Size s){return r.resource
    && r.description.type==FFX_API_RESOURCE_TYPE_TEXTURE2D
    && r.description.width>=s.width && r.description.height>=s.height
    && r.description.depth==1 && r.description.mipCount==1
    && r.description.flags==FFX_API_RESOURCE_FLAGS_NONE;}
bool input(const FfxApiResource& r,const Resource& m){return inputShape(r,m.size) && id(r.resource)==m.id
    && (r.state==FFX_API_RESOURCE_STATE_COMPUTE_READ || r.state==FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ);}
bool resourcesMatch(const Frame& f,const SdkResources141& r){
    return input(r.color,f.color) && colorFormat(r.color.description.format)
        && input(r.depth,f.depth) && r.depth.description.format==FFX_API_SURFACE_FORMAT_R32_FLOAT
        && input(r.motion,f.motion) && (r.motion.description.format==FFX_API_SURFACE_FORMAT_R16G16_FLOAT
            || r.motion.description.format==FFX_API_SURFACE_FORMAT_R32G32_FLOAT)
        && shape(r.output,f.display) && r.output.state==FFX_API_RESOURCE_STATE_UNORDERED_ACCESS
        && (r.output.description.usage&FFX_API_RESOURCE_USAGE_UAV)!=0
        && (r.output.description.format==FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT
            || r.output.description.format==FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM)
        && r.color.resource!=r.depth.resource && r.color.resource!=r.motion.resource
        && r.depth.resource!=r.motion.resource && r.output.resource!=r.color.resource
        && r.output.resource!=r.depth.resource && r.output.resource!=r.motion.resource;
}
bool contextMatches(const Frame& f,const SdkContext141& c,const SdkResources141& r){
    std::uint32_t expected=FFX_UPSCALE_ENABLE_AUTO_EXPOSURE;
    if(f.transfer==ColorTransfer::Srgb)expected|=FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE;
    if(f.projection.depthConvention==DepthConvention::Reversed)expected|=FFX_UPSCALE_ENABLE_DEPTH_INVERTED;
    if(f.projection.infiniteFar)expected|=FFX_UPSCALE_ENABLE_DEPTH_INFINITE;
    // Only these context variants are implemented; unsupported flags must not
    // silently change motion, exposure, depth or color interpretation.
    const auto optional=FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE|FFX_UPSCALE_ENABLE_DEBUG_CHECKING;
    if((c.flags&~optional)!=expected)return false;
    if((c.flags&FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE)
        && (f.transfer!=ColorTransfer::Linear || r.color.description.format!=FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT
            || r.output.description.format!=FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT))return false;
    return c.context && c.device && c.queue && r.commandList
        && id(c.device)==f.deviceId && id(c.queue)==f.consumerQueueId
        && c.device==r.device && c.queue==r.queue
        && f.render.width<=c.maxRender.width && f.render.height<=c.maxRender.height
        && same(f.display,c.display);
}
bool scalarMetadata(const Frame& f,bool experimental){
    // Engine contract: real, non-zero render jitter and a protected HUD. Experimental final-image contract: exactly
    // no jitter (none was applied, none is invented) and whatever HUD state the policy accepted.
    const bool jitterOk=experimental
        ? (static_cast<float>(f.jitter.x)==0 && static_cast<float>(f.jitter.y)==0)
        : (static_cast<float>(f.jitter.x)!=0 || static_cast<float>(f.jitter.y)!=0);
    const bool hudOk=experimental
        ? (f.hud==HudProtection::MixedFinalImage || f.hud==HudProtection::SeparateUiLayer || f.hud==HudProtection::VerifiedHudless)
        : (f.hud==HudProtection::SeparateUiLayer || f.hud==HudProtection::VerifiedHudless);
    return positiveFloat(f.frameTimeMs) && positiveFloat(f.preExposure)
        && positiveFloat(f.projection.nearPlane) && positiveFloat(f.projection.verticalFovRadians)
        && positiveFloat(f.projection.viewSpaceToMeters)
        && (f.projection.infiniteFar || (positiveFloat(f.projection.farPlane)
            && static_cast<float>(f.projection.farPlane)>static_cast<float>(f.projection.nearPlane)))
        && std::isfinite(f.jitter.x) && std::isfinite(f.jitter.y)
        && std::abs(f.jitter.x)<=0.5 && std::abs(f.jitter.y)<=0.5
        && jitterOk
        // Same aspect within 1%: a game's resolution list rarely holds the exact ratio of the display's.
        && [&]{const std::uint64_t x=std::uint64_t(f.render.width)*f.display.height,y=std::uint64_t(f.display.width)*f.render.height;
               return (x>y?x-y:y-x)*100<=y;}()
        && hudOk;
}
// As sdk_context141.cpp: the bare name SDK 2.4's DLLs report, or the "FSR "-prefixed one; " *" marks the default.
bool version412(const char* s){
    if(!s)return false;
    if(std::strncmp(s,"FSR ",4)==0)s+=4;
    return std::strcmp(s,"4.1.2")==0 || std::strcmp(s,"4.1.2 *")==0;
}
}
RecordResult141 RecordUpscale141(Controller& controller,const NativeUpscalerGuard& guard,const LegacyPermit& permit,
    const Frame& frame,const SdkContext141& context,const SdkResources141& resources,const SdkApi141& api,bool requested,
    SrInputContract contract){
    const bool experimental=contract==SrInputContract::ExperimentalFinalImage;
    const SrRoute wanted=experimental?SrRoute::ExperimentalTemporalEligible:SrRoute::NativeMetadataEligible;
    auto fail=[](RecordStatus141 s,ffxReturnCode_t code=FFX_API_RETURN_OK){return RecordResult141{s,code,std::nullopt};};
    if(!requested)return fail(RecordStatus141::NotRequested);
    if(!guard.can_submit(permit) || frame.ownership!=UpscalerOwnership::LegacyConfirmed)
        return fail(RecordStatus141::OwnershipBlocked);
    if(!api.query || !api.dispatch || !contextMatches(frame,context,resources))return fail(RecordStatus141::ContextMismatch);
    if(!resourcesMatch(frame,resources))return fail(RecordStatus141::ResourceMismatch);
    if(frame.backend!=Backend::DX12 || !scalarMetadata(frame,experimental))return fail(RecordStatus141::MetadataRejected);
    // Preflight metadata independently of GPU calls. Runtime permission below
    // comes from the live context query, not this temporary capability record.
    Capabilities caps{};caps.runtimeQueried=true;caps.nativeSr=true;caps.backend=Backend::DX12;caps.deviceId=frame.deviceId;
    Request request{};request.superResolution=true;request.srInputContract=contract;
    // Recording SR must not request a provider switch or create an artificial
    // per-frame history reset when the independent XeMFG path is already active.
    request.fg=controller.history().provider;
    auto decision=controller.evaluate(frame,caps,request);
    if(decision.sr!=wanted)return fail(RecordStatus141::MetadataRejected);
    auto handle=context.context;
    ffxQueryGetProviderVersion version{};version.header.type=FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION;
    auto code=api.query(&handle,&version.header);
    if(code!=FFX_API_RETURN_OK)return fail(RecordStatus141::ProviderQueryFailed,code);
    // The live provider must be the one its owner selected when it made this context.
    if(handle!=context.context || version.versionId==0 || version.versionId!=context.providerId
        || !version412(version.versionName))
        return fail(RecordStatus141::ProviderUnsupported);
    if(!guard.can_submit(permit))return fail(RecordStatus141::OwnershipBlocked);
    ffxDispatchDescUpscale d{};d.header.type=FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
    d.commandList=resources.commandList;d.color=resources.color;d.depth=resources.depth;
    d.motionVectors=resources.motion;d.output=resources.output;
    d.renderSize={frame.render.width,frame.render.height};d.upscaleSize={frame.display.width,frame.display.height};
    d.jitterOffset={static_cast<float>(frame.jitter.x),static_cast<float>(frame.jitter.y)};
    d.motionVectorScale={1.0f,1.0f};d.reset=decision.reset || context.forceReset;
    d.frameTimeDelta=static_cast<float>(frame.frameTimeMs);d.preExposure=static_cast<float>(frame.preExposure);
    d.cameraNear=static_cast<float>(frame.projection.nearPlane);
    d.cameraFar=frame.projection.infiniteFar?std::numeric_limits<float>::max():static_cast<float>(frame.projection.farPlane);
    if(frame.projection.depthConvention==DepthConvention::Reversed)std::swap(d.cameraNear,d.cameraFar);
    d.cameraFovAngleVertical=static_cast<float>(frame.projection.verticalFovRadians);
    d.viewSpaceToMetersFactor=static_cast<float>(frame.projection.viewSpaceToMeters);
    if(frame.transfer==ColorTransfer::Srgb)d.flags=FFX_UPSCALE_FLAG_NON_LINEAR_COLOR_SRGB;
    code=api.dispatch(&handle,&d.header);
    if(code!=FFX_API_RETURN_OK || handle!=context.context){
        // A failing SDK may have recorded partial work. Invalidate temporal
        // metadata; the caller must discard/drain that command list separately.
        controller.commit(decision,false,false);
        return fail(RecordStatus141::SdkFailure,code==FFX_API_RETURN_OK?ffxReturnCode_t(FFX_API_RETURN_ERROR):code);
    }
    return {RecordStatus141::Recorded,code,std::move(decision)};
}
const char* RecordDiagnostic141(RecordStatus141 status){
    switch(status){
    case RecordStatus141::Recorded:return "FSR komutları kaydedildi; GPU tamamlanması ve sunum henüz doğrulanmadı.";
    case RecordStatus141::NotRequested:return "FSR yükseltme istenmedi.";
    case RecordStatus141::OwnershipBlocked:return "Oyunun mevcut yükseltme yolu korunuyor; eski oyun izni geçerli değil.";
    case RecordStatus141::MetadataRejected:return "FSR için gerçek sahne, hareket, jitter veya HUD bilgisi eksik/geçersiz.";
    case RecordStatus141::ContextMismatch:return "FSR bağlamı, cihaz, kuyruk veya oluşturma ayarları kareyle uyuşmuyor.";
    case RecordStatus141::ResourceMismatch:return "FSR kaynaklarının kimliği, biçimi, boyutu veya durumu uyuşmuyor.";
    case RecordStatus141::ProviderUnsupported:return "Çalışan bağlamda FSR 4.1.2 doğrulanamadı.";
    case RecordStatus141::SdkFailure:return "FSR SDK komut kaydı başarısız oldu.";
    case RecordStatus141::ProviderQueryFailed:return "FSR sağlayıcı sorgusu başarısız oldu. Bu kare için FSR komutu kaydedilmedi.";
    }
    return "Bilinmeyen FSR kayıt durumu.";
}
}
