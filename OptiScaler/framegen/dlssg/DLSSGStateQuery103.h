#pragma once
#include <atomic>

// slDLSSGGetState is not thread safe. Capability initialization and native
// Present observers share this process-wide, nonblocking SDK-call boundary.
class DLSSGStateQuery103
{
    inline static std::atomic_flag busy = ATOMIC_FLAG_INIT;
    bool owned = !busy.test_and_set(std::memory_order_acquire);
  public:
    DLSSGStateQuery103() = default;
    DLSSGStateQuery103(const DLSSGStateQuery103&) = delete;
    DLSSGStateQuery103& operator=(const DLSSGStateQuery103&) = delete;
    ~DLSSGStateQuery103() { if (owned) busy.clear(std::memory_order_release); }
    explicit operator bool() const { return owned; }
};
