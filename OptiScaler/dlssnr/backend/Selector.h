#pragma once
#include "Kind.h"

namespace DlssNr::Backend
{
Kind ActiveKindFromConfig();
bool SubmissionHooksWanted();
bool PresentRuntimeSupported();
// Where mochizuki runs with this game's upscaler ([DlssNr] MochizukiPlacement, as the game started with it). Before SR
// for every other runtime and on anything but a native D3D12 swapchain (the bridges and the Vulkan seam run before SR
// only).
enum class MochizukiPlace
{
    BeforeSr,
    AfterSr,
    Present
};
MochizukiPlace MochizukiPlacementNow();
} // namespace DlssNr::Backend
