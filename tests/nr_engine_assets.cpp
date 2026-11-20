#include "../OptiScaler/dlssnr/backend/NrEngineAssets.h"
#include "../OptiScaler/dlssnr/backend/NrMochiShaderFiles.h"
#include <cassert>
#include <iostream>
#include <iterator>
using namespace DlssNr::Backend::Assets;
namespace fs = std::filesystem;
static std::string readBytes(const fs::path& file)
{
    std::ifstream stream(file, std::ios::binary);
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}

static void writeBytes(const fs::path& file, const std::string& text)
{
    std::ofstream stream(file, std::ios::binary);
    stream << text;
    assert(stream.good());
}

static void checkSelectionWatch(const fs::path& root)
{
    const auto ini = root / "dlssnr-amd.ini";
    const auto classic = root / "dlssnr-amd/dlssnr.bin";
    const auto alias = root / "dlssnr-amd/CC_SILVER_AARDWOLD.bin";
    ModelSelectionWatch watch;

    writeBytes(ini, "[Network]\nModel=old\n");
    assert(watch.Refresh(root, false, false, 0).base == classic);
    const auto previousTime = fs::last_write_time(ini);
    writeBytes(ini, "[Network]\nModel=new\n"); // Same length and timestamp, different family.
    fs::last_write_time(ini, previousTime);
    for (unsigned time = 1; time < 1000; ++time)
        assert(!watch.Changed(root, false, false, time));
    assert(watch.Changed(root, false, false, 1000));
    assert(watch.Refresh(root, false, false, 1000).base.filename() == "dlssnr-small.bin");

    fs::remove(ini);
    assert(watch.Changed(root, false, false, 2000));
    assert(watch.Refresh(root, false, false, 2000).base == classic);
    fs::remove(classic);
    assert(watch.Changed(root, false, false, 3000));
    assert(watch.Refresh(root, false, false, 3000).base.filename() == "dlssnr-small.bin");
    writeBytes(alias, "fixture");
    assert(watch.Changed(root, false, false, 4000));
    assert(watch.Refresh(root, false, false, 4000).base == alias);
    writeBytes(classic, "fixture");
    assert(watch.Changed(root, false, false, 5000));
    assert(watch.Refresh(root, false, false, 5000).base == classic);
    assert(!watch.Changed(root, false, false, 6000));
    assert(watch.Changed(root, false, true, 6001));
    fs::remove(alias);
    fs::remove(classic);
    watch.Refresh(root, true, false, 7000);
    writeBytes(classic, "fixture");
    assert(watch.Changed(root, true, false, 8000)); // Forced Classic path kept its name.
    writeBytes(ini, "[Network]\nModel=CC_SMALL_FP8");
    watch.Refresh(root, false, false, 8000);
    writeBytes(ini, "[Network]\nModel=experimental");
    assert(watch.Changed(root, false, false, 9000)); // Shared payload, new preference.
    watch.Refresh(root, false, false, 9000);
    fs::remove(classic);
    assert(watch.Changed(root, false, false, 10000)); // Even with Small selected.
    writeBytes(classic, "fixture");
    const auto int4Model = root / "dlssnr-amd/dlssnr-int4.bin";
    watch.Refresh(root, false, true, 10000);
    fs::remove(int4Model);
    assert(watch.Changed(root, false, true, 11000));
    writeBytes(int4Model, "fixture");
    std::cout << "Selection watch: preference edits, polling interval, removed INI, Classic removal and arrival, alias, flags and INT4 presence PASS\n";
}

int main(int argc, char** argv) {
 const fs::path fixture = argc == 2 ? fs::path(argv[1]) / "engine-assets" : fs::temp_directory_path() / "h024-nr-engine-fixture";
 const auto root = fixture / "OptiScaler64"; // Stage or installed host root for an x86 game.
 fs::remove_all(fixture);fs::create_directories(root/"OptiScaler");
 writeBytes(fixture / "dlssnr-amd.ini", "[Network]\nModel=CC_SMALL_FP8\n");
 const auto hostIni = root / "OptiScaler.ini";
 const auto shipped = fs::path(__FILE__).parent_path().parent_path() / "packaging/v20/tests/fixtures/opennr";
 const auto hostSettings = readBytes(shipped / "OptiScaler.ini");
 const auto networkSettings = readBytes(shipped / "dlssnr-amd.ini");
 assert(hostSettings.find("MochizukiInt4=false") != hostSettings.npos &&
        hostSettings.find("MochizukiOriginalModel=false") != hostSettings.npos &&
        hostSettings.find("MochizukiAco=true") != hostSettings.npos);
 assert(networkSettings.find("Model = CC_SILVER_AARDWOLD") != networkSettings.npos &&
        networkSettings.find("Optimized = 1") != networkSettings.npos);
 writeBytes(hostIni, hostSettings);
 // SHA-256 of the only seven bytes accepted as an ordinary DLL fixture ("fixture").
 const std::string sha = "f16d05ec6b29248d2c61adb1e9263f78e4f7bace1b955014a2d17872cfe4064d";
 nlohmann::json manifest={{"schema",1},{"release","H024"},{"available",{{"mochizuki",false}}},
 {"runtime_files",nlohmann::json::array()},{"model_files",nlohmann::json::array()}};
 auto add=[&](const char* group,const std::string& name,const std::string& hash){
  fs::create_directories((root/name).parent_path());std::ofstream(root/name)<<"fixture";
  manifest[group].push_back({{"path",name},{"bytes",7},{"sha256",hash}});
 };
 add("runtime_files","MochizukiNrRuntime.dll",sha);
 add("model_files","dlssnr-amd/dlssnr-small.bin",SmallSha);
 add("model_files","dlssnr-amd/dlssnr.bin",ClassicSha);
 add("model_files","dlssnr-amd/dlssnr-int4.bin",Int4Sha);
 auto save=[&]{std::ofstream(root/"OptiScaler/h024-assets.json")<<manifest.dump();};
 // The ordinary DLL must match its literal bytes and precomputed SHA. For model
 // files alone, substitute the same seven bytes for an official weight digest.
 std::vector<fs::path> verified;
 auto verify=[&](const fs::path& file,std::uint64_t bytes,const std::string& hash){
  verified.push_back(file.filename());
  if (bytes != 7 || readBytes(file) != "fixture") return false;
  if (hash == sha) return true;
  return file.parent_path() == root / "dlssnr-amd" && (hash == ClassicSha || hash == SmallSha || hash == Int4Sha);
 };
 auto check=[&](bool original=false,bool int4=false){save();return VerifyMochi(root,original,int4,verify);};
 assert(!check()); // Omitting all shader rows must never claim readiness.
 for(const auto& shader:RequiredShaders){add("runtime_files",shader.path,sha);fs::resize_file(root/shader.path,shader.bytes);manifest["runtime_files"].back()["bytes"]=shader.bytes;}
 // Shipped Network default, both Opti model overrides off; only Classic is installed.
 const auto network = root/"dlssnr-amd.ini";
 writeBytes(network, networkSettings);
 fs::remove(root/"dlssnr-amd/dlssnr-small.bin");
 fs::remove(root/"dlssnr-amd/dlssnr-int4.bin");
 assert(check() && "default Classic without Small must be ready");
 assert(readBytes(network) == networkSettings && readBytes(hostIni) == hostSettings);

 // All payloads stay identical. Only the model directory entry changes type.
 const auto data = root / "dlssnr-amd";
 const auto realData = root / "same-model-data";
 ModelSelectionWatch directoryWatch;
 assert(VerifyMochi(root, directoryWatch.Refresh(root, false, false, 0), verify));
 fs::rename(data, realData);
 fs::create_directory_symlink(realData.filename(), data);
 assert(!check());
 assert(directoryWatch.Changed(root, false, false, 1000) && "model directory became a symlink");
 assert(!VerifyMochi(root, directoryWatch.Refresh(root, false, false, 1000), verify));
 fs::remove(data);
 fs::rename(realData, data);
 assert(check());
 assert(directoryWatch.Changed(root, false, false, 2000) && "model directory restored");
 std::cout << "PASS picker invalidates real directory -> symlink -> real directory\n";

 for (const auto* alias : {"CC_SILVER_AARDWOLD_OPTIMIZED", "optimized"}) {
     const auto text = std::string("[Network]\nModel=") + alias;
     writeBytes(network, text);
     assert(check() && "optimized alias requires only installed Classic");
     assert(!check(false, true)); // Effective INT4 also needs its own file.
     assert(readBytes(network) == text);
 }
 writeBytes(root/"dlssnr-amd/dlssnr-small.bin", "fixture");
 writeBytes(root/"dlssnr-amd/dlssnr-int4.bin", "fixture");
 const std::string explicitSmall = "[Network]\nModel = CC_SMALL_FP8\n";
 const auto classic = root / "dlssnr-amd/dlssnr.bin";
 const auto smallModel = root / "dlssnr-amd/dlssnr-small.bin";
 const auto int4Model = root / "dlssnr-amd/dlssnr-int4.bin";
 struct Case { const char* label; const char* text; const char* expected; };
 const Case cases[] = {
     {"absent file", nullptr, "dlssnr.bin"},
     {"absent key", "[Network]\nOptimized=0\n[Other]\nModel=experimental", "dlssnr.bin"},
     {"canonical Old", "[Network]\nModel=CC_SILVER_AARDWOLD\n", "dlssnr.bin"},
     {"old alias", "[Network]\nModel=oLd\n", "dlssnr.bin"},
     {"310.8 alias", "[Network]\nModel=310.8\n", "dlssnr.bin"},
     {"original alias", "[Network]\nModel=Original\n", "dlssnr.bin"},
     {"explicit Small", "[Network]\nModel=CC_SMALL_FP8\nOptimized=1", "dlssnr-small.bin"},
     {"experimental alias", "[Network]\nModel=ExPeRiMeNtAl\n", "dlssnr-small.bin"},
     {"canonical Experimental", "[Network]\nModel=CC_SMALL_FP8_EXPERIMENTAL\n", "dlssnr-small.bin"},
     {"canonical optimized alias", "[Network]\nModel=CC_SILVER_AARDWOLD_OPTIMIZED", "dlssnr.bin"},
     {"unknown value", "[Network]\nModel=not-a-model\n", "dlssnr-small.bin"},
     {"empty value", "[Network]\nModel= ; empty\n", "dlssnr-small.bin"},
     {"BOM, comments and duplicate", "\xEF\xBB\xBF[ NeTwoRk ] ; real section\r\nModel=CC_SMALL_FP8 # first\r\n  MoDeL = OLD ; last\r\n[Other]\r\nModel=experimental", "dlssnr.bin"},
     {"last duplicate Small", "[Network]\nModel=old\nmodel=experimental # last", "dlssnr-small.bin"},
 };
 for (const auto& c : cases) {
     if (c.text) writeBytes(network, c.text); else fs::remove(network);
     verified.clear();
     assert(check());
     assert((verified == std::vector<fs::path>{"MochizukiNrRuntime.dll", c.expected}));
     if (c.text) assert(readBytes(network) == c.text); else assert(!fs::exists(network));
     std::cout << "PASS picker " << c.label << '\n';
 }
 writeBytes(network, "[Network]\nModel=old\n");
 fs::remove(classic);
 assert(check()); // Network Old falls back to Small; forced Old and INT4 cannot.
 assert(!check(true));assert(!check(false,true));
 writeBytes(network, "[Network]\nModel=OPTIMIZED");
 verified.clear();assert(check());
 assert((verified == std::vector<fs::path>{"MochizukiNrRuntime.dll", "dlssnr-small.bin"}));
 writeBytes(classic, "tamper!");
 assert(!check()); // A present but corrupt Classic cannot fall back to ready Small.
 writeBytes(classic, "fixture");
 writeBytes(network, explicitSmall);
 fs::remove(int4Model);
 assert(check(true));assert(!check(false,true));
 writeBytes(int4Model, "fixture");
 verified.clear();assert(check(false,true));
 assert((verified == std::vector<fs::path>{"MochizukiNrRuntime.dll", "dlssnr.bin", "dlssnr-int4.bin"}));
 fs::remove(smallModel);
 assert(!check());assert(check(true));
 writeBytes(network, "[Network]\nModel=experimental\n");
 assert(!check());
 writeBytes(smallModel, "fixture");
 checkSelectionWatch(root);
 writeBytes(network, explicitSmall);
 assert(check());assert(check(true));assert(check(false,true));
 // v0.0.9 names retain the exact model-family pins. No legacy assertion is replaced.
 writeBytes(root/"MochizukiNrRuntime.dll", "tamper!");
 assert(!check());
 writeBytes(root/"MochizukiNrRuntime.dll", "fixture");
 const auto legacyManifest=manifest;
 fs::rename(root/"dlssnr-amd/dlssnr-small.bin",root/"dlssnr-amd/CC_SMALL_FP8.bin");
 fs::rename(root/"dlssnr-amd/dlssnr.bin",root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");
 manifest["model_files"][0]["path"]="dlssnr-amd/CC_SMALL_FP8.bin";
 manifest["model_files"][1]["path"]="dlssnr-amd/CC_SILVER_AARDWOLD.bin";
 assert(check());assert(check(true));assert(check(false,true));
 writeBytes(network, "[Network]\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\n");
 fs::remove(root/"dlssnr-amd/CC_SMALL_FP8.bin");
 assert(check()); // Classic CC alias with no Small of either name.
 const auto classicAlias = root / "dlssnr-amd/CC_SILVER_AARDWOLD.bin";
 fs::rename(classicAlias, root / "same-size-file");
 fs::create_symlink(root / "same-size-file", classicAlias);
 assert(!check()); // The pinned alias is a symlink, with the right target size.
 fs::remove(classicAlias);
 fs::rename(root / "same-size-file", classicAlias);
 writeBytes(root/"dlssnr-amd/CC_SMALL_FP8.bin", "fixture");
 writeBytes(classic, "bad");
 assert(!check()); // Invalid legacy Classic shadows its pinned CC alias.
 fs::remove(classic);
 fs::create_symlink(root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin", classic);
 assert(!check());
 fs::remove(classic);
 fs::create_symlink(root/"missing-target", classic);
 assert(!check()); // Dangling legacy link must not silently select valid Small.
 fs::remove(classic);
 writeBytes(network, explicitSmall);
 // An existing unpinned legacy file cannot be hidden by a valid newer alias.
 std::ofstream(root/"dlssnr-amd/dlssnr-small.bin")<<"bad";assert(!check());
 fs::remove(root/"dlssnr-amd/dlssnr-small.bin");
 const auto aliasManifest=manifest;
 manifest["model_files"][0]["sha256"]=ClassicSha;assert(!check());manifest=aliasManifest;
 manifest["model_files"][1]["sha256"]=SmallSha;assert(!check(true));manifest=aliasManifest;
 save();assert(!VerifyMochi(root,false,false,[](const auto&,auto,const auto&){return false;}));
 fs::rename(root/"dlssnr-amd/CC_SMALL_FP8.bin",root/"dlssnr-amd/dlssnr-small.bin");
 fs::rename(root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin",root/"dlssnr-amd/dlssnr.bin");
 manifest=legacyManifest;
 manifest["available"]["mochizuki"]=true;fs::remove(root/"dlssnr-amd/dlssnr-small.bin");assert(!check());
 std::ofstream(root/"dlssnr-amd/dlssnr-small.bin")<<"fixture";
 auto good=manifest;manifest["model_files"][0]["sha256"]=sha;assert(!check());manifest=good;
 manifest["runtime_files"].erase(2);assert(!check());manifest=good;
 fs::remove(root/RequiredShaders[10].path);assert(!check());std::ofstream(root/RequiredShaders[10].path)<<"fixture";fs::resize_file(root/RequiredShaders[10].path,RequiredShaders[10].bytes);
 std::ofstream(root/RequiredShaders[11].path)<<"bad";assert(!check());std::ofstream(root/RequiredShaders[11].path)<<"fixture";fs::resize_file(root/RequiredShaders[11].path,RequiredShaders[11].bytes);
 manifest["schema"]=2;assert(!check());manifest=good;
 manifest["runtime_files"][0]["path"]="../MochizukiNrRuntime.dll";assert(!check());manifest=good;
 manifest["runtime_files"].push_back(manifest["runtime_files"][0]);assert(!check());manifest=good;
 manifest["runtime_files"][0]["bytes"]=-7;assert(!check());manifest=good;
 save();assert(!VerifyMochi(root,false,false,[](const auto&,auto,const auto&){return false;}));
 fs::remove(root/RequiredShaders[12].path);fs::create_symlink(root/RequiredShaders[13].path,root/RequiredShaders[12].path);assert(!check());
 assert(readBytes(hostIni) == hostSettings);
 assert(readBytes(network) == explicitSmall);
 fs::remove_all(fixture);
 std::cout<<"Mochi assets: complete shader inventory, modes, missing/tampered/pin/schema/traversal/duplicate/symlink/hash failure PASS; synthetic hash callback, no closed models\n";
}
