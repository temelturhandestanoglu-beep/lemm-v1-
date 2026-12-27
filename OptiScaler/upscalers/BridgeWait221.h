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

template <class Queue, class Fence> bool Retry(Queue* queue, Fence* fence, UINT64 value)
{
    return queue->Signal(fence, value) == S_OK || queue->Signal(fence, value) == S_OK;
}

// Preserve only the dependencies still missing after a rejected queue operation.
// Never replay a command list and never signal a shared timeline ahead of its writer.
struct QueueRepair
{
    UINT64 input = 0, output = 0, marker = 0;
    bool ordered = false, handed = false, tracked = false;
};

template <class Queue, class Fence>
bool Retry(Queue* queue, Fence* fence, Fence* shared, QueueRepair& repair)
{
    const auto done = fence->GetCompletedValue();
    const auto copied = shared->GetCompletedValue();
    if (done == UINT64_MAX || copied == UINT64_MAX)
        return true; // device removed, never declare the feature reusable

    if (done >= repair.marker)
        repair.tracked = true;
    if (!repair.handed)
    {
        if (copied >= repair.output)
            repair.handed = true;
        else if (repair.ordered && !repair.tracked)
            repair.handed = Retry(queue, shared, repair.output);
        else if (repair.ordered ? done >= repair.marker : copied >= repair.input)
            repair.handed = shared->Signal(repair.output) == S_OK;
    }
    if (!repair.tracked)
        repair.tracked = Retry(queue, fence, repair.marker);
    return repair.handed && repair.tracked;
}

template <class Shared> bool ReleaseInput(Shared* shared, UINT64 input)
{
    // An abort hook may already have released this dependency.
    return shared->GetCompletedValue() >= input || shared->Signal(input) == S_OK ||
           shared->GetCompletedValue() >= input || shared->Signal(input) == S_OK;
}

// Vulkan cancelled its copy-back after ExecuteCommandLists. Release only the
// input dependency. The private queue marker must exceed the old value even
// on frame zero. A refused marker leaves the feature quarantined.
template <class Queue, class Fence, class Shared>
UINT64 AbortSubmitted(Queue* queue, Fence* fence, Shared* shared, UINT64 input, UINT64 frame,
                      QueueRepair* repair = nullptr)
{
    const bool released = ReleaseInput(shared, input);
    const UINT64 target = frame + 1;
    const bool tracked = Retry(queue, fence, target);
    if (repair)
        *repair = { 0, input, target, false, released, tracked };
    return tracked && released ? target : UINT64_MAX;
}

// The Vulkan queue is already waiting on the shared marker. Only fall back
// to a host signal after the relevant GPU work is known to have finished.
// This is an error path, never a wait in the normal submission sequence.
template <class Queue, class Fence, class Execute>
bool SubmitDeferred(Queue* queue, Fence* fence, Fence* shared, UINT64 input, UINT64 output,
                    UINT64 marker, bool aborted, Execute execute, QueueRepair* repair = nullptr)
{
    const bool ordered = !aborted && (queue->Wait(shared, input) == S_OK || queue->Wait(shared, input) == S_OK);
    if (ordered)
        execute();
    const bool handed = aborted || (ordered && Retry(queue, shared, output));
    const bool tracked = Retry(queue, fence, marker);
    if (repair)
        *repair = { input, output, marker, ordered, handed, tracked };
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
