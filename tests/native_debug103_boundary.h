#pragma once
// Production capture and frame readiness; only final D3D12 rasterization is a
// boundary spy here. Shader dispatch is separately executed on software Vulkan.
#include "OptiScaler/legacy_motion/native/diagnostics/NativeDebugCapture103.h"
#include "OptiScaler/legacy_motion/native/FlowDebugViews.h"
namespace native::motion_debug {
inline std::optional<Frame103> debugFrame103;
inline bool RenderNative103(IDXGISwapChain*,ID3D12CommandQueue*,const Frame103& frame){debugFrame103=frame;return true;}
}
