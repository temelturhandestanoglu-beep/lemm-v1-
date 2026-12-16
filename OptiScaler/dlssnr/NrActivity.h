#pragma once

#include <atomic>
#include <cstdint>
#include <cstring>

namespace DlssNr::Activity
{
// All callers pass string literals. Fixed capacity, no heap allocation or string
// construction on the common, unselected seam. Publish a reason at most once.
class SkipReasons
{
    std::atomic<const char*> seen[32] {};

  public:
    bool First(const char* literal) noexcept
    {
        for (auto& item : seen)
        {
            auto* known = item.load(std::memory_order_relaxed);
            if (!known && item.compare_exchange_strong(known, literal, std::memory_order_relaxed))
                return true;
            if (known == literal || std::strcmp(known, literal) == 0)
                return false;
        }
        return false;
    }
};

struct Calls
{
    std::uint32_t pre;
    std::uint32_t post;
    explicit operator bool() const noexcept { return pre || post; }
};

// A single source frame may reach both seams. Count the two lanes separately.
// Enabling NR and recording an actual result are two distinct events. Tracking
// never gates recording, invalidates history, or changes the user's option.
class SwitchWindow
{
    using Word = std::uint64_t;
    static constexpr Word Mask = 0x7fffffffULL;
    static constexpr Word AwaitOutput = Word { 1 } << 63;
    std::atomic<Word> state { 0 };

  public:
    bool Off(bool before) noexcept
    {
        const unsigned shift = before ? 0 : 32;
        Word old = state.load(std::memory_order_relaxed);
        do
        {
            const Word calls = old & ~AwaitOutput;
            if (((calls >> shift) & Mask) == Mask)
                return false;
            if (state.compare_exchange_weak(old, calls + (Word { 1 } << shift), std::memory_order_relaxed))
                return !calls;
        } while (true);
    }

    Calls Resume() noexcept
    {
        Word old = state.load(std::memory_order_relaxed);
        while (old && old != AwaitOutput)
        {
            if (state.compare_exchange_weak(old, AwaitOutput, std::memory_order_relaxed))
                return { static_cast<std::uint32_t>(old & Mask), static_cast<std::uint32_t>(old >> 32) };
        }
        return {};
    }

    bool Waiting() const noexcept { return state.load(std::memory_order_relaxed) == AwaitOutput; }
    bool Output() noexcept
    {
        Word old = AwaitOutput;
        return state.compare_exchange_strong(old, 0, std::memory_order_relaxed);
    }
};
} // namespace DlssNr::Activity
