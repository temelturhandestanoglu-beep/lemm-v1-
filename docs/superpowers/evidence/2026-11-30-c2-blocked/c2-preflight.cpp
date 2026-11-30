#include <concepts>
#include <cstdint>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include "telemetry/MfgTelemetry.h"

// Exact production configuration type; platform-only Config includes omitted.
enum HasDefaultValue
{
    WithDefault,
    NoDefault,
    SoftDefault // Change always gets saved to the config
};

template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional : public std::optional<T>
{
  private:
    T _defaultValue;
    std::optional<T> _configIni;
    bool _volatile;

  public:
    CustomOptional(T defaultValue)
        requires(defaultState != NoDefault)
        : std::optional<T>(), _defaultValue(std::move(defaultValue)), _configIni(std::nullopt), _volatile(false)
    {
    }

    CustomOptional()
        requires(defaultState == NoDefault)
        : std::optional<T>(), _defaultValue(T {}), _configIni(std::nullopt), _volatile(false)
    {
    }

    // Prevents a change from being saved to ini
    constexpr void set_volatile_value(const T& value)
    {
        if (!_volatile)
        { // make sure the previously set value is saved
            if (this->has_value())
                _configIni = this->value();
            else
                _configIni = std::nullopt;
        }
        _volatile = true;
        std::optional<T>::operator=(value);
    }

    constexpr bool has_volatile_value() const noexcept { return _volatile; }

    // Persist a next-launch preference without changing the running pipeline.
    constexpr void queue_for_restart(const T& value)
        requires(defaultState != NoDefault)
    {
        const T running = value_or_default();
        *this = value;
        set_volatile_value(running);
    }

    // Use this when first setting a CustomOptional
    constexpr void set_from_config(const std::optional<T>& opt)
    {
        if (!this->has_value())
        {
            _configIni = opt;
            std::optional<T>::operator=(opt);
        }
    }

    constexpr CustomOptional& operator=(const T& value)
    {
        _volatile = false;
        std::optional<T>::operator=(value);
        return *this;
    }

    constexpr CustomOptional& operator=(T&& value)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(value));
        return *this;
    }

    constexpr CustomOptional& operator=(const std::optional<T>& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(opt);
        return *this;
    }

    constexpr CustomOptional& operator=(std::optional<T>&& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(opt));
        return *this;
    }

    // Needed for string literals for some reason
    constexpr CustomOptional& operator=(const char* value)
        requires std::same_as<T, std::string>
    {
        _volatile = false;
        std::optional<T>::operator=(T(value));
        return *this;
    }

    constexpr T value_or_default() const&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? this->value() : _defaultValue;
    }

    constexpr T value_or_default() &&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? std::move(this->value()) : std::move(_defaultValue);
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
        {
            if (_configIni != _defaultValue)
                return _configIni;

            return std::nullopt;
        }

        if (!this->has_value() || *this == _defaultValue)
            return std::nullopt;

        return this->value();
    }

    // For a key a game quirk may change: what the player set is written even when it is the default, so a quirk
    // that acts only on auto does not undo it; a quirk's own value, or none, is written as auto.
    constexpr std::optional<T> value_as_chosen()
    {
        if (_volatile)
            return _configIni;

        return *this;
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState != WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }

    constexpr T value_for_config_or(T other)
    {
        auto option = value_for_config();

        if (option.has_value())
            return option.value();
        else
            return other;
    }

    // Like value_for_config(), but keeps an explicit value that happens to equal
    // the class default - "unset" stays a distinct state.
    constexpr std::optional<T> value_for_config_ignore_default()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }
};



struct ConfigFragment {
    CustomOptional<bool> MfgTelemetryEnabled { false };
};

namespace ImGui {
unsigned checkboxCalls = 0;
bool Checkbox(const char* label, bool*) {
    if (std::string(label) != "Telemetriyi etkinleştir##LemmyTelemetry")
        throw std::runtime_error("unexpected checkbox boundary");
    ++checkboxCalls;
    return false; // No user toggle after the measurement-start click.
}
}

bool ExistingMenuSwitch(bool& enabled) {
    using namespace Lemmylevni::Telemetry;
    const bool changed = ImGui::Checkbox("Telemetriyi etkinleştir##LemmyTelemetry", &enabled);
    SetEnabled(enabled);

    return changed;
}

int main() {
    namespace T = Lemmylevni::Telemetry;
    ConfigFragment config;
    struct { ConfigFragment* config; } ctx{&config};
    const bool previousTelemetry = config.MfgTelemetryEnabled.value_or_default();
    T::SetEnabled(previousTelemetry);

    // Literal telemetry action specified for C2 Start. No new Measure code exists.
    T::SetEnabled(true);
    const bool afterStart = T::For(T::Route::Native).Enabled();

    // Actual menu configuration read followed by its actual switch statements.
            bool enabled = ctx.config->MfgTelemetryEnabled.value_or_default();
    const bool menuReadValue = enabled;
    const bool menuChanged = ExistingMenuSwitch(enabled);
    const bool afterMenu = T::For(T::Route::Native).Enabled();

    // Independent second reproduction: accepted real Recorder events, then the
    // specified restore-before-summary-read ordering with the default false.
    T::SetEnabled(true);
    auto& recorder = T::For(T::Route::Native);
    constexpr std::uintptr_t context = 0xc2114;
    recorder.SetContext(context);
    recorder.SetCounts(context, 2, 2, 2);
    recorder.Present(context, 100.0, true, true, 2, true, true, 0);
    recorder.Present(context, 250.0, true, true, 2, true, true, 0);
    const auto beforeRestore = recorder.Read(250.0);
    T::SetEnabled(previousTelemetry);
    const auto afterRestore = recorder.Read(250.0);
    // A re-enabled read proves Clear erased events, rather than merely hiding them.
    T::SetEnabled(true);
    const auto afterReenable = recorder.Read(250.0);
    T::SetEnabled(previousTelemetry);

    const bool menuConflict = !previousTelemetry && afterStart && !menuReadValue &&
        !menuChanged && ImGui::checkboxCalls == 1 && !afterMenu;
    const bool restoreConflict = beforeRestore.enabled && beforeRestore.sampleCount == 2 &&
        beforeRestore.gameFps.known && beforeRestore.sdkQueuedRatio.known &&
        !afterRestore.enabled && afterRestore.sampleCount == 0 && !afterRestore.gameFps.known &&
        afterReenable.enabled && afterReenable.sampleCount == 0;
    std::cout << std::boolalpha
        << "{\n  \"default_config_enabled\": " << previousTelemetry
        << ",\n  \"menu_conflict\": {\"after_spec_start\": " << afterStart
        << ", \"production_menu_read\": " << menuReadValue
        << ", \"checkbox_calls\": " << ImGui::checkboxCalls
        << ", \"checkbox_changed\": " << menuChanged
        << ", \"after_existing_menu\": " << afterMenu
        << ", \"reproduced\": " << menuConflict << "},\n"
        << "  \"finish_restore_conflict\": {\"before_enabled\": " << beforeRestore.enabled
        << ", \"sample_count_before\": " << beforeRestore.sampleCount
        << ", \"game_fps_known_before\": " << beforeRestore.gameFps.known
        << ", \"game_fps_before\": " << beforeRestore.gameFps.value
        << ", \"sdk_ratio_known_before\": " << beforeRestore.sdkQueuedRatio.known
        << ", \"sdk_ratio_before\": " << beforeRestore.sdkQueuedRatio.value
        << ", \"after_enabled\": " << afterRestore.enabled
        << ", \"sample_count_after\": " << afterRestore.sampleCount
        << ", \"game_fps_known_after\": " << afterRestore.gameFps.known
        << ", \"sample_count_after_reenable\": " << afterReenable.sampleCount
        << ", \"reproduced\": " << restoreConflict << "},\n"
        << "  \"both_conflicts_reproduced\": " << (menuConflict && restoreConflict) << "\n}\n";
    return menuConflict && restoreConflict ? 0 : 1;
}
