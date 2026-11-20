#include "../OptiScaler/dlssnr/backend/NrEngineAssets.h"
#include "../OptiScaler/dlssnr/backend/NrMochiShaderFiles.h"
#include <cassert>
#include <iostream>
using namespace DlssNr::Backend::Assets;
namespace fs = std::filesystem;
int main() {
 const auto root=fs::temp_directory_path()/"h024-nr-engine-fixture";fs::remove_all(root);fs::create_directories(root/"OptiScaler");
 const std::string sha(64,'a');
 nlohmann::json manifest={{"schema",1},{"release","H024"},{"available",{{"mochi",false}}},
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
 // The callback is an explicit verifier fixture: these files are not NVIDIA weights.
 int calls=0;auto verify=[&](const fs::path&,std::uint64_t bytes,const std::string& hash){++calls;return bytes==7&&hash.size()==64;};
 auto check=[&](bool original=false,bool int4=false){save();return VerifyMochi(root,original,int4,verify);};
 assert(!check()); // Omitting all shader rows must never claim readiness.
 for(const auto& shader:RequiredShaders){add("runtime_files",shader.path,sha);fs::resize_file(root/shader.path,shader.bytes);manifest["runtime_files"].back()["bytes"]=shader.bytes;}
 assert(check());assert(check(true));assert(check(false,true));
 // v0.0.9 names retain the exact model-family pins. No legacy assertion is replaced.
 const auto legacyManifest=manifest;
 fs::rename(root/"dlssnr-amd/dlssnr-small.bin",root/"dlssnr-amd/CC_SMALL_FP8.bin");
 fs::rename(root/"dlssnr-amd/dlssnr.bin",root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");
 manifest["model_files"][0]["path"]="dlssnr-amd/CC_SMALL_FP8.bin";
 manifest["model_files"][1]["path"]="dlssnr-amd/CC_SILVER_AARDWOLD.bin";
 assert(check());assert(check(true));assert(check(false,true));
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
 manifest["available"]["mochi"]=true;fs::remove(root/"dlssnr-amd/dlssnr-small.bin");assert(!check());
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
 fs::remove_all(root);
 std::cout<<"Mochi assets: complete shader inventory, modes, missing/tampered/pin/schema/traversal/duplicate/symlink/hash failure PASS; synthetic hash callback, no closed models\n";
}
