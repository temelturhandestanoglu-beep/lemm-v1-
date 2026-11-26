#pragma once
#include <cstdint>
#include <mutex>
#include <optional>
#include <string>

// Host-only control plane. No graphics object is touched by the menu thread.
namespace HostFgSwitch
{
enum class Status : uint32_t { Idle, Pending, Applying, Applied, Kept, RolledBack, Passthrough, Failed, Stale, NativeFallback, RestartRequired };
// Vendor Off/free/proxy Release can block inside a pacer and cannot be
// cancelled by our mutex deadline. Until full recreation is established, FG
// provider changes are saved for a fresh process; live NR is independent.
inline constexpr bool LiveProviderTransitionsEnabled() { return false; }
struct Selection
{
    uint32_t input=0, output=0, replacement=0;
    std::string custom;
    bool operator==(const Selection&) const = default;
};
struct Request
{
    Selection before, requested;
    uintptr_t owner=0;
    uint64_t generation=0, serial=0;
};
class Mailbox
{
    mutable std::mutex mutex_;
    uintptr_t owner_=0;
    uint64_t generation_=0, serial_=0, applying_=0;
    std::optional<Request> pending_;
    std::optional<Selection> applyingSelection_;
    Status status_=Status::Idle;
  public:
    std::optional<Request> Observe(uintptr_t owner,uint64_t generation)
    {
        std::lock_guard lock(mutex_);
        if(owner_==owner&&generation_==generation)return {};
        auto stale=pending_;
        pending_.reset();owner_=owner;generation_=generation;
        if(stale)status_=Status::Stale;
        return stale;
    }
    bool Available()const{std::lock_guard lock(mutex_);return owner_!=0;}
    bool Busy()const{std::lock_guard lock(mutex_);return applying_!=0;}
    bool Queue(const Selection& before,const Selection& requested)
    {
        std::lock_guard lock(mutex_);
        if(!owner_||applying_)return false;
        // An explicit return to the active route cancels an unconsumed choice.
        // It never needs to retire and recreate the already-running presenter.
        if(before==requested) {
            if(pending_) { pending_.reset(); status_=Status::Idle; }
            return true;
        }
        if(serial_==UINT64_MAX)return false;
        if(pending_&&pending_->requested==requested)return true;
        pending_=Request{before,requested,owner_,generation_,++serial_};status_=Status::Pending;return true;
    }
    std::optional<Request> Take()
    {
        std::lock_guard lock(mutex_);
        if(!pending_||applying_)return {};
        auto result=pending_;
        applyingSelection_=result->requested;
        pending_.reset();
        applying_=result->serial;
        status_=Status::Applying;
        return result;
    }
    void Finish(const Request& request,Status status)
    {
        std::lock_guard lock(mutex_);
        if(applying_!=request.serial)return;
        applying_=0;applyingSelection_.reset();status_=status;
    }
    std::optional<Selection> TryRequested(const Selection& selected, const std::optional<Selection>& restart) const
    {
        std::unique_lock lock(mutex_,std::try_to_lock);
        if (!lock) return {};
        if (applyingSelection_) return restart ? restart : applyingSelection_;
        if (pending_) return pending_->requested;
        return selected;
    }
    Status GetStatus()const{std::lock_guard lock(mutex_);return status_;}
};
inline Mailbox Control;

// Exactly one candidate, one rollback, then one plain-presenter attempt. Failed
// retirement/cleanup never permits constructing another provider over live resources.
template<class Prepare,class Retire,class Candidate,class Cleanup,class Rollback,class Plain>
Status Transition(Prepare prepare,Retire retire,Candidate candidate,Cleanup cleanup,Rollback rollback,Plain plain)
{
    if(!prepare()||!retire())return Status::Kept;
    if(candidate())return Status::Applied;
    if(!cleanup())return Status::Failed;
    if(rollback())return Status::RolledBack;
    if(!cleanup())return Status::Failed;
    return plain()?Status::Passthrough:Status::Failed;
}
}
