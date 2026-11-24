#include <framegen/nvngx/DanielRuntimePaths.h>
#include <cassert>
#include <fstream>
#include <iostream>
#include <map>

namespace fs = std::filesystem;
using namespace DanielRuntime::Paths;

int main(int argc, char** argv)
{
    assert(argc == 3);
    const std::string name = argv[1];
    const auto root = fs::absolute(argv[2]);
    fs::remove_all(root);
    auto touch = [](const fs::path& p) {
        fs::create_directories(p.parent_path());
        std::ofstream(p, std::ios::binary) << "model-fixture";
    };
    Sources source;
    source.modDirectory = root / (name == "x86" ? "game/OptiScaler64" : "game");
    source.legacyLibraryDirectory = source.modDirectory / "OptiScaler";
    source.registryRuntime = root / "installed/runtime";
    source.registryStore = root / "installed/store";
    touch(source.registryRuntime / "neuralhub_host.dll");
    const auto local = source.modDirectory / "DanielMFG/data";
    const auto legacy = source.legacyLibraryDirectory / "DanielMFG/data";
    const auto registry = source.registryStore / "data";
    const auto managed = source.modDirectory / "OptiScaler/DanielMFG/lemmylevni-data";
    std::map<std::pair<fs::path, Slot>, ModelRecord> records;
    auto add = [&](const fs::path& data, Slot slot, char hash) {
        const auto file = slot == Slot::Nr ? "nr.dll" : "fg.dll";
        touch(data / file);
        records[{data, slot}] = {file, std::string(64, hash)};
    };
    auto read = [&](const fs::path& data, Slot slot)->std::optional<ModelRecord> {
        auto found = records.find({data, slot});
        return found == records.end() ? std::nullopt : std::optional{found->second};
    };
    add(managed, Slot::Nr, 'a');
    add(managed, Slot::Fg, 'b');
    bool wantNr = true, wantFg = false;
    fs::path expected = managed;
    bool nr = true, fg = true;
    if (name == "fresh" || name == "x86") {
        // KUR alone supplied the model index; no separately imported user store exists.
    } else if (name == "custom-main-library") {
        source.legacyLibraryDirectory = root / "custom-library";
    } else if (name == "complete-local") {
        add(local, Slot::Nr, 'c'); add(local, Slot::Fg, 'd');
        wantFg = true; expected = local;
    } else if (name == "complete-registry") {
        add(registry, Slot::Nr, 'c'); add(registry, Slot::Fg, 'd');
        wantFg = true; expected = registry;
    } else if (name == "augment-fg" || name == "changed-fg") {
        add(local, Slot::Fg, name == "changed-fg" ? 'c' : 'b');
        wantFg = true;
        if (name == "changed-fg") { expected = local; nr = false; }
    } else if (name == "augment-nr" || name == "changed-nr") {
        add(local, Slot::Nr, name == "changed-nr" ? 'c' : 'a');
        wantFg = true;
        if (name == "changed-nr") { expected = local; fg = false; }
    } else if (name == "fg-only-keeps-store") {
        add(registry, Slot::Fg, 'd'); wantNr = false; wantFg = true;
        expected = registry; nr = false;
    } else if (name == "managed-missing-requested") {
        add(local, Slot::Fg, 'b'); records.erase({managed, Slot::Fg});
        wantFg = true; expected = local; nr = false;
    } else if (name == "explicit-partial" || name == "explicit-empty") {
        source.explicitData = local;
        if (name == "explicit-partial") add(local, Slot::Fg, 'b');
        wantFg = true; expected = local; nr = false; fg = name == "explicit-partial";
    } else if (name == "managed-link-escape") {
        fs::remove(managed / "nr.dll"); touch(root / "outside.dll");
        fs::create_symlink(root / "outside.dll", managed / "nr.dll");
        expected = registry; nr = false; fg = false;
    } else {
        std::cerr << "unknown case\n"; return 2;
    }
    const auto binding = DiscoverShared(source, read, wantNr, wantFg);
    assert(binding && binding->dataDirectory == expected);
    assert(bool(binding->nr) == nr && bool(binding->fg) == fg);
    assert(binding->runtimeDirectory == source.registryRuntime);
    assert(binding->storeDirectory == source.modDirectory / "DanielMFG/store");
    if (binding->nr) assert(HasFile(binding->dataDirectory / binding->nr->file));
    if (binding->fg) assert(HasFile(binding->dataDirectory / binding->fg->file));
    fs::remove_all(root);
    std::cout << "PASS " << name << '\n';
}
