#pragma once

#include <atomic>
#include <cstdint>
#include <optional>

namespace FsrProvider
{
// Read the feature being displayed, including a DX12 feature wrapped by DX11 or Vulkan.
struct PresetSource
{
    virtual std::optional<uint32_t> ConfirmedPreset() const = 0;

    template <class Feature> static std::optional<uint32_t> Read(const Feature* feature)
    {
        const auto* source = dynamic_cast<const PresetSource*>(feature);
        return source ? source->ConfirmedPreset() : std::nullopt;
    }

  protected:
    ~PresetSource() = default;
};

class PresetStatus
{
    static constexpr uint32_t Unknown = UINT32_MAX;
    const void* provider = nullptr;
    std::atomic<uint32_t> confirmed { Unknown };

  public:
    // Called at context creation, never on a preference change in the menu.
    void Reset(const void* module = nullptr)
    {
        provider = module;
        confirmed.store(Unknown, std::memory_order_relaxed);
    }

    std::optional<uint32_t> Current() const
    {
        const auto value = confirmed.load(std::memory_order_relaxed);
        if (value == Unknown)
            return std::nullopt;
        return value;
    }

    // A model can be created synchronously inside a provider dispatch. Other callbacks have
    // no reliable owning feature. A successful frame can also reuse a previously created model.
    class Dispatch
    {
        static inline thread_local Dispatch* active = nullptr;
        PresetStatus& status;
        Dispatch* previous;
        uint32_t preset = Unknown;
        bool seen = false;

      public:
        explicit Dispatch(PresetStatus& owner) : status(owner), previous(active) { active = this; }
        Dispatch(const Dispatch&) = delete;
        Dispatch& operator=(const Dispatch&) = delete;

        static void Created(const void* module, const void* context, uint32_t submitted, bool success)
        {
            if (!active || !module || module != active->status.provider)
                return;
            // Multiple calls are ambiguous, even if one succeeded. Reject unknown future IDs.
            active->preset = !active->seen && context && success && submitted <= 5 ? submitted : Unknown;
            active->seen = true;
        }

        // Only report a change on a successful model creation followed by a successful dispatch.
        std::optional<uint32_t> Finish(bool success)
        {
            active = previous;
            if (!success)
                status.confirmed.store(Unknown, std::memory_order_relaxed);
            else if (seen && status.confirmed.exchange(preset, std::memory_order_relaxed) != preset &&
                     preset != Unknown)
                return preset;
            return std::nullopt;
        }

        ~Dispatch()
        {
            if (active == this)
                Finish(false);
        }
    };
};
} // namespace FsrProvider
