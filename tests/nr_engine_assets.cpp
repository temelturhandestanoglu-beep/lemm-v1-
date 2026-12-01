template<class... Args> inline void FixtureMochiWarn(const Args&...) {}
#define LOG_WARN(...) FixtureMochiWarn(__VA_ARGS__)
#include "../OptiScaler/dlssnr/backend/NrEngineAssets.h"
#include "../third_party/mochizuki/windows/src/core/nr_experimental_weights.hpp"
#include <cassert>
#include <iostream>
#include <iterator>
using namespace DlssNr::Backend::Assets;
namespace fs=std::filesystem;
static std::string read(const fs::path& p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
static void write(const fs::path& p,const std::string& text){fs::create_directories(p.parent_path());std::ofstream f(p,std::ios::binary);f<<text;assert(f.good());}
static std::string sha(const std::string& s){return nr::experimental::sha256_hex(reinterpret_cast<const uint8_t*>(s.data()),s.size());}
struct Fixture {
    fs::path root,module;std::vector<fs::path> verified;
    nlohmann::json manifest={{"schema",1},{"release","H024"},{"product_version","1.1"},{"available",{{"mochizuki",false}}},
        {"runtime_files",nlohmann::json::array()},{"model_files",nlohmann::json::array()}};
    explicit Fixture(fs::path p):root(std::move(p)),module(root){fs::create_directories(root/"OptiScaler");}
    void add(const char* group,const std::string& path,const std::string& hash,const std::string& bytes){
        write(root/path,bytes);manifest[group].push_back({{"path",path},{"sha256",hash},{"bytes",bytes.size()}});
    }
    void data(){
        add("runtime_files","MochizukiNrRuntime.dll",sha("compat!"),"compat!");
        add("runtime_files","dlssnr-amd/lemmylevni/MochizukiNative.dll",sha("native!"),"native!");
        for(const auto& s:RequiredShaders){add("runtime_files",s.path,s.sha256,"shader");fs::resize_file(root/s.path,s.bytes);manifest["runtime_files"].back()["bytes"]=s.bytes;}
        const std::pair<const char*,const char*> weights[]={
            {"CC_SILVER_AARDWOLD.bin","2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"},
            {"CC_SMALL_FP8.bin","7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33"},
            {"CC_SILVER_AARDWOLD_OPTIMIZED.bin","6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e"},
            {"CC_SMALL_FP8_OPTIMIZED.bin","af5190597f1b5765d19b5d5881e23d3727ba0e0e2a0217d84778d90b932ac4f4"},
            {"CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin","af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f"},
            {"CC_SMALL_FP8_OPTIMIZED_INT4.bin","6b682c293adf820530b01def10b17fecc744698e6105f7b0dce8483308fd4bdc"},
            {"CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin","2467c90cf3ba494783ca567ad3ed4916c6f669ebd8062105f402dfee42ee3dd2"}};
        for(const auto& w:weights)add("model_files",std::string("dlssnr-amd/")+w.first,w.second,"weights");
    }
    void ini(const std::string& model,const std::string& adapter="compatibility",const std::string& extra=""){
        write(root/"dlssnr-amd.ini","; saved\n[Lemmylevni]\nSettingsSchema=110\nAdapter="+adapter+"\n[Network]\nModel="+model+"\n"+extra);
    }
    void save(){write(root/"OptiScaler/h024-assets.json",manifest.dump());}
    bool verifier(const fs::path& file,uint64_t bytes,const std::string& expected){
        verified.push_back(file);if(fs::file_size(file)!=bytes)return false;
        if(file.extension()==".dll")return sha(read(file))==expected; // Real DLL hash, exact loaded module path.
        std::ifstream f(file,std::ios::binary);char prefix[7]{};f.read(prefix,7);
        // Closed weights/shaders alone use byte-marker fixtures. The separate installer test creates and hashes real weights.
        if(std::string(prefix,7)=="weights")return true;
        const auto count=static_cast<size_t>(std::min<uint64_t>(6,bytes));
        return std::string(prefix,count)==std::string("shader",count)&&expected.size()==64;
    }
    bool check(bool original=false,bool int4=false){save();verified.clear();return VerifyMochi(module,root,ResolveModelSelection(root,original,int4),[&](const auto& f,auto b,const auto& h){return verifier(f,b,h);});}
    bool saw(const std::string& name)const{return std::find(verified.begin(),verified.end(),root/name)!=verified.end();}
};
int main(int argc,char** argv){
    const fs::path area=argc==2?fs::path(argv[1])/"engine-assets":fs::temp_directory_path()/"mochi110-engine-assets";
    fs::remove_all(area);Fixture f(area/"OptiScaler64");f.ini("CC_SMALL_FP8");assert(!f.check());f.data();assert(f.check());
    const auto initialIni=read(f.root/"dlssnr-amd.ini");
    assert(f.saw("MochizukiNrRuntime.dll")&&!f.saw("dlssnr-amd/lemmylevni/MochizukiNative.dll")&&f.saw("dlssnr-amd/CC_SMALL_FP8.bin"));
    // Explicit selected identity never falls back to another present model.
    f.ini("CC_SILVER_AARDWOLD");fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");assert(!f.check());
    write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin","weights");assert(f.check());
    f.ini("CC_SMALL_FP8","native");fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");assert(f.check());
    assert(f.saw("dlssnr-amd/lemmylevni/MochizukiNative.dll")&&!f.saw("MochizukiNrRuntime.dll"));
    // An obsolete top-level DLL cannot satisfy the private path loaded by the host.
    const auto privateNative=f.root/"dlssnr-amd/lemmylevni/MochizukiNative.dll";
    fs::rename(privateNative,f.root/"MochizukiNative.dll");assert(!f.check());
    fs::rename(f.root/"MochizukiNative.dll",privateNative);assert(f.check());
    write(privateNative,"tamper!");assert(!f.check());write(privateNative,"native!");assert(f.check());
    assert(!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin")); // Native Small is independent of Silver.
    assert(f.check(true,true)); // Native route ignores dormant compatibility host flags.
    // Admission and native execution use one captured document even if an external
    // editor changes the disk file before the next epoch is admitted.
    const auto capturedSmall=read(f.root/"dlssnr-amd.ini");
    f.ini("CC_SILVER_AARDWOLD","native");
    const auto snapshot=ResolveModelSelection(f.root,false,false,capturedSmall);
    assert(snapshot.valid&&snapshot.native&&snapshot.weights.size()==1&&snapshot.weights[0].path=="dlssnr-amd/CC_SMALL_FP8.bin");
    assert(VerifyMochi(f.module,f.root,snapshot,[&](const auto& p,auto b,const auto& h){return f.verifier(p,b,h);}));
    assert(!f.check()); // The next document requests the absent Silver file.
    assert(!ResolveModelSelection(f.root,false,false,"[broken").valid);
    f.ini("CC_SMALL_FP8","native");
    write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin","weights");
    const auto groupFile=[](uint32_t mask)->const ShaderFile&{for(const auto& file:RequiredShaders)if(file.mask&mask)return file;std::abort();};
    for(int layers=0;layers<4;++layers){
        f.ini("CC_SILVER_AARDWOLD_OPTIMIZED","native","[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers="+std::to_string(layers)+"\n");
        assert(f.check());assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin"));
        assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin"));
        fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");assert(!f.check());
        write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin","weights");assert(f.check());
        assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin")==bool(layers));
        assert(f.saw(groupFile(kMochiSilverQuality).path)); // upstream may fall back to Quality on capability failure
        if(layers>=2)assert(f.saw(groupFile(kMochiSilverBalanced).path));
        if(layers>=3)assert(f.saw(groupFile(kMochiSilverPerformance).path));

        fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin");assert(f.check()==(layers==0));
        write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin","weights");
    }
    f.ini("CC_SMALL_FP8_OPTIMIZED","native","[CC_SMALL_FP8_OPTIMIZED]\nLayers=3\n");assert(f.check());
    assert(f.saw("dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4.bin")&&f.saw("dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin"));
    assert(f.saw("dlssnr-amd/CC_SMALL_FP8.bin"));
    fs::remove(f.root/"dlssnr-amd/CC_SMALL_FP8.bin");assert(!f.check());write(f.root/"dlssnr-amd/CC_SMALL_FP8.bin","weights");assert(f.check());
    assert(f.saw(groupFile(kMochiSmallQuality).path)&&f.saw(groupFile(kMochiSmallPerformance).path));
    const auto& fallback=groupFile(kMochiSmallPerformance);fs::remove(f.root/fallback.path);assert(!f.check());
    write(f.root/fallback.path,"shader");fs::resize_file(f.root/fallback.path,fallback.bytes);

    fs::remove(f.root/"dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin");assert(!f.check());
    write(f.root/"dlssnr-amd/CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin","weights");
    // Old optimized saved meaning is Quality, not new native Ultra default; file bytes are unchanged.
    const std::string old="[Network]\nModel=optimized\nReset Warm-up=0\n";write(f.root/"dlssnr-amd.ini",old);assert(f.check());
    assert(!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin")&&read(f.root/"dlssnr-amd.ini")==old);
    f.ini("CC_SMALL_FP8_EXPERIMENTAL");assert(f.check());assert(f.saw("dlssnr-amd/CC_SMALL_FP8.bin"));
    assert(!f.saw("dlssnr-amd/legacy104/dlssnr-small-experimental.bin"));
    for(const auto& file:RequiredShaders){
        const std::string path=file.path;
        assert(path.find("/experimental/")==std::string::npos&&path.find("/legacy104/int4/")==std::string::npos&&path.find("/legacy104/aco/int4/")==std::string::npos);
    }
    // Old custom composition shaders remain pinned even though old models are gone.
    assert(f.saw("dlssnr-amd/legacy104/shaders/runtime/cascade_blur.spv"));
    f.ini("CC_SMALL_FP8");assert(f.check(true,true));
    assert(f.saw("dlssnr-amd/CC_SMALL_FP8.bin")&&!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin"));
    write(f.root/"dlssnr-amd.ini","[Network]\nModel=CC_SMALL_FP8\n");assert(f.check(false,true));
    assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin")&&!f.saw("dlssnr-amd/legacy104/dlssnr-int4.bin"));
    f.ini("CC_SILVER_AARDWOLD","compatibility","[Lemmylevni]\nCompatibilityModel=legacy_int4\n");assert(f.check());
    assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin")&&!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin"));
    // Explicit modern official models and every layer level beat both dormant host flags.
    for(const char* adapter:{"compatibility","native"})for(const char* model:{"CC_SILVER_AARDWOLD","CC_SMALL_FP8","CC_SMALL_FP8_OPTIMIZED","CC_SILVER_AARDWOLD_OPTIMIZED"})for(int layers=0;layers<4;++layers){
        f.ini(model,adapter,std::string("[")+model+"]\nLayers="+std::to_string(layers)+"\n");assert(f.check(true,true));
        assert(f.saw(std::string("dlssnr-amd/")+model+".bin"));
        assert(!f.saw("dlssnr-amd/legacy104/dlssnr-int4.bin")&&!f.saw("dlssnr-amd/legacy104/dlssnr-small-experimental.bin"));
    }
    // Layer ordering, disabled layers and replacement of a duplicated section match native read_chain.
    f.ini("CC_SMALL_FP8","native","[NRControl]\nLayers=1\n[Layer2]\nNetwork=CC_SILVER_AARDWOLD_OPTIMIZED\n[Layer1]\nNetwork=CC_SILVER_AARDWOLD\n[Layer2]\nEnabled=0\nNetwork=CC_SMALL_FP8_OPTIMIZED\n");
    assert(f.check());assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin")&&!f.saw("dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin")&&!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin"));
    f.ini("CC_SMALL_FP8","native","[NRControl]\nLayers=0\n[Layer7]\nNetwork=CC_SILVER_AARDWOLD\n[Layer2]\nNetwork=CC_SMALL_FP8_OPTIMIZED\n");
    assert(f.check());assert(f.saw("dlssnr-amd/CC_SMALL_FP8_OPTIMIZED.bin")&&!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD.bin"));
    // Every explicit enabled layer overrides the global default; no unused Silver dependency.
    f.ini("CC_SILVER_AARDWOLD_OPTIMIZED","native","[Layer1]\nNetwork=CC_SMALL_FP8\n");
    fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin");assert(f.check());
    assert(f.saw("dlssnr-amd/CC_SMALL_FP8.bin")&&!f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin"));
    f.ini("CC_SILVER_AARDWOLD_OPTIMIZED","native","[Layer1]\nNetwork=\n");assert(!f.check());
    write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin","weights");
    f.ini("CC_SMALL_FP8","native","[Layer1]\nEnabled=0\nEnabled=invalid\nNetwork=CC_SILVER_AARDWOLD_OPTIMIZED\n");
    assert(f.check());assert(ResolveModelSelection(f.root,false,false).weights.empty());
    f.ini("CC_SMALL_FP8","native","[Layer1]\nEnabled=0\nToggleKey=F8\nNetwork=CC_SILVER_AARDWOLD_OPTIMIZED\n");
    assert(f.check());assert(f.saw("dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin"));
    f.ini("CC_SMALL_FP8","native","[Layer1]\nNetwork=unknown-model\n");assert(!f.check());
    f.ini("CC_SMALL_FP8","native","[Layer1]\nEnabled=0\nNetwork=unknown-model\n");assert(f.check());
    f.ini("CC_SMALL_FP8","native","[Layer1]\nEnabled=0\nToggleKey=F8\nNetwork=unknown-model\n");assert(!f.check());
    f.ini("CC_SMALL_FP8","compatibility","[Layer1]\nNetwork=CC_SMALL_FP8\n");assert(!f.check()); // No ignored native-only request.
    f.ini("CC_SMALL_FP8");assert(f.check());
    // Official core opens the canonical file. An unrelated old alias cannot stand in for a missing canonical pack.
    write(f.root/"dlssnr-amd/dlssnr-small.bin","bad");assert(f.check());
    fs::remove(f.root/"dlssnr-amd/CC_SMALL_FP8.bin");assert(!f.check());write(f.root/"dlssnr-amd/CC_SMALL_FP8.bin","weights");
    const auto good=f.manifest;
    f.manifest["available"]["mochizuki"]=true;fs::remove(f.root/"dlssnr-amd/CC_SMALL_FP8.bin");assert(!f.check());write(f.root/"dlssnr-amd/CC_SMALL_FP8.bin","weights");f.manifest=good;
    auto malformed=[&](auto edit){edit(f.manifest);assert(!f.check());f.manifest=good;};
    malformed([](auto& m){m["schema"]=2;});malformed([](auto& m){m["product_version"]="1.04";});
    malformed([](auto& m){m["runtime_files"][0]["path"]="../MochizukiNrRuntime.dll";});
    malformed([](auto& m){m["runtime_files"].push_back(m["runtime_files"][0]);});
    malformed([](auto& m){m["runtime_files"][0]["bytes"]=-7;});
    malformed([](auto& m){m["model_files"][1]["sha256"]=ClassicSha;});
    malformed([](auto& m){m["runtime_files"][0]["sha256"]=std::string(64,'0');});
    const ShaderFile* common=nullptr;for(const auto& s:RequiredShaders)if(s.mask&kMochiCommon){common=&s;break;}assert(common);
    const auto shader=f.root/common->path;fs::remove(shader);assert(!f.check());write(shader,"shader");fs::resize_file(shader,common->bytes);assert(f.check());
    write(shader,"tamper");fs::resize_file(shader,common->bytes);assert(!f.check());write(shader,"shader");fs::resize_file(shader,common->bytes);
    // Watch re-reads selected identities even if the INI keeps its size and timestamp; tracks files and parent type.
    ModelSelectionWatch watch;watch.Refresh(f.root,false,false,0);const auto stamp=fs::last_write_time(f.root/"dlssnr-amd.ini");
    f.ini("CC_SILVER_AARDWOLD");fs::last_write_time(f.root/"dlssnr-amd.ini",stamp);assert(!watch.Changed(f.root,false,false,999));assert(watch.Changed(f.root,false,false,1000));
    watch.Refresh(f.root,false,false,1000);fs::remove(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin");assert(watch.Changed(f.root,false,false,2000));
    write(f.root/"dlssnr-amd/CC_SILVER_AARDWOLD.bin","weights");f.ini("CC_SMALL_FP8");watch.Refresh(f.root,false,false,3000);
    const auto data=f.root/"dlssnr-amd",plain=f.root/"plain-data";fs::rename(data,plain);fs::create_directory_symlink(plain.filename(),data);
    assert(watch.Changed(f.root,false,false,4000)&&!f.check());fs::remove(data);fs::rename(plain,data);
    const auto weight=data/"CC_SMALL_FP8.bin";fs::rename(weight,f.root/"plain-weight");fs::create_symlink(f.root/"plain-weight",weight);assert(!f.check());fs::remove(weight);fs::rename(f.root/"plain-weight",weight);
    const auto receipt=f.root/"OptiScaler/h024-assets.json";f.save();fs::rename(receipt,f.root/"plain-receipt");fs::create_symlink(f.root/"plain-receipt",receipt);
    auto verify=[&](const auto& p,auto b,const auto& h){return f.verifier(p,b,h);};assert(!VerifyMochi(f.module,f.root,ResolveModelSelection(f.root,false,false),verify));fs::remove(receipt);fs::rename(f.root/"plain-receipt",receipt);
    // Only the actually loaded DLL at the module root counts; the data receipt always stays at the data root.
    f.module=area/"copied-module";write(f.module/"MochizukiNrRuntime.dll","compat!");assert(f.check());
    write(f.module/"MochizukiNrRuntime.dll","tamper!");assert(!f.check());write(f.module/"MochizukiNrRuntime.dll","compat!");
    write(f.root/"MochizukiNrRuntime.dll","tamper!");assert(f.check());
    fs::create_directories(f.module/"OptiScaler");write(f.module/"OptiScaler/h024-assets.json",good.dump());fs::remove(receipt);
    assert(!VerifyMochi(f.module,f.root,ResolveModelSelection(f.root,false,false),verify));f.save();
    auto unknown=ResolveModelSelection(f.root,false,false);assert(!unknown.weights.empty());
    unknown.weights.front().sha256.clear();
    assert(!VerifyMochi(f.module,f.root,unknown,verify));
    const auto selected=ResolveModelSelection(f.root,false,false);assert(!VerifyMochi({},f.root,selected,verify));assert(!VerifyMochi(f.module,{},selected,verify));assert(!VerifyMochi(fs::relative(f.module),f.root,selected,verify));
    fs::create_directory_symlink(f.root.filename(),area/"data-link");fs::create_directory_symlink(f.module.filename(),area/"module-link");
    assert(VerifyMochi(area/"module-link",area/"data-link",ResolveModelSelection(area/"data-link",false,false),verify));
    const auto dll=f.module/"MochizukiNrRuntime.dll";fs::rename(dll,area/"plain-dll");fs::create_symlink(area/"plain-dll",dll);assert(!f.check());fs::remove(dll);fs::rename(area/"plain-dll",dll);
    f.save();assert(!VerifyMochi(f.module,f.root,selected,[](const auto&,auto,const auto&){return false;}));
    assert(read(f.root/"dlssnr-amd.ini")==initialIni);fs::remove_all(area);
    std::cout<<"Mochi 1.1 assets: actual route DLL, canonical selected weights, all optimized levels, native Small independence, layers, retired model migration without legacy files, hash/corruption/symlink/split-root/watch contracts passed; controlled weight/shader fixtures, no GPU\n";
}
