#pragma once
#include <atomic>

namespace xefg
{
// Some legacy inputs toggle the SDK outside the FG mutex. Displays can share
// access, but a transition and a display must not cross inside the SDK.
class GenerationAccess
{
    std::atomic<int> users_ { 0 };
  public:
    enum class Operation { Display, Change };
    class Lease
    {
        GenerationAccess* owner_ = nullptr;
        Operation operation_;
      public:
        Lease(GenerationAccess* owner, Operation operation) : operation_(operation)
        {
            if (!owner) return;
            int users = 0;
            if (operation == Operation::Change)
            {
                if (!owner->users_.compare_exchange_strong(users, -1)) return;
            }
            else
            {
                while (!owner->users_.compare_exchange_weak(users, users + 1))
                    if (users < 0) return;
            }
            owner_ = owner;
        }
        explicit operator bool() const { return owner_ != nullptr; }
        Lease(const Lease&) = delete;
        Lease& operator=(const Lease&) = delete;
        ~Lease() { End(); }
        void End()
        {
            if (!owner_) return;
            owner_->users_.fetch_add(operation_ == Operation::Change ? 1 : -1);
            owner_ = nullptr;
        }
    };
};

// The SDK exposes one latest status per swapchain. Count simultaneous calls
// and remember collisions until the last caller exits. Atomic bookkeeping
// never holds a lock across a native Present or a status query.
class PresentObservation
{
    static constexpr unsigned Collision = 1u << 31;
    std::atomic<unsigned> active_ { 0 };
  public:
    class Scope
    {
        PresentObservation* owner_;
      public:
        explicit Scope(PresentObservation* owner) : owner_(owner)
        {
            if (!owner_) return;
            auto state = owner_->active_.load();
            while (!owner_->active_.compare_exchange_weak(state, state ? ((state + 1) | Collision) : 1)) {}
        }
        Scope(const Scope&) = delete;
        Scope& operator=(const Scope&) = delete;
        ~Scope() { Finish(); }
        bool Finish()
        {
            if (!owner_) return false;
            auto& active = owner_->active_;
            owner_ = nullptr;
            auto state = active.load();
            while (!active.compare_exchange_weak(state, (state & ~Collision) == 1 ? 0 : state - 1)) {}
            return state == 1;
        }
    };
};
}
