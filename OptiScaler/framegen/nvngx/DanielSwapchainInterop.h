#pragma once
#include <cstdint>

struct IDXGISwapChain;
struct IUnknown;

namespace DanielSwapchainInterop
{
enum class BindResult { Bound, RetryLater, Rejected };
// Owns the accepted queue proof until the outer wrapper publishes its metadata.
// No swapchain reference is retained. Current() performs no COM calls.
class ResizeReceipt
{
    friend struct ResizeReceiptAccess;
    IUnknown* binding_ = nullptr;
    IUnknown* queue_ = nullptr;
    std::uint64_t generation_ = 0;
    bool accepted_ = false;
  public:
    ResizeReceipt() = default;
    ResizeReceipt(const ResizeReceipt&) = delete;
    ResizeReceipt& operator=(const ResizeReceipt&) = delete;
    ~ResizeReceipt();
    bool Current() const;
    IUnknown* TakeQueue() { auto* queue = queue_; queue_ = nullptr; return queue; }
};
// Pass the native IDXGISwapChain3 endpoint (converted to its base interface).
// Captures one native call and shares its outcome with an installed native hook.
HRESULT ForwardResizeBuffers1(IDXGISwapChain* created, UINT count, UINT width, UINT height,
                             DXGI_FORMAT format, UINT flags, const UINT* nodeMasks,
                             IUnknown* const* presentQueues, ResizeReceipt& receipt);
// Process capability is constant: native creation may precede asynchronous host
// load or a live Daniel request. Retaining queue proof does not activate NR/FG.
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
// Explicitly retire a binding without replacement proof. Queue-bearing native
// resizes use the outcome path above so they can preserve a validated new queue.
void CancelPending(IDXGISwapChain* created);
}
