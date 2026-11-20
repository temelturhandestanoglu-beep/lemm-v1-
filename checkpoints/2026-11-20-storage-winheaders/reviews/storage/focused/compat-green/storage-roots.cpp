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

using HMODULE = void*; using LPCWSTR = const wchar_t*;
constexpr DWORD MAX_PATH=260,GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2;
namespace fixture { int hostToken,runtimeToken; fs::path hostModule,runtimeModule,exeModule; }
HMODULE dllModule=&fixture::hostToken;
DWORD GetModuleFileNameW(HMODULE module,wchar_t* output,DWORD capacity) {
    const auto& file=!module?fixture::exeModule:module==&fixture::runtimeToken?fixture::runtimeModule:fixture::hostModule;
    const auto name=file.wstring(); if(!capacity)return 0;
    const auto count=std::min<DWORD>(capacity-1,static_cast<DWORD>(name.size()));
    std::copy_n(name.data(),count,output);output[count]=0;
    return name.size()>=capacity?capacity:count;
}
bool GetModuleHandleExW(DWORD,LPCWSTR,HMODULE* result){*result=&fixture::runtimeToken;return true;}
extern "C" int32_t LmxxfNrGetApi(uint32_t,LmxxfNrApi*){return 0;}
#define LOG_INFO(...) ((void)0)
#define __declspec(x)
namespace Util {fs::path root;fs::path DllPath();fs::path ExePath(){return fixture::exeModule;}}
std::filesystem::path Util::DllPath()
{
    static std::filesystem::path dll;

    if (dll.empty())
    {
        wchar_t dllPath[MAX_PATH];
        GetModuleFileNameW(dllModule, dllPath, MAX_PATH);
        dll = std::filesystem::path(dllPath);

        LOG_INFO("{0}", wstring_to_string(dll.wstring()));
    }

    return dll;
}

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
const mochi::storage::Roots& StorageRoots()
{
    static const auto roots = mochi::storage::Resolve(Util::DllPath().parent_path(), Util::ExePath().parent_path());
    return roots;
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
// Actual production bodies are inserted by test_mochizuki_storage_roots20.py.
// Win32 module/COM/publication seams below own no path-selection algorithm.
#include "OptiScaler/dlssnr/backend/NrEngineAssets.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include <memory>
#include <new>

DWORD GetFileAttributesW(const wchar_t* text) { return GetFileAttributesW(fs::path(text).string().c_str()); }
namespace RuntimeRoot {
std::wstring DllDirectory()
{
    HMODULE mod = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&LmxxfNrGetApi), &mod);
    if (!mod)
        return {};
    // GetModuleFileNameW truncates to the buffer and returns its size then: grow it until the name fits.
    std::wstring path(MAX_PATH, L'\0');
    for (;;)
    {
        const DWORD n = GetModuleFileNameW(mod, path.data(), DWORD(path.size()));
        if (!n)
            return {};
        if (n < path.size())
        {
            path.resize(n);
            break;
        }
        if (path.size() >= 65536)
            return {};
        path.resize(path.size() * 2);
    }
    const size_t slash = path.find_last_of(L"\\/");
    if (slash == std::wstring::npos)
        return {};
    path.resize(slash);
    return path;
}
std::wstring ExecutableDirectory()
{
    std::wstring exe(32768, L'\0');
    const DWORD n = GetModuleFileNameW(nullptr, exe.data(), DWORD(exe.size()));
    exe.resize(n < exe.size() ? n : 0);
    const auto slash = exe.find_last_of(L"\\/");
    return slash == std::wstring::npos ? std::wstring {} : exe.substr(0, slash);
}
mochi::storage::Binding& DataRoots()
{
    static mochi::storage::Binding roots;
    return roots;
}
bool BindDataDirectory(const wchar_t* requested, bool explicitRoot)
{
    try {
        if (explicitRoot && (!requested || !requested[0])) return false;
        const std::filesystem::path data = explicitRoot ? requested : L"";
        return DataRoots().Bind(DllDirectory(), ExecutableDirectory(), explicitRoot ? &data : nullptr);
    } catch (...) { return false; }
}
std::wstring DataDirectory()
{
    static const std::wstring directory = [] {
        const auto roots = DataRoots().Read(DllDirectory(), ExecutableDirectory());
        if (!roots.valid) throw std::runtime_error("Mochizuki data root is invalid or unsafe");
        return roots.data.wstring();
    }();
    return directory;
}
struct IUnknown {
    bool valid = true;
    void QueryInterface(IUnknown** output) { *output = valid ? this : nullptr; }
};
#define IID_PPV_ARGS(output) output
struct Session {
    bool zeroOutputFallback = false, aco = false;
    int hooks = 0;
    IUnknown* device = nullptr;
    IUnknown* queue = nullptr;
};
int Hooks() { return 0; }
std::string error;
int32_t Fail(int32_t code, const char* message) { error = message; return code; }
int32_t Create(const LmxxfNrCreateInfo* info, void** context)
{
    if (!info || !context || info->struct_size != sizeof(LmxxfNrCreateInfo))
        return Fail(LMXXF_NR_INVALID_ARGUMENT, "Create: struct_size mismatch");
    if (!info->device || !info->queue)
        return Fail(LMXXF_NR_INVALID_ARGUMENT, "Create: device and queue required");
    if (info->flags & ~uint32_t(LMXXF_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK | LMXXF_NR_CREATE_FLAG_ACO | LMXXF_NR_CREATE_FLAG_DATA_ROOT))
        return Fail(LMXXF_NR_INVALID_ARGUMENT, "Create: unknown flags");
    auto* s = new (std::nothrow) Session;
    if (!s)
        return Fail(LMXXF_NR_FAILED, "Create: out of memory");
    s->zeroOutputFallback = (info->flags & LMXXF_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK) != 0;
    s->aco = (info->flags & LMXXF_NR_CREATE_FLAG_ACO) != 0;
    s->hooks = Hooks();
    static_cast<IUnknown*>(info->device)->QueryInterface(IID_PPV_ARGS(&s->device));
    static_cast<IUnknown*>(info->queue)->QueryInterface(IID_PPV_ARGS(&s->queue));
    if (!s->device || !s->queue)
    {
        delete s;
        return Fail(LMXXF_NR_INVALID_ARGUMENT, "Create: device or queue is not a D3D12 object");
    }
    // Commit only after all session admission checks. A failed Create cannot
    // consume the process root, and a later session cannot replace it.
    if (!BindDataDirectory(info->assets_directory, (info->flags & LMXXF_NR_CREATE_FLAG_DATA_ROOT) != 0))
    {
        delete s;
        return Fail(LMXXF_NR_INVALID_ARGUMENT, "Create: data root is unsafe or conflicts with the process root");
    }
    *context = s;
    return LMXXF_NR_OK;
}
extern "C" __declspec(dllexport) uint32_t MochizukiNrGetFeatures(void) { return MOCHIZUKI_NR_FEATURE_ANY_QUEUE | MOCHIZUKI_NR_FEATURE_OBSERVED_WORK | MOCHIZUKI_NR_FEATURE_STAGE_TIMING | MOCHIZUKI_NR_FEATURE_FAST_SINGLE | MOCHIZUKI_NR_FEATURE_DATA_ROOT; }
}
namespace HostRoot {
bool ConfigureMochizukiDataRoot(const mochi::storage::Roots& roots, uint32_t features,
                              std::wstring& assets, LmxxfNrCreateInfo& info)
{
    if (!mochi::storage::Usable(roots)) return false;
    if (features & MOCHIZUKI_NR_FEATURE_DATA_ROOT) {
        assets = roots.data.wstring();
        info.assets_directory = assets.c_str();
        info.flags |= LMXXF_NR_CREATE_FLAG_DATA_ROOT;
        return true;
    }
    // An old runtime ignores assets_directory. It is safe only when its local
    // data is still present and agrees with the host's frozen root.
    return mochi::storage::SamePath(roots.module, roots.data) &&
        mochi::storage::DirectoryEntry(roots.module / L"dlssnr-amd") == mochi::storage::Entry::Directory;
}
bool RuntimeModuleMatches(HMODULE module, const std::filesystem::path& expected)
{
    std::wstring path(MAX_PATH, L'\0');
    for (;;) {
        const DWORD size = GetModuleFileNameW(module, path.data(), static_cast<DWORD>(path.size()));
        if (!size) return false;
        if (size < path.size()) {
            path.resize(size);
            return mochi::storage::SamePath(path, expected);
        }
        if (path.size() >= 65536) return false;
        path.resize(path.size() * 2);
    }
}
}

static std::string bytes(const fs::path& file) {
    std::ifstream in(file, std::ios::binary);
    return {std::istreambuf_iterator<char>(in), {}};
}
static void file(const fs::path& path, const std::string& text) {
    fs::create_directories(path.parent_path());
    std::ofstream out(path, std::ios::binary); out << text;
    if (!out.good()) throw std::runtime_error("fixture file write failed");
}
static void data(const fs::path& root, int warmup) {
    file(root / "dlssnr-amd/dlssnr.bin", "model-presence sentinel only");
    file(root / "dlssnr-amd.ini", "[Network]\nModel=OPTIMIZED\nReset Warm-up=" + std::to_string(warmup) + "\n");
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const fs::path scratch = argv[1]; const std::string scenario = argv[2];
    if (fs::exists(scratch)) return 3;
    const auto game = scratch / "game";
    if (scenario == "library-junction") {
        fs::create_directories(scratch / "real-game");
        fs::create_directory_symlink(scratch / "real-game", game);
    }
    const bool same = scenario == "normal" || scenario == "x86";
    const auto module = scenario == "normal" ? game : scenario == "x86" ? game / "OptiScaler64" : game / "_storage_";
    const auto executable = scenario == "x86" ? module : game;
    fs::create_directories(module); fs::create_directories(executable);
    fixture::hostModule = module / "OptiScaler.dll";
    fixture::runtimeModule = module / "MochizukiNrRuntime.dll";
    fixture::exeModule = executable / (scenario == "x86" ? "OptiScalerDx9Host.exe" : "game.exe");
    Util::root = module;
    for (const auto& path : {fixture::hostModule, fixture::runtimeModule, fixture::exeModule})
        file(path, "module path sentinel, not an executable");
    if (scenario != "no-data") data(executable, 7);
    if (scenario == "x86") data(game, 1); // The original x86 game's files must not win.
    if (scenario == "both") data(module, 3);
    if (scenario == "invalid-local-file") file(module / "dlssnr-amd", "not a directory");
    if (scenario == "invalid-local-link") fs::create_directory_symlink(executable / "dlssnr-amd", module / "dlssnr-amd");
    int failed = 0, checks = 0;
    const auto check = [&](bool passed, const char* name) { ++checks; failed += !passed;
        std::cout << (passed ? "PASS " : "FAIL ") << name << '\n'; };
    using namespace DlssNr;
    RuntimeRoot::IUnknown device, queue;
    auto create = [&](const fs::path& requested, uint32_t flags, void** output) {
        const auto wide = requested.wstring();
        LmxxfNrCreateInfo info{}; info.struct_size = sizeof(info);
        info.device = &device; info.queue = &queue; info.assets_directory = wide.c_str(); info.flags = flags;
        return RuntimeRoot::Create(&info, output);
    };
    const auto destroy = [](void* session) { delete static_cast<RuntimeRoot::Session*>(session); };
    constexpr uint32_t bindingFlag = 4u;
    if (scenario == "path-equality") {
        const auto unicode = module / fs::path(std::u8string(u8"İstanbul-çağrı"));
        check(mochi::storage::SamePath(module, module / ""), "trailing separator keeps root identity");
        check(mochi::storage::SamePath(unicode, unicode / ""), "root equality preserves Unicode names with trailing separator");
        check(!mochi::storage::SamePath(module, module / "other"), "different directory remains different");
#ifdef _WIN32
        check(mochi::storage::SamePath(L"C:\\Games\\İstanbul\\", L"c:\\games\\İstanbul"), "Windows root equality ignores case without lossy conversions");
#endif
    } else if (scenario == "host-request") {
#if 1
        auto roots = mochi::storage::Resolve(module, executable);
        LmxxfNrCreateInfo info{}; info.flags = 3;
        std::wstring assets = (module / "lmxxf-modules").wstring(); info.assets_directory = assets.c_str();
        check(!HostRoot::ConfigureMochizukiDataRoot(roots, 0, assets, info), "legacy runtime refuses split-root host request");
        check(info.flags == 3, "rejected legacy request preserves unrelated flags");
        check(HostRoot::ConfigureMochizukiDataRoot(roots, 16, assets, info) && info.flags == 7 && fs::path(info.assets_directory) == executable,
            "capable runtime receives selected root and preserves zero-fallback and ACO flags");
        data(module, 3); roots = mochi::storage::Resolve(module, executable);
        info.flags = 3; assets = module.wstring(); info.assets_directory = assets.c_str();
        check(HostRoot::ConfigureMochizukiDataRoot(roots, 0, assets, info) && info.flags == 3,
            "legacy runtime remains supported with valid co-located local data");
        fs::remove_all(module / "dlssnr-amd");
        check(!HostRoot::ConfigureMochizukiDataRoot(roots, 0, assets, info), "removed local data cannot silently redirect a legacy runtime");
        check(HostRoot::RuntimeModuleMatches(&fixture::runtimeToken, fixture::runtimeModule), "actual expected runtime module path is accepted");
        const auto expected = fixture::runtimeModule; fixture::runtimeModule = executable / "MochizukiNrRuntime.dll";
        check(!HostRoot::RuntimeModuleMatches(&fixture::runtimeToken, expected), "another loaded DLL cannot stand in for the validated module copy");
#else
        check(false, "host does not yet negotiate a shared data-root contract");
#endif
    } else if (scenario == "features") {
        check((RuntimeRoot::MochizukiNrGetFeatures() & 16u) != 0, "runtime advertises explicit data-root binding");
    } else if (scenario == "bind-twice") {
        void* first = nullptr; const auto one = create(executable, bindingFlag, &first);
        check(one == LMXXF_NR_OK && first, "first valid Create accepts explicit executable data root");
        data(module, 3);
        void* again = nullptr; check(create(executable, bindingFlag, &again) == LMXXF_NR_OK && again,
            "second Create with same data root is idempotent");
        void* rejected = nullptr; check(create(module, bindingFlag, &rejected) != LMXXF_NR_OK && !rejected,
            "second Create cannot change process data root");
        check(fs::path(RuntimeRoot::DataDirectory()) == executable, "rejected rebind leaves first root selected");
        destroy(first); destroy(again); destroy(rejected);
    } else if (scenario == "early-access") {
        check(fs::path(RuntimeRoot::DataDirectory()) == executable, "early data access selects executable fallback");
        data(module, 3);
        void* rejected = nullptr; check(create(module, bindingFlag, &rejected) != LMXXF_NR_OK && !rejected,
            "Create refuses to replace root already consumed by data or log access");
        void* accepted = nullptr; check(create(executable, bindingFlag, &accepted) == LMXXF_NR_OK && accepted,
            "Create accepts the already consumed root");
        destroy(rejected); destroy(accepted);
    } else if (scenario == "invalid-create") {
        void* context = nullptr;
        device.valid = false;
        check(create(executable, bindingFlag, &context) != LMXXF_NR_OK && !context,
            "failed device validation does not publish a session");
        device.valid = true;
        data(module, 3);
        check(create(scratch / "unrelated", bindingFlag, &context) != LMXXF_NR_OK && !context,
            "arbitrary data root is rejected without a session");
        check(create(module, bindingFlag, &context) == LMXXF_NR_OK && context,
            "failed Create did not freeze another root");
        check(fs::path(RuntimeRoot::DataDirectory()) == module, "successful Create owns the selected module root");
        destroy(context);
    } else if (scenario == "frozen-executable") {
        check(LemmylevniControls::Read().warmup == 7, "host chooses executable before runtime starts");
        data(module, 3);
        void* context = nullptr;
        check(create(executable, bindingFlag, &context) == LMXXF_NR_OK && context,
            "Create honors earlier host choice after local data appears");
        check(LemmylevniControls::Read().warmup == 7 && fs::path(RuntimeRoot::DataDirectory()) == executable,
            "host and runtime keep executable choice for process lifetime");
        destroy(context);
    } else if (scenario == "legacy-create") {
        void* context = nullptr;
        check(create(module / "lmxxf-modules", 0, &context) == LMXXF_NR_OK && context,
            "legacy Create keeps old assets-directory meaning");
        check(fs::path(RuntimeRoot::DataDirectory()) == executable,
            "legacy host retains executable fallback rather than treating modules as data");
        destroy(context);
    } else if (scenario == "invalid-local-file" || scenario == "invalid-local-link") {
        const auto before = bytes(executable / "dlssnr-amd.ini");
        auto options = LemmylevniControls::Read(); auto edited = options; edited.warmup = 2;
        check(!LemmylevniControls::WriteChanges(edited, options), "unsafe local candidate blocks settings publication");
        check(!fs::exists(module / "dlssnr-amd.ini") && bytes(executable / "dlssnr-amd.ini") == before,
            "unsafe local data is not masked by a fallback or a new shadow INI");
    } else {
        const auto expected = same || scenario == "both" || scenario == "no-data" ? module : executable;
        const int initial = scenario == "both" ? 3 : scenario == "no-data" ? 0 : 7;
                static const auto& storageRoots = LemmylevniControls::StorageRoots();
        static const auto runtimeRoot = storageRoots.data;

        const auto before = LemmylevniControls::Read();
        check(before.warmup == initial, "host reads the runtime data INI");
        check(runtimeRoot == expected, "menu uses the same resolved data root");
        check(LemmylevniControls::OriginalModelInstalled() == (scenario != "no-data"),
            "host model availability uses the selected data root");
        const auto runtimeData = fs::path(RuntimeRoot::DataDirectory());
        check(runtimeData == expected, "runtime selects the intended data root");
        auto edited = before; edited.warmup = 2;
        if (scenario == "publish-failure") {
            const auto original = bytes(expected / "dlssnr-amd.ini");
            lemmy::store::saveFault = lemmy::store::SaveFault::Publish;
            check(!LemmylevniControls::WriteChanges(edited, before), "publication fault is reported");
            check(bytes(expected / "dlssnr-amd.ini") == original, "publication fault preserves runtime INI bytes");
            lemmy::store::saveFault = lemmy::store::SaveFault::None;
        }
        check(LemmylevniControls::WriteChanges(edited, before), "host control update succeeds");
        const auto after = lemmy::FileFixture{(runtimeData / "dlssnr-amd.ini").string()}.Read();
        check(after.warmup == 2, "runtime observes the host control update");
        if (scenario != "no-data") check(after.optimizedWanted, "root fix preserves implicit Optimized preference");
        if (expected != module) check(!fs::exists(module / "dlssnr-amd.ini"), "host does not create a shadow INI beside copied DLL");
    }
    std::cout << "RESULT " << checks - failed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
