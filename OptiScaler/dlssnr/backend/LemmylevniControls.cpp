#include "LemmylevniControlsSettings.h"
#include "ObservedNrOptions.h"
#include "Selector.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "mochizuki_runtime/MochizukiSettingsTransaction.h"
#include "MochizukiRouteController.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include <Util.h>
#include <Config.h>
#include <filesystem>
#include <type_traits>
#include <chrono>
#include <mutex>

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
namespace {
ObservedNrOptions observed;
std::filesystem::path File()
{
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) ? roots.data / L"dlssnr-amd.ini" : std::filesystem::path {};
}
}
Options Read()
{
    const auto epoch=observed.BeginRead();
    std::string text;
    bool missing=false;
    const auto file=File();
    const bool ok=!file.empty() && lemmy::store::ReadText(file,text,missing);
    auto options=ReadOptions(text);
    observed.EndRead(epoch,ok && !missing && text.find('\0')==std::string::npos ? std::optional(options) : std::nullopt);
    return options;
}
std::optional<Options> TryReadObservedOptions() { return observed.Read(); }

static bool SaveObserved(const Options& options, const Options* baseline)
{
    const auto updates=Updates(options,baseline);
    const auto file=File();
    if (!updates || file.empty()) return false;
    if (updates->empty()) return true;
    const auto previous = observed.Read();
    const bool saved = observed.Write([&](std::string& committed) {
        lemmy::store::WindowsOps ops(file);
        std::string error;
        return mochi::settings110::Transaction(ops,[&](const std::string& original,std::string&)->std::optional<std::string>{
            return CompatibilityDocument(original,options,baseline);
        },error,&committed);
    },ReadOptions);
    if (saved && (baseline ? baseline->model != options.model : !previous || previous->model != options.model))
        Backend::ModelChanged(Backend::Kind::Mochizuki);
    if(saved)Backend::MochizukiSettingsChanged();
    return saved;
}
bool Write(const Options& options) { return SaveObserved(options,nullptr); }
bool WriteChanges(const Options& options, const Options& baseline) { return SaveObserved(options,&baseline); }

namespace {
std::string MigrationHostSettings()
{
    auto& config=*Config::Instance();std::string text="[DlssNr]\n";
    const auto add=[&](const char* key,const auto& value){
        text+=key;text+='=';
        using T=std::remove_cvref_t<decltype(value)>;
        if constexpr(std::is_same_v<T,bool>)text+=value?"1":"0";
        else if constexpr(std::is_arithmetic_v<T>)text+=mochi::settings110::Text(value);
        else text+=value;
        text+='\n';
    };
#define MZ_HOST(name) add(#name,config.name.value_or_default())
    MZ_HOST(MochizukiOriginalModel);MZ_HOST(MochizukiInt4);MZ_HOST(MochizukiHistoryStrength);
    MZ_HOST(MochizukiNoiseEveryFrame);MZ_HOST(MochizukiStyleGrade);MZ_HOST(MochizukiApplyModel);
    MZ_HOST(MochizukiPreprocess);MZ_HOST(MochizukiPreprocessExposure);MZ_HOST(MochizukiPreprocessBias);
    MZ_HOST(MochizukiPreprocessCurve);MZ_HOST(MochizukiPreprocessContrast);MZ_HOST(MochizukiPreprocessSaturation);
    MZ_HOST(DlssNrPresent);MZ_HOST(DlssNrRunBeforeSr);
    add("MochizukiTemporal",config.MochizukiTemporal.value_or(config.LmxxfTemporal.value_or_default()));
#define MZR_F(name,def,lo,hi,group,label,member,help) MZ_HOST(name);
#define MZR_U(name,def,lo,hi,group,label,member,help) MZ_HOST(name);
#define MZR_B(name,def,lo,hi,group,label,member,help) MZ_HOST(name);
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
#undef MZ_HOST
    return text;
}
}
bool EnsureMochi010Settings(std::string& error)
{
    const auto file=File();if(file.empty()){error="Mochi veri klasörü doğrulanamadı.";return false;}
    const auto host=MigrationHostSettings();bool changed=false;
    const bool saved=observed.Write([&](std::string& committed){
        lemmy::store::WindowsOps ops(file);
        return mochi::settings110::MigrateFile(ops,host,error,&committed,&changed);
    },ReadOptions);
    if(saved&&changed)Backend::MochizukiSettingsChanged();
    return saved;
}
bool ReadNativeConfig(std::string& text,std::string& error)
{
    bool missing=false;const auto file=File();
    if(file.empty()||!lemmy::store::ReadText(file,text,missing)||missing){
        error="Mochi ayar dosyası okunamadı veya henüz oluşturulmadı.";return false;
    }
    return mochi::settings110::Validate(text,error);
}
bool SaveNativeConfig(const std::string& expected,const std::string& edited,std::string& error)
{
    const auto file=File();if(file.empty()){error="Mochi veri klasörü doğrulanamadı.";return false;}
    bool changed=false;
    const bool saved=observed.Write([&](std::string& committed){
        lemmy::store::WindowsOps ops(file);
        return mochi::settings110::SaveEdit(ops,expected,edited,error,&committed,&changed);
    },ReadOptions);
    if(saved&&changed)Backend::MochizukiSettingsChanged();
    return saved;
}
bool SelectNativeAdapter(const char* preference,std::string& error)
{
    if(!preference||(std::string_view(preference)!="auto"&&std::string_view(preference)!="native"&&
                    std::string_view(preference)!="compatibility")){error="Geçersiz Mochi işleme yolu.";return false;}
    std::string original;
    if(!ReadNativeConfig(original,error))return false;
    const auto edited=mochi::settings110::Put(original,"Lemmylevni","Adapter",preference);
    return SaveNativeConfig(original,edited,error);
}
mochi::settings110::RouteRequest NativeRouteRequest()
{
    // Both the menu and the owner poll this. Do not read/reparse a megabyte INI at render rate.
    static std::mutex mutex;static mochi::settings110::RouteRequest cached;
    static std::chrono::steady_clock::time_point checked{};
    static uint64_t generation=UINT64_MAX;
    std::lock_guard guard(mutex);
    const auto now=std::chrono::steady_clock::now();const auto current=Backend::MochizukiSettingsGeneration();
    if(current==generation&&now-checked<std::chrono::milliseconds(250))return cached;
    generation=current;checked=now;
    std::string text,error;
    if(!ReadNativeConfig(text,error)){
        cached={};cached.blocked=true;cached.reasons.push_back(std::move(error));return cached;
    }
    cached=mochi::settings110::Route(text);return cached;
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
    const auto data = roots.data / L"dlssnr-amd";
    const auto root = data / L"legacy104";
    std::error_code error;
    const auto local = root / L"dlssnr-int4.bin";
    const auto entry = std::filesystem::symlink_status(local, error);
    // Match nr::legacy::old_file: a damaged selected legacy104 entry is not
    // hidden by a valid old top-level alias.
    const auto weights = std::filesystem::exists(entry) || (error && error != std::errc::no_such_file_or_directory)
        ? local : data / L"dlssnr-int4.bin";
    error.clear();
    return std::filesystem::is_regular_file(weights, error) &&
           std::filesystem::file_size(weights, error) > 0 && !error &&
           std::filesystem::is_regular_file(root / L"int4" / L"settings.txt", error) &&
           std::filesystem::is_directory(root / L"int4" / L"shaders" / L"temporal", error) &&
           std::filesystem::is_directory(root / L"int4" / L"vit", error) &&
           std::filesystem::is_directory(root / L"aco" / L"int4" / L"records", error);
}
} // namespace DlssNr::LemmylevniControls
