#pragma once

struct IDXGISwapChain;
struct IUnknown;

namespace DanielSwapchainInterop
{
enum class BindResult { Bound, RetryLater, Rejected };
// NR needs first-present queue discovery even when another engine owns FG.
// Use the process launch selection, before asynchronous host/model readiness.
bool Wanted();
// Call on a successfully created native swapchain before installing an outer
// wrapper. The creation argument must be its actual DIRECT command queue.
// This publishes a host-only queue-discovery fallback, not FG readiness.
// Contention retains a non-resolving pending record owned by that swapchain.
// Other failures never expose or retain a queue for later retry. A failed
// installation may leave an inert private-data marker owned by the swapchain.
BindResult TryBind(IDXGISwapChain* created, IUnknown* creationDevice);
bool Bind(IDXGISwapChain* created, IUnknown* creationDevice);
// One nonblocking attempt at the exact native endpoint passed to TryBind and
// retained by its outer owner. Other aliases leave its record pending. A settled or
// invalidated record is never rebound; no global/current queue is consulted.
BindResult RetryPending(IDXGISwapChain* created);
// Successful explicit-queue resize must cancel an unfinished creation binding,
// including when its native ResizeBuffers1 hook was not installed yet.
void CancelPending(IDXGISwapChain* created);
}
