#pragma once

// A proxy may call Present or Present1 again on the same thread. Process only
// its outermost call; another thread must never inherit that suppression.
namespace FGPresentRecursion
{
inline thread_local unsigned depth = 0;
struct Scope
{
    const bool outermost;
    Scope() : outermost(depth++ == 0) {}
    ~Scope() { --depth; }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
};
}
