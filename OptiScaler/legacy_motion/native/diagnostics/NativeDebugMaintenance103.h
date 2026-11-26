#pragma once
struct IUnknown;
namespace native::motion_debug {
// Called after owned queues are idle, before the actual native ResizeBuffers.
// Only this chain's completed diagnostic slots are released. Pending or unknown
// submissions keep their references and decline the resize without waiting.
bool BeforeNativeResize103(IUnknown* chain);
}
