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
namespace fixture { int hostToken,runtimeToken; fs::path hostModule,runtimeModule,exeModule;
    std::wstring hostName,runtimeName,exeName; }
HMODULE dllModule=&fixture::hostToken;
DWORD GetModuleFileNameW(HMODULE module,wchar_t* output,DWORD capacity) {
    const auto& file=!module?fixture::exeModule:module==&fixture::runtimeToken?fixture::runtimeModule:fixture::hostModule;
    const auto& overrideName=!module?fixture::exeName:module==&fixture::runtimeToken?fixture::runtimeName:fixture::hostName;
    const auto name=overrideName.empty()?file.wstring():overrideName; if(!capacity)return 0;
    const auto count=std::min<DWORD>(capacity-1,static_cast<DWORD>(name.size()));
    std::copy_n(name.data(),count,output);output[count]=0;
    return name.size()>=capacity?capacity:count;
}
extern "C" int32_t LmxxfNrGetApi(uint32_t,LmxxfNrApi*){return 0;}
bool GetModuleHandleExW(DWORD,LPCWSTR address,HMODULE* result){
    *result=address==reinterpret_cast<LPCWSTR>(&LmxxfNrGetApi)?&fixture::runtimeToken:&fixture::hostToken;return true;}
#define LOG_INFO(...) ((void)0)
#define __declspec(x)
namespace Util {fs::path root;fs::path DllPath();fs::path ExePath();}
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
std::filesystem::path Util::ExePath()
{
    static std::filesystem::path exe;

    if (exe.empty())
    {
        wchar_t exePath[MAX_PATH];
        GetModuleFileNameW(nullptr, exePath, MAX_PATH);
        exe = std::filesystem::path(exePath);
    }

    return exe;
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
    static Config* Instance() { static Config config; return &config; }
    struct BackendChoice { const char* value_or_default() const { return "mochi"; } } NrBackend;
    bool NrEngineSwitchSupported() const { return true; }
    void QueueNrEngine(int, bool) {}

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
#include <cstring>

DWORD GetFileAttributesW(const wchar_t* text) { return GetFileAttributesW(fs::path(text).string().c_str()); }
static fs::path nativeFile(const wchar_t* text) {
    auto path=fs::path(text).string(); std::replace(path.begin(),path.end(),'\\','/'); return path;
}
FILE* _wfopen(const wchar_t* path,const wchar_t* mode) { return std::fopen(nativeFile(path).c_str(),fs::path(mode).string().c_str()); }
bool DeleteFileW(const wchar_t* path) { std::error_code error;return fs::remove(nativeFile(path),error); }
struct SYSTEMTIME {unsigned wHour=0,wMinute=0,wSecond=0,wMilliseconds=0;};
void GetLocalTime(SYSTEMTIME*){}
namespace RuntimeRoot {
std::wstring DllDirectory()
{
    HMODULE mod = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&LmxxfNrGetApi), &mod);
    if (!mod)
        return {};
    return mochi::storage::ParentDirectory(mochi::storage::ModuleFileName([mod](wchar_t* buffer, uint32_t capacity) {
        return GetModuleFileNameW(mod, buffer, capacity);
    }));
}
std::wstring ExecutableDirectory()
{
    return mochi::storage::ParentDirectory(mochi::storage::ModuleFileName([](wchar_t* buffer, uint32_t capacity) {
        return GetModuleFileNameW(nullptr, buffer, capacity);
    }));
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
    static const mochi::storage::Roots roots = [] {
        const auto roots = DataRoots().Read(DllDirectory(), ExecutableDirectory());
        if (!mochi::storage::Usable(roots)) throw std::runtime_error("Mochizuki data root is invalid or unsafe");
        return roots;
    }();
    if (!mochi::storage::Usable(roots)) throw std::runtime_error("Mochizuki data root became invalid or unsafe");
    return roots.data.wstring();
}
void LogLine(const char* line)
{
    try {
        static std::mutex mutex;
        const auto directory = DataDirectory(); // Revalidate even after the log path was cached.
        static const std::wstring path = directory + L"\\mochizuki_nr.log";
        std::lock_guard lock(mutex);
        FILE* f = _wfopen(path.c_str(), L"ab");
        if (!f)
            return;
        SYSTEMTIME t {};
        GetLocalTime(&t);
        std::fprintf(f, "%02u:%02u:%02u.%03u %s\r\n", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds, line);
        std::fclose(f);
    } catch (...) { /* Invalid roots must never produce a relative/CWD log path. */ }
}
    struct BuildMarker
    {
        std::wstring pending = DataDirectory() + L"\\dlssnr-amd\\build.pending";
        std::wstring failed = DataDirectory() + L"\\dlssnr-amd\\build.failed";
        bool lastDied = GetFileAttributesW(pending.c_str()) != INVALID_FILE_ATTRIBUTES ||
                        GetFileAttributesW(failed.c_str()) != INVALID_FILE_ATTRIBUTES;

        BuildMarker()
        {
            if (FILE* f = _wfopen(pending.c_str(), L"wb"))
                std::fclose(f);
        }
        ~BuildMarker()
        {
            try {
                DataDirectory(); // Never delete through a replaced owned directory.
                DeleteFileW(pending.c_str());
                DeleteFileW(failed.c_str());
            } catch (...) {}
        }
        BuildMarker(const BuildMarker&) = delete;
        BuildMarker& operator=(const BuildMarker&) = delete;
    };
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
using ULONGLONG=uint64_t;
static ULONGLONG clockNow=0;
ULONGLONG GetTickCount64(){return clockNow;}
DWORD GetEnvironmentVariableW(const wchar_t*,wchar_t*,DWORD){return 0;}
template<class T> bool SetEnvironmentVariableW(const wchar_t*,T){return true;}
bool SetEnvironmentVariableA(const char*,const char*){return true;}
int _putenv(const char*){return 0;}
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
struct GUID {uint32_t a;uint16_t b,c;uint8_t d[8];};
static constexpr GUID IID_IUnknown{};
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
    const auto path = mochi::storage::ModuleFileName([module](wchar_t* buffer, uint32_t capacity) {
        return GetModuleFileNameW(module, buffer, capacity);
    });
    return mochi::storage::SamePath(path, expected);
}
using DlssNr::LemmylevniControls::StorageRoots;
namespace LemmylevniControls=DlssNr::LemmylevniControls;
struct IUnknown {
    unsigned queries=0;
    void QueryInterface(const GUID&,void** output){++queries;*output=this;}
    struct Desc {int Type=0;}; Desc GetDesc()const{return {};}
    void Release(){}
};
struct ScopedSkipVulkanHooks {~ScopedSkipVulkanHooks(){}};
struct ScopedCreatingD3DDevice {~ScopedCreatingD3DDevice(){}};
std::wstring WidenPath(const fs::path& path){return path.wstring();}
std::filesystem::path ResolveModulesDir(const std::filesystem::path& directory)
{
    wchar_t env[MAX_PATH] {};
    if (GetEnvironmentVariableW(L"LMXXF_MODULES_DIR", env, MAX_PATH) && env[0])
        return env;
    const auto nextToDll = directory / L"lmxxf-modules";
    if (std::filesystem::exists(nextToDll))
        return nextToDll;
    // Dev layout: repo exports/lmxxf-modules-68dc099 relative to OptiScaler.dll parent is uncommon;
    // prefer env. Fall back to directory itself so Create can still run and fail loudly.
    return directory;
}
struct LmxxfBackend {
    bool sessionReady=false,sessionUnavailable=false;
    void* session=nullptr;
    uint32_t sessionFailures=0;
    ULONGLONG nextSessionRetry=0;
    IUnknown *device=nullptr,*queue=nullptr;
    fs::path directory;
    struct Api {
    PFN_MochizukiNrGetFeatures getFeatures{};
    PFN_MochizukiNrSetControls setControls{};
    PFN_MochizukiNrGetInfo getInfo{};
    PFN_MochizukiNrSetExposure setExposure{};
    PFN_MochizukiNrGetControlDefaults getControlDefaults{};
    MochizukiNrControls controlDefaults{};
    bool anyQueue=false;
    LmxxfNrApi table{};uint32_t features=0,createFlags=0;bool controlsSentValid=false;};
    Api* api=nullptr;
    std::string status;
    unsigned runtimeQueries=0;
    bool Lmxxf()const{return false;}
    
    std::wstring runtimeFile=L"MochizukiNrRuntime.dll";
    void* runtimeDll=nullptr;
    bool EnsureRuntime();
    void SetStatus(const char* text){status=text;}
    bool SessionStartFailed(const char*,const char*);
    bool EnsureSession();
};
bool LmxxfBackend::SessionStartFailed(const char* step, const char* err)
{
    if (Lmxxf())
    {
        SetStatus((std::string("lmxxf: ") + step + " failed").c_str());
        return false;
    }
    if (std::strncmp(err, "[unsupported]", 13) == 0)
    {
        sessionUnavailable = true;
        LOG_ERROR("mochizuki: {} reports this GPU or driver unsupported; NR stays off for this process: {}", step, err);
        SetStatus((std::string("lmxxf: ") + err + " (NO NR)").c_str());
        return false;
    }
    ++sessionFailures;
    const ULONGLONG delay = std::min<ULONGLONG>(2000ull << std::min<uint32_t>(sessionFailures - 1, 5u), 60000ull);
    nextSessionRetry = GetTickCount64() + delay;
    char text[128] {};
    std::snprintf(text, sizeof text, "lmxxf: %s failed (attempt %u; retrying in %llu s)", step, sessionFailures,
                  static_cast<unsigned long long>(delay / 1000));
    SetStatus(text);
    return false;
}
bool LmxxfBackend::EnsureSession()
{
    if (sessionReady && session)
        return true;
    // Before anything else, the weights scan and the QueryInterface calls included.
    if (!Lmxxf() && (sessionUnavailable || (sessionFailures && GetTickCount64() < nextSessionRetry)))
        return false;
    if (!EnsureRuntime() || !device || !queue)
        return false;
    // mochizuki logs its first attempt and every tenth; lmxxf logs them all.
    const uint32_t attempt = sessionFailures + 1;
    const bool verbose = Lmxxf() || attempt == 1 || attempt % 10 == 0;

    // Upstream 0.21+: auto picks 720/900/1080 from Color size. Unset defaults to 1080 and blacks 720p Color.
    if (Lmxxf() && !std::getenv("DLSS5_NETWORK_HEIGHT"))
    {
        _putenv("DLSS5_NETWORK_HEIGHT=auto");
        SetEnvironmentVariableA("DLSS5_NETWORK_HEIGHT", "auto");
        LOG_INFO("lmxxf: DLSS5_NETWORK_HEIGHT defaulted to auto");
    }
    // Weights directory detection:
    // 1. Prioritize local folder next to OptiScaler / game (native-game-tiled-assets or lmxxf-weights).
    // 2. Sibling hint file (lmxxf-weights-dir.txt).
    // 3. Fallback to LMXXF_WEIGHTS_DIR environment variable (for development/benchmarks).
    // mochizuki's runtime reads its model from the dlssnr-amd folder beside it.
    if (Lmxxf())
    {
        const auto localWeights = directory / L"native-game-tiled-assets";
        const auto altWeights = directory / L"lmxxf-weights";
        const auto hint = directory / L"lmxxf-weights-dir.txt";

        if (std::filesystem::exists(localWeights) && std::filesystem::is_directory(localWeights))
        {
            SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", localWeights.c_str());
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR prioritized local dir: {}", localWeights.string());
        }
        else if (std::filesystem::exists(altWeights) && std::filesystem::is_directory(altWeights))
        {
            SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", altWeights.c_str());
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR prioritized local dir: {}", altWeights.string());
        }
        else if (std::filesystem::exists(hint))
        {
            std::wifstream in(hint);
            std::wstring line;
            if (in && std::getline(in, line) && !line.empty())
            {
                while (!line.empty() && (line.back() == L'\r' || line.back() == L' '))
                    line.pop_back();
                if (std::filesystem::exists(line) && std::filesystem::is_directory(line))
                {
                    SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", line.c_str());
                    LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR from hint file: {}", std::filesystem::path(line).string());
                }
            }
        }
        else
        {
            // Fallback: check environment variable for development, but validate that it exists!
            wchar_t env[MAX_PATH] {};
            if (GetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", env, MAX_PATH) && env[0])
            {
                if (std::filesystem::exists(env) && std::filesystem::is_directory(env))
                {
                    LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR from environment: {}", std::filesystem::path(env).string());
                }
                else
                {
                    LOG_WARN("lmxxf: LMXXF_WEIGHTS_DIR in environment points to non-existent path '{}', ignoring",
                             std::filesystem::path(env).string());
                    SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", nullptr);
                }
            }
        }

        wchar_t now[MAX_PATH] {};
        if (GetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", now, MAX_PATH) && now[0])
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR={}", std::filesystem::path(now).string());
        else
            LOG_WARN("lmxxf: LMXXF_WEIGHTS_DIR unset (PrepareSession may fail without tiled weights)");
    }

    const auto modules = ResolveModulesDir(directory);
    std::wstring modulesW = WidenPath(modules);
    LmxxfNrCreateInfo info {};
    info.struct_size = sizeof(info);
    info.device = device;
    info.queue = queue;
    info.assets_directory = modulesW.c_str();
    info.flags = LMXXF_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK;
    if (!Lmxxf() && Config::Instance()->MochizukiAco.value_or_default())
        info.flags |= LMXXF_NR_CREATE_FLAG_ACO;
    if (!Lmxxf())
    {
        const auto roots = LemmylevniControls::StorageRoots();
        if (!mochi::storage::SamePath(roots.module, directory) ||
            !ConfigureMochizukiDataRoot(roots, api->features, modulesW, info))
        {
            SessionStartFailed("data-root binding", "Selected data root is unsafe or runtime binding is unavailable");
            SetStatus("Mochizuki data root is unsafe or this runtime cannot bind it (retry delayed)");
            return false;
        }
    }
    if (verbose)
    {
        LOG_INFO("lmxxf: assets/modules dir={}", modules.string());

        static constexpr GUID kStreamlineRiid = {
            0xADEC44E2, 0x61F0, 0x45C3, { 0xAD, 0x9F, 0x1B, 0x37, 0x37, 0x92, 0x84, 0xFF }
        };
        IUnknown* qId = nullptr;
        if (queue)
            queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&qId));
        IUnknown* slQueue = nullptr;
        if (queue)
            queue->QueryInterface(kStreamlineRiid, reinterpret_cast<void**>(&slQueue));
        LOG_INFO("lmxxf: session queue={:p} (type {}) id={:p} sl={:p}", reinterpret_cast<void*>(queue),
                 queue ? static_cast<int>(queue->GetDesc().Type) : -1, reinterpret_cast<void*>(qId),
                 reinterpret_cast<void*>(slQueue));
        if (qId)
            qId->Release();
        if (slQueue)
            slQueue->Release();
    }

    void* ctx = nullptr;
    int32_t createRc = api->table.Create(&info, &ctx);
    // A runtime from before ACO refuses the flag: it runs without it.
    if (createRc == LMXXF_NR_INVALID_ARGUMENT && (info.flags & LMXXF_NR_CREATE_FLAG_ACO))
    {
        LOG_WARN("mochizuki: this MochizukiNrRuntime.dll has no ACO; MochizukiAco is ignored");
        info.flags &= ~uint32_t(LMXXF_NR_CREATE_FLAG_ACO);
        createRc = api->table.Create(&info, &ctx);
    }
    if (createRc != LMXXF_NR_OK || !ctx)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if (Lmxxf() || std::strncmp(err, "[unsupported]", 13) != 0)
            LOG_ERROR("lmxxf: Create rc={} err={}", createRc, err);
        return SessionStartFailed("Create", err);
    }
    if (verbose && api->table.GetStatus)
    {
        char st[256] {};
        api->table.GetStatus(ctx, st, sizeof st);
        LOG_INFO("lmxxf: after Create status={}", st);
    }
    int32_t prepRc;
    {
        // mochizuki's runtime creates its Vulkan instance and device here. They are not the game's, so the
        // Vulkan hooks leave them alone, as they do for the devices DXVK and vkd3d create.
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedCreatingD3DDevice creatingDevice {};
        prepRc = api->table.PrepareSession(ctx);
    }
    if (prepRc != LMXXF_NR_OK)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if (Lmxxf() || (verbose && std::strncmp(err, "[unsupported]", 13) != 0))
            LOG_ERROR("lmxxf: PrepareSession rc={} err={} (attempt {})", prepRc, err, attempt);
        api->table.Destroy(ctx);
        return SessionStartFailed("PrepareSession", err);
    }
    session = ctx;
    api->createFlags = info.flags;
    sessionReady = true;
    sessionFailures = 0;
    api->controlsSentValid = false; // a new session starts from the runtime's defaults
    SetStatus("lmxxf: session ready");
    return true;
}
}
namespace DlssNr::Backend {
using Kind=int;
Kind ActiveKindFromConfig(){return 0;}
Kind ParseKind(const char*){return 0;}
struct CheckedAsset {bool Open(const fs::path&,uint64_t,const std::string&){return false;}};
namespace EngineMenu {
struct Availability {bool checked=false,mochi=false;};
inline Availability observed;
inline bool manualCheck=false;
template<class Check,class Queue> void Draw(Availability& files,Kind,Kind,bool,Check check,Queue){
    if(manualCheck){files=check();manualCheck=false;}observed=files;
}
}
}
static void drawStorageMenu() {
    using namespace DlssNr;
    const auto config=Config::Instance();
        static Backend::EngineMenu::Availability engineFiles;
        static Backend::Assets::ModelSelectionWatch modelSelection;
        static auto storageRoots = LemmylevniControls::StorageRoots();
        static auto runtimeRoot = storageRoots.data;
        static bool storageUsable = mochi::storage::Usable(storageRoots);
        static ULONGLONG lastStoragePoll = 0;
        const auto now = GetTickCount64();
        const bool original = config->MochizukiOriginalModel.value_or_default();
        const bool selectedInt4 = config->MochizukiInt4.value_or_default() && config->MochizukiAco.value_or_default();
        const auto refreshStorage = [&] {
            const auto next = LemmylevniControls::StorageRoots();
            const bool usable = mochi::storage::Usable(next);
            const bool changed = usable != storageUsable || (usable &&
                (!mochi::storage::SamePath(next.module, storageRoots.module) ||
                 !mochi::storage::SamePath(next.data, runtimeRoot)));
            storageRoots = next;
            runtimeRoot = next.data;
            storageUsable = usable;
            lastStoragePoll = now;
            return changed;
        };
        if (engineFiles.checked && now - lastStoragePoll >= 1000 && refreshStorage())
            engineFiles = {};
        if (engineFiles.checked && storageUsable && modelSelection.Changed(runtimeRoot, original, selectedInt4, now))
            engineFiles = {};
        Backend::EngineMenu::Draw(engineFiles, Backend::ActiveKindFromConfig(),
            Backend::ParseKind(config->NrBackend.value_or_default()), config->NrEngineSwitchSupported(),
            [&] {
                Backend::EngineMenu::Availability result;
                result.checked = true;
                refreshStorage();
                if (!storageUsable) return result;
                const auto& selected = modelSelection.Refresh(runtimeRoot, original, selectedInt4, now);
                result.mochi = Backend::Assets::VerifyMochi(storageRoots.module, runtimeRoot, selected,
                    [](const auto& path, auto bytes, const auto& sha) {
                        Backend::CheckedAsset checked;
                        return checked.Open(path, bytes, sha);
                    });
                return result;
            }, [&](Backend::Kind next, bool available) { config->QueueNrEngine(next, available); });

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
int existingStorageMain(int argc, char** argv) {
    if (argc != 3) return 2;
    const fs::path scratch = argv[1]; const std::string scenario = argv[2];
    if (fs::exists(scratch)) return 3;
    auto game = scratch / "game";
    if(scenario=="long-path") for(int i=0;i<7;++i)game/=std::string(47,'a')+std::to_string(i);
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
    if (scenario == "invalid-local-file" || scenario=="repair-invalid" || scenario=="menu-invalid") file(module / "dlssnr-amd", "not a directory");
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
    if(scenario=="module-path-boundaries") {
        fixture::runtimeName=L"C:\\MochizukiNrRuntime.dll";fixture::exeName=L"C:\\game.exe";
        check(RuntimeRoot::DllDirectory()==L"C:\\", "runtime DLL drive root keeps its absolute separator");
        check(RuntimeRoot::ExecutableDirectory()==L"C:\\", "process EXE drive root keeps its absolute separator");
        fixture::runtimeName=L"\\\\?\\C:\\MochizukiNrRuntime.dll";fixture::exeName=L"\\\\?\\C:\\game.exe";
        check(RuntimeRoot::DllDirectory()==L"\\\\?\\C:\\" && RuntimeRoot::ExecutableDirectory()==L"\\\\?\\C:\\", "extended drive roots keep their absolute separator");
        fixture::runtimeName=L"\\\\server\\share\\MochizukiNrRuntime.dll";
        const auto share=RuntimeRoot::DllDirectory();
        check(share==L"\\\\server\\share" || share==L"\\\\server\\share\\", "UNC share parent is preserved as a share root");
        fixture::runtimeName=L"C:\\İstanbul-çağrı\\MochizukiNrRuntime.dll";
        const auto unicode=RuntimeRoot::DllDirectory();
        check(unicode==L"C:\\İstanbul-çağrı\\", "module parent extraction preserves wide Unicode text");
        fixture::runtimeName=std::wstring(65536,L'x')+L"\\MochizukiNrRuntime.dll";
        check(RuntimeRoot::DllDirectory().empty(), "oversize module query fails without a truncated root");
        fixture::runtimeName=L"MochizukiNrRuntime.dll";
        check(RuntimeRoot::DllDirectory().empty(), "relative module name cannot create a CWD root");
    } else if(scenario=="long-path") {
        const auto roots=LemmylevniControls::StorageRoots();
        check(roots.module==module && roots.data==executable && roots.valid, "host module and executable roots survive MAX_PATH truncation boundary");
        check(LemmylevniControls::Read().warmup==7, "long process path reads the real runtime INI");
        check(fs::path(RuntimeRoot::DataDirectory())==executable, "runtime and host agree beyond MAX_PATH");
    } else if(scenario=="repair-invalid") {
        check(!LemmylevniControls::StorageRoots().valid, "initial invalid local directory is refused");
        bool refused=false;try{RuntimeRoot::DataDirectory();}catch(const std::runtime_error&){refused=true;}
        check(refused, "invalid early runtime access does not yield a relative or fallback path");
        void* context=nullptr;
        check(create(module,bindingFlag,&context)!=LMXXF_NR_OK && !context, "invalid initial Create does not publish a session");
        fs::remove(module/"dlssnr-amd");data(module,3);
        check(LemmylevniControls::Read().warmup==3, "host recovers after invalid local directory is repaired");
        check(create(module,bindingFlag,&context)==LMXXF_NR_OK && context, "a failed initial resolution does not consume runtime root binding");
        bool recovered=false;try{recovered=fs::path(RuntimeRoot::DataDirectory())==module;}catch(...){}
        check(recovered, "first valid runtime access commits the repaired root");destroy(context);
    } else if(scenario=="replaced-data") {
        void* context=nullptr;
        check(create(executable,bindingFlag,&context)==LMXXF_NR_OK && context, "valid Create binds before a later directory replacement");
        RuntimeRoot::LogLine("before replacement");
        const auto logBefore=bytes(executable/"mochizuki_nr.log");
        auto marker=std::make_unique<RuntimeRoot::BuildMarker>();
        const auto outside=scratch/"outside";
        file(outside/"build.pending","external pending sentinel");file(outside/"build.failed","external failed sentinel");
        fs::rename(executable/"dlssnr-amd",executable/"held-data");
        fs::create_directory_symlink(outside,executable/"dlssnr-amd");
        bool refused=false;try{RuntimeRoot::DataDirectory();}catch(const std::runtime_error&){refused=true;}
        check(refused, "runtime refuses an owned data directory replaced after Create");
        RuntimeRoot::LogLine("must not be written");
        check(!logBefore.empty() && bytes(executable/"mochizuki_nr.log")==logBefore, "cached LogLine path revalidates its chosen root before writing");
        marker.reset();
        check(bytes(outside/"build.pending")=="external pending sentinel" && bytes(outside/"build.failed")=="external failed sentinel", "BuildMarker cleanup does not delete through a replaced owned directory");
        fs::remove(executable/"dlssnr-amd");fs::rename(executable/"held-data",executable/"dlssnr-amd");
        check(fs::path(RuntimeRoot::DataDirectory())==executable, "repaired committed data root remains unchanged");destroy(context);
    } else if(scenario=="backend-retry") {
        HostRoot::IUnknown hostDevice,hostQueue;HostRoot::LmxxfBackend::Api api;
        HostRoot::LmxxfBackend host;host.device=&hostDevice;host.queue=&hostQueue;host.api=&api;host.directory=module;
        clockNow=100;
        check(!host.EnsureSession() && host.sessionFailures==1 && host.nextSessionRetry==2100, "unsupported split layout enters existing bounded retry policy");
        const auto calls=host.runtimeQueries;clockNow=116;host.EnsureSession();clockNow=132;host.EnsureSession();
        check(host.runtimeQueries==calls && hostQueue.queries==0, "retry window avoids repeated loader checks and verbose COM calls");
        check(host.status.find("root")!=std::string::npos, "binding refusal keeps an actionable root failure status");
        clockNow=2100;host.EnsureSession();
        check(host.sessionFailures==2 && host.nextSessionRetry==6100, "successive admission failure doubles the existing retry delay");
        static std::vector<uint32_t> flags;
        api.features=16;
        api.table.Create=[](const LmxxfNrCreateInfo* info,void** out)->int32_t {flags.push_back(info->flags);if(flags.size()==1)return LMXXF_NR_INVALID_ARGUMENT;*out=reinterpret_cast<void*>(1);return LMXXF_NR_OK;};
        api.table.PrepareSession=[](void*)->int32_t{return LMXXF_NR_OK;};
        clockNow=6100;
        check(host.EnsureSession() && host.sessionReady && host.sessionFailures==0, "capable replacement resumes only after the scheduled retry");
        check(flags==std::vector<uint32_t>({7,5}) && api.createFlags==5, "actual ACO compatibility retry preserves root-binding and zero-fallback flags");
    } else if(scenario=="menu-invalid") {
        using namespace Backend::EngineMenu;
        clockNow=100;manualCheck=true;drawStorageMenu();
        check(observed.checked && !observed.mochi, "manual unsafe-root check reports an unavailable result");
        clockNow=116;drawStorageMenu();
        check(observed.checked && !observed.mochi, "unsafe-root result remains visible on the next frame");
        fs::remove(module/"dlssnr-amd");data(module,3);
        clockNow=120;drawStorageMenu();
        check(observed.checked && !observed.mochi, "root polling observes the existing one-second result budget");
        clockNow=1100;drawStorageMenu();
        check(!observed.checked, "repair invalidates stale unavailable result at the next root poll");
        clockNow=1101;manualCheck=true;drawStorageMenu();
        check(observed.checked && LemmylevniControls::Read().warmup==3, "manual revalidation uses the repaired selected root");
    } else if (scenario == "path-equality") {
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
        RuntimeRoot::LogLine("early root consumer");
        check(fs::path(RuntimeRoot::DataDirectory()) == executable, "early data access selects executable fallback");
        data(module, 3);
        void* rejected = nullptr; check(create(module, bindingFlag, &rejected) != LMXXF_NR_OK && !rejected,
            "Create refuses to replace root already consumed by data or log access");
        void* accepted = nullptr; check(create(executable, bindingFlag, &accepted) == LMXXF_NR_OK && accepted,
            "Create accepts the already consumed root");
        destroy(rejected); destroy(accepted);
    } else if (scenario == "invalid-create") {
        void* untouched=reinterpret_cast<void*>(1);
        LmxxfNrCreateInfo invalid{};invalid.struct_size=sizeof(invalid)-1;
        invalid.device=&device;invalid.queue=&queue;invalid.flags=bindingFlag;
        check(RuntimeRoot::Create(&invalid,&untouched)!=LMXXF_NR_OK && untouched==reinterpret_cast<void*>(1),
            "bad Create struct preserves caller output");
        invalid.struct_size=sizeof(invalid);invalid.flags=8;
        check(RuntimeRoot::Create(&invalid,&untouched)!=LMXXF_NR_OK && untouched==reinterpret_cast<void*>(1),
            "unknown Create flag preserves caller output");
        invalid.flags=bindingFlag;
        check(RuntimeRoot::Create(&invalid,&untouched)!=LMXXF_NR_OK && untouched==reinterpret_cast<void*>(1),
            "missing explicit root preserves caller output and does not consume binding");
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
                static auto storageRoots = LemmylevniControls::StorageRoots();
        static auto runtimeRoot = storageRoots.data;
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

#include <atomic>
namespace HostRoot {
namespace MochizukiFastHost {std::atomic<uint32_t> features; std::atomic<bool> known;}
unsigned loads=0,lookups=0,apiCalls=0,featureCalls=0,defaultsCalls=0,unloads=0;
fs::path loadedRequest,overrideLoaded;
constexpr DWORD SEM_FAILCRITICALERRORS=1,SEM_NOOPENFILEERRORBOX=2,ERROR_FILE_NOT_FOUND=2,ERROR_MOD_NOT_FOUND=126,
                ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION=4551,ERROR_INVALID_IMAGE_HASH=577,ERROR_ACCESS_DISABLED_BY_POLICY=1260;
void SetThreadErrorMode(DWORD,DWORD*) {}
DWORD GetLastError(){return ERROR_FILE_NOT_FOUND;}
HMODULE LoadLibraryW(const char* path) {
    ++loads;loadedRequest=fs::path(path);
    fixture::runtimeModule=overrideLoaded.empty()?loadedRequest:overrideLoaded;
    return &fixture::runtimeToken;
}
void FreeLibrary(HMODULE){++unloads;}
int32_t getApi(uint32_t,LmxxfNrApi*){++apiCalls;return LMXXF_NR_OK;}
uint32_t getFeatures(){++featureCalls;return MOCHIZUKI_NR_FEATURE_DATA_ROOT;}
int32_t getDefaults(MochizukiNrControls*){++defaultsCalls;return LMXXF_NR_OK;}
using Proc=void(*)();
Proc GetProcAddress(HMODULE,const char* name){
    ++lookups;
    if(std::string(name)=="LmxxfNrGetApi")return reinterpret_cast<Proc>(getApi);
    if(std::string(name)=="MochizukiNrGetFeatures")return reinterpret_cast<Proc>(getFeatures);
    if(std::string(name)=="MochizukiNrGetControlDefaults")return reinterpret_cast<Proc>(getDefaults);
    return nullptr;
}
bool LmxxfBackend::EnsureRuntime()
{
    if (runtimeFile != L"MochizukiNrRuntime.dll")
    {
        SetStatus("Desteklenmeyen sinir ağı motoru; yalnız Mochizuki kullanılabilir");
        return false;
    }

    const auto roots = LemmylevniControls::StorageRoots();
    if (!directory.is_absolute() || !mochi::storage::Usable(roots) ||
        !mochi::storage::SamePath(roots.module, directory))
    {
        SessionStartFailed("runtime directory", "Runtime directory differs from the host module root or its data root is unsafe");
        SetStatus("Mochizuki runtime directory differs from the host module root, or its data root is unsafe (retry delayed)");
        return false;
    }

    if (runtimeDll && api && api->table.EnqueueHip)
        return true;
    const auto dllPath = directory / runtimeFile;
    // No "Bad Image" box over the game when Windows refuses the file: the status says why.
    DWORD oldMode = 0;
    SetThreadErrorMode(SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX, &oldMode);
    runtimeDll = reinterpret_cast<void*>(LoadLibraryW(dllPath.c_str()));
    const DWORD error = runtimeDll ? 0 : GetLastError();
    SetThreadErrorMode(oldMode, nullptr);
    if (!runtimeDll)
    {
        const std::string name = dllPath.filename().string();
        if (error == ERROR_FILE_NOT_FOUND || error == ERROR_MOD_NOT_FOUND)
            SetStatus(("lmxxf: " + name + " missing next to OptiScaler").c_str());
        else if (error == ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION || error == ERROR_INVALID_IMAGE_HASH ||
                 error == ERROR_ACCESS_DISABLED_BY_POLICY)
            SetStatus(("lmxxf: Windows blocked " + name + " (error " + std::to_string(error) +
                      ": Smart App Control or a code integrity policy); allow it or turn Smart App Control off")
                          .c_str());
        else
            SetStatus(("lmxxf: " + name + " did not load (error " + std::to_string(error) + ")").c_str());
        return false;
    }
    if (!RuntimeModuleMatches(reinterpret_cast<HMODULE>(runtimeDll), dllPath))
    {
        FreeLibrary(reinterpret_cast<HMODULE>(runtimeDll));
        runtimeDll = nullptr;
        SetStatus("Mochizuki runtime loaded from a different module path; data-root binding refused");
        return false;
    }
    auto getApi = reinterpret_cast<int32_t (*)(uint32_t, LmxxfNrApi*)>(
        GetProcAddress(reinterpret_cast<HMODULE>(runtimeDll), "LmxxfNrGetApi"));
    if (!getApi)
    {
        SetStatus("lmxxf: LmxxfNrGetApi missing");
        return false;
    }
    api->table.struct_size = sizeof(LmxxfNrApi);
    if (getApi(LMXXF_NR_ABI_VERSION, &api->table) != LMXXF_NR_OK)
    {
        SetStatus("lmxxf: GetApi failed");
        return false;
    }
    if (!Lmxxf())
    {
        const auto dll = reinterpret_cast<HMODULE>(runtimeDll);
        api->getFeatures = reinterpret_cast<PFN_MochizukiNrGetFeatures>(GetProcAddress(dll, "MochizukiNrGetFeatures"));
        api->setControls = reinterpret_cast<PFN_MochizukiNrSetControls>(GetProcAddress(dll, "MochizukiNrSetControls"));
        api->getInfo = reinterpret_cast<PFN_MochizukiNrGetInfo>(GetProcAddress(dll, "MochizukiNrGetInfo"));
        api->setExposure = reinterpret_cast<PFN_MochizukiNrSetExposure>(GetProcAddress(dll, "MochizukiNrSetExposure"));
        api->getControlDefaults =
            reinterpret_cast<PFN_MochizukiNrGetControlDefaults>(GetProcAddress(dll, "MochizukiNrGetControlDefaults"));
        const uint32_t features = api->getFeatures ? api->getFeatures() : 0u;
        api->features = features;
        MochizukiFastHost::features.store(features);
        MochizukiFastHost::known.store(true);
        api->anyQueue = (features & MOCHIZUKI_NR_FEATURE_ANY_QUEUE) != 0;
        // The runtime's own defaults under the fields the keys fill, so a field this host does not know stays at
        // what the runtime would use without it.
        api->controlDefaults = {};
        api->controlDefaults.struct_size = sizeof(MochizukiNrControls);
        if (api->getControlDefaults && api->getControlDefaults(&api->controlDefaults) != LMXXF_NR_OK)
        {
            api->controlDefaults = {};
            api->controlDefaults.struct_size = sizeof(MochizukiNrControls);
        }
        api->controlsSentValid = false;
        LOG_INFO("mochizuki: runtime features=0x{:X} (export {}); controls {}; info {}", features,
                 api->getFeatures ? "present" : "absent", api->setControls ? "present" : "absent (defaults only)",
                 api->getInfo ? "present" : "absent");
    }
    return true;
}
}
int main(int argc,char**argv){
    if(argc!=3)return 2;
    fs::path work=fs::absolute(argv[1]);std::string mode=argv[2];
    // The second artificial component straddles GetModuleFileNameW's old 260-unit boundary.
    auto real=work/std::string(130,'a')/std::string(130,'b')/"module";
    file(real/"dlssnr-amd/presence","model presence");
    fixture::hostModule=real/"OptiScaler.dll";fixture::exeModule=work/"game.exe";
    const auto canonical=DlssNr::LemmylevniControls::StorageRoots().module;
    const auto truncated=Util::DllPath().parent_path();
    if(real!=canonical || truncated.empty() || truncated==real || !fs::is_directory(truncated))return 3;
    const auto supplied=mode=="mismatch"?truncated:mode=="relative"?fs::path("wrong"):real;
    if(mode=="mismatch")file(truncated/"MochizukiNrRuntime.dll","inert unrelated fixture");
    if(mode=="unexpected-return")HostRoot::overrideLoaded=work/"other"/"MochizukiNrRuntime.dll";
    HostRoot::LmxxfBackend backend;HostRoot::LmxxfBackend::Api api{};backend.directory=supplied;backend.api=&api;
    const bool ok=backend.EnsureRuntime();
    using namespace HostRoot;
    bool retryPolicy=true;
    if(mode=="mismatch" || mode=="relative") {
        retryPolicy=backend.sessionFailures==1 && backend.nextSessionRetry==2000;
        clockNow=1;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        clockNow=1999;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        retryPolicy=retryPolicy && backend.sessionFailures==1;
        clockNow=2000;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        retryPolicy=retryPolicy && backend.sessionFailures==2 && backend.nextSessionRetry==6000;
    }
    const bool pass=mode=="valid" ? ok&&loads==1&&apiCalls==1&&featureCalls==1&&defaultsCalls==1 :
      mode=="unexpected-return" ? !ok&&loads==1&&unloads==1&&!lookups&&!apiCalls :
      !ok&&!loads&&!lookups&&!apiCalls&&!featureCalls&&!defaultsCalls&&retryPolicy;
    std::cout<<mode<<" return="<<ok<<" loads="<<loads<<" lookups="<<lookups<<" GetApi="<<apiCalls
      <<" GetFeatures="<<featureCalls<<" GetControlDefaults="<<defaultsCalls<<" unloads="<<unloads
      <<" retry_policy="<<retryPolicy
      <<" result="<<(pass?"PASS":"FAIL")<<"\n";
    return pass?0:1;
}
