#pragma once
#include <d3d12.h>
#include <cstdint>
namespace LegacyLatency {
// Classic inputs stay on one source thread. Native FFX uses its verified
// Capture/Present transaction to hand the shared timeline between CPU threads.
// Generated-frame hooks never call these. The Context owns the device/queue; this module retains its device.
bool CheckTimelineOwner();
void Prepare(ID3D12Device* device);
void PresentStart();
void PresentEnd(bool success);
uint32_t FrameId();
bool Running();
}
