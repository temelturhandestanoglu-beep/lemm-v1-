#include "policy.hpp"
#include <cmath>
#include <limits>

namespace lemmylevni { namespace legacy {
namespace {
bool sameSize(Size a, Size b) { return a.width==b.width && a.height==b.height; }
bool positiveFinite(double v) { return std::isfinite(v) && v>0; }
bool trusted(Provenance p) { return p==Provenance::Engine || p==Provenance::VerifiedGeometry; }
bool supported(Backend b) { return b==Backend::DX12 || b==Backend::Vulkan; }
bool validSize(Size s) { return s.width>0 && s.height>0; }
bool validFrame(const Frame& f) {
    return validSize(f.render) && validSize(f.display) && positiveFinite(f.frameTimeMs)
        && f.streamId!=0 && f.deviceId!=0 && f.consumerQueueId!=0
        && f.backend!=Backend::Unknown;
}
bool readable(const Resource& r, const Frame& f, Size expected) {
    const bool state=(f.backend==Backend::DX12 && r.state==ReadState::DX12ShaderRead)
        || (f.backend==Backend::Vulkan && r.state==ReadState::VulkanShaderRead);
    const bool synchronized=r.fenceId!=0 &&
        (r.cpuCompletedValue>=r.producerFenceValue ||
         (r.waitRecorded && r.waitDeviceId==f.deviceId && r.waitQueueId==f.consumerQueueId
          && r.waitFenceId==r.fenceId && r.waitValue>=r.producerFenceValue));
    return r.id!=0 && sameSize(r.size,expected) && r.frameId==f.frameId
        && r.epoch==f.epoch && r.streamId==f.streamId && r.viewId==f.viewId
        && r.consumerDeviceId==f.deviceId && r.importOrCopyVerified && state && synchronized;
}
bool validProjection(const Projection& p, bool configuredAllowed=false) {
    const bool farValid=p.infiniteFar ? (std::isinf(p.farPlane) && p.farPlane>0)
        : (std::isfinite(p.farPlane) && p.farPlane>p.nearPlane);
    return (trusted(p.provenance) || (configuredAllowed && p.provenance==Provenance::Configured))
        && positiveFinite(p.nearPlane) && farValid
        && positiveFinite(p.verticalFovRadians) && p.verticalFovRadians<3.141592653589793
        && positiveFinite(p.viewSpaceToMeters)
        && (p.depthConvention==DepthConvention::Conventional || p.depthConvention==DepthConvention::Reversed);
}
bool finiteVector(Vec3 v) { return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z); }
double dot(Vec3 a, Vec3 b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
bool validPose(const Pose& p) {
    constexpr double tolerance=1e-4;
    return trusted(p.provenance) && finiteVector(p.position) && finiteVector(p.up)
        && finiteVector(p.right) && finiteVector(p.forward)
        && std::abs(dot(p.up,p.up)-1)<=tolerance
        && std::abs(dot(p.right,p.right)-1)<=tolerance
        && std::abs(dot(p.forward,p.forward)-1)<=tolerance
        && std::abs(dot(p.up,p.right))<=tolerance
        && std::abs(dot(p.up,p.forward))<=tolerance
        && std::abs(dot(p.right,p.forward))<=tolerance;
}
bool knownJitter(const Frame& f) {
    const auto& j=f.jitter;
    if(!trusted(j.provenance) || j.frameId!=f.frameId || j.epoch!=f.epoch
       || !std::isfinite(j.x) || !std::isfinite(j.y)) return false;
    if(j.mode==JitterMode::KnownNone) return j.x==0 && j.y==0;
    return j.mode==JitterMode::AppliedDuringRender && j.patternId!=0;
}
bool nativeJitter(const Frame& f) {
    return knownJitter(f) && f.jitter.mode==JitterMode::AppliedDuringRender
        && (f.jitter.x!=0 || f.jitter.y!=0);
}
bool sameHistory(const Frame& f, const History& h) {
    return h.valid && h.hasCommittedFrame && h.frameId!=std::numeric_limits<std::uint64_t>::max()
        && f.frameId==h.frameId+1 && f.epoch==h.epoch && f.streamId==h.streamId
        && f.viewId==h.viewId && f.deviceId==h.deviceId && f.backend==h.backend
        && sameSize(f.render,h.render) && sameSize(f.display,h.display) && !f.cameraCut;
}
bool duplicate(const Frame& f, const History& h) {
    // Epoch changes explicitly start a new source sequence. Pixels are never hashed.
    return h.hasCommittedFrame && f.epoch==h.epoch && f.streamId==h.streamId && f.frameId<=h.frameId;
}
const char* diagnostic(Reason r) {
    switch(r) {
    case Reason::Deferred: return "FSR kare üretimi bu aşamada ertelendi.";
    case Reason::OwnershipUnknown: return "Eski oyun sınıflandırması doğrulanmadı; mevcut yükseltme yolu korunuyor.";
    case Reason::NativeUpscalerPresent: return "Oyunun yerel yükselticisi algılandı; mevcut yükseltme yolu korunuyor.";
    case Reason::InvalidFrame: return "Kare boyutu, kimliği veya milisaniye süresi geçersiz.";
    case Reason::InvalidColor: return "Renk aktarımı veya pozitif preExposure bilgisi doğrulanmadı.";
    case Reason::InvalidResource: return "Kaynak kimliği, boyutu, cihazı, okunabilir durumu veya senkronizasyon kanıtı geçersiz.";
    case Reason::MissingProjection: return "Gerçek projection ve derinlik sözleşmesi eksik veya geçersiz.";
    case Reason::MissingMotion: return "Tam sahneye ait mevcut kareden öncekiye render-piksel hareketi doğrulanmadı.";
    case Reason::MissingJitter: return "İstenen yol için gerçek render jitter bilgisi uygun değil.";
    case Reason::MissingPose: return "ML kare üretimi için gerçek konum ve normalize dik kamera eksenleri gerekli.";
    case Reason::MissingHudProtection: return "Gerçek ayrı UI veya doğrulanmış HUDless koruması yok.";
    case Reason::RuntimeUnavailable: return "İstenen sağlayıcı için cihaz ve backend üzerinde sorgulanmış runtime yeteneği yok.";
    case Reason::HistoryReset: return "Geçmiş yeniden kuruluyor; bu karede ara kare üretilmez.";
    case Reason::ProviderNotDrained: return "Önceki sağlayıcının sunum işleri boşaltılmadan sağlayıcı değiştirilemez.";
    case Reason::DuplicateSource: return "Aynı epoch içindeki eski veya yinelenen kaynak kare reddedildi.";
    case Reason::NotRequested: return "Bu işlem istenmedi.";
    }
    return "Bilinmeyen karar nedeni.";
}
void add(Decision& d, std::vector<Reason>& list, Reason r) {
    list.push_back(r);
    // One human diagnostic per distinct reason, even when SR and FG share it.
    const std::string message=diagnostic(r);
    for(const auto& existing:d.diagnostics) if(existing==message) return;
    d.diagnostics.push_back(message);
}
} // namespace

Decision Controller::evaluate(const Frame& f, const Capabilities& c, const Request& r) const {
    Decision d;
    d.owner_=this; d.generation_=history_.generation; d.source_=f;
    const bool frameOk=validFrame(f);
    const bool sourceOld=duplicate(f,history_);
    const bool colorOk=(f.transfer==ColorTransfer::Linear || f.transfer==ColorTransfer::Srgb)
        && positiveFinite(f.preExposure);
    const bool sceneColor=readable(f.color,f,f.render) && trusted(f.color.provenance);
    const bool depthOk=readable(f.depth,f,f.render) && trusted(f.depth.provenance);
    const bool motionOk=readable(f.motion,f,f.render) && trusted(f.motion.provenance)
        && f.fullSceneMotion
        && f.motionConvention==MotionConvention::CurrentToPreviousRenderPixelsTopLeftUnjittered;
    const bool projectionOk=validProjection(f.projection);
    const bool runtimeOk=c.runtimeQueried && c.deviceId==f.deviceId && c.backend==f.backend && supported(f.backend);
    const bool aspectOk=std::uint64_t(f.render.width)*f.display.height
        ==std::uint64_t(f.display.width)*f.render.height;
    const bool hudOk=f.hud==HudProtection::SeparateUiLayer || f.hud==HudProtection::VerifiedHudless;
    const bool presentOk=readable(f.presentColor,f,f.display) && trusted(f.presentColor.provenance);
    const bool deferred=r.fg==FgProvider::FsrMl || r.fg==FgProvider::FsrAnalytical;
    const FgProvider target=deferred?history_.provider:r.fg;
    const bool transition=target!=history_.provider;
    const bool drainBlocked=transition && history_.provider!=FgProvider::Off && !r.previousProviderDrained;
    d.provider=drainBlocked?history_.provider:target;
    d.committedProvider_=d.provider;
    const bool sourceReset=!sameHistory(f,history_);
    const bool fgReset=sourceReset || transition;
    const bool ownershipOk=f.ownership==UpscalerOwnership::LegacyConfirmed;
    const bool srReset=sourceReset || !history_.nativeSrValid
        || !ownershipOk || f.ownership!=history_.ownership;
    // The experimental final-image contract (SrInputContract::ExperimentalFinalImage): a captured final image and
    // captured scene depth, image-estimated motion that does not claim the full scene, no render jitter (the game
    // applies none, and none is made up), configured camera values and a HUD mixed into the image. Real FSR runs on
    // these, named for what they are; synthetic depth, unknown inputs or a claim of engine quality are refused. Its
    // controller owns no frame generation provider, and its history is kept apart from the native one.
    const bool experimental=r.superResolution && r.srInputContract==SrInputContract::ExperimentalFinalImage;
    const auto captured=[](Provenance p){ return p==Provenance::Captured || trusted(p); };
    const bool expColor=readable(f.color,f,f.render) && captured(f.color.provenance);
    const bool expDepth=readable(f.depth,f,f.render) && captured(f.depth.provenance);
    const bool expMotion=readable(f.motion,f,f.render) && f.motion.provenance==Provenance::ImageEstimated
        && !f.fullSceneMotion
        && f.motionConvention==MotionConvention::CurrentToPreviousRenderPixelsTopLeftUnjittered;
    const bool expJitter=f.jitter.mode==JitterMode::KnownNone && f.jitter.x==0 && f.jitter.y==0
        && f.jitter.frameId==f.frameId && f.jitter.epoch==f.epoch
        && (f.jitter.provenance==Provenance::Configured || trusted(f.jitter.provenance));
    const bool expSrReset=sourceReset || !history_.experimentalSrValid
        || !ownershipOk || f.ownership!=history_.ownership;
    d.reset=(experimental?expSrReset:srReset) || transition;
    d.committable_=frameOk && colorOk && (sceneColor || (experimental && expColor)) && !sourceOld;
    d.estimatedCandidate=f.motion.provenance==Provenance::ImageEstimated
        || f.depth.provenance==Provenance::ImageEstimated;

    if(!r.superResolution) add(d,d.srReasons,Reason::NotRequested);
    else if(experimental) {
        if(f.ownership==UpscalerOwnership::NativePresent) add(d,d.srReasons,Reason::NativeUpscalerPresent);
        else if(!ownershipOk) add(d,d.srReasons,Reason::OwnershipUnknown);
        if(!frameOk) add(d,d.srReasons,Reason::InvalidFrame);
        if(sourceOld) add(d,d.srReasons,Reason::DuplicateSource);
        if(!colorOk) add(d,d.srReasons,Reason::InvalidColor);
        if(!expColor || !expDepth) add(d,d.srReasons,Reason::InvalidResource);
        if(!expMotion) add(d,d.srReasons,Reason::MissingMotion);
        if(!validProjection(f.projection,true)) add(d,d.srReasons,Reason::MissingProjection);
        if(!expJitter) add(d,d.srReasons,Reason::MissingJitter);
        if(f.hud!=HudProtection::MixedFinalImage && !hudOk) add(d,d.srReasons,Reason::MissingHudProtection);
        if(!runtimeOk || !c.nativeSr) add(d,d.srReasons,Reason::RuntimeUnavailable);
        // A dedicated SR owner: it neither takes over nor shares another provider's frame generation state.
        if(r.fg!=FgProvider::Off || history_.provider!=FgProvider::Off) add(d,d.srReasons,Reason::ProviderNotDrained);
        if(f.render.width>f.display.width || f.render.height>f.display.height)
            add(d,d.srReasons,Reason::InvalidFrame);
        if(d.srReasons.empty()) d.sr=SrRoute::ExperimentalTemporalEligible;
    }
    else {
        if(f.ownership==UpscalerOwnership::NativePresent) add(d,d.srReasons,Reason::NativeUpscalerPresent);
        else if(!ownershipOk) add(d,d.srReasons,Reason::OwnershipUnknown);
        if(!frameOk) add(d,d.srReasons,Reason::InvalidFrame);
        if(sourceOld) add(d,d.srReasons,Reason::DuplicateSource);
        if(!colorOk) add(d,d.srReasons,Reason::InvalidColor);
        if(!sceneColor || !depthOk) add(d,d.srReasons,Reason::InvalidResource);
        if(!motionOk) add(d,d.srReasons,Reason::MissingMotion);
        if(!projectionOk) add(d,d.srReasons,Reason::MissingProjection);
        if(!nativeJitter(f)) add(d,d.srReasons,Reason::MissingJitter);
        if(!runtimeOk || !c.nativeSr) add(d,d.srReasons,Reason::RuntimeUnavailable);
        if(f.render.width>f.display.width || f.render.height>f.display.height)
            add(d,d.srReasons,Reason::InvalidFrame);
        if(d.srReasons.empty()) d.sr=SrRoute::NativeMetadataEligible;
        else if(ownershipOk && frameOk && colorOk && sceneColor && !sourceOld) d.sr=SrRoute::Spatial;
    }
    if(drainBlocked) add(d,d.fgReasons,Reason::ProviderNotDrained);
    if(deferred) add(d,d.fgReasons,Reason::Deferred);
    if(r.fg==FgProvider::Off) add(d,d.fgReasons,Reason::NotRequested);
    else {
        if(!frameOk) add(d,d.fgReasons,Reason::InvalidFrame);
        if(sourceOld) add(d,d.fgReasons,Reason::DuplicateSource);
        if(!colorOk) add(d,d.fgReasons,Reason::InvalidColor);
        if(!sceneColor) add(d,d.fgReasons,Reason::InvalidResource);
        if(r.fg==FgProvider::XeMfg) {
            if(!c.xeMfgReady) add(d,d.fgReasons,Reason::RuntimeUnavailable);
        } else {
            const bool selectedRuntime=runtimeOk &&
                ((r.fg==FgProvider::FsrMl && c.mlFg) || (r.fg==FgProvider::FsrAnalytical && c.analyticalFg));
            if(!selectedRuntime) add(d,d.fgReasons,Reason::RuntimeUnavailable);
            if(!depthOk || !presentOk || !aspectOk) add(d,d.fgReasons,Reason::InvalidResource);
            if(!motionOk) add(d,d.fgReasons,Reason::MissingMotion);
            if(!projectionOk) add(d,d.fgReasons,Reason::MissingProjection);
            if(!knownJitter(f)) add(d,d.fgReasons,Reason::MissingJitter);
            if(r.fg==FgProvider::FsrMl && !validPose(f.pose)) add(d,d.fgReasons,Reason::MissingPose);
            if(!hudOk) add(d,d.fgReasons,Reason::MissingHudProtection);
        }
        if(fgReset) add(d,d.fgReasons,Reason::HistoryReset);
        d.fgEligible=d.fgReasons.empty();
    }
    d.committedSr_=d.sr;
    return d;
}

bool Controller::commit(const Decision& d, bool success, bool presented) {
    if(d.owner_!=this || d.generation_!=history_.generation || !d.committable_
       || history_.generation==std::numeric_limits<std::uint64_t>::max()) return false;
    ++history_.generation;
    if(!success || !presented) {
        history_.valid=false; history_.nativeSrValid=false; history_.experimentalSrValid=false; return false;
    }
    const auto& f=d.source_;
    history_.valid=true; history_.hasCommittedFrame=true;
    history_.nativeSrValid=d.committedSr_==SrRoute::NativeMetadataEligible;
    history_.experimentalSrValid=d.committedSr_==SrRoute::ExperimentalTemporalEligible;
    history_.frameId=f.frameId; history_.epoch=f.epoch;
    history_.streamId=f.streamId; history_.viewId=f.viewId; history_.deviceId=f.deviceId;
    history_.backend=f.backend; history_.render=f.render; history_.display=f.display;
    history_.ownership=f.ownership;
    history_.provider=d.committedProvider_;
    return true;
}
}} // namespace lemmylevni::legacy
