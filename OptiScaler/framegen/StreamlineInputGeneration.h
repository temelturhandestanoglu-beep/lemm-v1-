#pragma once
#include <atomic>
#include <cstdint>

// A recycled provider or presentation handle needs a new identity.
class StreamlineInputGeneration
{
    inline static std::atomic<std::uint64_t> _next { 1 };
    std::atomic<std::uint64_t> _value { _next.fetch_add(1) };
  public:
    std::uint64_t Get() const { return _value.load(); }
    void Renew() { _value.store(_next.fetch_add(1)); }
};
