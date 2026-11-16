#pragma once

struct IDXGISwapChain;
struct IUnknown;

namespace DanielSwapchainInterop
{
// Call on a successfully created native swapchain before installing an outer
// wrapper. The creation argument must be its actual DIRECT command queue.
// This publishes a host-only queue-discovery fallback, not FG readiness.
// Failed installation/validation never publishes a new association.
bool Bind(IDXGISwapChain* created, IUnknown* creationDevice);
}
