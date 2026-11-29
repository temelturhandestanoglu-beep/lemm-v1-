#include "LemmylevniControlsSettings.h"
#include "ObservedNrOptions.h"
#include "Selector.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "mochizuki_runtime/MochizukiSettingsTransaction.h"
#include "mochizuki_runtime/MochizukiLiveSettings.h"
#include "MochizukiRouteController.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include <Util.h>
#include <Config.h>
#include <filesystem>
#include <type_traits>
#include <chrono>
#include <atomic>
#include <memory>
#include <mutex>

namespace DlssNr::LemmylevniControls {
mochi::storage::Roots StorageRoots()
{
    // The first successful resolution is immutable for the host's lifetime.
    static std::atomic<const mochi::storage::Roots*> published{};
    if(auto* roots=published.load(std::memory_order_acquire))return *roots;
    if(ObserveStorageRoots::Active())return {};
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
    auto candidate=mochi::storage::Resolve(module,executable);
    if(!candidate.valid){
        if(auto* roots=published.load(std::memory_order_acquire))return *roots;
        return candidate;
    }
    auto owned=std::make_unique<const mochi::storage::Roots>(std::move(candidate));
    const mochi::storage::Roots* winner=nullptr;
    if(published.compare_exchange_strong(winner,owned.get(),std::memory_order_acq_rel))
        winner=owned.release();
    return *winner;
}
namespace {
ObservedNrOptions observed;
std::filesystem::path File()
{
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) ? roots.data / L"dlssnr-amd.ini" : std::filesystem::path {};
}
}
uint64_t MenuDocumentEpoch() { return observed.BeginRead(); }
Options Read()
{
    const auto epoch=observed.BeginRead();
    std::string text,error;
    bool missing=false;
    const auto file=File();
    const bool ok=!file.empty() && lemmy::store::ReadText(file,text,missing);
    auto options=ReadOptions(text);
    observed.EndRead(epoch,ok && !missing && mochi::settings110::Validate(text,error) ? std::optional(options) : std::nullopt);
    return options;
}

static bool SaveObserved(const Options& options, const Options* baseline, const MenuReadout* expected=nullptr,
                         uint64_t (*generation)()=nullptr)
{
    const auto updates=Updates(options,baseline);
    const auto file=File();
    if (!updates || file.empty()) return false;
    if (updates->empty()) return true;
    const auto previous = observed.Read();
    bool liveCommit=false;
    auto& view=DisplayedMenu();
    const bool editingView=baseline && view.settings && view.source==file;
    bool sameDocument=false;
    auto proof=view.proof;
    std::optional<ObservedNrOptions::Committed> receipt;
    const bool saved = observed.Write([&](std::string& committed) {
        lemmy::store::WindowsOps ops(file);
        std::string error;
        return mochi::settings110::Transaction(ops,[&](const std::string& original,std::string&)->std::optional<std::string>{
            if(expected && (file!=expected->source || observed.BeginRead()!=expected->epoch+1 ||
               original!=expected->settings->document || expected->proof->Generation()!=generation() ||
               std::chrono::steady_clock::now()-expected->checked>=std::chrono::seconds(1)))return {};
            auto next=CompatibilityDocument(original,options,baseline);
            liveCommit=next && mochi::settings110::LiveCompatibilityEdit(original,*next);
            const auto start=observed.BeginRead();
            sameDocument=next && editingView && start==view.epoch+1 && view.settings->document==original;
            if(sameDocument){
                if(!liveCommit && (!proof || proof->watcherClaimed))
                    proof=std::make_shared<MenuWriteProof>(view.generation,original);
                if(proof && !proof->watcherClaimed)
                    MenuWriteRevision::OfferDocument(proof,file,*next,start);
            }
            return next;
        },error,&committed);
    },ReadOptions,editingView?&receipt:nullptr);
    const bool continued=sameDocument && receipt && receipt->before==view.epoch;
    MenuWriteRevision revision(continued?proof:nullptr);
    if (saved && !liveCommit && (baseline ? baseline->model != options.model : !previous || previous->model != options.model))
        Backend::ModelChanged(Backend::Kind::Mochizuki);
    if(saved) {
        if(liveCommit)Backend::MochizukiLiveSettingsChanged();
        else Backend::MochizukiSettingsChanged();
    }
    if(continued){
        auto route=mochi::settings110::Route(receipt->document);
        const auto& previousRoute=view.settings->route;
        if(!previousRoute.blocked && !previousRoute.requiresNative && previousRoute.preference!=mochi::settings110::Preference::Native &&
           !route.blocked && !route.requiresNative && route.preference==previousRoute.preference &&
           route.compatibilityModel==previousRoute.compatibilityModel && receipt->options.networkChoice==view.settings->options.networkChoice){
            auto next=std::make_shared<MenuSettings>();
            next->route=std::move(route);
            next->document=std::move(receipt->document);
            next->options=receipt->options;
            next->originalInstalled=view.settings->originalInstalled;
            view.settings=std::move(next);
            view.epoch=receipt->after;
            view.proof=std::move(proof);
            if(view.proof)view.generation=view.proof->Generation();
        }
    }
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
    const auto flags=config.AssetModelFlags();
    add("MochizukiOriginalModel",flags.original);add("MochizukiInt4",flags.pendingInt4);MZ_HOST(MochizukiHistoryStrength);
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
    if(saved)Config::Instance()->ConsumeNrInt4Migration();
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
    thread_local mochi::settings110::RouteRequest cached;
    thread_local std::chrono::steady_clock::time_point checked{};
    thread_local uint64_t generation=UINT64_MAX;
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
namespace {
using MenuClock=std::chrono::steady_clock;
struct MenuObservation {
    std::mutex mutex;
    MenuReadout sample;
    MenuClock::time_point retry{};
    uint64_t requestedGeneration{}, requestedEpoch{};
    std::atomic<bool> working{false};
};
MenuObservation& MenuCache() {static auto* cache=new MenuObservation;return *cache;}

DWORD WINAPI RefreshMenuSettings(void* module)
{
    auto& cache=MenuCache();
    {
        MenuReadout sample;
        sample.generation=Backend::MochizukiSettingsGeneration();
        sample.epoch=observed.BeginRead();
        sample.checked=MenuClock::now();
        std::optional<Options> options;
        try {
            const auto roots=StorageRoots();
            if(mochi::storage::Usable(roots)){
                sample.source=roots.data / L"dlssnr-amd.ini";
                auto result=std::make_shared<MenuSettings>();
                std::string text,error;
                bool missing=false;
                if(lemmy::store::ReadText(sample.source,text,missing) && !missing && mochi::settings110::Validate(text,error)){
                    result->route=mochi::settings110::Route(text);
                    result->options=ReadOptions(text);
                    result->document=std::move(text);
                    std::error_code ec;
                    const auto model=nr::model_paths::base(roots.data / L"dlssnr-amd",false);
                    const bool installed=std::filesystem::is_regular_file(model,ec);
                    if(!ec || ec==std::errc::no_such_file_or_directory)result->originalInstalled=installed;
                    options=result->options;
                }else{
                    result->route.blocked=true;
                    result->route.reasons.push_back(error.empty()?"Mochi ayar dosyası okunamadı veya henüz oluşturulmadı.":std::move(error));
                }
                sample.settings=std::move(result);
            }
        }catch(...){sample.settings.reset();options.reset();}
        std::lock_guard lock(cache.mutex);
        if(sample.generation==Backend::MochizukiSettingsGeneration())
            observed.EndRead(sample.epoch,options,sample.generation);
        cache.sample=std::move(sample);
        cache.retry=MenuClock::now()+std::chrono::milliseconds(250);
        cache.working=false;
    }
    FreeLibraryAndExitThread(static_cast<HMODULE>(module),0);
    return 0;
}
}
std::shared_ptr<const MenuSettings> ObserveMenuSettings()
{
    // Draw can borrow an already published root. Only an owner may resolve the first root.
    ObserveStorageRoots observe;
    if(!StorageRoots().valid)return {};
    auto& cache=MenuCache();
    auto& view=DisplayedMenu();
    std::unique_lock lock(cache.mutex,std::try_to_lock);
    const auto now=MenuClock::now();
    const auto generation=Backend::MochizukiSettingsGeneration();
    const auto epoch=observed.BeginRead();
    if(view.proof)view.generation=view.proof->Generation();
    if(lock && cache.sample.generation==generation){
        const auto& sample=cache.sample;
        if(sample.epoch==epoch){
            auto proof=view.proof;
            const bool same=proof && view.epoch==epoch && view.generation==generation && view.source==sample.source &&
                view.settings && sample.settings && view.settings->document==sample.settings->document;
            view=sample;
            if(same)view.proof=std::move(proof);
        }else if(view.generation==generation && view.epoch==epoch && view.settings &&
                 sample.checked>view.checked){
            // Only a successful matching local live edit can carry the document
            // across epochs. Fresh worker metadata has its own observation time.
            if(sample.source==view.source && sample.settings && !sample.settings->document.empty()){
                if(view.settings->originalInstalled!=sample.settings->originalInstalled){
                    auto updated=std::make_shared<MenuSettings>(*view.settings);
                    updated->originalInstalled=sample.settings->originalInstalled;
                    view.settings=std::move(updated);
                }
                view.checked=sample.checked;
            }else{
                view={};
            }
        }
    }
    const bool current=generation!=UINT64_MAX && view.generation==generation && observed.Current(view.epoch);
    auto published=current && now-view.checked<std::chrono::seconds(1)?view.settings:nullptr;
    if(!lock || cache.working || (now<cache.retry && (published ||
       (generation==cache.requestedGeneration && epoch==cache.requestedEpoch))))return published;
    cache.working=true;
    cache.requestedGeneration=generation;
    cache.requestedEpoch=epoch;
    cache.retry=now+std::chrono::milliseconds(250);
    lock.unlock();
    HMODULE module=nullptr;
    if(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,reinterpret_cast<LPCWSTR>(&RefreshMenuSettings),&module)){
        if(auto thread=CreateThread(nullptr,0,RefreshMenuSettings,module,0,nullptr)){
            CloseHandle(thread);
            return published;
        }
        FreeLibrary(module);
    }
    cache.working=false;
    return published;
}
DragValidation ValidateMenuDrag(const MenuReadout& origin,const std::shared_ptr<const MenuSettings>& current)
{
    const auto& view=DisplayedMenu();
    if(!origin.proof || !origin.proof->watcherClaimed || !origin.settings || !view.settings ||
       !observed.Current(origin.epoch) || view.epoch!=origin.epoch || origin.source!=view.source ||
       view.settings->document!=origin.settings->document ||
       MenuClock::now()-origin.checked>=std::chrono::seconds(1))return DragValidation::Rejected;
    const auto writerRevision=origin.proof->initial+origin.proof->writerAdvances.load();
    const auto generation=Backend::MochizukiSettingsGeneration();
    const auto acknowledged=origin.proof->watcherAfter.load();
    // A mismatched sample may keep the active input alive, but cannot commit it.
    if(writerRevision==UINT64_MAX || generation==UINT64_MAX ||
       (generation!=writerRevision && generation!=writerRevision+1) ||
       (acknowledged && acknowledged!=writerRevision+1))return DragValidation::Rejected;
    if(current && current->document==origin.settings->document &&
       generation==writerRevision+1 && acknowledged==generation)return DragValidation::Confirmed;
    return DragValidation::Waiting;
}
bool SaveMenuDrag(const MenuReadout& origin,const Options& requested)
{
    auto& view=DisplayedMenu();
    if(ValidateMenuDrag(origin,view.settings)!=DragValidation::Confirmed)return false;
    view.proof=origin.proof;
    return SaveObserved(requested,&origin.settings->options,&origin,Backend::MochizukiSettingsGeneration);
}
std::optional<Options> TryReadObservedOptions() {
    return observed.Read(Backend::MochizukiSettingsGeneration());
}
} // namespace DlssNr::LemmylevniControls
