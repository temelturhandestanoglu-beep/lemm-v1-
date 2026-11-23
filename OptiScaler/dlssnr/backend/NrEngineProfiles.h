#pragma once
#include "Kind.h"
#include <array>
#include <optional>
#include <string>

namespace DlssNr::Backend::Profiles
{
struct Shared
{
    bool enabled = true, after = false, present = false;
    bool operator==(const Shared&) const = default;
};
inline int SchemaVersion(const char* raw)
{
    if (!raw) return 0; // Only an absent key is a legacy schema.
    const std::string_view value(raw);
    if (value == "0") return 0;
    if (value == "1") return 1;
    return -1; // Unknown/malformed/future schemas must never be downgraded.
}
inline constexpr bool Supported(Kind kind)
{ return kind == Kind::Mochizuki || kind == Kind::Daniel; }
inline constexpr size_t Index(Kind kind) { return kind == Kind::Daniel ? 1 : 0; }
inline constexpr std::array<std::array<const char*, 3>, 2> Keys {{
    {"MochiEnabled", "MochiApplyAfterRR", "MochiPresentWithoutUpscaler"},
    {"DanielEnabled", "DanielApplyAfterRR", "DanielPresentWithoutUpscaler"},
}};

// Only three shared host controls need profiles; the model/quality controls
// already have engine-owned keys. Never load a pending session's
// values into the live renderer. One State belongs to one Config lifetime.
class State
{
    bool initialized_ = false, supported_ = false;
    Kind running_ = Kind::Off;
    std::array<Shared, 2> stored_ {{{true, false, true}, {true, false, true}}};
public:
    template<class Read>
    std::optional<Shared> Load(Kind selected, Shared legacy, int version, Read read)
    {
        if (initialized_) return std::nullopt;
        initialized_ = true;
        running_ = selected;
        if (!Supported(selected) || (version != 0 && version != 1)) return std::nullopt;
        supported_ = true;
        std::array<bool, Keys.size()> complete {};
        for (size_t i = 0; i < stored_.size(); ++i)
        {
            const auto enabled = read(Keys[i][0]), after = read(Keys[i][1]), present = read(Keys[i][2]);
            complete[i] = enabled.has_value() && after.has_value() && present.has_value();
            if (enabled) stored_[i].enabled = *enabled;
            if (after) stored_[i].after = *after;
            if (present) stored_[i].present = *present;
        }
        const auto index = Index(selected);
        // Old/incomplete files keep the existing active controls. Complete v1
        // profiles take precedence over generic fields left by the last engine.
        if (version != 1 || !complete[index]) stored_[index] = legacy;
        return stored_[index];
    }
    template<class Write> void Save(Shared current, Write write) const
    {
        if (!supported_) return;
        auto profiles = stored_;
        profiles[Index(running_)] = current;
        for (size_t i = 0; i < profiles.size(); ++i)
        {
            write(Keys[i][0], profiles[i].enabled);
            write(Keys[i][1], profiles[i].after);
            write(Keys[i][2], profiles[i].present);
        }
    }
    bool CanSelect() const { return supported_; }
    Kind Running() const { return running_; }
};

template<class Config> bool Queue(Config& config, Kind next, bool assetsVerified, const State& state)
{
    if (!assetsVerified || !state.CanSelect() || !Supported(next)) return false;
    // RequestedKind remains frozen. These are next-launch
    // preferences and are persisted in the same atomic INI publication.
    config.NrBackend = std::string(next == Kind::Daniel ? "daniel" : "mochizuki");
    return true;
}
} // namespace DlssNr::Backend::Profiles
