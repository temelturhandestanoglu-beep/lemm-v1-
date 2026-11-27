#pragma once
#include "nr_ini_network.hpp"
#include "nr_ini_int4.hpp"
#include "mochizuki_runtime/MochizukiSettingsTransaction.h"

namespace mochi::native {
inline int document_network(const std::string& text, const std::string& override_model = {}) {
    const auto value = settings110::Read(text, "Network", "Model");
    const int model = nr::network_choice(override_model.empty() ? value.value_or("CC_SMALL_FP8") : override_model);
    if (model < 0) return model;
    const auto silver_text = settings110::Read(text, "CC_SILVER_AARDWOLD_OPTIMIZED", "Layers");
    const auto small_text = settings110::Read(text, "CC_SMALL_FP8_OPTIMIZED", "Layers");
    const int silver = silver_text ? nr::layers_value(settings110::Trim(*silver_text)) : -1;
    const int small = small_text ? nr::layers_value(settings110::Trim(*small_text)) : -1;
    return nr::network_with_levels(model, silver < 0 ? nr::kLayersDefault : silver,
                                  small < 0 ? nr::kSmallFp8LayersDefault : small);
}
// Official optimized levels and their canonical base stay in one model family.
// A missing Small model must never silently become the global Silver model (or vice versa).
template<class Available>
int family_network(int requested, const Available& available) {
    if (requested < 0 || requested >= nr::kNetworkChoices) return requested;
    if (available(requested)) return requested;
    int next = requested;
    if (next == nr::kSmallFp8OptimizedUltra) {
        next = nr::kSmallFp8OptimizedPerformance;
        if (available(next)) return next;
    }
    if (next == nr::kSmallFp8OptimizedPerformance) {
        next = nr::kSmallFp8Optimized;
        if (available(next)) return next;
    }
    if (nr::network_small_fp8_optimized(next) && available(nr::kSmallFp8)) return nr::kSmallFp8;
    if (next == nr::kSilverAardwoldOptimizedUltra) {
        next = nr::kSilverAardwoldOptimizedPerformance;
        if (available(next)) return next;
    }
    if (next == nr::kSilverAardwoldOptimizedPerformance) {
        next = nr::kSilverAardwoldOptimized;
        if (available(next)) return next;
    }
    if (next == nr::kSilverAardwoldOptimized) {
        next = nr::kSilverAardwoldOptimizedFp8;
        if (available(next)) return next;
    }
    if (nr::network_silver_aardwold_optimized(next) && available(nr::kSilverAardwold)) return nr::kSilverAardwold;
    return requested; // Keep the unavailable request visible; the caller must refuse to run it.
}
template<class Available>
int layer_network(int global, int layer, int silver_layers, int small_layers, const Available& available) {
    const int requested = layer < 0 || layer >= nr::kNetworkChoices ? global
        : nr::network_with_levels(layer, silver_layers, small_layers);
    return family_network(requested, available);
}
// This is an intent edit under the same settings mutex as the host menu. Model and
// Layers publish together, and unrelated changes are taken from the latest locked file.
// The caller notifies the owner only after this function released that mutex.
inline bool publish_network(lemmy::store::Ops& ops, int requested, std::string& error, bool& changed) {
    changed = false;
    if (requested < 0 || requested >= nr::kNetworkChoices) {
        error = "The requested native network is not a supported model.";
        return false;
    }
    return settings110::Transaction(ops, [&](const std::string& original, std::string& why)
        -> std::optional<std::string> {
        const std::string codename = nr::network_codename(requested);
        auto edited = settings110::Put(original, "Network", "Model", codename);
        if (nr::network_levelled(requested)) {
            const auto saved = settings110::Read(original, codename, "Layers");
            const auto text = saved ? settings110::Lower(settings110::Trim(*saved)) : std::string{};
            // Small Quality and Balanced are the same network. Keep a user's explicit
            // Balanced spelling when selecting that network again.
            const bool equivalent_balanced = requested == nr::kSmallFp8Optimized &&
                (text == "1" || text == "balanced");
            if (!equivalent_balanced)
                edited = settings110::Put(edited, codename, "Layers", std::to_string(nr::network_layers(requested)));
        }
        if (!settings110::ValidateEdit(original, edited, why)) return {};
        return edited;
    }, error, nullptr, &changed);
}
} // namespace mochi::native
