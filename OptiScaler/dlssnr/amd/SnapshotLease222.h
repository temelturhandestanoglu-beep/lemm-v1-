#pragma once
#include "GraphicsRestore.h"
#include <memory>
#include <new>

// OpenNR-OptiScaler 6e43f90afd7 (GPL-3.0) takes this state off the stack.
// Keep only idle storage on the thread. A nested evaluate, even on another
// fiber of this thread, cannot overwrite a suspended caller's bindings.
namespace AmdPreSr::GraphicsSnap
{
class SnapshotLease222
{
    struct Slot
    {
        GraphicsSnapshot candidate, frozen;
        RestorePlan plan;
        std::unique_ptr<Slot> next;
    };
    inline static thread_local std::unique_ptr<Slot> idle;
    std::unique_ptr<Slot> slot;

  public:
    SnapshotLease222() noexcept : slot(std::move(idle))
    {
        if (slot)
            idle = std::move(slot->next);
        else
            slot.reset(new (std::nothrow) Slot);
    }
    SnapshotLease222(const SnapshotLease222&) = delete;
    SnapshotLease222& operator=(const SnapshotLease222&) = delete;
    explicit operator bool() const { return slot != nullptr; }
    Slot* get() const { return slot.get(); }
    Slot* operator->() const { return slot.get(); }

    ~SnapshotLease222()
    {
        if (!slot)
            return;
        // Drop all descriptor references before returning to the caller.
        std::destroy_at(&slot->candidate);
        std::construct_at(&slot->candidate);
        std::destroy_at(&slot->frozen);
        std::construct_at(&slot->frozen);
        slot->plan.count = 0; // BuildRestorePlan fills each used command.
        slot->next = std::move(idle);
        idle = std::move(slot);
    }
};
}
