#pragma once
// Lemmylevni 2.0 (GPL-3.0): F5's optical flow as the motion of "NR without upscaling".
//
// F5 is janblade's OptiScaler-F5-DLSSNR-Multipass motion estimator (legacy_motion/, see its NOTICE.txt): a luma
// pyramid block match with a camera prior and scene-cut detection, then a trust mask that builds full-resolution
// guide motion. OpenNR makes the same guide with FidelityFX Optical Flow; this is the other choice for it
// ([DlssNr] LegacyFlowEngine=1). FidelityFX stays the default, and a frame whose F5 work cannot be made falls back
// to it.
//
// One per PresentExperimental::Context, used only on its thread and command list. The Context waits for its
// previous frame before it records the next one, so at Record every resource here is idle and the previous frame's
// scene-cut readback is complete.
#include "../../legacy_motion/motion/OpticalFlow_Dx12.h"
#include "../../legacy_motion/motion/TrustMask_Dx12.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <string>

namespace AmdPresentExperimental
{
class F5Flow
{
  public:
    struct Settings
    {
        bool camera = true;     // the camera model is a candidate for every block
        bool edges = true;      // depth-aware matching and brightness weights near edges
        bool stillHud = true;   // keep still pixels (HUD, overlays) at zero motion
        bool background = true; // uncovered background takes its surface's motion
    };

    // false: Error() says why. Called once; a failed F5 stays failed for the session.
    bool Init(ID3D12Device* device);

    // Records F5's flow of `colour` into `motion`.
    // colour: the frame (format as given), NON_PIXEL_SHADER_RESOURCE before and after.
    // depth: R32_FLOAT, NON_PIXEL_SHADER_RESOURCE, or null when the frame has no real depth.
    // motion: R16G16_FLOAT, width x height, NON_PIXEL_SHADER_RESOURCE before and after, full-resolution pixels,
    //         previous position minus current (the convention of OpenNR's FidelityFX guides).
    // Returns true when `motion` holds this frame's flow. false leaves `motion` as it was (the warm-up frames and
    // every failure); Failed() tells the two apart.
    bool Record(ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format, ID3D12Resource* depth,
                bool depthReversed, ID3D12Resource* motion, UINT width, UINT height, const Settings& settings);

    // The scene-cut flag F5 found on the last recorded frame. Call only once that frame has finished on the GPU;
    // each recorded flag is returned once.
    bool ReadSceneCut();

    // Forget the history (resize, device move). The next frames warm up again.
    void Reset();

    ID3D12Resource* StillAge() const { return flow_.StillAge(); }
    ID3D12Resource* CutFlag() const { return flow_.SceneCutFlag(); }
    bool Ready() const { return ready_; }
    bool Failed() const { return failed_; }
    const std::string& Error() const { return error_; }

  private:
    OpticalFlowDx12 flow_;
    TrustMaskDx12 trust_;
    Microsoft::WRL::ComPtr<ID3D12Device> device_;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap_;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root_;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> copy_;
    Microsoft::WRL::ComPtr<ID3D12Resource> cutReadback_;
    bool ready_ = false, failed_ = false, cutRecorded_ = false;
    std::string error_;
};
} // namespace AmdPresentExperimental
