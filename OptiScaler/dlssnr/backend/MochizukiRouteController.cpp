#include "pch.h"
#include "MochizukiRouteController.h"
#include "MochizukiRouteGate.h"
#include "MochizukiNativeApi.h"
#include "MochizukiNativeControl.h"
#include "MochizukiNativeStates.h"
#include "MochizukiIdle.h"
#include "LemmylevniControls.h"
#include "LmxxfBackend.h"
#include "Selector.h"
#include "../amd/AmdBridge.h"
#include <Config.h>
#include <State.h>
#include <Util.h>
#include <algorithm>
#include <atomic>
#include <filesystem>
#include <mutex>
#include <vector>

namespace DlssNr::Backend
{
struct MochizukiRouteRegistration
{
    std::mutex lifetime;
    LmxxfBackend* host = nullptr;
    bool quarantined = false;
};

namespace
{
using MochiRoute::Adapter;
struct Coordinator
{
    MochiRoute::Gate gate;
    std::atomic<std::uint64_t> revision{1};
    std::atomic<std::uint64_t> activationSelection{0}, activationRevision{0}, activationEpoch{0};
    std::atomic<bool> compatibilityRequested{true}, nativeDrained{true}, openControls{false};
    std::atomic<const MochizukiNativeApi*> native{nullptr};
    std::atomic<HANDLE> wake{nullptr};
    std::once_flag start;
    std::mutex registrationsMutex, statusMutex;
    std::vector<std::shared_ptr<MochizukiRouteRegistration>> registrations;
    std::string status = "Mochi 0.1.0: mevcut görüntü kaynağı";
    HMODULE nativeModule = nullptr;
    MochizukiNativeApi nativeTable{};
    std::filesystem::path nativeDataRoot;
    std::uint64_t nativeConfigRevision = 0;
    Coordinator()
    {
        auto epoch = gate.Request(Adapter::Compatibility, 1);
        gate.Publish(epoch, true, true);
    }
};
Coordinator& Owner()
{
    // Resources and callbacks are process-owned. Static destruction must not
    // unload code or release resource registries while another thread runs.
    static Coordinator* owner = new Coordinator;
    return *owner;
}
void Status(const std::string& message)
{
    auto& owner=Owner();
    std::lock_guard lock(owner.statusMutex);
    owner.status=message;
}
void Wake() noexcept
{
    if(auto event=Owner().wake.load(std::memory_order_acquire)) SetEvent(event);
}
void Invalidate() noexcept
{
    try {
        auto& owner=Owner();
        auto value=owner.revision.load(std::memory_order_acquire);
        while(value!=UINT64_MAX && !owner.revision.compare_exchange_weak(value,value+1,
              std::memory_order_acq_rel,std::memory_order_acquire)) {}
        owner.gate.Request(Adapter::Off,owner.revision.load(std::memory_order_acquire));
        // AdmitNative observes the closed host gate immediately. Only the
        // coordinator thread mutates native lifecycle state, using its epoch.
        Wake();
    } catch(...) { Owner().compatibilityRequested.store(false,std::memory_order_release); }
}

int MOCHI_NATIVE_CALL QueryStates(void*, const void* opaque, std::uint32_t states[5])
{
    if(!opaque || !states) return 0;
    try {
        const auto& cfg=*Config::Instance();
        const auto& state=State::Instance();
        MochiStates::Input input;
        const auto set=[&](std::size_t index,const auto& configured) {
            if(configured.has_value()) input.explicitStates[index]=static_cast<std::uint32_t>(configured.value());
        };
        set(0,cfg.ColorResourceBarrier); set(1,cfg.DepthResourceBarrier);
        set(2,cfg.MVResourceBarrier); set(3,cfg.ExposureResourceBarrier); set(4,cfg.OutputResourceBarrier);
        input.unreal=state.NVNGX_Engine==NVSDK_NGX_ENGINE_TYPE_UNREAL ||
            state.gameEngine==GameEngineType::Unreal || (state.gameQuirks&GameQuirk::ForceUnrealEngine);
        input.replacedColour=DlssNr::AmdBridge::HasReplacement(
            const_cast<NVSDK_NGX_Parameter*>(static_cast<const NVSDK_NGX_Parameter*>(opaque)));
        const auto actual=MochiStates::Resolve(input);
        std::copy(actual.begin(),actual.end(),states);
        return 1;
    } catch(...) { return 0; }
}

int MOCHI_NATIVE_CALL AdmitNative(void*, std::uint64_t epoch)
{
    try {
        auto& owner=Owner();
        const auto selection=RequestedSelection();
        const auto packed=(selection.generation<<2)|static_cast<unsigned>(selection.kind);
        return selection.kind==Kind::Mochizuki && epoch &&
            owner.activationEpoch.load(std::memory_order_acquire)==epoch &&
            owner.activationSelection.load(std::memory_order_acquire)==packed &&
            owner.activationRevision.load(std::memory_order_acquire)==owner.revision.load(std::memory_order_acquire) &&
            owner.gate.Published(Adapter::Native,epoch);
    } catch(...) { return 0; }
}

bool DrainCompatibility()
{
    auto& owner=Owner();
    if(owner.gate.CompatibilityLeases()) return false;
    std::vector<std::shared_ptr<MochizukiRouteRegistration>> registrations;
    {
        std::lock_guard lock(owner.registrationsMutex);
        registrations=owner.registrations;
    }
    bool drained=true;
    for(const auto& entry:registrations) {
        std::unique_lock borrow(entry->lifetime,std::try_to_lock);
        if(!borrow || entry->quarantined) { drained=false; continue; }
        if(!entry->host) continue;
        entry->host->SetLiveDemand(false);
        if(!entry->host->Quiescent() || !entry->host->RetireGeneration()) drained=false;
    }
    return drained;
}

bool PollNative(std::string& detail)
{
    auto& owner=Owner();
    const auto* native=owner.native.load(std::memory_order_acquire);
    if(!native) return owner.nativeDrained.load(std::memory_order_acquire);
    MochizukiNativeSnapshot snapshot{};
    snapshot.size=sizeof snapshot;
    snapshot.version=MOCHI_NATIVE_ABI_VERSION;
    const int result=native->PollDrain(&snapshot);
    const bool drained=result==MOCHI_NATIVE_OK &&
        (snapshot.state==MOCHI_NATIVE_DRAINED || snapshot.state==MOCHI_NATIVE_IDLE) &&
        !snapshot.inflight && !snapshot.pending_tails && !snapshot.pending_gpu_tickets && !snapshot.pending_workers;
    owner.nativeDrained.store(drained,std::memory_order_release);
    if(!drained) {
        detail="Mochi geçişi GPU tamamlanmasını bekliyor";
        if(snapshot.detail[0]) detail+="; "+std::string(snapshot.detail,strnlen(snapshot.detail,sizeof snapshot.detail));
    }
    return drained;
}

bool LoadNative(std::string& error)
{
    auto& owner=Owner();
    const auto dataRoot=LemmylevniControls::StorageRoots().data;
    if(dataRoot.empty()) {error="Mochi veri klasörü doğrulanamadı.";return false;}
    if(owner.native.load(std::memory_order_acquire)) {
        if(dataRoot==owner.nativeDataRoot)return true;
        error="Mochi veri klasörü çalışma sırasında değişti; yeni konumu kullanmak için oyunu yeniden başlatın.";
        return false;
    }
    if(Util::IsDx9BridgeHost()) {
        error="Seçilen ayarlar oyunun kendi görüntü yolunu gerektiriyor; F5/yardımcı süreç kaynağında uygulanamaz.";
        return false;
    }
    if(!LemmylevniControls::EnsureMochi010Settings(error)) return false;
    const auto expected=(Util::DllPath().parent_path()/L"MochizukiNative.dll").lexically_normal();
    std::error_code filesystemError;
    if(!std::filesystem::is_regular_file(expected,filesystemError)) {
        error="MochizukiNative.dll bulunamadı; istenen özellik mevcut yola çevrilmedi.";
        return false;
    }
    owner.nativeDrained.store(false,std::memory_order_release);
    HMODULE module=LoadLibraryExW(expected.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!module) {
        owner.nativeDrained.store(true,std::memory_order_release);
        error="MochizukiNative.dll yüklenemedi ("+std::to_string(GetLastError())+").";
        return false;
    }
    wchar_t loaded[32768]{};
    const DWORD length=GetModuleFileNameW(module,loaded,static_cast<DWORD>(std::size(loaded)));
    bool same=false;
    if(length && length<std::size(loaded))
        same=std::filesystem::equivalent(expected,std::filesystem::path(loaded),filesystemError)&&!filesystemError;
    const auto get=reinterpret_cast<MochizukiNativeGetApiFn>(GetProcAddress(module,"MochizukiNativeGetApi"));
    MochizukiNativeApi api{}; api.size=sizeof api; api.version=MOCHI_NATIVE_ABI_VERSION;
    if(!same || !get || get(MOCHI_NATIVE_ABI_VERSION,&api)!=MOCHI_NATIVE_OK ||
       api.version!=MOCHI_NATIVE_ABI_VERSION || api.size<sizeof api || !api.Initialize || !api.Resume ||
       !api.StopAdmission || !api.PollDrain || !api.GetSnapshot || !api.SetControlsVisible || !api.NotifyConfigChanged) {
        // Initialize was never called; no native callbacks can own this module.
        FreeLibrary(module);
        owner.nativeDrained.store(true,std::memory_order_release);
        error="Mochi native modül kimliği veya yaşam döngüsü ABI'si uyumsuz.";
        return false;
    }
    HMODULE host=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                          reinterpret_cast<LPCWSTR>(&MochizukiStartRoutes),&host)) {
        FreeLibrary(module); owner.nativeDrained.store(true,std::memory_order_release);
        error="Mochi ana modül kimliği alınamadı."; return false;
    }
    owner.nativeModule=module;
    owner.nativeTable=api;
    // Publish the immutable table before initialization: a concurrent selection
    // change can already close admission. The native gate starts closed.
    owner.native.store(&owner.nativeTable,std::memory_order_release);
    MochizukiNativeInit init{};
    init.size=sizeof init; init.version=MOCHI_NATIVE_ABI_VERSION;
    init.host_module=reinterpret_cast<std::uintptr_t>(host);
    owner.nativeDataRoot=dataRoot;
    init.data_root=owner.nativeDataRoot.c_str();
    init.query_d3d12_states=&QueryStates;
    init.admit=&AdmitNative;
    init.settings_changed=[](void*) { MochizukiSettingsChanged(); };
    if(api.Initialize(&init)!=MOCHI_NATIVE_OK) {
        error="Mochi native başlatması başarısız; modül ve olası callback kaynakları korunuyor.";
        return false; // do not unload a partially hooked module
    }
    return true;
}

void ObserveNative(const MochizukiNativeApi* native,std::uint64_t epoch)
{
    auto& owner=Owner();
    MochizukiNativeSnapshot snapshot{};snapshot.size=sizeof snapshot;snapshot.version=MOCHI_NATIVE_ABI_VERSION;
    const auto result=native?native->GetSnapshot(&snapshot):MOCHI_NATIVE_INVALID;
    const bool submitted=result==MOCHI_NATIVE_OK && snapshot.state==MOCHI_NATIVE_ACTIVE &&
        snapshot.epoch==epoch && snapshot.submitted_outputs;
    ObserveSelection(reinterpret_cast<std::uintptr_t>(&owner),submitted?Kind::Mochizuki:Kind::Off,!submitted,true);
    if(submitted)Status("Mochi 0.1.0: ilk native NR çıktısı GPU kuyruğuna gönderildi");
    else if(result==MOCHI_NATIVE_FAILED || result==MOCHI_NATIVE_QUARANTINED)
        Status(std::string("Mochi native yolu durdu; kaynaklar korunuyor: ")+snapshot.detail);
    else Status("Mochi 0.1.0 native yolu hazır; ilk doğrulanmış çıktı bekleniyor");
}

DWORD WINAPI Run(void*)
{
    auto& owner=Owner();
    std::uint64_t applied=1;
    Adapter appliedAdapter=Adapter::Compatibility;
    std::filesystem::file_time_type fileStamp{};
    std::filesystem::path filePath;
    bool haveStamp=false;
    for(;;) {
        if(Idle::processTerminating) return 0;
        try {
            std::error_code error;
            const auto path=LemmylevniControls::StorageRoots().data/L"dlssnr-amd.ini";
            if(!filePath.empty() && path!=filePath) {Invalidate();haveStamp=false;}
            filePath=path;
            const auto stamp=std::filesystem::last_write_time(path,error);
            if(!error && haveStamp && stamp!=fileStamp) Invalidate();
            if(!error) { fileStamp=stamp; haveStamp=true; }
            else if(haveStamp) {Invalidate();haveStamp=false;}
            const auto revision=owner.revision.load(std::memory_order_acquire);
            const auto selection=RequestedSelection();
            const auto profile=Config::Instance()->NrProfile(selection.kind);
            auto request=LemmylevniControls::NativeRouteRequest();
            Adapter desired=Adapter::Off;
            std::string why;
            if(selection.kind==Kind::Mochizuki && profile.enabled) {
                if(request.blocked) {
                    why="Mochi ayarları uygulanamadı";
                    for(const auto& reason:request.reasons) why+="; "+reason;
                } else {
                    const bool native=request.preference==mochi::settings110::Preference::Native ||
                        (request.preference==mochi::settings110::Preference::Automatic && request.requiresNative);
                    desired=native?Adapter::Native:Adapter::Compatibility;
                    if(native && Util::IsDx9BridgeHost()) {
                        desired=Adapter::Off;
                        why="Bu ayar oyunun kendi görüntü ve hareket verisini gerektiriyor; F5/yardımcı süreç için desteklenmiyor.";
                    }
                }
            }
            if(revision!=owner.revision.load(std::memory_order_acquire)) continue;
            owner.compatibilityRequested.store(desired==Adapter::Compatibility,std::memory_order_release);
            const auto epoch=owner.gate.Request(desired,revision);
            if(applied==epoch && appliedAdapter==desired && owner.gate.Published(desired,epoch)) {
                if(desired==Adapter::Native)ObserveNative(owner.native.load(),epoch);
                if(desired==Adapter::Native && owner.openControls.exchange(false)) {
                    if(const auto* native=owner.native.load()) native->SetControlsVisible(1);
                }
                WaitForSingleObject(owner.wake.load(),40);
                continue;
            }
            if(const auto* native=owner.native.load()) {
                owner.nativeDrained.store(false,std::memory_order_release);
                if(!MochiRoute::StopActiveNative(*native))why="Mochi native kabul kapısı kapatılamadı; geçiş bekliyor";
            }
            const bool compatibility=DrainCompatibility();
            const bool nativeDrained=PollNative(why);
            const bool framesRetired=desired!=Adapter::Native || owner.gate.FrameOwnersRetired();
            if(!compatibility || !nativeDrained || !framesRetired) {
                Status(why.empty()?"Mochi geçişi bekleyen kayıt ve GPU kaynaklarını tamamlıyor":why);
            } else if(owner.gate.Matches(desired,epoch)) {
                bool ready=true;
                if(desired==Adapter::Native) {
                    ready=LoadNative(why);
                    if(ready) {
                        const auto* native=owner.native.load();
                        // The newly initialized module also starts with a real
                        // closed/drained state; no inference admission precedes it.
                        ready=MochiRoute::StopActiveNative(*native) && PollNative(why);
                        if(ready && owner.gate.Matches(desired,epoch)) {
                            ready=native->NotifyConfigChanged(revision)==MOCHI_NATIVE_OK;
                            if(ready && owner.gate.Matches(desired,epoch)) {
                                owner.activationSelection.store((selection.generation<<2)|static_cast<unsigned>(selection.kind),
                                                                std::memory_order_release);
                                owner.activationRevision.store(revision,std::memory_order_release);
                                owner.activationEpoch.store(epoch,std::memory_order_release);
                                owner.nativeDrained.store(false,std::memory_order_release);
                                ready=native->Resume(epoch)==MOCHI_NATIVE_OK;
                            }
                        }
                    }
                }
                if(ready && owner.gate.Publish(epoch,true,true)) {
                    applied=epoch; appliedAdapter=desired;
                    if(desired==Adapter::Native) {
                        ObserveNative(owner.native.load(),epoch);
                        if(owner.openControls.exchange(false)) owner.native.load()->SetControlsVisible(1);
                    } else {
                        ObserveSelection(reinterpret_cast<std::uintptr_t>(&owner),Kind::Off,false);
                        Status(!why.empty()?why:desired==Adapter::Compatibility?
                            "Mochi 0.1.0: mevcut F5/görüntü kaynağı ve özel ayarlar":
                            "Mochi görüntü işlemesi kapalı");
                    }
                } else if(!why.empty()) Status(why);
            }
        } catch(const std::exception& error) {
            Invalidate(); Status(std::string("Mochi geçişi durdu; kaynaklar korunuyor: ")+error.what());
        } catch(...) {
            Invalidate(); Status("Mochi geçişi durdu; kaynaklar korunuyor.");
        }
        WaitForSingleObject(owner.wake.load(),40);
    }
}
}

void MochizukiStartRoutes() noexcept
{
    try {
        auto& owner=Owner();
        std::call_once(owner.start,[&] {
            HMODULE module=nullptr;
            if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
                                  reinterpret_cast<LPCWSTR>(&Run),&module)) {
                Status("Mochi geçiş çalışanı için modül tutulamadı."); return;
            }
            HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
            if(!event) { Status("Mochi geçiş olayı oluşturulamadı."); return; }
            owner.wake.store(event,std::memory_order_release);
            HANDLE worker=CreateThread(nullptr,0,&Run,nullptr,0,nullptr);
            if(worker) CloseHandle(worker);
            else Status("Mochi geçiş çalışanı başlatılamadı.");
        });
    } catch(...) {}
}
void MochizukiSelectionChanged() noexcept { Invalidate(); MochizukiStartRoutes(); }
void MochizukiSettingsChanged() noexcept
{
    Invalidate();
    ModelChanged(Kind::Mochizuki);
    MochizukiStartRoutes();
}
std::uint64_t MochizukiSettingsGeneration() noexcept { return Owner().revision.load(std::memory_order_acquire); }
bool MochizukiNativeDrained() noexcept { return Owner().nativeDrained.load(std::memory_order_acquire); }
bool MochizukiCompatibilityRequested() noexcept { return Owner().compatibilityRequested.load(std::memory_order_acquire); }
std::uint64_t MochizukiFrameEnter(std::uintptr_t owner) noexcept { return Owner().gate.EnterFrame(owner); }
void MochizukiFrameExit(std::uintptr_t owner,std::uint64_t call,bool retired) noexcept
{
    Owner().gate.ExitFrame(owner,call,retired);Wake();
}
std::string MochizukiRouteStatus()
{
    auto& owner=Owner(); std::lock_guard lock(owner.statusMutex); return owner.status;
}
bool MochizukiOpenNativeControls() noexcept
{
    try {
        std::string error;
        if(!LemmylevniControls::SelectNativeAdapter("native",error)) { Status(error); return false; }
        Owner().openControls.store(true,std::memory_order_release);
        MochizukiStartRoutes(); Wake(); return true;
    } catch(...) { return false; }
}
std::shared_ptr<MochizukiRouteRegistration> MochizukiRegisterCompatibility(LmxxfBackend* host)
{
    auto entry=std::make_shared<MochizukiRouteRegistration>(); entry->host=host;
    auto& owner=Owner();
    { std::lock_guard lock(owner.registrationsMutex); owner.registrations.push_back(entry); }
    MochizukiStartRoutes(); return entry;
}
void MochizukiBeginCompatibilityDetach(const std::shared_ptr<MochizukiRouteRegistration>& entry) noexcept
{
    if(!entry) return;
    std::lock_guard lock(entry->lifetime); entry->host=nullptr; entry->quarantined=true;
}
void MochizukiDetachCompatibility(const std::shared_ptr<MochizukiRouteRegistration>& entry,bool drained) noexcept
{
    if(!entry) return;
    std::lock_guard lock(entry->lifetime); entry->host=nullptr; entry->quarantined=!drained;
    Wake();
}
MochizukiCompatibilityLease::MochizukiCompatibilityLease() noexcept
{
    try { held_=Owner().gate.AcquireCompatibility(); } catch(...) {}
}
MochizukiCompatibilityLease::~MochizukiCompatibilityLease()
{
    if(held_) { Owner().gate.ReleaseCompatibility(); Wake(); }
}
}
