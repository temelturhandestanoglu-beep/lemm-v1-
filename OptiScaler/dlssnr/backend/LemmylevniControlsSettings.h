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
    options.networkChoice=parsed.networkChoice;options.optimizedLayers=parsed.optimizedLayers;
    options.officialModelExplicit=parsed.officialModelExplicit;
    return options;
}
inline std::optional<std::vector<std::pair<std::string, std::string>>>
Updates(const Options& options, const Options* baseline)
{
    if (options.model < 0 || options.model > 3 ||
        (options.fast.method != nr::lemmy_fast::kExtrapolation && options.fast.method != nr::lemmy_fast::kEditStrength && options.fast.method != nr::lemmy_fast::kNeuralDetail) ||
        (options.fast.method == nr::lemmy_fast::kNeuralDetail && !mochi::settings110::Finite(options.fast.detail_strength)) || !mochi::settings110::Finite(options.fast.passes) || !mochi::settings110::Finite(options.fast.edit_strength) ||
        !mochi::settings110::Finite(options.fast.halo_guard) || !mochi::settings110::Finite(options.fast.glow_guard)) return std::nullopt;
    std::vector<std::pair<std::string, std::string>> changes;
    auto add = [&](const char* key, std::string value, bool changed) {
        if (!baseline || changed) changes.emplace_back(key, std::move(value));
    };
    auto number = [](float value) { std::ostringstream s; s.imbue(std::locale::classic());
        s << std::fixed << std::setprecision(3) << value; return s.str(); };
    const Options before = baseline ? *baseline : Options {};
    static constexpr const char* models[] = { "CC_SMALL_FP8", "CC_SMALL_FP8",
                                            "CC_SILVER_AARDWOLD", "CC_SILVER_AARDWOLD" };
    const auto modelName=[&](const Options& value){return value.model==0&&value.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED?
        "CC_SMALL_FP8_OPTIMIZED":models[value.model];};
    const bool modelChanged = options.model != before.model||std::string_view(modelName(options))!=modelName(before);
    add("Model", modelName(options), modelChanged);
    // Canonical Model names do not carry an Optimized alias's implicit preference.
    add("Optimized", options.model!=3&&options.optimizedWanted ? "1" : "0", modelChanged || options.optimizedWanted != before.optimizedWanted);
    add("Fast Passes", options.fast.on ? "1" : "0", options.fast.on != before.fast.on);
    const bool detail = options.fast.method == nr::lemmy_fast::kNeuralDetail;
    const bool methodChanged = options.fast.method != before.fast.method;
    add("Fast Method", detail ? "neural detail" : options.fast.method == nr::lemmy_fast::kEditStrength ? "edit strength" : "extrapolation",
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
inline std::optional<std::string> CompatibilityDocument(const std::string& original,const Options& options,
                                                       const Options* baseline)
{
    const auto updates=Updates(options,baseline);if(!updates)return {};
    auto text=lemmy::document::Update(original,*updates);
    using namespace mochi::settings110;
    if(mochi::settings110::Read(text,"Lemmylevni","SettingsSchema").value_or("")!="110")return mochi::settings110::RetireLegacyModels(text);
    const auto put=[&](const char* section,const char* key,const std::string& value){text=Put(text,section,key,value);};
    const bool modelChanged=!baseline||options.model!=baseline->model||
        (options.model==0&&(options.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED)!=
         (baseline->networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED));
    if(modelChanged||options.optimizedWanted!=baseline->optimizedWanted){
        const char* models[]={"CC_SMALL_FP8","CC_SMALL_FP8","CC_SILVER_AARDWOLD","CC_SILVER_AARDWOLD"};
        put("Network","Model",options.model==2&&options.optimizedWanted?"CC_SILVER_AARDWOLD_OPTIMIZED":
            options.model==0&&options.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED?"CC_SMALL_FP8_OPTIMIZED":models[options.model]);
        put("Lemmylevni","CompatibilityModel","");
        // An inherited old Optimized selection means Quality. A complete modern
        // settings snapshot already owns an explicit official level; retain it.
        if(options.model==2&&options.optimizedWanted)
            put("CC_SILVER_AARDWOLD_OPTIMIZED","Layers",std::to_string(options.optimizedLayers<=3?options.optimizedLayers:
                Layers(mochi::settings110::Read(original,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers").value_or(""),0)));
    }
    const bool neural=options.fast.method==nr::lemmy_fast::kNeuralDetail;
    put("Lemmylevni","CompatibilityFast",neural?"neural detail":"");
    const bool interleaved=options.interleaved>=2;
    put("RenoDX","NRPassesMode",interleaved||(options.fast.on&&!neural)?"fast":"legacy");
    put("RenoDX","NRFastMethod",interleaved?"0":options.fast.method==nr::lemmy_fast::kEditStrength?"4":"1");
    put("RenoDX","NRFastExtrapolationPasses",Text(std::clamp(options.fast.passes,1.f,8.f)));
    put("RenoDX","NRFastEditStrength",Text(std::clamp(options.fast.edit_strength,0.f,4.f)));
    put("RenoDX","NRFastInterleavedPasses",std::to_string(interleaved?std::min(options.interleaved,8):3));
    put("RenoDX","NRFastInterleavedPreset",options.interleavedPreset==2?"2":"1");
    return RetireLegacyModels(text);
}
} // namespace DlssNr::LemmylevniControls
