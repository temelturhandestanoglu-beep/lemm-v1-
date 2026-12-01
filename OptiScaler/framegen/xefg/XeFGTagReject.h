#pragma once
// Lemmylevni 1.1.6 G1: why XeFG_Dx12::SetResourceInternal declined a tag.
// Diagnostics only: recording a reason never changes a return value or a side effect.
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace xefg
{
enum class TagReject : std::uint8_t
{
    None,
    TimelineOwner,
    NullInput,
    BadIndex,
    BadType,
    FirstHudlessPolicy,
    IncompatibleDuplicate,
    IdempotentRepeat,
    NullResource,
    InactiveOrPaused,
    InvalidInput,
    WaitingExecution,
    SlotClosed,
    SlotPoisoned,
    SlotAttempted,
    SuppressedSerial,
    NoSdkId,
    SuppressedProbe,
    RegionMismatch,
    HudlessDisabled,
    HudlessAlreadyStaged,
    UiDisabled,
    UiAlreadyStaged,
    DistortionStaged,
    AlreadyStaged,
    NoCommandList,
    DistortionUnsupported,
    FlipFailed,
    NoUiCommandList,
    DepthInvertBatch,
    DepthInvertState,
    DepthInvertDispatch,
    CopyFailed,
    TagFailed,
    Count
};

constexpr std::string_view TagRejectName(TagReject reason)
{
    switch (reason)
    {
    case TagReject::None: return "None";
    case TagReject::TimelineOwner: return "TimelineOwner";
    case TagReject::NullInput: return "NullInput";
    case TagReject::BadIndex: return "BadIndex";
    case TagReject::BadType: return "BadType";
    case TagReject::FirstHudlessPolicy: return "FirstHudlessPolicy";
    case TagReject::IncompatibleDuplicate: return "IncompatibleDuplicate";
    case TagReject::IdempotentRepeat: return "IdempotentRepeat";
    case TagReject::NullResource: return "NullResource";
    case TagReject::InactiveOrPaused: return "InactiveOrPaused";
    case TagReject::InvalidInput: return "InvalidInput";
    case TagReject::WaitingExecution: return "WaitingExecution";
    case TagReject::SlotClosed: return "SlotClosed";
    case TagReject::SlotPoisoned: return "SlotPoisoned";
    case TagReject::SlotAttempted: return "SlotAttempted";
    case TagReject::SuppressedSerial: return "SuppressedSerial";
    case TagReject::NoSdkId: return "NoSdkId";
    case TagReject::SuppressedProbe: return "SuppressedProbe";
    case TagReject::RegionMismatch: return "RegionMismatch";
    case TagReject::HudlessDisabled: return "HudlessDisabled";
    case TagReject::HudlessAlreadyStaged: return "HudlessAlreadyStaged";
    case TagReject::UiDisabled: return "UiDisabled";
    case TagReject::UiAlreadyStaged: return "UiAlreadyStaged";
    case TagReject::DistortionStaged: return "DistortionStaged";
    case TagReject::AlreadyStaged: return "AlreadyStaged";
    case TagReject::NoCommandList: return "NoCommandList";
    case TagReject::DistortionUnsupported: return "DistortionUnsupported";
    case TagReject::FlipFailed: return "FlipFailed";
    case TagReject::NoUiCommandList: return "NoUiCommandList";
    case TagReject::DepthInvertBatch: return "DepthInvertBatch";
    case TagReject::DepthInvertState: return "DepthInvertState";
    case TagReject::DepthInvertDispatch: return "DepthInvertDispatch";
    case TagReject::CopyFailed: return "CopyFailed";
    case TagReject::TagFailed: return "TagFailed";
    case TagReject::Count: break;
    }
    return "Unknown";
}

class TagRejectLog
{
  public:
    // Always returns false so a rejecting branch can be written as `return Note(reason);`.
    bool Note(TagReject reason) noexcept
    {
        const auto index = static_cast<std::size_t>(reason);
        if (index >= _counts.size())
            return false;
        _last.store(reason, std::memory_order_relaxed);
        _counts[index].fetch_add(1, std::memory_order_relaxed);
        return false;
    }

    TagReject Last() const noexcept { return _last.load(std::memory_order_relaxed); }

    std::uint64_t Count(TagReject reason) const noexcept
    {
        const auto index = static_cast<std::size_t>(reason);
        return index < _counts.size() ? _counts[index].load(std::memory_order_relaxed) : 0;
    }

  private:
    std::atomic<TagReject> _last { TagReject::None };
    std::array<std::atomic<std::uint64_t>, static_cast<std::size_t>(TagReject::Count)> _counts {};
};
} // namespace xefg
