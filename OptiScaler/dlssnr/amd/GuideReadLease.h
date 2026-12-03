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
} // namespace AmdPresentExperimental
