#pragma once
#include "LemmylevniControls.h"
#include "mochizuki_runtime/LemmylevniSettingsStore.h"
#include <optional>
#include <sstream>
#include <iomanip>
#include <locale>

namespace DlssNr::LemmylevniControls {
inline Options ReadOptions(const std::string& text)
{
    const auto parsed = lemmy::Parse(lemmy::document::Lines(text));
    Options options; options.model = parsed.model; options.fast = parsed.fast; options.warmup = parsed.warmup;
    options.interleaved = parsed.interleaved; options.interleavedPreset = parsed.interleavedPreset;
    options.optimizedWanted = parsed.optimizedWanted;
    return options;
}
inline std::optional<std::vector<std::pair<std::string, std::string>>>
Updates(const Options& options, const Options* baseline)
{
    if (options.model < 0 || options.model > 3 ||
        (options.fast.method != nr::fast::kExtrapolation && options.fast.method != nr::fast::kEditStrength && options.fast.method != nr::fast::kNeuralDetail) ||
        (options.fast.method == nr::fast::kNeuralDetail && !std::isfinite(options.fast.detail_strength)) || !std::isfinite(options.fast.passes) || !std::isfinite(options.fast.edit_strength) ||
        !std::isfinite(options.fast.halo_guard) || !std::isfinite(options.fast.glow_guard)) return std::nullopt;
    std::vector<std::pair<std::string, std::string>> changes;
    auto add = [&](const char* key, std::string value, bool changed) {
        if (!baseline || changed) changes.emplace_back(key, std::move(value));
    };
    auto number = [](float value) { std::ostringstream s; s.imbue(std::locale::classic());
        s << std::fixed << std::setprecision(3) << value; return s.str(); };
    const Options before = baseline ? *baseline : Options {};
    static constexpr const char* models[] = { "CC_SMALL_FP8", "CC_SMALL_FP8_EXPERIMENTAL",
                                            "CC_SILVER_AARDWOLD", "CC_SILVER_AARDWOLD" };
    const bool modelChanged = options.model != before.model;
    add("Model", models[options.model], modelChanged);
    // Canonical Model names do not carry an Optimized alias's implicit preference.
    add("Optimized", options.optimizedWanted ? "1" : "0", modelChanged || options.optimizedWanted != before.optimizedWanted);
    add("Fast Passes", options.fast.on ? "1" : "0", options.fast.on != before.fast.on);
    const bool detail = options.fast.method == nr::fast::kNeuralDetail;
    const bool methodChanged = options.fast.method != before.fast.method;
    add("Fast Method", detail ? "neural detail" : options.fast.method == nr::fast::kEditStrength ? "edit strength" : "extrapolation",
        options.fast.method != before.fast.method);
    add("Fast Edit Strength", number(std::clamp(options.fast.edit_strength, 0.f, 4.f)),
        options.fast.edit_strength != before.fast.edit_strength);
    // One atomic document update. Old parsers treat unknown methods as extrapolation;
    // neutralise that wire value while retaining the user's ordinary Fast preference.
    add("Fast Strength", number(detail ? 1.f : std::clamp(options.fast.passes, 1.f, 8.f)),
        methodChanged || options.fast.passes != before.fast.passes);
    if (detail) {
        add("Fast Saved Strength", number(std::clamp(options.fast.passes, 1.f, 8.f)),
            methodChanged || options.fast.passes != before.fast.passes);
        add("Fast Detail Strength", number(std::clamp(options.fast.detail_strength, 0.f, 1.f)),
            methodChanged || options.fast.detail_strength != before.fast.detail_strength);
    }
    add("Fast Match Passes", options.fast.match ? "1" : "0", options.fast.match != before.fast.match);
    add("Halo Guard", number(std::clamp(options.fast.halo_guard, 0.f, 1.f)), options.fast.halo_guard != before.fast.halo_guard);
    add("Glow Guard", number(std::clamp(options.fast.glow_guard, 0.f, 1.f)), options.fast.glow_guard != before.fast.glow_guard);
    add("Reset Warm-up", std::to_string(std::clamp(options.warmup, 0, 8)), options.warmup != before.warmup);
    const int interleaved = options.interleaved >= 2 ? std::min(options.interleaved, 8) : 0;
    add("Interleaved Passes", std::to_string(interleaved), interleaved != before.interleaved);
    add("Interleaved Preset", options.interleavedPreset == 2 ? "2" : "1", options.interleavedPreset != before.interleavedPreset);
    return changes;
}
} // namespace DlssNr::LemmylevniControls
