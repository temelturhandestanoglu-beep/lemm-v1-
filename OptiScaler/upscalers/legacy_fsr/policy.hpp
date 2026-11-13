#ifndef LEMMYLEVNI_LEGACY_FSR_POLICY_HPP
#define LEMMYLEVNI_LEGACY_FSR_POLICY_HPP
#include <cstdint>
#include <string>
#include <vector>
namespace lemmylevni { namespace legacy {

enum class Backend { Unknown, DX9, DX10, DX11, DX12, OpenGL, Vulkan };
enum class Provenance { Unknown, Engine, VerifiedGeometry, ImageEstimated, Captured, Configured };
enum class ReadState { Unknown, DX12ShaderRead, VulkanShaderRead };
enum class MotionConvention { Unknown, CurrentToPreviousRenderPixelsTopLeftUnjittered };
enum class DepthConvention { Unknown, Conventional, Reversed };
enum class JitterMode { Unknown, KnownNone, AppliedDuringRender };
enum class ColorTransfer { Unknown, Linear, Srgb };
enum class HudProtection { Unknown, SeparateUiLayer, VerifiedHudless, HeuristicMask, MixedFinalImage };
enum class FgProvider { Off, XeMfg, FsrMl, FsrAnalytical };
enum class UpscalerOwnership { Unknown, LegacyConfirmed, NativePresent };
enum class SrRoute { Preserve, Spatial, NativeMetadataEligible, ExperimentalTemporalEligible };
// Explicit internal renderer contract. Final-image estimates are never promoted
// to engine metadata, and this option does not grant native ownership permission.
enum class SrInputContract { EngineMetadata, ExperimentalFinalImage };
enum class Reason {
    InvalidFrame, InvalidColor, InvalidResource, MissingProjection, MissingMotion,
    MissingJitter, MissingPose, MissingHudProtection, RuntimeUnavailable,
    HistoryReset, ProviderNotDrained, DuplicateSource, NotRequested, Deferred,
    OwnershipUnknown, NativeUpscalerPresent
};
struct Size { std::uint32_t width=0, height=0; };
struct Vec3 { double x=0, y=0, z=0; };
// Evidence only: no GPU pointer, fence operation, ownership or runtime dispatch.
struct Resource {
    std::uint64_t id=0, frameId=0, epoch=0, streamId=0, viewId=0;
    std::uint64_t consumerDeviceId=0;
    Size size;
    Provenance provenance=Provenance::Unknown;
    bool importOrCopyVerified=false;
    ReadState state=ReadState::Unknown;
    std::uint64_t fenceId=0, producerFenceValue=0, cpuCompletedValue=0;
    bool waitRecorded=false;
    std::uint64_t waitDeviceId=0, waitQueueId=0, waitFenceId=0, waitValue=0;
};
struct Projection {
    Provenance provenance=Provenance::Unknown;
    double nearPlane=0, farPlane=0, verticalFovRadians=0, viewSpaceToMeters=0;
    bool infiniteFar=false;
    DepthConvention depthConvention=DepthConvention::Unknown;
};
struct Pose {
    Provenance provenance=Provenance::Unknown;
    Vec3 position, up, right, forward;
};
struct Jitter {
    JitterMode mode=JitterMode::Unknown;
    Provenance provenance=Provenance::Unknown;
    std::uint64_t frameId=0, epoch=0, patternId=0;
    double x=0, y=0;
};
struct Frame {
    std::uint64_t frameId=0, epoch=0, streamId=0, viewId=0, deviceId=0;
    std::uint64_t consumerQueueId=0;
    Backend backend=Backend::Unknown;
    UpscalerOwnership ownership=UpscalerOwnership::Unknown;
    Size render, display;
    double frameTimeMs=0;
    Resource color, depth, motion, presentColor;
    MotionConvention motionConvention=MotionConvention::Unknown;
    bool fullSceneMotion=false, cameraCut=false;
    Projection projection;
    Pose pose;
    Jitter jitter;
    ColorTransfer transfer=ColorTransfer::Unknown;
    double preExposure=0;
    HudProtection hud=HudProtection::Unknown;
};
struct Capabilities {
    bool runtimeQueried=false, nativeSr=false, mlFg=false, analyticalFg=false;
    bool xeMfgReady=false;
    std::uint64_t deviceId=0;
    Backend backend=Backend::Unknown;
};
struct Request {
    bool superResolution=false;
    FgProvider fg=FgProvider::Off;
    bool previousProviderDrained=false;
    SrInputContract srInputContract=SrInputContract::EngineMetadata;
};
struct History {
    // Source presentation continuity is independent of native SR execution.
    bool valid=false, hasCommittedFrame=false, nativeSrValid=false;
    bool experimentalSrValid=false;
    UpscalerOwnership ownership=UpscalerOwnership::Unknown;
    std::uint64_t generation=0, frameId=0, epoch=0, streamId=0, viewId=0, deviceId=0;
    Backend backend=Backend::Unknown;
    Size render, display;
    FgProvider provider=FgProvider::Off;
};
class Controller;
struct Decision {
    SrRoute sr=SrRoute::Preserve;
    bool fgEligible=false, reset=true, estimatedCandidate=false;
    FgProvider provider=FgProvider::Off;
    std::vector<Reason> srReasons, fgReasons;
    std::vector<std::string> diagnostics;
private:
    friend class Controller;
    const Controller* owner_=nullptr;
    std::uint64_t generation_=0;
    Frame source_;
    FgProvider committedProvider_=FgProvider::Off;
    SrRoute committedSr_=SrRoute::Preserve;
    bool committable_=false;
};
// One controller per externally serialized stream; not thread safe or an IPC ABI.
class Controller {
public:
    Controller()=default;
    Controller(const Controller&)=delete;
    Controller& operator=(const Controller&)=delete;
    Decision evaluate(const Frame&, const Capabilities&, const Request&) const;
    bool commit(const Decision&, bool operationSucceeded, bool realFramePresented);
    const History& history() const { return history_; }
private:
    History history_;
};
}} // namespace lemmylevni::legacy
#endif
