#pragma once
#include <with_dx12/BridgeFence220.h>

// The feature can outlive a timed-out wait, never reset it or its allocator on
// the strength of an event alone. Use the same bounded budget as DX11 Present.
namespace BridgeWait221
{
template <class Fence> DWORD Wait(Fence* fence, HANDLE event, UINT64 target)
{
    if (!fence)
        return WAIT_FAILED;
    const auto done = fence->GetCompletedValue();
    if (done == UINT64_MAX)
        return WAIT_FAILED;
    if (done >= target)
        return WAIT_OBJECT_0;
    if (!event || FAILED(fence->SetEventOnCompletion(target, event)))
        return WAIT_FAILED;
    return BridgeFence220::WaitArmed(fence, event, target, 5000);
}

// Vulkan cancelled its copy-back after ExecuteCommandLists. Release only the
// input dependency. The private queue marker must exceed the old value even
// on frame zero. A refused marker leaves the feature quarantined.
template <class Queue, class Fence, class Shared>
UINT64 AbortSubmitted(Queue* queue, Fence* fence, Shared* shared, UINT64 input, UINT64 frame)
{
    if (shared->GetCompletedValue() < input)
        shared->Signal(input);
    const UINT64 target = frame + 1;
    return FAILED(queue->Signal(fence, target)) ? UINT64_MAX : target;
}

// The Vulkan queue is already waiting on the shared marker. Only fall back
// to a host signal after the relevant GPU work is known to have finished.
// This is an error path, never a wait in the normal submission sequence.
template <class Queue, class Fence, class Execute>
bool SubmitDeferred(Queue* queue, Fence* fence, Fence* shared, UINT64 input, UINT64 output,
                    UINT64 marker, bool aborted, Execute execute)
{
    const auto signal = [queue](Fence* f, UINT64 value) {
        return queue->Signal(f, value) == S_OK || queue->Signal(f, value) == S_OK;
    };
    if (aborted)
        return signal(fence, marker); // no input was submitted, no copy-back was requested

    const bool ordered = queue->Wait(shared, input) == S_OK || queue->Wait(shared, input) == S_OK;
    if (ordered)
        execute();
    const bool handed = ordered && signal(shared, output);
    const bool tracked = signal(fence, marker);
    if (!handed && (!ordered || tracked))
    {
        // A refused Wait means there was no D3D12 dispatch. Preserve the
        // incoming Vulkan signal's order even in this case.
        HANDLE event = CreateEvent(nullptr, false, false, nullptr);
        const auto status = ordered ? Wait(fence, event, marker) : Wait(shared, event, input);
        if (event)
            CloseHandle(event);
        if (status == WAIT_OBJECT_0 && shared->GetCompletedValue() < output)
            shared->Signal(output);
    }
    return handed && tracked;
}

// A failed wait does not cancel submitted work. Do not retain an owning
// smart pointer inside the deferred callback itself. Dropping the callback
// during shutdown must not destroy objects still referenced by a live GPU.
template <class Retired> void Poll(Retired* retired)
{
    if (retired->Finished())
        delete retired;
    else
        DeferredRelease::Enqueue([retired] { Poll(retired); });
}
} // namespace BridgeWait221
