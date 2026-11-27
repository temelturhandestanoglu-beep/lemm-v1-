#include "OptiScaler/dlssnr/backend/MochizukiNativeNetwork.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeConfig.h"
#include <array>
#include <cassert>
#include <string>

struct Files final : lemmy::store::Ops {
    std::string text, staged;
    bool locked = false, fail_publish = false, fail_read = false;
    unsigned writes = 0;
    bool Lock() override { assert(!locked); locked = true; return true; }
    void Unlock() override { assert(locked); locked = false; }
    bool Read(std::string& result, bool& missing) override {
        assert(locked); result = text; missing = false; return !fail_read;
    }
    bool Stage(const std::string& next) override { assert(locked); staged = next; return true; }
    bool Publish() override {
        assert(locked); if (fail_publish) return false;
        text = staged; staged.clear(); ++writes; return true;
    }
    void Discard() override { staged.clear(); }
};
int main() {
    using namespace mochi::native;
    using namespace nr;
    std::array<bool, kNetworkChoices> available{};
    auto can = [&](int n) { assert(n >= 0 && n < kNetworkChoices); return available[n]; };
    available[kSilverAardwold] = true;
    // An unavailable explicit Small layer never becomes the available global Silver model.
    assert(layer_network(kSilverAardwold, kSmallFp8, kLayersUltra, kLayersQuality, can) == kSmallFp8);
    assert(family_network(kSmallFp8, can) == kSmallFp8);
    // Official optimized-level reductions remain in the requested model family.
    available[kSmallFp8OptimizedPerformance] = true;
    assert(layer_network(kSilverAardwold, kSmallFp8Optimized, kLayersUltra, kLayersUltra, can)
        == kSmallFp8OptimizedPerformance);
    available[kSmallFp8OptimizedPerformance] = false;
    available[kSmallFp8] = true;
    assert(family_network(kSmallFp8OptimizedUltra, can) == kSmallFp8);
    available[kSilverAardwoldOptimized] = true;
    assert(family_network(kSilverAardwoldOptimizedUltra, can) == kSilverAardwoldOptimized);
    assert(layer_network(kSmallFp8, -1, kLayersUltra, kLayersQuality, can) == kSmallFp8);

    Files file;
    file.text = "\xEF\xBB\xBF[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=native\r\n"
        "[Network]\r\nModel=CC_SMALL_FP8 ; model note\r\n[Future]\nKeep=external\n"
        "[CC_SMALL_FP8_OPTIMIZED]\r\nLayers=1 ; balanced stays equivalent\r\n"
        "[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=0 ; quality note\n";
    const auto original = file.text;
    std::string error;
    AcceptedConfig snapshot;
    assert(!snapshot.capture());
    assert(snapshot.accept(original.data(), original.size(), error));
    const auto old_reader = snapshot.capture();
    assert(old_reader && *old_reader == original);
    auto caller_buffer = original;
    assert(snapshot.accept(caller_buffer.data(), caller_buffer.size(), error));
    caller_buffer.assign("external edit after validation");
    assert(*snapshot.capture() == original); // No borrowed host bytes or reread of a mutable file.
    const std::string binary_document("abc\0def", 7);
    assert(!snapshot.accept(binary_document.data(), binary_document.size(), error));
    assert(*snapshot.capture() == original);
    bool changed = false;
    assert(publish_network(file, kSilverAardwoldOptimizedUltra, error, changed));
    assert(changed && file.writes == 1 && !file.locked);
    assert(mochi::settings110::Read(file.text, "Network", "Model") == "CC_SILVER_AARDWOLD_OPTIMIZED");
    assert(mochi::settings110::Read(file.text, "CC_SILVER_AARDWOLD_OPTIMIZED", "Layers") == "3");
    assert(file.text.find("; model note\r\n") != std::string::npos);
    assert(file.text.find("; quality note\n") != std::string::npos);
    assert(file.text.find("[Future]\nKeep=external\n") != std::string::npos);
    assert(file.text.compare(0, 3, "\xEF\xBB\xBF") == 0);
    const auto committed = file.text;
    assert(*snapshot.capture() == original); // Publishing a request is not acceptance into the current epoch.
    assert(snapshot.accept(committed.data(), committed.size(), error));
    assert(*snapshot.capture() == committed && *old_reader == original);
    assert(publish_network(file, kSilverAardwoldOptimizedUltra, error, changed));
    assert(!changed && file.writes == 1 && file.text == committed);
    file.fail_publish = true;
    assert(!publish_network(file, kSmallFp8OptimizedPerformance, error, changed));
    assert(!changed && file.text == committed && file.staged.empty() && !file.locked);
    file.fail_publish = false;
    // The edit applies to the latest locked document, preserving a concurrent writer's unrelated change.
    file.text += "[Another]\nNewSetting=retained\n";
    assert(publish_network(file, kSmallFp8Optimized, error, changed));
    assert(file.text.find("NewSetting=retained") != std::string::npos);
    assert(mochi::settings110::Read(file.text, "CC_SMALL_FP8_OPTIMIZED", "Layers") == "1");
    file.fail_read = true;
    const auto before_failure = file.text;
    assert(!publish_network(file, kSmallFp8, error, changed));
    assert(file.text == before_failure && !changed && !file.locked);
    file.fail_read = false;
    assert(!publish_network(file, -1, error, changed));
    assert(file.text == before_failure && !changed);
    const unsigned writes_before_env = file.writes;
    assert(publish_environment(file, "", error, changed));
    assert(!changed && file.text == before_failure && file.writes == writes_before_env);
    assert(publish_environment(file, "UNRECOGNIZED_MODEL", error, changed));
    assert(!changed && file.text == before_failure && file.writes == writes_before_env);
    // The model's level is resolved from the document read under the transaction lock,
    // including edits made before this intent was processed by the coordinator.
    file.text = mochi::settings110::Put(file.text, "CC_SILVER_AARDWOLD_OPTIMIZED", "Layers", "performance");
    assert(publish_environment(file, "CC_SILVER_AARDWOLD_OPTIMIZED", error, changed));
    assert(changed && document_network(file.text) == kSilverAardwoldOptimizedPerformance);
    assert(mochi::settings110::Read(file.text, "CC_SILVER_AARDWOLD_OPTIMIZED", "Layers") == "performance");
    assert(file.writes == writes_before_env + 1 && !file.locked);
    const auto environment_published = file.text;
    assert(publish_environment(file, "CC_SILVER_AARDWOLD_OPTIMIZED", error, changed));
    assert(!changed && file.text == environment_published && file.writes == writes_before_env + 1);
    file.fail_publish = true;
    assert(!publish_environment(file, "CC_SMALL_FP8", error, changed));
    assert(!changed && file.text == environment_published && file.staged.empty() && !file.locked);
    file.fail_publish = false;
    assert(original != committed);
}
