#pragma once

#include <framegen/IFGFeature.h>
#include "TemporalCamera.h"
#include "PresentedRate.h"
#include "DanielOptionsCache.h"
#include "GuideFormatState.h"
#include <mutex>
#include <atomic>

#include <proxies/Streamline_Proxy.h>

// The Streamline side of the DLSSG output, shared by the D3D12 and Vulkan ones
class DLSSG_Common : public virtual IFGFeature
{
  protected:
    sl::ViewportHandle _viewport { 0 };

    PresentedRate _presentedRate;
    std::atomic<bool> _danielOffConfirmed { false };
    // SDK options are not thread safe. Never wait here: a setter can call back
    // through a thread which must reach a Present/disable boundary to return.
    std::atomic<bool> _optionsBusy { false };
    // Mask 1 retains allocations; mask 2 requests their release and takes priority.
    std::atomic<unsigned> _pendingDisable { 0 };
    GuideFormatState _guideFormat;
    virtual bool ApplyOptions(const sl::DLSSGOptions& options, bool gameMarkersReachStreamline, uint64_t dispatchEpoch = 0,
                              const DlssgOptions::IdleShutdown* idleShutdown = nullptr);
    bool CanObservePresentedRate() const;
    virtual void BeginInputPresent103(std::uint64_t) {}
    virtual bool NeedsInputPresent103(std::uint64_t) const { return false; }
    virtual void CaptureInputPresent103(std::uint64_t, const sl::DLSSGState&) {}
    virtual void EndInputPresent103(std::uint64_t, bool) {}

    std::mutex _temporalMutex;
    struct GameCamera : TemporalCamera::Frame
    {
        TemporalCamera::Matrix viewToClip {}, clipToView {};
        bool projectionValid = false;
        sl::Boolean orthographic = sl::eInvalid;
        sl::Boolean depthInverted = sl::eInvalid;
        sl::Boolean reset = sl::eInvalid;
        sl::Boolean jittered = sl::eInvalid;
        sl::Boolean dilated = sl::eInvalid;
        sl::Boolean cameraMotionIncluded = sl::eInvalid;
        sl::Boolean motionVectors3D = sl::eInvalid;
        float invalidMotionValue = sl::INVALID_FLOAT;
    };
    std::array<GameCamera, BUFFER_COUNT> _temporalFrames {};
    bool ResolveTemporalCamera(int index, uint64_t frame, sl::Constants& constants);
    void ClearTemporalCamera();

    // Max interpolation count and DMFG support, once the swapchain exists
    void QueryState();

    // DLSSG and Reflex options for the next present, Reflex optimizes with the game's markers when it has them
    bool DisableInterpolation(bool retainResources);
    bool TrySetOptions(bool gameMarkersReachStreamline, uint64_t dispatchEpoch = 0);
    void SetOptions(bool gameMarkersReachStreamline);

    // The dispatch retains the borrowed SDK token for its own resource tags.
    bool SetConstants(int fIndex, uint64_t frameId, uint32_t mvWidth, uint32_t mvHeight, sl::FrameToken*& frameToken);

    void PauseAfterError();

  public:
    bool DanielInterpolationBlocked() const;
    bool DanielPresentSafe() const;
    virtual bool PrepareDanielPresentation();
    PresentedRate::PresentScope BeginPresentObservation()
    {
        PrepareDanielPresentation();
        auto present = _presentedRate.BeginPresent();
        BeginInputPresent103(present.Id());
        return present;
    }
    void ObservePresent(bool succeeded,PresentedRate::PresentScope* present=nullptr,bool measureRate=true);
    std::optional<double> PresentedFps(double now) const
    {
        return CanObservePresentedRate() ? _presentedRate.Fps(now) : std::nullopt;
    }
    PresentedRate::Observation PresentedSample(double now) const
    {
        return CanObservePresentedRate() ? _presentedRate.Sample(now) : PresentedRate::Observation {};
    }

    template<class Constants>
    void SetTemporalCamera(uint64_t frame, const Constants& data)
    {
        std::lock_guard lock(_temporalMutex);
        auto& slot = _temporalFrames[frame % BUFFER_COUNT];
        TemporalCamera::Save(slot, frame, data.clipToPrevClip, data.prevClipToClip);
        TemporalCamera::SaveMotionScale(slot, frame, data.mvecScale.x, data.mvecScale.y);
        slot.viewToClip = std::bit_cast<TemporalCamera::Matrix>(data.cameraViewToClip);
        slot.clipToView = std::bit_cast<TemporalCamera::Matrix>(data.clipToCameraView);
        slot.projectionValid = TemporalCamera::AreInverses(slot.viewToClip, slot.clipToView);
        // SL1 and SL2 have different Constants layouts but use the same Boolean wire values.
        using Boolean = decltype(data.cameraMotionIncluded);
        static_assert(int(Boolean::eTrue) == int(sl::eTrue) && int(Boolean::eFalse) == int(sl::eFalse) &&
                      int(Boolean::eInvalid) == int(sl::eInvalid));
        slot.orthographic = static_cast<sl::Boolean>(data.orthographicProjection);
        slot.depthInverted = static_cast<sl::Boolean>(data.depthInverted);
        slot.reset = static_cast<sl::Boolean>(data.reset);
        slot.jittered = static_cast<sl::Boolean>(data.motionVectorsJittered);
        slot.dilated = static_cast<sl::Boolean>(data.motionVectorsDilated);
        slot.cameraMotionIncluded = static_cast<sl::Boolean>(data.cameraMotionIncluded);
        slot.motionVectors3D = static_cast<sl::Boolean>(data.motionVectors3D);
        slot.invalidMotionValue = data.motionVectorsInvalidValue;
    }

    // IFGFeature
    const char* Name() override final { return "DLSSG"; }
    feature_version Version() override final;
    void Activate() override final;
    void Deactivate() override;
    bool SetInterpolatedFrameCount(UINT interpolatedFrameCount) override final { return true; }
  protected:
    // Append state without inserting it between existing members.
    DlssgOptions::DanielCache _danielOptionsCache;
};
