#pragma once

#include "SysUtils.h"

#include <atomic>
#include <shared_mutex>

class OwnedMutex
{
  private:
    std::shared_mutex mtx;
    std::atomic<uint32_t> owner { 0 }; // don't use 0

  public:
    void lock(uint32_t _owner)
    {
        mtx.lock();
        owner.store(_owner, std::memory_order_release);
    }

    bool try_lock(uint32_t _owner)
    {
        // Refuse same-thread reentry as well as known foreign owners. The
        // underlying try_lock is still the authority for acquiring the mutex.
        if (owner.load(std::memory_order_acquire) != 0 || !mtx.try_lock())
            return false;
        owner.store(_owner, std::memory_order_release);
        return true;
    }

    // Only unlocks if owner matches
    void unlockThis(uint32_t _owner)
    {
        uint32_t current_owner = owner.load(std::memory_order_acquire);

        if (current_owner == 0 || current_owner != _owner)
        {
            LOG_WARN("current_owner: {}, _owner: {}", current_owner, _owner);
            return;
        }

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
