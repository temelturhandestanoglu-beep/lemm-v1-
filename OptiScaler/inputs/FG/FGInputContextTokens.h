#pragma once
#include <cstdint>
#include <climits>

namespace FgInputLifetime
{
enum class Kind { FrameGeneration, Swapchain };

// Two live slots and one monotonic counter. Issued generations remain recognizable without retaining a registry.
// The high-byte tags are noncanonical on Windows x64; the low-bit marker also excludes aligned native SDK
// allocations on x86. Tokens are opaque values, never dereferenced. Exhaustion fails rather than wrapping.
class Tokens
{
    static constexpr unsigned Shift = sizeof(uintptr_t) * CHAR_BIT - 8;
    static constexpr uintptr_t TagMask = uintptr_t(0xff) << Shift;
    static constexpr uintptr_t FgTag = uintptr_t(0xf5) << Shift;
    static constexpr uintptr_t ScTag = uintptr_t(0xf6) << Shift;
    static constexpr uintptr_t SerialMask = (~TagMask) >> 1;
    uint64_t next_ = 0;
    void* fg_ = nullptr;
    void* sc_ = nullptr;

  public:
    void* Issue(Kind kind)
    {
        if (next_ >= uint64_t(SerialMask))
            return nullptr;
        const auto tag = kind == Kind::FrameGeneration ? FgTag : ScTag;
        return reinterpret_cast<void*>(tag | (uintptr_t(++next_) << 1) | uintptr_t(1));
    }

    bool Owns(const void* value) const
    {
        const auto bits = reinterpret_cast<uintptr_t>(value);
        const auto tag = bits & TagMask;
        const auto serial = (bits & ~TagMask) >> 1;
        return (tag == FgTag || tag == ScTag) && (bits & uintptr_t(1)) != 0 && serial != 0 && uint64_t(serial) <= next_;
    }

    bool IsFrameGeneration(const void* value) const
    {
        return Owns(value) && (reinterpret_cast<uintptr_t>(value) & TagMask) == FgTag;
    }

    bool IsActive(const void* value) const { return Owns(value) && (value == fg_ || value == sc_); }

    void Publish(void* value)
    {
        if (Owns(value))
            (IsFrameGeneration(value) ? fg_ : sc_) = value;
    }

    void Retire(const void* value)
    {
        if (value == fg_)
            fg_ = nullptr;
        if (value == sc_)
            sc_ = nullptr;
    }
};
} // namespace FgInputLifetime
