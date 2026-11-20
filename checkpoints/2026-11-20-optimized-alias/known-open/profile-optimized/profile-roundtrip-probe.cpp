#include "OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include "OptiScaler/dlssnr/backend/MochizukiResultPreset.h"
// Windows RPC headers define this token before the runtime includes our helper.
#define small char
#include "third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#undef small
#include "OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h"
#include <filesystem>
#include <fstream>
#include <iostream>
namespace fs=std::filesystem;
using DWORD=uint32_t;
constexpr DWORD INVALID_FILE_ATTRIBUTES=0xffffffffu,FILE_ATTRIBUTE_DIRECTORY=16,FILE_ATTRIBUTE_REPARSE_POINT=1024;
namespace Util {fs::path root; fs::path DllPath(){return root/"OptiScaler.dll";} fs::path ExePath(){return root/"game.exe";}}
DWORD GetFileAttributesW(const char* text){
    std::string name=text;std::replace(name.begin(),name.end(),'\\','/');const fs::path p=name;
    std::error_code ec;const auto st=fs::symlink_status(p,ec);
    if(ec||st.type()==fs::file_type::not_found)return INVALID_FILE_ATTRIBUTES;
    return (fs::is_directory(st)?FILE_ATTRIBUTE_DIRECTORY:0u)|(fs::is_symlink(st)?FILE_ATTRIBUTE_REPARSE_POINT:0u);
}
namespace lemmy::store {
fs::path Utf8Path(std::string value){std::replace(value.begin(),value.end(),'\\','/');return fs::path(std::u8string(value.begin(),value.end()));}
}
// Single-writer fixture for the Win32 mutex and publication boundary. WriteChanges,
// Updates, Commit and the document transformation all come from production.
namespace lemmy::store {
inline bool failPublish=false;
inline unsigned publishAttempts=0;
struct FileOps : Ops {
    fs::path path;
    std::string staged;
    explicit FileOps(fs::path target):path(std::move(target)) {}
    bool Lock() override {return true;}
    void Unlock() override {}
    bool Read(std::string& text,bool& missing) override {
        missing=!fs::exists(path);
        std::ifstream file(path,std::ios::binary);
        text.assign(std::istreambuf_iterator<char>(file),{});
        return missing||!file.bad();
    }
    bool Stage(const std::string& text) override {staged=text;return true;}
    bool Publish() override {++publishAttempts;if(failPublish)return false;std::ofstream file(path,std::ios::binary);return bool(file<<staged);}
    void Discard() override {staged.clear();}
};
bool ReadText(const fs::path& path,std::string& text,bool& missing) {
    return FileOps(path).Read(text,missing);
}
bool Save(const fs::path& path,const std::vector<std::pair<std::string,std::string>>& changes) {
    FileOps ops(path);return Commit(ops,changes);
}
}
namespace lemmy::detail {
std::vector<std::string> Lines(const std::string& file){std::ifstream in(store::Utf8Path(file));return document::Lines(std::string(std::istreambuf_iterator<char>(in),{}));}
}
namespace lemmy {
struct FileFixture {std::string path_;
    Settings Read() const
    {
        Settings s = Parse(detail::Lines(path_));
        const auto old = nr::model_paths::base(store::Utf8Path(path_).parent_path() / L"dlssnr-amd", false);
        const DWORD a = GetFileAttributesW(old.c_str());
        s.oldAvailable = a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
        s.experimental = s.Effective() == kExperimental;
        s.original = s.Effective() == kOld;
        return s;
    }
};
}
namespace DlssNr::LemmylevniControls {
std::filesystem::path File() { return Util::DllPath().parent_path() / L"dlssnr-amd.ini"; }
Options Read()
{
    std::string text; bool missing = false;
    if (!lemmy::store::ReadText(File(), text, missing)) text.clear();
    return ReadOptions(text);
}
bool Write(const Options& options)
{
    const auto updates = Updates(options, nullptr);
    return updates && lemmy::store::Save(File(), *updates);
}
bool WriteChanges(const Options& options, const Options& baseline)
{
    const auto updates = Updates(options, &baseline);
    return updates && lemmy::store::Save(File(), *updates);
}
bool OriginalModelInstalled()
{
    std::error_code error;
    return std::filesystem::is_regular_file(nr::model_paths::base(Util::DllPath().parent_path() / L"dlssnr-amd", false), error);
}
bool Int4ModelInstalled()
{
    const auto root = Util::DllPath().parent_path() / L"dlssnr-amd";
    std::error_code error;
    return std::filesystem::is_regular_file(root / L"dlssnr-int4.bin", error) &&
           std::filesystem::file_size(root / L"dlssnr-int4.bin", error) > 0 && !error &&
           std::filesystem::is_regular_file(root / L"int4" / L"settings.txt", error) &&
           std::filesystem::is_directory(root / L"int4" / L"shaders" / L"temporal", error) &&
           std::filesystem::is_directory(root / L"int4" / L"vit", error) &&
           std::filesystem::is_directory(root / L"aco" / L"int4" / L"records", error);
}
}
namespace LemmyLut {
struct PreparedSettings {Settings settings;};
struct Boundary {
    Settings current;
    bool failPrepare=false;
    Settings CurrentSettings() const {return current;}
    bool PrepareSettings(const Settings& settings,PreparedSettings& prepared){prepared.settings=settings;return !failPrepare;}
    void CommitPrepared(PreparedSettings&& prepared){current=std::move(prepared.settings);}
};
Boundary& Controls(){static Boundary c;return c;}
}
struct Flag {
    bool value=true;
    bool value_or_default()const{return value;}
    std::optional<bool> value_as_chosen()const{return value;}
    Flag& operator=(std::optional<bool> next){value=next.value_or(false);return *this;}
    Flag& operator=(bool next){value=next;return *this;}
};
struct Count {unsigned value_or_default() const {return 1;}};
struct Config {
    Flag MochizukiAco, MochizukiInt4{false}, MochizukiOriginalModel{false}, MochizukiRenoUnlockPasses{false},
         MochizukiCascadeDetail{false}, MochizukiAntiHalo{false}, MochizukiPassEstimate{false};
    Count MochizukiRenoPasses;
    Flag NrSourceDetail;
};
struct MochizukiFrameSettings {uint32_t passes,flags;};
MochizukiFrameSettings MochizukiFrame(const Config& cfg)
{
    MochizukiFrameSettings s {};
    s.passes = std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,
                          cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u);
    // int4 mixed runs as ACO's machine code only: without ACO the runtime would build the default network anyway.
    const bool int4 = cfg.MochizukiInt4.value_or_default() && cfg.MochizukiAco.value_or_default();
    // int4 mixed is made from the 310.8 model only.
    const bool original = int4 || cfg.MochizukiOriginalModel.value_or_default();
    // Cascade detail, anti-halo and the pass 3 estimate do nothing in the RenoDX stage; they go as before.
    s.flags = (int4 ? LMXXF_NR_FRAME_FLAG_INT4 : 0) | (original ? LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL : 0) |
              (cfg.MochizukiCascadeDetail.value_or_default() ? LMXXF_NR_FRAME_FLAG_CASCADE_DETAIL : 0) |
              (cfg.MochizukiAntiHalo.value_or_default() ? LMXXF_NR_FRAME_FLAG_ANTI_HALO : 0) |
              (cfg.MochizukiPassEstimate.value_or_default() ? LMXXF_NR_FRAME_FLAG_PASS3_ESTIMATE : 0);
    return s;
}
struct CallerConfig {int network=-1,int4_mixed=-1;};
CallerConfig callerConfig(const lemmy::Settings& lemmySet,const Config& host={},bool rdna3=false)
{
    const auto frame=MochizukiFrame(host);
    const auto* info=&frame;
    struct Session {struct {bool rdna3;} vk;} session{{rdna3}};
    const auto* s=&session;
    const auto& vk=s->vk;
    const bool int4 = (info->flags & LMXXF_NR_FRAME_FLAG_INT4) != 0;
    const bool original = (info->flags & LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL) != 0 || lemmySet.original;
    struct {bool original,int4,experimental,optimized;} key{original,int4,false,false};
    key.experimental = lemmySet.experimental && !original && !int4 && !s->vk.rdna3;
    key.optimized = original && lemmySet.optimizedWanted && !int4 && !s->vk.rdna3;
    CallerConfig config;
    config.network = key.optimized ? 3 : key.original ? 0 : key.experimental ? 2 : 1;
    config.int4_mixed = key.int4 && !vk.rdna3 ? 1 : 0;
    return config;
}
namespace DlssNr::Appearance {
// Only the host field touched by this comparison fixture needs backing storage.
template<class Visitor> void VisitHost(::Config& config,Visitor visit){visit("NrSourceDetail",config.NrSourceDetail);}
inline std::string Utf8Name(const std::filesystem::path& path)
{
    const auto text=path.u8string();return {text.begin(),text.end()};
}
template<class Option> std::string OptionText(Option& option)
{
    const auto value=option.value_as_chosen();
    if(!value)return "auto";
    using T=std::remove_cvref_t<decltype(*value)>;
    if constexpr(std::is_same_v<T,bool>)return *value?"true":"false";
    else {char buffer[64];const auto result=std::to_chars(buffer,buffer+sizeof buffer,*value);
        return result.ec==std::errc{}?std::string(buffer,result.ptr):std::string{};}
}
template<class Option> void ApplyOption(Option& option,const std::string& text)
{
    using T=std::remove_cvref_t<decltype(option.value_or_default())>;
    if(text=="auto"){option=std::optional<T>{};return;}
    if constexpr(std::is_same_v<T,bool>)option=text=="true"||text=="1";
    else {double value=0;Number(text,value);option=static_cast<T>(value);}
}
struct MenuAdapter {Config& config;bool int4Supported=true;LemmylevniControls::Options runtime;LemmyLut::PreparedSettings preparedLut;
    Document Capture()
    {
        Document result;result.name="Mevcut görünüm";result.game=Utf8Name(Util::ExePath().filename());
        if(!SafeName(result.game))result.game.clear();
        VisitHost(config,[&](const char* key,auto& option){result.host[key]=OptionText(option);});
        const auto options=LemmylevniControls::Read();
        if(const auto values=LemmylevniControls::Updates(options,nullptr))
            for(const auto& [key,value]:*values)result.network[key]=value;
        const auto settings=LemmyLut::Controls().CurrentSettings();
        result.lut["Enabled"]=settings.enabled?"1":"0";result.lut["Count"]=std::to_string(settings.layers.size());
        for(size_t i=0;i<settings.layers.size();++i){
            const auto suffix=std::to_string(i+1);const auto& r=settings.layers[i];char strength[64];
            const auto converted=std::to_chars(strength,strength+sizeof strength,r.strength);
            result.lut["File"+suffix]=r.file;result.lut["Strength"+suffix]=std::string(strength,converted.ptr);
            result.lut["Input"+suffix]=std::to_string(r.input);result.lut["LayerEnabled"+suffix]=r.enabled?"1":"0";
        }
        return result;
    }
    bool Prepare(const Document& value,std::string& error)
    {
        runtime=LemmylevniControls::ReadOptions(SectionText("Network",value.network));
        const auto flag=[&](const char* key){const auto i=value.host.find(key);return i!=value.host.end()&&(i->second=="true"||i->second=="1");};
        runtime.model=LemmylevniControls::SelectedModel(runtime.model,flag("MochizukiOriginalModel"),flag("MochizukiInt4"));
        const auto modelRoot=Util::DllPath().parent_path()/L"dlssnr-amd";
        std::error_code ec;const auto model=nr::model_paths::base(modelRoot,runtime.model<2);
        const auto attributes=GetFileAttributesW(model.c_str());
        if(attributes==INVALID_FILE_ATTRIBUTES||(attributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY))||
           !std::filesystem::is_regular_file(model,ec)||!std::filesystem::file_size(model,ec)||ec){
            error="Profilin modeli bulunamadı; mevcut model ve bütün ayarlar korunuyor.";return false;
        }
        if(runtime.model==3&&(!int4Supported||!config.MochizukiAco.value_or_default()||!LemmylevniControls::Int4ModelInstalled())){
            error="Profilin INT4 modeli veya gerekli çalışma yolu hazır değil; mevcut seçim korunuyor.";return false;
        }
        LemmyLut::Settings lut;
        if(!LemmyLut::ParseSettings(SectionText("PostNRLUT",value.lut),lut,error))return false;
        if(!LemmyLut::Controls().PrepareSettings(lut,preparedLut)){
            error="Profilin etkin LUT dosyası okunamadı; bütün ayarlar korunuyor.";return false;
        }
        return true;
    }
    bool PersistNetwork(const Document&){return LemmylevniControls::Write(runtime);}
    void Commit(const Document& value)
    {
        VisitHost(config,[&](const char* key,auto& option){const auto item=value.host.find(key);if(item!=value.host.end())ApplyOption(option,item->second);});
        LemmyLut::Controls().CommitPrepared(std::move(preparedLut));
    }
};
struct ResultPresetAdapter : MenuAdapter {
    bool PersistNetwork(const Document& requested) {return requested.network==Capture().network;}
};
}

static std::string ReadBytes(const fs::path& path) {
    std::ifstream file(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(file), {});
}
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    using namespace DlssNr::Appearance;
    Util::root = argv[1];
    if (fs::exists(Util::root)) return 3;
    fs::create_directories(Util::root / "dlssnr-amd");
    std::ofstream(Util::root / "dlssnr-amd/dlssnr.bin") << "owned model-presence sentinel";
    const auto ini = Util::root / "dlssnr-amd.ini";
    const std::string original = "[Network]\r\nModel = OpTiMiZeD ; user preference\r\nReset Warm-up=1\r\n";
    std::ofstream(ini, std::ios::binary) << original;
    Config host;
    host.NrSourceDetail = true;
    MenuAdapter adapter{host, true, {}, {}};
    const lemmy::FileFixture settings{ini.string()};
    const auto before = settings.Read();
    auto captured = adapter.Capture();
    captured.name = "Optimized roundtrip";
    const auto profile = Util::root / "saved-profile.ini";
    lemmy::store::FileOps profileDisk(profile);
    const bool saved = SaveDocument(captured, profileDisk);
    Document loaded;
    std::string error;
    const bool parsed = saved && Parse(ReadBytes(profile), loaded, error);
    std::optional<Document> undo;
    const bool applied = parsed && ApplyDocument(loaded, adapter, undo, error);
    const auto after = settings.Read();
    const auto afterApply = ReadBytes(ini);
    bool restored = false;
    if (undo) {
        const auto previous = *undo;
        restored = ApplyDocument(previous, adapter, undo, error);
    }
    const auto afterUndo = settings.Read();
    std::cout << std::boolalpha
        << "{\"saved\":" << saved << ",\"parsed\":" << parsed
        << ",\"applied\":" << applied << ",\"restored\":" << restored
        << ",\"capture_has_optimized_key\":" << captured.network.contains("Optimized")
        << ",\"profile_has_optimized_key\":" << loaded.network.contains("Optimized")
        << ",\"before_model\":" << before.model
        << ",\"before_optimized\":" << before.optimizedWanted
        << ",\"before_caller_network\":" << callerConfig(before, host).network
        << ",\"after_model\":" << after.model
        << ",\"after_optimized\":" << after.optimizedWanted
        << ",\"after_caller_network\":" << callerConfig(after, host).network
        << ",\"after_undo_optimized\":" << afterUndo.optimizedWanted
        << ",\"after_undo_caller_network\":" << callerConfig(afterUndo, host).network
        << ",\"ini_changed\":" << (afterApply != original) << "}\n";
    if (!saved || !parsed || !applied || !restored || !before.original || !before.optimizedWanted)
        return 2;
    return after.optimizedWanted && afterUndo.optimizedWanted ? 0 : 17;
}
