#pragma once

#include <framegen/IFGFeature.h>
#include "TemporalCamera.h"
#include <mutex>

#include <proxies/Streamline_Proxy.h>

// The Streamline side of the DLSSG output, shared by the D3D12 and Vulkan ones
class DLSSG_Common : public virtual IFGFeature
{
  protected:
    sl::ViewportHandle _viewport { 0 };
    sl::FrameToken* _frameToken = nullptr;

    std::mutex _temporalMutex;
    std::array<TemporalCamera::Frame, BUFFER_COUNT> _temporalFrames {};
    void ResolveTemporalCamera(int index, uint64_t frame, sl::Constants& constants);
    void ClearTemporalCamera();

    // Max interpolation count and DMFG support, once the swapchain exists
    void QueryState();

    // DLSSG and Reflex options for the next present, Reflex optimizes with the game's markers when it has them
    void SetOptions(bool gameMarkersReachStreamline);

    // Fills _frameToken and sends the frame's constants, pauses FG when Streamline refuses them
    bool SetConstants(int fIndex, uint64_t frameId, uint32_t mvWidth, uint32_t mvHeight);

    void PauseAfterError();

  public:
    template<class Matrix>
    void SetTemporalCamera(uint64_t frame, const Matrix& forward, const Matrix& inverse, float motionScaleX, float motionScaleY)
    {
        std::lock_guard lock(_temporalMutex);
        auto& slot = _temporalFrames[frame % BUFFER_COUNT];
        TemporalCamera::Save(slot, frame, forward, inverse);
        TemporalCamera::SaveMotionScale(slot, frame, motionScaleX, motionScaleY);
    }

    // IFGFeature
    const char* Name() override final { return "DLSSG"; }
    feature_version Version() override final;
    void Activate() override final;
    void Deactivate() override final;
    bool SetInterpolatedFrameCount(UINT interpolatedFrameCount) override final { return true; }
};
