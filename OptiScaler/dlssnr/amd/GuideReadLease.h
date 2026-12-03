#pragma once

#include <atomic>

namespace AmdPresentExperimental
{
// A GL or Vulkan child may keep these UNTIL_NEXT_PRESENT resources across a failed SDK
// call. Acquisition is under the producer mutex; returning them requires no
// second lock, GPU wait or per-frame allocation. Contexts have process lifetime.
class GuideReadLease
{
    std::atomic_bool* owner = nullptr;
  public:
    GuideReadLease() = default;
    GuideReadLease(const GuideReadLease&) = delete;
    GuideReadLease& operator=(const GuideReadLease&) = delete;
    ~GuideReadLease() { Release(); }
    bool Held() const { return owner != nullptr; }
    void Acquire(std::atomic_bool& active)
    {
        owner = &active;
        active.store(true);
    }
    void Release()
    {
        if (owner)
        {
            owner->store(false);
            owner = nullptr;
        }
    }
};

// Bind one lease to the outer Present call. A nested or foreign call cannot
// release this lease while the owning SDK call is still preparing/submitting
// its reads. After it returns, same-queue ordering protects those GPU reads.
class FinalImageGuideReadScope
{
    inline static thread_local FinalImageGuideReadScope* current = nullptr;
    FinalImageGuideReadScope* previous;
    GuideReadLease lease;
    bool enabled;
  public:
    explicit FinalImageGuideReadScope(bool enable) : previous(current), enabled(enable && previous == nullptr)
    {
        current = this;
    }
    FinalImageGuideReadScope(const FinalImageGuideReadScope&) = delete;
    FinalImageGuideReadScope& operator=(const FinalImageGuideReadScope&) = delete;
    ~FinalImageGuideReadScope()
    {
        lease.Release();
        current = previous;
    }
    static GuideReadLease* Current() { return current && current->enabled ? &current->lease : nullptr; }
};
} // namespace AmdPresentExperimental
