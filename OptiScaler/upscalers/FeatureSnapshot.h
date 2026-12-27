#pragma once

#include <atomic>
#include <cstddef>
#include <mutex>
#include <shared_mutex>

// NGX retains unique ownership and destroys the object on the original release path.
// Present only borrows it for a short observation. It skips a sample during a release.
template <class T> class PublishedFeature
{
    std::atomic<T*> current { nullptr };
    mutable std::shared_mutex access;
    std::atomic<unsigned> withdrawing { 0 };

  public:
    class Read
    {
        inline static thread_local bool reading = false;
        std::shared_lock<std::shared_mutex> lock;
        T* value = nullptr;

      public:
        explicit Read(const PublishedFeature& slot) : lock(slot.access, std::defer_lock)
        {
            // A re-entrant driver callback must not try to lock the same shared_mutex twice.
            if (!reading && !slot.withdrawing.load() && lock.try_lock())
            {
                reading = true;
                value = slot.current.load();
            }
        }
        Read(const Read&) = delete;
        Read& operator=(const Read&) = delete;
        ~Read() { Reset(); }

        T* get() const { return value; }
        T* operator->() const { return value; }
        explicit operator bool() const { return value != nullptr; }
        bool operator==(std::nullptr_t) const { return !value; }
        void Reset()
        {
            value = nullptr;
            if (lock.owns_lock())
            {
                lock.unlock();
                reading = false;
            }
        }
    };

    [[nodiscard]] Read TryRead() const { return Read(*this); }

    // A replacement may already be visible. Drain readers of the old object in either case.
    // Never hold this lock over destruction, a fence wait, or drawing the menu.
    bool Withdraw(T* owner)
    {
        if (!owner)
            return false;
        ++withdrawing;
        const bool matched = current.compare_exchange_strong(owner, nullptr);
        std::unique_lock lock(access);
        --withdrawing;
        return matched;
    }

    // Shutdown also retires the publication before calling into NGX.
    T* Clear()
    {
        ++withdrawing;
        auto* previous = current.exchange(nullptr);
        std::unique_lock lock(access);
        --withdrawing;
        return previous;
    }

    // Existing game-thread paths own the feature independently of this publication.
    T* operator=(T* feature)
    {
        current.store(feature);
        return feature;
    }
    operator T*() const { return current.load(); }
    T* operator->() const { return current.load(); }
};
