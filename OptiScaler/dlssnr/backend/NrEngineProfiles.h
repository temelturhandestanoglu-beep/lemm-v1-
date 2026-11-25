#pragma once
#include "Kind.h"
#include <array>
#include <optional>
#include <string>
#include <mutex>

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
// already have engine-owned keys. Generic controls edit the requested engine;
// rendering owners obtain a snapshot for their actual engine. One State belongs
// to one Config lifetime.
class State
{
    mutable std::mutex mutex_;
    bool initialized_ = false, supported_ = false;
    Kind running_ = Kind::Off;
    std::array<Shared, 2> stored_ {{{true, false, true}, {true, false, true}}};
public:
    template<class Read>
    std::optional<Shared> Load(Kind selected, Shared legacy, int version, Read read)
    {
        std::lock_guard lock(mutex_);
        if (initialized_) return std::nullopt;
        initialized_ = true;
        running_ = selected;
        if (version != 0 && version != 1) return std::nullopt;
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
        if (!Supported(selected)) return Shared{false,legacy.after,legacy.present};
        const auto index = Index(selected);
        // Old/incomplete files keep the existing active controls. Complete v1
        // profiles take precedence over generic fields left by the last engine.
        if (version != 1 || !complete[index]) stored_[index] = legacy;
        return stored_[index];
    }
    template<class Write> void Save(Shared current, Write write) const
    {
        std::lock_guard lock(mutex_);
        if (!supported_) return;
        auto profiles = stored_;
        if (Supported(running_)) profiles[Index(running_)] = current;
        for (size_t i = 0; i < profiles.size(); ++i)
        {
            write(Keys[i][0], profiles[i].enabled);
            write(Keys[i][1], profiles[i].after);
            write(Keys[i][2], profiles[i].present);
        }
    }
    Shared Snapshot(Kind kind, Shared current) const
    {
        std::lock_guard lock(mutex_);
        return !Supported(kind) ? Shared{false,false,false} :
            kind == running_ ? current : stored_[Index(kind)];
    }
    // Move the editor to a requested profile. This is not runtime acceptance.
    // Owners still on the old engine read its saved snapshot. Off never writes
    // either engine's profile.
    Shared Accept(Kind next, Shared current)
    {
        std::lock_guard lock(mutex_);
        if (!supported_ || next == running_) return current;
        if (Supported(running_)) stored_[Index(running_)] = current;
        running_ = next;
        return Supported(next) ? stored_[Index(next)] : Shared{false,current.after,current.present};
    }
    bool CanSelect() const { std::lock_guard lock(mutex_); return supported_; }
    Kind Running() const { std::lock_guard lock(mutex_); return running_; }
};

template<class Config> bool Queue(Config& config, Kind next, bool assetsVerified, const State& state)
{
    if (!state.CanSelect() || (next != Kind::Off && (!assetsVerified || !Supported(next)))) return false;
    // The live request and the next launch share one persisted preference.
    // Each rendering owner accepts it only after preparation and retirement.
    config.NrBackend = std::string(next == Kind::Daniel ? "daniel" : next == Kind::Mochizuki ? "mochizuki" : "off");
    return true;
}
} // namespace DlssNr::Backend::Profiles
