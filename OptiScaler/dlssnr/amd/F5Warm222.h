#pragma once
#include "F5Flow.h"
#include "WarmWork217.h"
#include <string>

namespace AmdPresentExperimental
{
// One job per context. Only the D3D12 device and the new engine travel to the worker.
// Never capture the context, its swapchain, command lists, guide textures or settings.
// F5Flow::Init makes size-independent objects. Dispatch allocates for the current frame,
// after the handoff, so a resize during initialization cannot publish old dimensions.
class F5Warm222
{
    struct Job
    {
        Microsoft::WRL::ComPtr<ID3D12Device> device;
        std::unique_ptr<F5Flow> flow;
        std::string error;
        std::atomic<bool> done { false };

        explicit Job(ID3D12Device* d) : device(d) {}

        void Build() noexcept
        {
            try
            {
                if (SUCCEEDED(device->GetDeviceRemovedReason()))
                {
                    auto candidate = std::make_unique<F5Flow>();
                    if (!candidate->Init(device.Get()))
                        error = candidate->Error();
                    else if (SUCCEEDED(device->GetDeviceRemovedReason()))
                        flow = std::move(candidate);
                }
            }
            catch (...)
            {
                // No partially initialized engine leaves this thread.
            }
            done.store(true, std::memory_order_release);
        }
    };

    std::shared_ptr<Job> job;
    std::string error;
    ULONGLONG requestedAt = 0;
    bool requested = false, finished = false;

  public:
    const char* Error() const noexcept { return error.empty() ? "worker or device unavailable" : error.c_str(); }

    // Single render-thread consumer. false = still preparing. true + no engine = terminal
    // failure, use the existing FidelityFX fallback. Never wait here or on destruction.
    bool Poll(ID3D12Device* device, std::unique_ptr<F5Flow>& out, bool& cold) noexcept
    {
        cold = false;
        if (finished || !device)
            return true;
        const auto now = GetTickCount64();
        if (!requested)
        {
            requestedAt = now;
            requested = true;
        }
        // Only a cold start can defer making a second GPU context. A stalled system pool
        // cannot keep guides unavailable indefinitely. A live FidelityFX path always runs.
        cold = now - requestedAt < 2000;
        if (!job)
        {
            if (AmdPreSr::Warm217::busy.load(std::memory_order_acquire))
                return false;
            try
            {
                auto next = std::make_shared<Job>(device);
                // Destruction before queue service cancels work. An already running job owns
                // its device through completion. Submit pins the module through callback return.
                if (AmdPreSr::Warm217::Submit(
                        [weak = std::weak_ptr<Job>(next)]
                        {
                            if (auto held = weak.lock())
                                held->Build();
                        }))
                    job = std::move(next);
                else if (AmdPreSr::Warm217::busy.load(std::memory_order_acquire))
                    return false;
            }
            catch (...)
            {
            }
        }
        if (job && !job->done.load(std::memory_order_acquire))
            return false;
        if (job && device == job->device.Get() && SUCCEEDED(device->GetDeviceRemovedReason()))
        {
            out = std::move(job->flow);
            error = std::move(job->error);
        }
        job.reset();
        finished = true;
        cold = false;
        return true;
    }
};
} // namespace AmdPresentExperimental
