#pragma once

#include <atomic>
#include <cstdint>
#include <mutex>
#include <optional>

namespace FsrFramePacingTuning
{
struct Settings
{
    bool enabled;
    float safetyMarginInMs;
    float varianceFactor;
    bool allowHybridSpin;
    uint32_t hybridSpinTime;
    bool allowWaitForSingleObjectOnFence;
};

template <typename ConfigType>
Settings ReadSettings(const ConfigType& config)
{
    return { config.FGFramePacingTuning.value_or_default(),
             config.FGFPTSafetyMarginInMs.value_or_default(),
             config.FGFPTVarianceFactor.value_or_default(),
             config.FGFPTAllowHybridSpin.value_or_default(),
             static_cast<uint32_t>(config.FGFPTHybridSpinTime.value_or_default()),
             config.FGFPTAllowWaitForSingleObjectOnFence.value_or_default() };
}

namespace Detail
{
inline std::mutex commandMutex;
// Settled swapchains only read the generation. Copying the payload takes the lock.
inline std::atomic<uint64_t> commandGeneration { 0 };
inline Settings submittedSettings {};

struct Command
{
    uint64_t generation;
    Settings settings;
};

inline Command ReadCommand()
{
    const std::scoped_lock lock(commandMutex);
    return { commandGeneration.load(std::memory_order_relaxed), submittedSettings };
}
} // namespace Detail

inline void Publish(const Settings& settings)
{
    const std::scoped_lock lock(Detail::commandMutex);
    Detail::submittedSettings = settings;
    Detail::commandGeneration.fetch_add(1, std::memory_order_release);
}

// The adapter owns this state under its existing swapchain ownership rules.
class SwapchainState
{
  public:
    void Reset()
    {
        ++_lifetime;
        _observedGeneration.reset();
        _pending = false;
        _customApplied = false;
        _configuring = false;
    }

    bool NeedsUpdate() const
    {
        return !_configuring &&
               (_pending || _observedGeneration != Detail::commandGeneration.load(std::memory_order_acquire));
    }

    template <typename ConfigType, typename ConfigureSdk>
    void Configure(const ConfigType& config, bool supported, ConfigureSdk configureSdk)
    {
        if (!NeedsUpdate())
            return;

        if (_observedGeneration != Detail::commandGeneration.load(std::memory_order_acquire))
        {
            const auto command = Detail::ReadCommand();
            _observedGeneration = command.generation;
            // Before the first explicit submission, initialize from the stored configuration.
            _pendingSettings = command.generation == 0 ? ReadSettings(config) : command.settings;
            _pending = true;
        }

        if (!_pendingSettings.enabled && !_customApplied)
        {
            _pending = false;
            return;
        }
        if (!supported)
            return;

        const auto lifetime = _lifetime;
        const auto settings = _pendingSettings;
        _configuring = true;
        const bool accepted = configureSdk(settings);
        // A reentrant swapchain replacement can reuse the handle.
        if (_lifetime != lifetime)
            return;

        _configuring = false;
        if (accepted)
        {
            _customApplied = settings.enabled;
            _pending = false;
        }
    }

  private:
    std::optional<uint64_t> _observedGeneration;
    Settings _pendingSettings {};
    uint64_t _lifetime = 0;
    bool _pending = false;
    bool _customApplied = false;
    bool _configuring = false;
};
} // namespace FsrFramePacingTuning
