#pragma once

#include "OptionsProvider.h"
#include <sl_dlss_g.h>
#include <atomic>
#include <bit>
#include <cstdint>
#include <optional>

namespace DlssgOptions
{
// Cache invalidation, NOT SDK serialization. Existing setter/Present gates still
// own synchronization. Unrelated observed writers conservatively expire receipts.
class MutationClock
{
    inline static std::atomic<std::uint64_t> epoch_ { 1 };
    inline static std::atomic<unsigned> writers_ { 0 };

  public:
    static std::optional<std::uint64_t> Snapshot()
    {
        const auto before = epoch_.load();
        if (writers_.load() != 0 || before != epoch_.load())
            return std::nullopt;
        return before;
    }
    static bool IsCurrent(std::uint64_t receipt)
    {
        const auto current = Snapshot();
        return current && *current == receipt;
    }

    class Mutation
    {
        std::uint64_t begin_;
        bool finished_ = false;

      public:
        Mutation()
        {
            writers_.fetch_add(1);
            begin_ = epoch_.fetch_add(1) + 1;
        }
        Mutation(const Mutation&) = delete;
        Mutation& operator=(const Mutation&) = delete;
        ~Mutation() { if (!finished_) Finish(); }
        std::optional<std::uint64_t> Finish()
        {
            if (finished_)
                return std::nullopt;
            finished_ = true;
            const auto end = epoch_.fetch_add(1) + 1;
            writers_.fetch_sub(1);
            // Nested/overlapping writers or context invalidation make the
            // completion ambiguous, even if the SDK itself returned eOk.
            return end == begin_ + 1 && IsCurrent(end) ? std::optional { end } : std::nullopt;
        }
    };
};

// Only the D3D12 disabled-frame evaluator may reuse a full shutdown.
struct IdleShutdown
{
    struct Context
    {
        const void* owner;
        const void* device;
        const void* swapchain;
        const void* publishedSwapchain;
        const void* queue;
        std::uint64_t generation;
        bool operator==(const Context&) const = default;
    } context;
    bool allowReuse;
};

inline sl::DLSSGOptions Off(bool retainResources)
{
    sl::DLSSGOptions options {};
    options.mode = sl::DLSSGMode::eOff;
    options.queueParallelismMode = sl::DLSSGQueueParallelismMode::eBlockPresentingClientQueue;
    if (retainResources)
        options.flags = sl::DLSSGFlags::eRetainResourcesWhenOff;
    return options;
}

// Accessed only while DLSSG_Common::_optionsBusy is owned. Lifecycle boundaries
// expire the global epoch instead of racing on this object's non-atomic fields.
class DanielCache
{
    struct Receipt
    {
        sl::DLSSGOptions options;
        std::uint32_t viewport;
        std::uintptr_t setter;
        std::uint64_t epoch;
        ProviderIdentity provider;
    };
    std::optional<Receipt> receipt_;
    struct IdleReceipt
    {
        IdleShutdown::Context context;
        std::uint32_t viewport;
        std::uintptr_t setter, reflexSetter;
        std::uint64_t epoch;
        bool operator==(const IdleReceipt&) const = default;
    };
    std::optional<IdleReceipt> idle_;

    static bool Equal(const sl::DLSSGOptions& a, const sl::DLSSGOptions& b)
    {
        // Never memcmp an SDK structure: padding and BaseStructure pointers are
        // not option values. Unknown versions/extensions are deliberately missed.
        return a.mode == b.mode && a.numFramesToGenerate == b.numFramesToGenerate && a.flags == b.flags &&
               a.dynamicResWidth == b.dynamicResWidth && a.dynamicResHeight == b.dynamicResHeight &&
               a.numBackBuffers == b.numBackBuffers && a.mvecDepthWidth == b.mvecDepthWidth &&
               a.mvecDepthHeight == b.mvecDepthHeight && a.colorWidth == b.colorWidth && a.colorHeight == b.colorHeight &&
               a.colorBufferFormat == b.colorBufferFormat && a.mvecBufferFormat == b.mvecBufferFormat &&
               a.depthBufferFormat == b.depthBufferFormat && a.hudLessBufferFormat == b.hudLessBufferFormat &&
               a.uiBufferFormat == b.uiBufferFormat && a.onErrorCallback == b.onErrorCallback &&
               a.bReserved15 == b.bReserved15 && a.queueParallelismMode == b.queueParallelismMode &&
               a.enableUserInterfaceRecomposition == b.enableUserInterfaceRecomposition &&
               std::bit_cast<std::uint32_t>(a.dynamicTargetFrameRate) ==
                   std::bit_cast<std::uint32_t>(b.dynamicTargetFrameRate);
    }

  public:
    static bool Known(const sl::DLSSGOptions& options)
    {
        return options.structVersion == sl::kStructVersion5 && options.structType == sl::DLSSGOptions::s_structType &&
               options.next == nullptr && !(options.flags & sl::DLSSGFlags::eRequestVRAMEstimate) &&
               (static_cast<std::uint32_t>(options.flags) & ~static_cast<std::uint32_t>(sl::DLSSGFlags::eAll)) == 0 &&
               (options.mode == sl::DLSSGMode::eOn || options.mode == sl::DLSSGMode::eDynamic) &&
               (std::bit_cast<std::uint32_t>(options.dynamicTargetFrameRate) & 0x7fffffffu) < 0x7f800000u;
    }
    void Clear()
    {
        receipt_.reset();
        idle_.reset();
    }
    bool MatchesIdle(const IdleShutdown::Context& context, std::uint32_t viewport, std::uintptr_t setter,
                     std::uintptr_t reflexSetter, std::uint64_t epoch) const
    {
        return idle_ == IdleReceipt {context, viewport, setter, reflexSetter, epoch};
    }
    void RememberIdle(const IdleShutdown::Context& context, std::uint32_t viewport, std::uintptr_t setter,
                      std::uintptr_t reflexSetter, std::uint64_t epoch)
    {
        idle_ = IdleReceipt {context, viewport, setter, reflexSetter, epoch};
    }

    bool Matches(const sl::DLSSGOptions& options, std::uint32_t viewport, std::uintptr_t setter,
                 std::uint64_t epoch, ProviderIdentity provider) const
    {
        return receipt_ && Known(options) && receipt_->viewport == viewport && receipt_->setter == setter &&
               receipt_->epoch == epoch && receipt_->provider == provider && Equal(receipt_->options, options);
    }
    void Remember(const sl::DLSSGOptions& options, std::uint32_t viewport, std::uintptr_t setter,
                  std::uint64_t epoch, ProviderIdentity provider)
    {
        receipt_ = Receipt { options, viewport, setter, epoch, provider };
    }
};
}
