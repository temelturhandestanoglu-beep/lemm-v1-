#include <framegen/nvngx/DanielSharedSettings.h>
#include <framegen/nvngx/DanielHostContract.h>
#include <framegen/nvngx/DanielRuntimePaths.h>
#include <cassert>
#include <fstream>
#include <iostream>
#include <limits>
using namespace DanielRuntime::Shared;
namespace fs = std::filesystem;
int main(int argc, char** argv)
{
    auto nrOnly = Enable({true, false}, true, true, false);
    assert(nrOnly.nr && !nrOnly.fg); // Missing FG must never block verified NR.
    auto fgOnly = Enable({false, true}, true, false, true);
    assert(!fgOnly.nr && fgOnly.fg);
    auto both = Enable({true, true}, true, true, true);
    assert(both.nr && both.fg);
    auto missingNr = Enable({true, true}, true, false, true);
    assert(!missingNr.nr && missingNr.fg);
    auto oldHost = Enable({true, true}, false, true, true);
    assert(!oldHost.nr && oldHost.fg);
    assert(!Enable({false, false}, true, true, true).nr);
    auto settings = GameSettings(nrOnly, {});
    assert(settings.find("[Enhancement]\r\nProvider=DLSS-NR\r\nPosition=Pre-upscale") != settings.npos);
    assert(settings.find("[FrameGeneration]\r\nProvider=Passthrough") != settings.npos);
    assert(settings.find("Model=Auto\r\nQuality=Fast\r\nPasses=1\r\nStructureIntensity=1\r\nToneIntensity=0") != settings.npos);
    assert(GameSettings(fgOnly, {}) == DanielRuntime::Contract::kGameSettings);
    auto normalized = Normalize({9, "SUPERFAST", -1, 4});
    assert(normalized.passes == 3 && normalized.quality == "superfast" && normalized.structure == 0 && normalized.tone == 2);
    normalized = Normalize({0, "unknown", std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::infinity()});
    assert(normalized.passes == 1 && normalized.quality == "fast" && normalized.structure == 1 && normalized.tone == 0);
    assert(GameSettings(both, {2, "reference", .5f, .25f}).find("Quality=Reference\r\nPasses=2\r\nStructureIntensity=0.5\r\nToneIntensity=0.25") != settings.npos);

    assert(argc == 2);
    const auto root = fs::absolute(argv[1]); fs::remove_all(root); fs::create_directories(root);
    using namespace DanielRuntime::Paths;
    auto touch=[](const fs::path& p){fs::create_directories(p.parent_path());std::ofstream(p) << "fixture";};
    Sources source; source.modDirectory=root/"mod"; source.registryStore=root/"registry";
    source.registryRuntime=root/"registry-runtime";
    touch(source.registryRuntime/"neuralhub_host.dll");
    const auto local=source.modDirectory/"DanielMFG/data", remote=source.registryStore/"data";
    touch(local/"nr.daniel");touch(remote/"fg.daniel");
    auto read=[](const fs::path& data, Slot slot)->std::optional<ModelRecord>{
        const auto name=slot==Slot::Nr?"nr.daniel":"fg.daniel";
        return HasFile(data/name)?std::optional<ModelRecord>{{name,std::string(64,'a')}}:std::nullopt;
    };
    auto binding=DiscoverShared(source,read,true,true);
    assert(binding && binding->dataDirectory==local && binding->nr && !binding->fg);
    binding=DiscoverShared(source,read,false,true);
    assert(binding && binding->dataDirectory==remote && !binding->nr && binding->fg);
    source.explicitData=local;
    binding=DiscoverShared(source,read,false,true);
    assert(binding && binding->dataDirectory==local && !binding->fg); // Explicit never falls through.
    touch(local/"fg.daniel");
    binding=DiscoverShared(source,read,true,true);
    assert(binding && binding->nr && binding->fg);
    fs::remove(local/"nr.daniel");
    binding=DiscoverShared(source,read,true,true);
    assert(binding && !binding->nr && binding->fg);
    source.explicitData.reset();
    source.legacyLibraryDirectory = root/"old-lib";
    const auto oldData = source.legacyLibraryDirectory/"DanielMFG/data";
    touch(oldData/"nr.daniel");
    binding=DiscoverShared(source,read,true,false);
    assert(binding && binding->dataDirectory==oldData && binding->nr && !binding->fg);
    assert(binding->storeDirectory==source.modDirectory/"DanielMFG/store");
    source.explicitRuntime=root/"missing-runtime";
    assert(!DiscoverShared(source,read,true,true));
    fs::remove_all(root);
    std::cout << "PASS independent NR/FG enablement\n";
}
