#pragma once
#include <framegen/lifecycle/FrameLifecycleDx12.h>

namespace FrameLifecycle::Dx12
{
// A copied input keeps its actual recording handle at record time. Looking up
// a list after Reset would select a different generation or find no old record.
// A single already-submitted producer is ordered before later work on its same
// queue; a different queue must actually complete. No CPU wait is introduced.
inline bool ProducerReadyForQueue103(const RecordingUse103& recording,ID3D12CommandQueue* consumerQueue)
{
    const auto point=Uses().SingleExecutionPoint(recording);
    if(!point)return false;
    if(point->Complete())return true;
    if(GpuFence::Read(point->Fence(),point->value)!=GpuFence::State::Pending)return false;
    const auto producer=Identity(point->Queue());
    return producer && consumerQueue && producer==Identity(consumerQueue);
}
}
