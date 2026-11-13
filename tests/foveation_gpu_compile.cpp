#include "../OptiScaler/dlssnr/amd/Foveation.h"
#include "../OptiScaler/telemetry/GpuStageTimer.h"

// Compile-only contract check. No Windows process or GPU is executed by this target.
void CheckFoveationContract(ID3D12Device* device, ID3D12GraphicsCommandList* list,
                            ID3D12CommandQueue* queue, const AmdPreSr::Frame& frame)
{
    AmdPreSr::Foveation::Passes passes(device);
    const auto grid = AmdPreSr::Foveation::MakeGrid(frame.width, frame.height,
                                                  AmdPreSr::Foveation::Preset(2));
    const auto in = passes.Warp(list, frame, grid);
    if (in.colour != frame.colour)
    {
        (void)passes.Unwarp(list, frame, in.colour);
        passes.End(list);
    }
    ID3D12CommandList* lists[]{list};
    passes.Submitted(queue, 1, lists);
    passes.Reset(list, true);
    passes.Idle();
    (void)passes.Status();
    Lemmylevni::Telemetry::GpuStageTimer timer;
    (void)timer.Init(device);
    (void)timer.Begin(0, list);
    timer.End(0, list);
    (void)timer.Submitted(queue, 1, lists, 0);
    (void)timer.Poll();
    timer.Discarded(list, true);
}
