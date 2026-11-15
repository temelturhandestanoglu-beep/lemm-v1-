#pragma once
#include <cstdint>
#include <utility>

namespace AmdPreSr::Foveation
{
// A slot is owned by all recorded producer/consumer lists until each was actually
// reset AND the last matching submission's fence completed. Counting frames is
// never retirement evidence. Failed signals are kept until process termination.
struct Lease
{
    bool recorded = false, sealed = false, poisoned = false;
    unsigned requiredMask = 0, resetMask = 0;
    std::uint64_t target = 0;
    bool CanReuse(std::uint64_t completed) const
    {
        if (poisoned) return false;
        if (!recorded) return true;
        if (!sealed) return false;
        if (!requiredMask || (resetMask & requiredMask) != requiredMask) return false;
        return target == 0 || (completed != UINT64_MAX && completed >= target);
    }
    bool Record(unsigned required, std::uint64_t completed = 0)
    {
        if (!required || !CanReuse(completed)) return false;
        *this = {};
        recorded = true;
        requiredMask = required;
        return true;
    }
    void Seal(unsigned required)
    {
        if (!recorded || !required || resetMask || (required & requiredMask) != requiredMask)
        {poisoned = true; return;}
        requiredMask = required;
        sealed = true;
    }
    void Reset(unsigned which, bool succeeded)
    {
        if (succeeded) resetMask |= which & requiredMask;
    }
    void Signal(std::uint64_t value, bool succeeded)
    {
        if (!recorded || !sealed || !succeeded || !value || value == UINT64_MAX || value <= target)
        {poisoned = true; return;}
        target = value;
    }
    void Poison() {poisoned = true;}
};
// Even a refused model or an exception must seal the last list that can refer
// to the warp resources. GetList is evaluated at Finish, after producer/consumer swaps.
template<class Owner, class GetList> class RecordScope final
{
    Owner* owner;
    GetList getList;
  public:
    RecordScope(Owner* value, GetList current) : owner(value), getList(std::move(current)) {}
    RecordScope(const RecordScope&) = delete;
    RecordScope& operator=(const RecordScope&) = delete;
    ~RecordScope() noexcept {try {Finish();} catch (...) {}}
    void Finish() {if (auto value=std::exchange(owner,nullptr)) value->End(getList());}
};
} // namespace AmdPreSr::Foveation
