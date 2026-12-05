// Where NeuralHub v0.10.0-pre.1 and its NR model are found; an explicit path is authoritative; a model record must
// stay inside its data folder.
#include "common.h"
#include "dlssnr/daniel010/Paths.h"
#include <fstream>
#include <map>
#include <unistd.h>
using namespace Daniel010::Paths;
namespace fs = std::filesystem;
namespace
{
void Put(const fs::path& p, const char* text = "x")
{
    fs::create_directories(p.parent_path());
    std::ofstream(p) << text;
}
std::map<fs::path, ModelRecord> indexes;
std::optional<ModelRecord> Read(const fs::path& data)
{
    auto it = indexes.find(data);
    if (it == indexes.end())
        return std::nullopt;
    return it->second;
}
} // namespace
int main()
{
    char tmpl[] = "/tmp/l2pathsXXXXXX";
    const fs::path root = mkdtemp(tmpl);
    const auto mod = root / "Game";
    const auto local = mod / "DanielMFG";
    const auto reg = root / "NeuralHub";
    const std::string sha(64, 'A');
    // Only the registry installation exists.
    Put(reg / "runtime" / "neuralhub_host.dll");
    Put(reg / "store" / "data" / "models" / "nr.bin");
    indexes[reg / "store" / "data"] = { "models/nr.bin", sha };
    Sources s;
    s.modDirectory = mod;
    s.registryRuntime = reg / "runtime";
    s.registryStore = reg / "store";
    auto b = Discover(s, Read);
    CHECK(b && b->runtimeDirectory == reg / "runtime" && b->dataDirectory == reg / "store" / "data");
    CHECK(b->nr.file == "models/nr.bin" && b->nr.sha256 == std::string(64, 'a'));
    CHECK(b->storeDirectory == local / "store" && b->gameIni == local / "neuralhub.ini");
    CHECK(b->LogPath() == local / "daniel010.log");
    // A local installation beside OptiScaler.dll wins over the registry.
    Put(local / "runtime" / "neuralhub_host.dll");
    Put(local / "data" / "nr.bin");
    indexes[local / "data"] = { "nr.bin", std::string(64, 'b') };
    b = Discover(s, Read);
    CHECK(b && b->runtimeDirectory == local / "runtime" && b->dataDirectory == local / "data");
    // An explicit runtime that has no host never falls through to another installation.
    s.explicitRuntime = root / "nowhere";
    CHECK(!Discover(s, Read));
    s.explicitRuntime.reset();
    // An explicit data folder without a valid record is authoritative too.
    s.explicitData = root / "emptydata";
    fs::create_directories(*s.explicitData);
    CHECK(!Discover(s, Read));
    s.explicitData.reset();
    // Model records: no escape from the data folder, a 64-digit hex digest, an existing non-empty file.
    const auto data = local / "data";
    CHECK(!ValidateModel(data, ModelRecord { "../outside.bin", sha }));
    CHECK(!ValidateModel(data, ModelRecord { "a/../../outside.bin", sha }));
    CHECK(!ValidateModel(data, ModelRecord { "/etc/passwd", sha }));
    CHECK(!ValidateModel(data, ModelRecord { "C:x.bin", sha }));
    CHECK(!ValidateModel(data, ModelRecord { "nr.bin", std::string(63, 'a') }));
    CHECK(!ValidateModel(data, ModelRecord { "nr.bin", std::string(64, 'g') }));
    CHECK(!ValidateModel(data, ModelRecord { "missing.bin", sha }));
    CHECK(!ValidateModel(data, std::nullopt));
    Put(root / "outside.bin");
    fs::create_symlink(root / "outside.bin", data / "link.bin");
    CHECK(!ValidateModel(data, ModelRecord { "link.bin", sha }));
    CHECK(ValidateModel(data, ModelRecord { "nr.bin", sha }));
    // No model in any data folder: nothing is found even though a host exists.
    indexes.clear();
    CHECK(!Discover(s, Read));
    // A session of its own per process.
    indexes[local / "data"] = { "nr.bin", sha };
    b = Discover(s, Read);
    CHECK(b);
    const auto session = ForProcessSession(*b, 1234, 5678);
    CHECK(session && session->gameIni == local / "sessions" / "1234-5678" / "neuralhub.ini");
    CHECK(session->storeDirectory == local / "sessions" / "1234-5678" / "store");
    CHECK(!ForProcessSession(*b, 0, 5678) && !ForProcessSession(*b, 1234, 0));
    fs::remove_all(root);
    PASS("daniel010_paths");
}
