#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsStore.h"
#include "../third_party/mochizuki/windows/src/core/nr_model_identity.hpp"
#include <cassert>
#include <iostream>

// Retain this workflow entry as the regression for retired model inputs. The
// former graph implementation is deleted; raw core rejection is executed by
// test_nr_model_producer_identity.py using actual constructor statements.
int main(int argc, char** argv) {
    assert(argc == 2);
    namespace fs = std::filesystem;
    using namespace mochi::settings110;
    const fs::path data = argv[1];
    fs::create_directories(data);
    for (const auto& pair : {std::pair{"experimental", "CC_SMALL_FP8"},
                            std::pair{"CC_SMALL_FP8_EXPERIMENTAL", "CC_SMALL_FP8"},
                            std::pair{"legacy_int4", "CC_SILVER_AARDWOLD"},
                            std::pair{"CC_SILVER_AARDWOLD_INT4_MIXED", "CC_SILVER_AARDWOLD"}}) {
        const std::string source = std::string("[Lemmylevni]\nSettingsSchema=110\nAdapter=compatibility\n[Network]\nModel=") + pair.first + "\n";
        const auto migrated = Migrate(source, "");
        assert(migrated.ok && migrated.changed);
        assert(Read(migrated.text, "Network", "Model") == pair.second);
        assert(!Migrate(migrated.text, "[DlssNr]\nMochizukiInt4=true\n").changed);
        const auto parsed = lemmy::Parse(lemmy::document::Lines(migrated.text));
        assert(parsed.networkChoice == (std::string(pair.second) == "CC_SMALL_FP8" ? 2u : 1u));
    }
    for (const char* model : {"CC_SMALL_FP8", "CC_SILVER_AARDWOLD", "CC_SMALL_FP8_OPTIMIZED", "CC_SILVER_AARDWOLD_OPTIMIZED"}) {
        const std::string source = std::string("[Lemmylevni]\nSettingsSchema=110\n[Network]\nModel=") + model + "\n";
        assert(Migrate(source, "[DlssNr]\nMochizukiInt4=true\nMochizukiOriginalModel=true\n").text == source);
    }
    // The historically named SHA helper still protects all official model
    // identities. It must remain usable after legacy graph removal.
    const auto path = data / "official-weight-fixture.bin";
    { std::ofstream file(path, std::ios::binary); file << "abc"; }
    nr::identity::FilePin pin(path);
    assert(pin.bytes() == 3);
    assert(pin.sha256() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    assert(!pin.protected_read()); // POSIX never claims Windows deny-write protection.
    assert(!fs::exists(data / "legacy104"));
    std::cout << "PASS retired model canonicalization, official priority, idempotence and real SHA identity without legacy assets\n";
}
