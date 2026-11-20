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
// BEGIN MODULE QUERY SEAM
namespace Util {fs::path root; fs::path DllPath(){return root/"OptiScaler.dll";} fs::path ExePath(){return root/"game.exe";}}
using HMODULE=void*; using LPCWSTR=const wchar_t*;
constexpr DWORD MAX_PATH=260,GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2;
bool GetModuleHandleExW(DWORD,LPCWSTR,HMODULE* module) {*module=reinterpret_cast<HMODULE>(1);return true;}
DWORD GetModuleFileNameW(HMODULE module,wchar_t* output,DWORD capacity) {
    const auto name=(module?Util::DllPath():Util::ExePath()).wstring();
    if(!capacity)return 0;
    const auto size=std::min<DWORD>(capacity-1,static_cast<DWORD>(name.size()));
    std::copy_n(name.data(),size,output);output[size]=0;
    return name.size()>=capacity?capacity:size;
}
// END MODULE QUERY SEAM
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
enum class SaveFault {None,Lock,Read,Stage,Publish};
inline SaveFault saveFault=SaveFault::None;
inline unsigned publishAttempts=0;
struct FileOps : Ops {
    fs::path path;
    std::string staged;
    SaveFault fault;
    explicit FileOps(fs::path target,SaveFault fault=SaveFault::None):path(std::move(target)),fault(fault) {}
    bool Lock() override {return fault!=SaveFault::Lock;}
    void Unlock() override {}
    bool Read(std::string& text,bool& missing) override {
        if(fault==SaveFault::Read)return false;
        missing=!fs::exists(path);
        std::ifstream file(path,std::ios::binary);
        text.assign(std::istreambuf_iterator<char>(file),{});
        return missing||!file.bad();
    }
    bool Stage(const std::string& text) override {staged=text;return fault!=SaveFault::Stage;}
    bool Publish() override {++publishAttempts;if(fault==SaveFault::Publish)return false;std::ofstream file(path,std::ios::binary);return bool(file<<staged);}
    void Discard() override {staged.clear();}
};
bool ReadText(const fs::path& path,std::string& text,bool& missing) {
    return FileOps(path).Read(text,missing);
}
bool Save(const fs::path& path,const std::vector<std::pair<std::string,std::string>>& changes) {
    FileOps ops(path,saveFault);return Commit(ops,changes);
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
mochi::storage::Roots StorageRoots()
{
    static const std::filesystem::path module = [] {
        HMODULE self = nullptr;
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                          reinterpret_cast<LPCWSTR>(&StorageRoots), &self);
        if (!self) return std::wstring {};
        return mochi::storage::ParentDirectory(mochi::storage::ModuleFileName([self](wchar_t* buffer, uint32_t capacity) {
            return GetModuleFileNameW(self, buffer, capacity);
        }));
    }();
    static const std::filesystem::path executable = mochi::storage::ParentDirectory(
        mochi::storage::ModuleFileName([](wchar_t* buffer, uint32_t capacity) {
            return GetModuleFileNameW(nullptr, buffer, capacity);
        }));
    static mochi::storage::Binding roots;
    return roots.Read(module, executable);
}
std::filesystem::path File()
{
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) ? roots.data / L"dlssnr-amd.ini" : std::filesystem::path {};
}
Options Read()
{
    std::string text; bool missing = false;
    const auto file = File();
    if (file.empty() || !lemmy::store::ReadText(file, text, missing)) text.clear();
    return ReadOptions(text);
}
bool Write(const Options& options)
{
    const auto updates = Updates(options, nullptr);
    const auto file = File();
    return updates && !file.empty() && lemmy::store::Save(file, *updates);
}
bool WriteChanges(const Options& options, const Options& baseline)
{
    const auto updates = Updates(options, &baseline);
    const auto file = File();
    return updates && !file.empty() && lemmy::store::Save(file, *updates);
}
bool OriginalModelInstalled()
{
    std::error_code error;
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) &&
        std::filesystem::is_regular_file(nr::model_paths::base(roots.data / L"dlssnr-amd", false), error);
}
bool Int4ModelInstalled()
{
    const auto& roots = StorageRoots();
    if (!mochi::storage::Usable(roots)) return false;
    const auto root = roots.data / L"dlssnr-amd";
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
// Back the host fields exercised by comparison and named-profile persistence.
template<class Visitor> void VisitHost(::Config& config,Visitor visit) {
    visit("NrSourceDetail",config.NrSourceDetail);
    visit("MochizukiOriginalModel",config.MochizukiOriginalModel);
    visit("MochizukiInt4",config.MochizukiInt4);
}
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
        const auto& roots=LemmylevniControls::StorageRoots();
        if(!mochi::storage::Usable(roots)){
            error="Mochizuki veri klasörü güvenli değil; bütün ayarlar korunuyor.";return false;
        }
        const auto modelRoot=roots.data/L"dlssnr-amd";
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
// Compile the Network widget and the two RenderMenu blocks that connect it to
// settings persistence. Other controls supply a changed option at that boundary.
#include "OptiScaler/dlssnr/backend/LemmylevniControlsMenu.h"
#include "OptiScaler/include/imgui/imgui_internal.h"

template<class Check>
void checkMenuFlags(const fs::path& root,Check check)
{
    using namespace DlssNr;
    Util::root=root/"host-fixture";
    fs::remove_all(Util::root/"dlssnr-amd");
    fs::create_directories(Util::root/"dlssnr-amd");
    const auto ini=Util::root/"dlssnr-amd.ini";
    const auto classic=Util::root/"dlssnr-amd/dlssnr.bin";
    fs::remove(classic);
    const lemmy::FileFixture settings{ini.string()};
    Config host;
    auto* config=&host;
    ImGui::CreateContext();
    auto& io=ImGui::GetIO();
    io.IniFilename=nullptr;io.DisplaySize=ImVec2(1000,800);io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.Fonts->AddFontDefault();
    ImVec2 button;
    float rowHeight=0,rowAdvance=0;
    enum class Edit {None,Fast,Interleaved,Warmup,Edge};
    auto frame=[&](Edit edit=Edit::None) {
        ImGui::NewFrame();ImGui::SetNextWindowPos(ImVec2(30,30));ImGui::SetNextWindowSize(ImVec2(700,600));
        ImGui::Begin("Network test");
        std::ifstream file(ini,std::ios::binary);
        auto lemmy=LemmylevniControls::ReadOptions(std::string(std::istreambuf_iterator<char>(file),{}));
        lemmy.model=LemmylevniControls::SelectedModel(lemmy.model,host.MochizukiOriginalModel.value,host.MochizukiInt4.value);
        const auto lemmyBeforeEdit=lemmy;
        bool lemmyChanged=false;
        const bool oldInstalled=fs::exists(classic), int4Installed=true, acoEnabled=true, rdna3=false;
        const char* int4Reason="unavailable";
        rowHeight=ImGui::GetTextLineHeight();
        rowAdvance=ImGui::GetTextLineHeightWithSpacing();
        ImGui::SeparatorText("Network");
            const bool networkSelected = LemmylevniControls::DrawNetwork(lemmy, oldInstalled,
                oldInstalled && int4Installed && acoEnabled && !rdna3, int4Reason);
            lemmyChanged |= networkSelected;

            
        button=ImGui::GetItemRectMin()+ImVec2(45,ImGui::GetFrameHeight()*.5f);
        switch(edit) {
        case Edit::Fast:lemmy.fast.on=!lemmy.fast.on;break;
        case Edit::Interleaved:lemmy.interleaved=3;break;
        case Edit::Warmup:lemmy.warmup=5;break;
        case Edit::Edge:lemmy.fast.halo_guard=.25f;break;
        case Edit::None:break;
        }
        lemmyChanged|=edit!=Edit::None;
        if (lemmyChanged)
            {
                if (!LemmylevniControls::WriteChanges(lemmy, lemmyBeforeEdit))
                    ImGui::TextColored(ImVec4(1, .5f, .3f, 1), "Could not save runtime settings. Host model choice was not changed.");
                else if (networkSelected)
                {
                    const auto flags = LemmylevniControls::ModelFlags(lemmy.model);
                    config->MochizukiInt4 = flags.int4;
                    config->MochizukiOriginalModel = flags.original;
                }
            }
        ImGui::End();ImGui::Render();
    };
    auto click=[&](ImVec2 p) {
        io.AddMousePosEvent(p.x,p.y);frame();
        io.AddMouseButtonEvent(0,true);frame();io.AddMouseButtonEvent(0,false);frame();frame();
    };
    auto select=[&](int row) {
        click(button);
        auto* popup=ImGui::FindWindowByName("##Combo_00");
        if(!popup||!popup->Active)throw std::runtime_error("real Network combo did not open");
        const auto p=popup->DC.CursorStartPos;
        click(ImVec2(p.x+50,p.y+row*rowAdvance+rowHeight*.5f));
    };
    frame();frame();
    for(const char* model:{"OPTIMIZED","old"}) {
        for(const auto edit:{Edit::Fast,Edit::Interleaved,Edit::Warmup,Edit::Edge}) {
            const auto initial=std::string("[Network]\nModel=")+model+"\n";
            std::ofstream(ini)<<initial;
            host.MochizukiOriginalModel.value=false;host.MochizukiInt4.value=false;
            frame(edit);
            std::ifstream saved(ini);
            const std::string written(std::istreambuf_iterator<char>(saved),{});
            check(written.starts_with(initial) && written.size()>initial.size() &&
                  !host.MochizukiOriginalModel.value && !host.MochizukiInt4.value &&
                  callerConfig(settings.Read(),host).network==1,
                  std::string("missing Classic keeps Small after unrelated menu edit: ")+model+" #"+std::to_string(int(edit)));
        }
    }
    std::ofstream(classic)<<"fixture";
    std::ofstream(ini)<<"[Network]\nModel=OPTIMIZED\n";
    host.MochizukiOriginalModel.value=false;
    frame();select(2);
    check(host.MochizukiOriginalModel.value&&!host.MochizukiInt4.value,
          "clicking the displayed Classic family explicitly commits host Original");
    host.MochizukiOriginalModel.value=false;host.MochizukiInt4.value=true;
    frame(Edit::Warmup);
    check(!host.MochizukiOriginalModel.value && host.MochizukiInt4.value,
          "unrelated menu edit preserves independently set host INT4 and Original flags");
    std::ofstream(ini)<<"[Network]\nModel=CC_SMALL_FP8\n";
    host.MochizukiOriginalModel.value=false;host.MochizukiInt4.value=false;
    frame();
    const auto attempted=lemmy::store::publishAttempts;
    lemmy::store::saveFault=lemmy::store::SaveFault::Publish;select(2);lemmy::store::saveFault=lemmy::store::SaveFault::None;
    check(lemmy::store::publishAttempts==attempted+1 && !host.MochizukiOriginalModel.value &&
          !host.MochizukiInt4.value && settings.Read().model==lemmy::kSmall,
          "failed model save preserves INI and host flags");
    select(3);
    check(host.MochizukiOriginalModel.value && host.MochizukiInt4.value,
          "successful explicit INT4 click applies both host flags");
    ImGui::DestroyContext();
}

#include "OptiScaler/dlssnr/backend/LemmylevniPageSettings.h"

template<class Check>
void checkComparisonPreset(const fs::path& root,Check check)
{
    using namespace DlssNr::Appearance;
    Util::root=root/"host-fixture";
    fs::remove_all(Util::root/"dlssnr-amd");
    fs::create_directories(Util::root/"dlssnr-amd");
    std::ofstream(Util::root/"dlssnr-amd/dlssnr.bin")<<"fixture";
    const auto ini=Util::root/"dlssnr-amd.ini";
    const auto contents=[&] {
        std::ifstream file(ini,std::ios::binary);
        return std::string(std::istreambuf_iterator<char>(file),{});
    };
    Config host;
    Config& config=host;
    const bool int4Supported=true;
    ResultPresetAdapter adapter{{config,int4Supported,{}, {}}};
    MenuAdapter fullProfile{config,int4Supported,{},{}};
    auto& lut=LemmyLut::Controls().current;
    std::optional<Document> undo;std::string error;
    for(const char* option:{"","Optimized=false\r\n","Optimized=1\r\n"}) {
        const std::string text=std::string("[Network]\r\n")+option+"Model = OpTiMiZeD ; chosen by user\r\n";
        std::ofstream(ini,std::ios::binary)<<text;
        host.NrSourceDetail=true;lut.enabled=true;
        const auto before=adapter.Capture();
        const auto target=ResultPreset::Target(before);
        const auto attempts=lemmy::store::publishAttempts;
        const bool applied=ApplyDocument(target,adapter,undo,error);
        check(applied && !host.NrSourceDetail.value && !lut.enabled && contents()==text,
              std::string("comparison applies without changing Network bytes: ")+option);
        ResultPreset preset;preset.Accept(before,adapter.Capture());
        const bool restored=ApplyDocument(preset.Restore(adapter.Capture()),adapter,undo,error);
        const auto read=lemmy::FileFixture{ini.string()}.Read();
        check(restored && host.NrSourceDetail.value && lut.enabled && contents()==text &&
              read.optimizedWanted==(std::string_view(option)!="Optimized=false\r\n") &&
              lemmy::store::publishAttempts==attempts,
              std::string("comparison restores host/LUT without publishing Network: ")+option);
    }

    // A user may select another network while comparing. Restore owns only
    // the captured host/LUT fields and must preserve the new Network choice.
    std::ofstream(ini,std::ios::binary)<<"[Network]\nModel=optimized\n";
    std::ofstream(Util::root/"dlssnr-amd/dlssnr-small.bin")<<"fixture";
    const auto prior=adapter.Capture();
    const bool comparing=ApplyDocument(ResultPreset::Target(prior),adapter,undo,error);
    ResultPreset active;active.Accept(prior,adapter.Capture());
    const std::string revised="[Network]\nModel=CC_SMALL_FP8 ; changed during comparison\n";
    std::ofstream(ini,std::ios::binary)<<revised;
    const auto publications=lemmy::store::publishAttempts;
    check(comparing && ApplyDocument(active.Restore(adapter.Capture()),adapter,undo,error) &&
          host.NrSourceDetail.value && lut.enabled && contents()==revised && callerConfig(lemmy::FileFixture{ini.string()}.Read()).network==1 &&
          lemmy::store::publishAttempts==publications,
          "restoring comparison preserves a newer user-selected model and exact INI");

    const std::string original="[Network]\r\nModel=optimized ; keep\r\nReset Warm-up = 1\r\n";
    std::ofstream(ini,std::ios::binary)<<original;
    const auto target=ResultPreset::Target(adapter.Capture());
    const auto attempts=lemmy::store::publishAttempts;
    undo.reset();
    fs::remove(Util::root/"dlssnr-amd/dlssnr.bin");
    check(!ApplyDocument(target,adapter,undo,error) && !undo && host.NrSourceDetail.value && lut.enabled,
          "missing model blocks comparison before host/LUT commit");
    std::ofstream(Util::root/"dlssnr-amd/dlssnr.bin")<<"fixture";
    LemmyLut::Controls().failPrepare=true;
    check(!ApplyDocument(target,adapter,undo,error) && !undo && host.NrSourceDetail.value && lut.enabled,
          "rejected LUT preparation blocks comparison before commit");
    LemmyLut::Controls().failPrepare=false;

    auto requested=target;requested.network["Reset Warm-up"]="6";
    check(!ApplyDocument(requested,adapter,undo,error) && !undo && host.NrSourceDetail.value && lut.enabled &&
          contents()==original && lemmy::store::publishAttempts==attempts,
          "comparison rejects a changed Network request without writing");
    std::ofstream(ini,std::ios::binary)<<"[Network]\nModel=optimized\nReset Warm-up=4\n";
    check(!ApplyDocument(target,adapter,undo,error) && !undo && host.NrSourceDetail.value && lut.enabled &&
          lemmy::FileFixture{ini.string()}.Read().warmup==4 && lemmy::store::publishAttempts==attempts,
          "comparison checks current INI against captured Network before commit");

    const auto changedPreference=original+"Optimized=0\r\n";
    std::ofstream(ini,std::ios::binary)<<changedPreference;
    check(!ApplyDocument(target,adapter,undo,error) && !undo && host.NrSourceDetail.value && lut.enabled &&
          contents()==changedPreference && lemmy::store::publishAttempts==attempts,
          "comparison rejects a stale target when only Optimized changed");

    // A named profile still uses the full transactional write.
    std::ofstream(ini,std::ios::binary)<<original;
    host.NrSourceDetail=true;lut.enabled=true;undo.reset();
    const auto beforeProfile=lemmy::store::publishAttempts;
    lemmy::store::saveFault=lemmy::store::SaveFault::Publish;
    const bool rejected=!ApplyDocument(requested,fullProfile,undo,error);
    lemmy::store::saveFault=lemmy::store::SaveFault::None;
    check(rejected && !undo && !error.empty() && host.NrSourceDetail.value && lut.enabled &&
          contents()==original && lemmy::store::publishAttempts==beforeProfile+1,
          "failed full profile publication leaves host, LUT and INI intact");
    const bool applied=ApplyDocument(requested,fullProfile,undo,error);
    check(applied && undo && !host.NrSourceDetail.value && !lut.enabled &&
          lemmy::FileFixture{ini.string()}.Read().warmup==6,
          "normal named profile still applies a changed Network option");
}

template<class Check>
void checkNamedProfilePreference(const fs::path& root,Check check)
{
    using namespace DlssNr::Appearance;
    using namespace DlssNr::LemmylevniControls;
    using lemmy::store::SaveFault;
    Util::root=root/"host-fixture";
    fs::remove_all(Util::root/"dlssnr-amd");
    const auto data=Util::root/"dlssnr-amd";
    fs::create_directories(data);
    std::ofstream(data/"dlssnr.bin")<<"fixture";
    std::ofstream(data/"dlssnr-small.bin")<<"fixture";
    const auto ini=Util::root/"dlssnr-amd.ini";
    const auto profilePath=Util::root/"saved.ini";
    const lemmy::FileFixture settings{ini.string()};
    auto writeIni=[&](const std::string& text){std::ofstream(ini,std::ios::binary)<<text;};
    auto bytes=[](const fs::path& path) {
        std::ifstream file(path,std::ios::binary);
        return std::string(std::istreambuf_iterator<char>(file),{});
    };
    Config host;MenuAdapter adapter{host,true,{},{}};
    auto& lut=LemmyLut::Controls().current;
    std::optional<Document> undo;std::string error;
    const std::string implied="[Network]\r\nModel = OpTiMiZeD ; user choice\r\n";
    const auto apply=[&](const Document& doc){return ApplyDocument(doc,adapter,undo,error);};

    for(bool wanted:{false,true}) {
        writeIni(wanted?implied:implied+"Optimized=false\r\n");
        host.NrSourceDetail=false;lut.enabled=false;
        const auto captured=adapter.Capture();
        lemmy::store::FileOps disk(profilePath);
        Document loaded;
        const bool saved=SaveDocument(captured,disk) && Parse(bytes(profilePath),loaded,error);
        const std::string wire=wanted?"1":"0";
        check(saved && loaded==captured && loaded.network.at("Model")=="CC_SILVER_AARDWOLD" &&
              loaded.network.at("Optimized")==wire,"named profile saves normalized Model and effective Optimized="+wire);

        writeIni(wanted?implied+"Optimized=0\r\n":implied);
        host.NrSourceDetail=true;lut.enabled=true;
        const auto before=adapter.Capture();
        check(apply(loaded) && undo && *undo==before && !host.NrSourceDetail.value && !lut.enabled &&
              settings.Read().optimizedWanted==wanted && callerConfig(settings.Read(),host).network==(wanted?3:0),
              "loading saved profile overrides opposite current preference: "+wire);
        if(!undo)throw std::runtime_error("missing undo after successful profile application");
        const auto previous=*undo;
        const auto published=bytes(ini);
        for(auto fault:{SaveFault::Lock,SaveFault::Read,SaveFault::Stage,SaveFault::Publish}) {
            lemmy::store::saveFault=fault;
            const bool failed=!apply(previous);
            lemmy::store::saveFault=SaveFault::None;
            check(failed && undo && *undo==previous && bytes(ini)==published && !host.NrSourceDetail.value && !lut.enabled,
                  "failed undo preserves retry target, INI, host and LUT (fault "+std::to_string(int(fault))+")");
        }
        fs::remove(data/"dlssnr.bin");
        check(!apply(previous) && undo && *undo==previous && bytes(ini)==published && !host.NrSourceDetail.value && !lut.enabled,
              "model preflight failure preserves undo and published state");
        std::ofstream(data/"dlssnr.bin")<<"fixture";
        LemmyLut::Controls().failPrepare=true;
        const bool lutRejected=!apply(previous);
        LemmyLut::Controls().failPrepare=false;
        check(lutRejected && undo && *undo==previous && bytes(ini)==published && !host.NrSourceDetail.value && !lut.enabled,
              "LUT preflight failure preserves undo and published state");
        check(apply(previous) && host.NrSourceDetail.value && lut.enabled && settings.Read().optimizedWanted!=wanted &&
              callerConfig(settings.Read(),host).network==(wanted?0:3),"successful undo restores previous preference and host/LUT");
    }

    Document legacy;
    check(Parse("[Profile]\nSchema=1\nName=Legacy\n[Network]\nModel=CC_SILVER_AARDWOLD\n",legacy,error) &&
          !legacy.network.contains("Optimized"),"old Schema 1 document parses without an Optimized field");
    for(bool wanted:{true,false}) {
        writeIni(wanted?implied:implied+"Optimized=0\r\n");
        check(apply(legacy) && settings.Read().optimizedWanted==wanted && callerConfig(settings.Read(),host).network==(wanted?3:0),
              std::string("legacy profile inherits current optimization: ")+(wanted?"true":"false"));
    }

    const std::string header="[Profile]\nSchema=1\nName=Partial\n[Network]\n";
    for(const char* bad:{"auto","yes","bad","1\nOptimized=0"}) {
        Document invalid;
        check(!Parse(header+"Optimized="+bad+"\n",invalid,error),"invalid or repeated profile Optimized value rejected");
    }
    for(const char* value:{"true","false","1","0"}) {
        writeIni("[Network]\nModel=experimental\nReset Warm-up=6\n");
        Document partial;
        const bool wanted=std::string_view(value)=="true"||std::string_view(value)=="1";
        check(Parse(header+"Optimized="+value+"\n",partial,error) && apply(partial) &&
              settings.Read().optimizedWanted==wanted && settings.Read().warmup==6 && callerConfig(settings.Read(),host).network==2,
              std::string("partial Optimized profile preserves Experimental and warm-up: ")+value);
    }

    writeIni(implied);
    const auto initial=Read();
    auto selection=initial;selection.model=lemmy::kSmall;
    check(WriteChanges(selection,initial) && settings.Read().model==lemmy::kSmall && settings.Read().optimizedWanted &&
          bytes(ini).find("Optimized = 1")!=std::string::npos && callerConfig(settings.Read(),host).network==1,
          "model edit materializes unchanged implicit true on Small");
    auto off=selection;off.optimizedWanted=false;
    check(WriteChanges(off,selection) && !settings.Read().optimizedWanted && settings.Read().model==lemmy::kSmall,
          "preference-only edit changes Optimized without changing Small");

    struct ResetCase {const char* name;std::string ini;bool wanted;};
    for(const auto& c:std::vector<ResetCase>{{"implicit alias",implied,true},
            {"explicit on","[Network]\nModel=experimental\nOptimized=1\n",true},
            {"explicit off","[Network]\nModel=small\nOptimized=false\n",false},
            {"no preference","[Network]\nModel=small\n",false}}) {
        writeIni(c.ini);
        auto preview=Read();const int previousModel=preview.model;
        bool resetHost=false;
        lemmy::store::saveFault=SaveFault::Publish;
        const bool failed=!ResetPage(preview,Write,[&]{resetHost=true;});
        lemmy::store::saveFault=SaveFault::None;
        check(failed && !resetHost && preview.model==previousModel && preview.optimizedWanted==c.wanted && bytes(ini)==c.ini,
              std::string("failed page reset preserves preview, host and exact INI: ")+c.name);
        const bool reset=ResetPage(preview,Write,[&]{resetHost=true;});
        const auto read=settings.Read();
        check(reset && resetHost && preview.model==lemmy::kOld && preview.optimizedWanted==c.wanted &&
              read.model==lemmy::kOld && read.optimizedWanted==c.wanted &&
              callerConfig(read,host).network==(c.wanted?3:0),
              std::string("page reset restores Classic and retains user's optimization: ")+c.name);
    }

    writeIni(implied);
    auto request=adapter.Capture();request.host["MochizukiInt4"]="true";
    const auto priorUndo=undo;
    fs::remove(data/"dlssnr-int4.bin");
    check(!apply(request) && undo==priorUndo && bytes(ini)==implied && !host.MochizukiInt4.value,
          "missing INT4 rejects profile with preference and undo intact");
    for(const auto* dir:{"int4/shaders/temporal","int4/vit","aco/int4/records"})fs::create_directories(data/dir);
    std::ofstream(data/"dlssnr-int4.bin")<<"fixture";std::ofstream(data/"int4/settings.txt")<<"fixture";
    host.MochizukiAco=false;
    check(!apply(request) && undo==priorUndo && bytes(ini)==implied && !host.MochizukiInt4.value,
          "ACO-off rejects requested INT4 without clearing preference");
    host.MochizukiAco=true;
    check(apply(request) && host.MochizukiInt4.value && settings.Read().optimizedWanted &&
          callerConfig(settings.Read(),host).network==0 && callerConfig(settings.Read(),host).int4_mixed==1 &&
          callerConfig(settings.Read(),host,true).int4_mixed==0,"INT4 and RDNA3 gating preserve stored Optimized");
    host.MochizukiInt4=false;
    check(callerConfig(settings.Read(),host,true).network==0 && callerConfig(settings.Read(),host).network==3,
          "stored preference runs when caller gating permits it");
    fs::remove(data/"dlssnr.bin");
    check(settings.Read().optimizedWanted && callerConfig(settings.Read(),host).network==1,
          "missing Classic falls back to Small without erasing stored preference");
}

int main(int argc,char** argv){
    if(argc!=2)return 2;const fs::path root=argv[1];fs::create_directories(root);
    int failures=0,checks=0;
    auto check=[&](bool ok,const std::string& name){++checks;std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';failures+=!ok;};
    auto file=[](const fs::path& p,const char* text="fixture"){fs::create_directories(p.parent_path());std::ofstream(p)<<text;};
    using namespace DlssNr;
    // One process has one module/data root. Reset payloads, never its module identity.
    Util::root=root/"host-fixture";fs::create_directories(Util::root);
    for(const bool current:{false,true}){
        fs::remove_all(Util::root/"dlssnr-amd");
        const auto data=Util::root/"dlssnr-amd";
        file(data/(current?"CC_SMALL_FP8.bin":"dlssnr-small.bin"));
        file(data/(current?"CC_SILVER_AARDWOLD.bin":"dlssnr.bin"));
        const std::string tag=current?"current":"legacy";
        check(LemmylevniControls::OriginalModelInstalled(),tag+" original model is offered");
        file(Util::root/"dlssnr-amd.ini","[Network]\nModel = CC_SILVER_AARDWOLD\nFast Passes = 1\nFast Method = edit strength\nInterleaved Passes = 3\n");
        lemmy::FileFixture settings{(Util::root/"dlssnr-amd.ini").string()};const auto read=settings.Read();
        check(read.oldAvailable&&read.original&&read.Effective()==lemmy::kOld,tag+" runtime settings keep requested original");
        check(read.fast.on&&read.fast.method==nr::fast::kEditStrength&&read.interleaved==3,tag+" fast and interleaved choices survive");
        Config config;
        for(const char* model:{"CC_SMALL_FP8","CC_SILVER_AARDWOLD"}){
            Appearance::Document profile;profile.network["Model"]=model;std::string error;
            Appearance::MenuAdapter adapter{config,true,{},{}};
            check(adapter.Prepare(profile,error),tag+" profile prepares "+model+": "+error);
        }
    }
    // Real File::Read parses on-disk settings. Network integers below are
    // literal RuntimeConfig wire values (classic=0, small=1, experimental=2, optimized=3).
    const auto ini=Util::root/"dlssnr-amd.ini";
    const lemmy::FileFixture settings{ini.string()};
    struct Case {const char* name;const char* lines;int network;bool optimized;};
    const Case cases[]={
        {"default", "", 0, false},
        {"canonical alias", "Model=CC_SILVER_AARDWOLD_OPTIMIZED", 3, true},
        {"mixed-case short alias", "mOdEl= OpTiMiZeD ; comment", 3, true},
        {"false before alias", "Optimized=no\nModel=OPTIMIZED", 0, false},
        {"false after alias", "Model=OPTIMIZED\nOptimized=Off", 0, false},
        {"true before alias", "Optimized=YeS\nModel=OPTIMIZED", 3, true},
        {"true after alias", "Model=OPTIMIZED\nOptimized=1", 3, true},
        {"invalid boolean only", "Optimized=invalid\nModel=OPTIMIZED\nOptimized=2", 3, true},
        {"last valid false", "Optimized=on\nOptimized=0\nModel=OPTIMIZED\nOptimized=oops", 0, false},
        {"last valid true", "Optimized=0\nModel=OPTIMIZED\nOptimized=true\nOptimized=oops", 3, true},
        {"alias then old", "Model=OPTIMIZED\nModel=old", 0, false},
        {"alias then small", "Model=OPTIMIZED\nModel=CC_SMALL_FP8", 1, false},
        {"alias then experimental", "Model=OPTIMIZED\nModel=experimental", 2, false},
        {"alias then unknown", "Model=OPTIMIZED\nModel=unknown", 1, false},
        {"old then alias", "Model=old\nModel=OPTIMIZED # last", 3, true},
        {"small with explicit true", "Model=small\nOptimized=on", 1, true},
        {"experimental with explicit true", "Optimized=yes\nModel=experimental", 2, true},
        {"ignore unrelated section", "Model=OPTIMIZED\n[Other]\nOptimized=0\nModel=small", 3, true}
    };
    for(const auto& c:cases) {
        const std::string text=std::string("\xEF\xBB\xBF[ NeTwOrK ]\r\n")+c.lines;
        file(ini,text.c_str());
        const auto read=settings.Read();
        check(callerConfig(read).network==c.network && read.optimizedWanted==c.optimized,c.name);
    }
    for(const auto& c:std::vector<Case>{{"persist implied","",3,true},
            {"persist explicit false","Optimized=0\r\n",0,false},{"persist explicit true","Optimized=yes\r\n",3,true}}) {
        const std::string prefix=std::string("[Network]\r\n")+c.lines+"Model = OpTiMiZeD ; preserve spelling\r\n";
        const auto initial=prefix+"Reset Warm-up = 1\r\n";
        file(ini,initial.c_str());
        const auto before=LemmylevniControls::ReadOptions(initial);
        auto edit=before;edit.warmup=5;
        const bool saved=LemmylevniControls::WriteChanges(edit,before);
        std::ifstream input(ini,std::ios::binary);
        const std::string written(std::istreambuf_iterator<char>(input),{});
        const auto read=settings.Read();
        check(saved && written==prefix+"Reset Warm-up = 5\r\n" && read.optimizedWanted==c.optimized &&
              callerConfig(read).network==c.network,c.name);
    }
    file(ini,"[Network]\nModel=OPTIMIZED");
    const auto optimized=settings.Read();
    Config int4Host;int4Host.MochizukiInt4.value=true;
    const auto int4Config=callerConfig(optimized,int4Host);
    check(int4Config.network==0&&int4Config.int4_mixed==1,"host INT4 takes Classic");
    int4Host.MochizukiAco.value=false;
    const auto acoOff=callerConfig(optimized,int4Host);
    check(acoOff.network==3&&acoOff.int4_mixed==0,"ACO off suppresses host INT4");
    check(callerConfig(optimized,{},true).network==0,"RDNA3 suppresses optimized request");
    file(ini,"[Network]\nModel=CC_SMALL_FP8");
    Config originalHost;originalHost.MochizukiOriginalModel.value=true;
    check(callerConfig(settings.Read(),originalHost).network==0,"host Original overrides Small");
    file(ini,"[Network]\nModel=CC_SILVER_AARDWOLD_OPTIMIZED");
    // A newer name never masks an existing invalid legacy entry in a profile.
    const auto data=Util::root/"dlssnr-amd";
    Config config;Appearance::Document profile;profile.network["Model"]="CC_SMALL_FP8";
    Appearance::MenuAdapter adapter{config,true,{},{}};std::string error;
    fs::create_symlink(data/"missing-target.bin",data/"dlssnr-small.bin");
    check(!adapter.Prepare(profile,error),"dangling legacy link is not hidden by current alias");
    fs::remove(data/"dlssnr-small.bin");file(data/"dlssnr-small.bin","");
    check(!adapter.Prepare(profile,error),"empty legacy selection is not hidden by current alias");
    fs::remove(data/"dlssnr-small.bin");fs::remove(data/"CC_SMALL_FP8.bin");
    fs::create_symlink(data/"CC_SILVER_AARDWOLD.bin",data/"CC_SMALL_FP8.bin");
    check(!adapter.Prepare(profile,error),"alias reparse point is rejected by actual profile preflight");
    fs::remove(data/"CC_SMALL_FP8.bin");fs::remove(data/"CC_SILVER_AARDWOLD.bin");
    check(!LemmylevniControls::OriginalModelInstalled(),"missing family is unavailable");
    lemmy::FileFixture missing{(Util::root/"dlssnr-amd.ini").string()};const auto fallback=missing.Read();
    check(!fallback.oldAvailable&&!fallback.original&&fallback.optimizedWanted&&callerConfig(fallback).network==1,"missing Classic falls back to Small for an optimized alias");
    file(ini,"[Network]\nModel=original");
    check(missing.Read().Effective()==lemmy::kSmall,"missing original retains existing small fallback");
    checkMenuFlags(root,check);
    checkComparisonPreset(root,check);
    checkNamedProfilePreference(root,check);
    std::cout<<"RESULT "<<checks-failures<<" passed, "<<failures<<" failed\n";return failures?1:0;
}
