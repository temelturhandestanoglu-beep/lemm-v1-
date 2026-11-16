#pragma once

#include "SysUtils.h"

#include <atomic>
#include <shared_mutex>
#include <thread>

class OwnedMutex
{
  private:
    std::shared_mutex mtx;
    std::atomic<uint32_t> owner { 0 }; // Operation label, not a thread identity; don't use 0.
    std::atomic<std::thread::id> ownerThread { std::thread::id {} };

  public:
    void lock(uint32_t _owner)
    {
        mtx.lock();
        ownerThread.store(std::this_thread::get_id(), std::memory_order_release);
        owner.store(_owner, std::memory_order_release);
    }

    bool try_lock(uint32_t _owner)
    {
        // Refuse same-thread reentry as well as known foreign owners. The
        // underlying try_lock is still the authority for acquiring the mutex.
        if (owner.load(std::memory_order_acquire) != 0 || !mtx.try_lock())
            return false;
        ownerThread.store(std::this_thread::get_id(), std::memory_order_release);
        owner.store(_owner, std::memory_order_release);
        return true;
    }

    // A shared operation label does not authorize a different thread to unlock.
    bool isOwnedByCurrentThread() const
    {
        return ownerThread.load(std::memory_order_acquire) == std::this_thread::get_id();
    }

    // Only the acquiring thread with the matching operation label may unlock.
    void unlockThis(uint32_t _owner)
    {
        uint32_t current_owner = owner.load(std::memory_order_acquire);

        if (current_owner == 0 || current_owner != _owner || !isOwnedByCurrentThread())
        {
            LOG_WARN("current_owner: {}, _owner: {}", current_owner, _owner);
            return;
        }

        ownerThread.store(std::thread::id {}, std::memory_order_release);
        owner.store(0, std::memory_order_release);
        mtx.unlock();
    }

    uint32_t getOwner() { return owner.load(std::memory_order_seq_cst); }
};

class OwnedLockGuard
{
  private:
    OwnedMutex& _mutex;
    uint32_t _owner_id;

  public:
    OwnedLockGuard(OwnedMutex& mutex, uint32_t owner_id) : _mutex(mutex), _owner_id(owner_id)
    {
        _mutex.lock(_owner_id);
    }

    ~OwnedLockGuard() { _mutex.unlockThis(_owner_id); }
    OwnedLockGuard(const OwnedLockGuard&) = delete;
    OwnedLockGuard& operator=(const OwnedLockGuard&) = delete;
};

class OwnedTryLockGuard
{
    OwnedMutex& _mutex;
    uint32_t _owner_id;
    bool _owns;

  public:
    OwnedTryLockGuard(OwnedMutex& mutex, uint32_t owner_id)
        : _mutex(mutex), _owner_id(owner_id), _owns(mutex.try_lock(owner_id)) {}
    ~OwnedTryLockGuard() { if (_owns) _mutex.unlockThis(_owner_id); }
    explicit operator bool() const { return _owns; }
    OwnedTryLockGuard(const OwnedTryLockGuard&) = delete;
    OwnedTryLockGuard& operator=(const OwnedTryLockGuard&) = delete;
};
