#pragma once
#include <atomic>
namespace nr {
inline thread_local const std::atomic<bool>* build_cancel = nullptr;
struct BuildCancelScope {
    const std::atomic<bool>* previous;
    explicit BuildCancelScope(const std::atomic<bool>* flag) noexcept : previous(build_cancel) { build_cancel = flag; }
    ~BuildCancelScope() { build_cancel = previous; }
    BuildCancelScope(const BuildCancelScope&) = delete;
    BuildCancelScope& operator=(const BuildCancelScope&) = delete;
};
}
