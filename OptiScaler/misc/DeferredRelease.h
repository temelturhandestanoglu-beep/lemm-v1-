#pragma once
#include "SysUtils.h"

#include <functional>

// Deferred destruction. EnqueueWhen uses an explicit completion predicate and
// must be used for GPU ownership. Enqueue/Release preserve the legacy age-based
// compatibility delay; neither elapsed wall time nor Present count proves that
// a GPU queue or an unsubmitted caller-owned recording has stopped using an object.
namespace DeferredRelease
{
// owner ties the entry to an API device that can go away before the entry runs, like a VkDevice
void Enqueue(std::function<void()> destroy, uint64_t owner = 0);
// Predicate runs under collector mutex and must not enqueue or mutate the queue.
void EnqueueWhen(std::function<bool()> ready, std::function<void()> destroy, uint64_t owner = 0);

// Call once per present
void Process();

// Releases what's ready without counting a present. For per frame paths that run even when
// the swapchain isn't hooked, like upscaler evaluation, so entries still go after a fallback age.
void Collect();

// Forgets owned entries of every other owner without running them. Their device is most likely destroyed already,
// destroying the objects then would be invalid, leaking them is the safe option.
void DropOwnersExcept(uint64_t keep);

template <typename T> void Release(T*& object)
{
    if (object == nullptr)
        return;

    auto* captured = object;
    object = nullptr;

    Enqueue([captured]() { captured->Release(); });
}
} // namespace DeferredRelease
