#include "pch.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include "DanielRuntime.h"
#include "DanielHostContract.h"
#include "DanielRuntimePaths.h"
#include "DanielSharedSettings.h"
#include "DanielHostScope.h"
#include <Config.h>
#include <Util.h>
#include <dlssnr/backend/NrCheckedAsset.h>
#include <dlssnr/backend/Selector.h>
#include <dlssnr/backend/MochizukiIdle.h>
#include <menu/input/input_system.h>
#include <hooks/Kernel_Hooks.h>
#include <proxies/KernelBase_Proxy.h>
#include <array>
#include <atomic>
#include <chrono>
#include <cstring>
#include <condition_variable>
#include <fstream>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string_view>

#pragma comment(lib, "advapi32.lib")

namespace DanielRuntime
{
namespace
{
using namespace Contract;
namespace fs = std::filesystem;
// The original KernelBase loader still enters our lower-level LdrLoadDll
// hook. Preserve only this verified carrier request through that hook; a
// process-wide basename exemption would also affect unrelated FFX loads.
thread_local std::wstring_view nrCarrierLoadPath;
class ScopedNrCarrierLoad
{
    std::wstring path;
    std::wstring_view previous;

  public:
    explicit ScopedNrCarrierLoad(const fs::path& requested)
        : path(requested.wstring()), previous(nrCarrierLoadPath)
    {
        nrCarrierLoadPath = path;
    }
    ~ScopedNrCarrierLoad() { nrCarrierLoadPath = previous; }
    ScopedNrCarrierLoad(const ScopedNrCarrierLoad&) = delete;
    ScopedNrCarrierLoad& operator=(const ScopedNrCarrierLoad&) = delete;
};
Config::DanielPaths ReadConfiguredModelPaths()
{
    return Config::Instance()->DanielMfgPaths();
}
struct State
{
    std::mutex mutex;
    std::condition_variable completion;
    StartupGate gate;
    bool running = false;
    bool available = false;
    std::chrono::steady_clock::time_point discoveryTime {};
    Config::DanielPaths discoveryPaths;
    std::atomic<bool> attempted { false }, started { false };
    std::atomic<DWORD> workerThread { 0 };
    std::atomic<HMODULE> module { nullptr };
    std::atomic<HMODULE> nrCarrier { nullptr };
    std::atomic<std::shared_ptr<const fs::path>> loadingCarrier;
    std::atomic<std::uint64_t> bootstrapEpoch{0};
    Asset::View bootstrapTicket;
    bool bootstrapNrValid=false; // written only by the current bootstrap owner
    std::mutex nrStatusMutex;
    std::string terminalNrStatus;
    std::atomic<bool> terminalNrStatusReady{false};
    std::atomic<bool> nrStarted { false }, fgStarted { false };
    std::atomic<std::size_t> imageBytes { 0 };
    std::atomic<KernelBaseProxy::PFN_GetProcAddress> getProc { nullptr };
    struct CarrierEntry
    {
        const char* name;
        FARPROC address = nullptr;
        std::array<unsigned char, 24> original {};
    };
    std::array<CarrierEntry, 2> carrierEntries {{ {"ffxCreateContext"}, {"ffxDispatch"} }};
    HMODULE retainedModule = nullptr;
    std::array<std::wstring, 7> paths;
    HostArgs args;
    std::string status = "Daniel: başlatılmadı; GPU/kare üretimi doğrulanmadı";
    std::string runtimePath;
    std::string nrStatus = "Daniel NR: varlıklar henüz doğrulanmadı";
    std::optional<Paths::SharedBinding> binding;
    // Bootstrap retries are serialized by verificationMutex.
    std::uint64_t processBirth = 0;
    fs::path ownedSession;
    Shared::NrSettings nrSettings;
    std::atomic<Shared::FastRequest> fastRequest {Shared::FastRequest{}};
    // Only bootstrap (before NrReady) and the serialized settings writer publish.
    // The renderer takes one coherent, lock-free snapshot on either side of dispatch.
    void PublishFast(float strength, bool hostRequestChanged = false)
    {
        const auto previous = fastRequest.load();
        if ((!hostRequestChanged && previous.strength == strength) || previous.generation == UINT32_MAX) return;
        const auto revision = previous.generation + 1;
        // Fail neutral on exhaustion instead of reusing an observable generation.
        fastRequest.store({revision == UINT32_MAX ? 1.f : strength, revision});
    }
    std::mutex nrSettingsMutex;
    std::recursive_mutex nrSettingsDispatchMutex;
    std::string nrSettingsStatus = "Daniel açılış ayarları iletildi.";
    bool nrSettingsWriteFailed = false;
    std::optional<Shared::NrSettings> requestedModel;
    std::atomic<unsigned> liveNrContexts{0};
    void (*retireNrOwner)()=nullptr; // serialized by apiMutex
    struct Demand {std::uintptr_t owner=0;std::uint64_t epoch=0;bool enabled=false;};
    std::array<Demand,64> demands{};
    std::mutex demandMutex;
    std::condition_variable demandChanged;
    std::uint64_t demandRevision=0,deliveredRevision=0;
    bool demandWorker=false;
    std::atomic<bool> nrDemand{false},nrDelivered{false};
    std::atomic<bool> nrDemandWriteFailure{false};
    std::recursive_mutex apiMutex;
    std::mutex verificationMutex;
};
// HostStart may retain args and path pointers. No process-detach destructor or
// FreeLibrary is safe for this host's worker threads/hooks.
State& Get() { static State* state = new State; return *state; }
// Captured after startup routing normalizes the requested replacement. Live menu
// choices belong to a future process, including while bootstrap is pending.
std::atomic<bool> launchFgSelected {false};
Shared::Selection Requested()
{
    // Exact pre.1's embedded public schema declares Enhancement.Provider live.
    // Provision the verified NR carrier/import scope once, even on an Off/Mochi
    // launch. Requested capacity is independent of an owner's active NR work.
    return { true, launchFgSelected.load(std::memory_order_acquire) };
}
bool Selected() { const auto requested=Requested();return requested.nr || requested.fg; }
Shared::NrSettings RequestedNrSettings()
{
    const auto* cfg=Config::Instance();
    return Shared::FromConfig(*cfg);
}
void SetStatus(std::string message)
{
    auto& state = Get();
    const auto line = "Daniel: " + std::move(message);
    {
        std::lock_guard lock(state.mutex);
        if (state.status == line) return;
        state.status = line;
    }
    LOG_INFO("{}", line);
}
void SetNrStatus(std::string message)
{
    auto& state=Get();const auto line="Daniel NR: "+std::move(message);
    { std::lock_guard lock(state.nrStatusMutex);if(state.nrStatus==line)return;state.nrStatus=line; }
    LOG_INFO("{}",line);
}
std::wstring RegistryPath(const wchar_t* name)
{
    DWORD bytes = 0;
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Danielblnc\\NeuralHub", name,
                     RRF_RT_REG_SZ, nullptr, nullptr, &bytes) != ERROR_SUCCESS ||
        bytes < sizeof(wchar_t) || bytes > 65536 || bytes % sizeof(wchar_t)) return {};
    std::wstring value(bytes / sizeof(wchar_t), L'\0');
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Danielblnc\\NeuralHub", name,
                     RRF_RT_REG_SZ, nullptr, value.data(), &bytes) != ERROR_SUCCESS) return {};
    const auto zero = value.find(L'\0');
    if (zero == value.npos) return {};
    value.resize(zero);
    return value;
}
std::optional<Paths::ModelRecord> ReadModelIndex(const fs::path& data, Paths::Slot slot)
{
    if (!Paths::HasFile(data / L"index.ini")) return std::nullopt;
    std::array<wchar_t, 32768> file {};
    std::array<wchar_t, 66> digest {};
    const auto index = data / L"index.ini";
    const auto* section=slot==Paths::Slot::Nr?L"nr":L"fg";
    const DWORD fileLength = GetPrivateProfileStringW(section, L"File", L"", file.data(),
                                                     static_cast<DWORD>(file.size()), index.c_str());
    const DWORD shaLength = GetPrivateProfileStringW(section, L"Sha256", L"", digest.data(),
                                                    static_cast<DWORD>(digest.size()), index.c_str());
    if (!fileLength || fileLength >= file.size() - 1 || shaLength != 64) return std::nullopt;
    std::string sha;
    for (DWORD i = 0; i < shaLength; ++i)
    {
        if (digest[i] > 127) return std::nullopt;
        sha += static_cast<char>(digest[i]);
    }
    return Paths::ModelRecord { fs::path(file.data()), std::move(sha) };
}
fs::path ReadManagedRuntime(const fs::path& modDirectory)
{
    const auto hint = modDirectory / L"OptiScaler" / L"DanielMFG" / L"installation.ini";
    if (!Paths::HasFile(hint)) return {};
    std::array<wchar_t, 32768> directory {};
    const auto length = GetPrivateProfileStringW(L"NeuralHub", L"RuntimePath", L"", directory.data(),
                                                 static_cast<DWORD>(directory.size()), hint.c_str());
    if (!length || length >= directory.size() - 1) return {};
    const fs::path runtime(directory.data());
    // The installer hint is discovery only. Bootstrap still pins and hashes the
    // actual host before loading it; explicit user paths remain authoritative.
    return runtime.is_absolute() ? runtime : fs::path{};
}
std::optional<Paths::SharedBinding> DiscoverOwned(Paths::Sources sources, bool wantNr, bool wantFg)
{
    sources.managedRuntime = ReadManagedRuntime(sources.modDirectory);
    sources.registryRuntime = RegistryPath(L"RuntimePath");
    sources.registryStore = RegistryPath(L"StorePath");
    return Paths::DiscoverShared(sources, ReadModelIndex, wantNr, wantFg);
}
std::optional<Paths::SharedBinding> Discover(bool verifyNr=false, bool probeFg=false,
                                             const Config::DanielPaths& paths=ReadConfiguredModelPaths())
{
    Paths::Sources sources;
    const auto config=Config::Instance()->ReadNrAssetConfig();
    sources.modDirectory=config.module;
    sources.legacyLibraryDirectory=config.legacy;
    if (!paths.runtime.empty()) sources.explicitRuntime = paths.runtime;
    if (!paths.data.empty()) sources.explicitData = paths.data;
    const auto requested=Requested();
    return DiscoverOwned(std::move(sources), verifyNr || (!probeFg && requested.nr) || (probeFg && NrReady()),
                         requested.fg || probeFg);
}
struct FileHandle
{
    HANDLE handle = INVALID_HANDLE_VALUE;
    FileHandle() = default;
    FileHandle(const FileHandle&) = delete;
    FileHandle& operator=(const FileHandle&) = delete;
    ~FileHandle() { if (handle != INVALID_HANDLE_VALUE) CloseHandle(handle); }
};
bool ReadEquals(const fs::path& path, std::string_view expected)
{
    std::ifstream stream(path, std::ios::binary);
    if (!stream) return false;
    std::string actual((std::istreambuf_iterator<char>(stream)), std::istreambuf_iterator<char>());
    return !stream.bad() && actual == expected;
}
bool WriteAtomic(const fs::path& path, std::string_view text, LmvEvidence::Details target)
{
    if (ReadEquals(path, text)) {
        auto unchanged = target;
        unchanged.valid |= unchanged.Observed;
        unchanged.observed = 0;
        LmvEvidence::Milestone(LmvEvidence::Site::DanielSettingsFile,LmvEvidence::EventKind::Transition,unchanged);
        return true;
    }
    static std::atomic<std::uint64_t> nextTemporaryId {0};
    const auto prefix = path.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-" +
                        std::to_wstring(GetCurrentThreadId()) + L"-";
    // A crash or a failed cleanup can leave an older temporary file behind.
    // Only remove a file after CREATE_NEW granted this attempt ownership.
    DWORD lastCollision = 0;
    for (unsigned attempt = 0; attempt < 16; ++attempt)
    {
        const fs::path temporary = prefix + std::to_wstring(nextTemporaryId.fetch_add(1, std::memory_order_relaxed));
        bool written;
        {
            FileHandle output;
            output.handle = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                        FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, nullptr);
            if (output.handle == INVALID_HANDLE_VALUE)
            {
                const DWORD error = GetLastError();
                if (error == ERROR_FILE_EXISTS || error == ERROR_ALREADY_EXISTS) {
                    lastCollision = error;
                    continue;
                }
                LmvEvidence::Observe(LmvEvidence::Site::DanielFileCreate,LmvEvidence::EventKind::Failure,
                    LmvEvidence::Current(),target,LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
                return false;
            }
            DWORD count = 0;
            written = LmvEvidence::WinBool(LmvEvidence::Site::DanielFileWrite,
                [&] { return WriteFile(output.handle, text.data(), static_cast<DWORD>(text.size()), &count, nullptr); },
                [] { return GetLastError(); }, target) && count == text.size() &&
                LmvEvidence::WinBool(LmvEvidence::Site::DanielFileFlush,
                    [&] { return FlushFileBuffers(output.handle); }, [] { return GetLastError(); }, target);
        }
        if (!written || !LmvEvidence::WinBool(LmvEvidence::Site::DanielFileReplace,
                [&] { return MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH); },
                [] { return GetLastError(); }, target))
        {
            DeleteFileW(temporary.c_str());
            return false;
        }
        return LmvEvidence::Boolean(LmvEvidence::Site::DanielSettingsFile,[&]{return ReadEquals(path,text);},
                                    LmvEvidence::EvidenceClass::FileIo,target);
    }
    LmvEvidence::Observe(LmvEvidence::Site::DanielFileCreate,LmvEvidence::EventKind::Failure,
        LmvEvidence::Current(),target,LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,lastCollision);
    return false;
}
// Pin parents in order without following reparse points. Windows denies renames
// while these handles are open, including between validation and replacement.
struct SettingsDirectories
{
    std::array<FileHandle,4> pins;
    explicit SettingsDirectories(const Paths::SharedBinding& binding, fs::path* ownedSession = nullptr)
    {
        const auto session = binding.gameIni.parent_path();
        const auto sessions = session.parent_path();
        const std::array dirs{sessions.parent_path(), sessions, session, binding.storeDirectory};
        for (size_t i = 0; i < dirs.size(); ++i)
        {
            const auto& dir = dirs[i];
            if (ownedSession)
            {
                std::error_code error;
                const bool created = fs::create_directory(dir, error);
                if (error || (dir == session && !created && *ownedSession != session))
                    throw std::runtime_error("özel ayar dizini oluşturulamadı veya bu oturuma ait değil");
                // Exclusive creation establishes ownership even if the following pin needs a retry.
                if (created && dir == session) *ownedSession = session;
            }
            pins[i].handle = CreateFileW(dir.c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ, nullptr,
                OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, nullptr);
            BY_HANDLE_FILE_INFORMATION info{};
            if (pins[i].handle == INVALID_HANDLE_VALUE || !GetFileInformationByHandle(pins[i].handle, &info) ||
                !(info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || (info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT))
                throw std::runtime_error("özel ayar dizini yok veya başka konuma yönlendirilmiş");
        }
    }
};
void CheckMutableFile(const fs::path& path)
{
    const DWORD attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES)
    {
        const DWORD error = GetLastError();
        if (error == ERROR_FILE_NOT_FOUND) return;
    }
    else if (!(attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)))
    {
        std::error_code error;
        if (fs::hard_link_count(path, error) == 1 && !error) return;
    }
    throw std::runtime_error("özel ayar veya günlük dosyası güvenli biçimde açılamadı");
}
void PrepareSettings(const Paths::SharedBinding& binding, Shared::Selection enabled, const Shared::NrSettings& settings,
                     bool nrCapacity)
{
    const auto global = binding.storeDirectory / L"settings.ini";
    CheckMutableFile(global);
    CheckMutableFile(binding.gameIni);
    CheckMutableFile(binding.LogPath());
    const auto globalTarget = LmvEvidence::DanielFileTarget(LmvEvidence::DanielFileRole::GlobalSettings, global.u16string());
    const auto gameTarget = LmvEvidence::DanielFileTarget(LmvEvidence::DanielFileRole::GameIni, binding.gameIni.u16string());
    if (!WriteAtomic(global, kGlobalSettings, globalTarget) ||
        !WriteAtomic(binding.gameIni, Shared::GameSettings(enabled,settings,nrCapacity), gameTarget))
        throw std::runtime_error("özel NR/FG ayarları atomik yazılamadı/doğrulanamadı; host yüklenmedi");
}
std::wstring Directory(const fs::path& path)
{
    auto result = path.wstring();
    if (!result.empty() && result.back() != L'\\' && result.back() != L'/') result += L'\\';
    return result;
}
fs::path ModulePath(HMODULE module)
{
    std::array<wchar_t, 32768> buffer {};
    const DWORD count = GetModuleFileNameW(module, buffer.data(), static_cast<DWORD>(buffer.size()));
    if (!count || count >= buffer.size()) throw std::runtime_error("yüklenen modül yolu doğrulanamadı");
    return fs::path(std::wstring(buffer.data(), count));
}
std::size_t ImageSize(HMODULE module)
{
    const auto* base = reinterpret_cast<const unsigned char*>(module);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0) return 0;
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return 0;
    return nt->OptionalHeader.SizeOfImage;
}
bool VerifyModel(const Paths::SharedBinding& binding, Paths::Slot slot,
                 DlssNr::Backend::CheckedAsset& asset)
{
    const auto& expected=slot==Paths::Slot::Nr?binding.nr:binding.fg;
    const auto current=Paths::ValidateModel(binding.dataDirectory,ReadModelIndex(binding.dataDirectory,slot));
    if(!expected||!current||current->file!=expected->file||current->sha256!=expected->sha256)return false;
    const auto file=binding.dataDirectory/current->file;
    std::error_code error;const auto bytes=fs::file_size(file,error);
    return !error&&asset.Open(file,bytes,current->sha256);
}
fs::path CarrierPath(const fs::path& module)
{
    return module / L"OptiScaler" / L"DanielMFG" / L"carrier" / L"amd_fidelityfx_dx12.dll";
}
fs::path CarrierPath() { return CarrierPath(Util::DllPath().parent_path()); }
bool VerifyCarrier(DlssNr::Backend::CheckedAsset& asset, const fs::path& path)
{
    auto sidecar=path;sidecar+=L".sha256";
    std::error_code error;const auto sidecarBytes=fs::file_size(sidecar,error);
    if(error||sidecarBytes<64||sidecarBytes>128)return false;
    std::ifstream stream(sidecar,std::ios::binary);std::string hash,tail;
    if(!std::getline(stream,hash))return false;
    if(!hash.empty()&&hash.back()=='\r')hash.pop_back();
    if(hash.size()!=64)return false;
    for(char& c:hash){if(c>='A'&&c<='F')c+='a'-'A';if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;}
    while(std::getline(stream,tail))if(!tail.empty()&&tail!="\r")return false;
    const auto bytes=fs::file_size(path,error);
    return !error&&asset.Open(path,bytes,hash);
}
HMODULE LoadNrCarrier(KernelBaseProxy::PFN_LoadLibraryExW load,
                      KernelBaseProxy::PFN_GetProcAddress getProc)
{
    auto& state=Get();const auto path=CarrierPath();
    const auto intended = std::make_shared<const fs::path>(path);
    state.loadingCarrier.store(intended, std::memory_order_release);
    struct PublishWindow
    {
        State& state;
        ~PublishWindow() { state.loadingCarrier.store(nullptr, std::memory_order_release); }
    } publishWindow {state};
    HMODULE carrier=state.nrCarrier.load(std::memory_order_acquire);
    if(!carrier)
    {
        const ScopedNrCarrierLoad preservePath(path);
        carrier=load(path.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    }
    if(!carrier)throw std::runtime_error("NR copy adapter Windows tarafından yüklenemedi");
    // Retain even a failed load; there is no unknown DLL detach in this path.
    const auto loadedPath=ModulePath(carrier);
    std::error_code error;
    if(!fs::equivalent(loadedPath,path,error)||error)
    {
        const auto expectedUtf8=path.u8string(), loadedUtf8=loadedPath.u8string();
        LOG_INFO("Daniel NR copy adapter path mismatch: expected={}, loaded={}, filesystem_error={}",
                 std::string(expectedUtf8.begin(),expectedUtf8.end()),
                 std::string(loadedUtf8.begin(),loadedUtf8.end()),error.value());
        throw std::runtime_error("NR copy adapter yolu doğrulanan dosyayla eşleşmiyor");
    }
    const auto identity=reinterpret_cast<const char*(*)()>(getProc(carrier,"LemmylevniFfxCopyIdentity"));
    const char* name=identity?identity():nullptr;
    if(!name||std::string_view(name)!="Lemmylevni public FFX identity copy adapter 2.3.6 (not AMD FSR)")
        throw std::runtime_error("NR copy adapter public kimliği eşleşmiyor");
    for(const auto* entry:{"ffxCreateContext","ffxDispatch","ffxConfigure","ffxQuery","ffxDestroyContext",
                           "LemmylevniFfxCopyBind","LemmylevniFfxCopyObserve","LemmylevniFfxCopyRetainSource"})
        if(!getProc(carrier,entry))throw std::runtime_error("NR copy adapter public exportu eksik");
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
                          reinterpret_cast<LPCWSTR>(carrier),&pinned)||pinned!=carrier)
        throw std::runtime_error("NR copy adapter süreç ömrüne sabitlenemedi");
    for (auto& entry : state.carrierEntries)
    {
        entry.address = getProc(carrier, entry.name);
        std::memcpy(entry.original.data(), reinterpret_cast<const void*>(entry.address), entry.original.size());
    }
    state.nrCarrier.store(carrier,std::memory_order_release);
    return carrier;
}
void BootstrapHost()
{
    auto& state = Get();
    std::lock_guard verification(state.verificationMutex);
    const auto requested=Requested();
    LOG_INFO("Daniel runtime stage=Discovery requested_nr={} requested_fg={}", int(requested.nr), int(requested.fg));
    const auto configuredPaths = ReadConfiguredModelPaths();
    const auto discovered = Discover(false, false, configuredPaths);
    if (!discovered) throw std::runtime_error("runtime yolu bulunamadı");
    const DWORD pid = GetCurrentProcessId();
    if (!state.processBirth)
    {
        FILETIME created{}, exited{}, kernel{}, user{};
        if (!LmvEvidence::WinBool(LmvEvidence::Site::DanielSessionBinding,
                [&] { return GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user); },
                [] { return GetLastError(); }))
            throw std::runtime_error("özel ayar oturumu için süreç oluşturma zamanı okunamadı");
        state.processBirth = (std::uint64_t(created.dwHighDateTime) << 32) | created.dwLowDateTime;
    }
    const auto binding = Paths::ForProcessSession(*discovered, pid, state.processBirth);
    auto identityDetail = LmvEvidence::Value(state.processBirth);
    identityDetail.valid |= identityDetail.Expected;
    identityDetail.expected = pid;
    LmvEvidence::Milestone(LmvEvidence::Site::DanielSessionBinding,
        binding ? LmvEvidence::EventKind::Transition : LmvEvidence::EventKind::Failure, identityDetail,
        binding ? LmvEvidence::Outcome::Returned : LmvEvidence::Outcome::Failed);
    if (!binding) throw std::runtime_error("özel ayar oturumu için süreç kimliği doğrulanamadı");
    LOG_INFO("Daniel özel ayar oturumu: PID={} oluşturma={} genel={} oyun={} günlük={}", pid, state.processBirth,
             (binding->storeDirectory / L"settings.ini").string(), binding->gameIni.string(), binding->LogPath().string());
    const auto hostPath = binding->runtimeDirectory / L"neuralhub_host.dll";
    {
        std::lock_guard lock(state.mutex);
        state.runtimePath = hostPath.string();state.binding=binding;
    }
    std::error_code error;
    const auto hostBytes = fs::file_size(hostPath, error);
    const auto* identity = error ? nullptr : FindHostBySize(hostBytes);
    DlssNr::Backend::CheckedAsset host;
    if (!identity || !LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetHost, [&] { return host.Open(hostPath, identity->bytes, identity->sha256); }, LmvEvidence::EvidenceClass::FileIo))
        throw std::runtime_error("neuralhub_host.dll boyutu/SHA-256 desteklenen sürümlerle eşleşmiyor");
    FileHandle index;
    index.handle = LmvEvidence::OpenFile(LmvEvidence::Site::DanielAssetIndex,INVALID_HANDLE_VALUE,
            [&]{return CreateFileW((binding->dataDirectory / L"index.ini").c_str(), GENERIC_READ,
                               FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);},[]{return GetLastError();});
    if (index.handle == INVALID_HANDLE_VALUE) throw std::runtime_error("model index.ini güvenli okunamadı");
    DlssNr::Backend::CheckedAsset nrModel,fgModel,carrierAsset;
    const bool supportsNr=identity->version=="v0.10.0-pre.1";
    const bool nrValid=requested.nr&&supportsNr&&binding->nr&&LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetModel, [&] { return VerifyModel(*binding,Paths::Slot::Nr,nrModel); }, LmvEvidence::EvidenceClass::FileIo,LmvEvidence::Role(1));
    const bool fgValid=requested.fg&&binding->fg&&LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetModel, [&] { return VerifyModel(*binding,Paths::Slot::Fg,fgModel); }, LmvEvidence::EvidenceClass::FileIo,LmvEvidence::Role(2));
    if(!requested.nr || !supportsNr || !binding->nr){
        auto d=LmvEvidence::Role(1);d.valid|=d.Detail;d.detail=!requested.nr?1u:!supportsNr?2u:3u;
        LmvEvidence::Milestone(LmvEvidence::Site::DanielAssetModel,LmvEvidence::EventKind::Transition,d,LmvEvidence::Outcome::NoResult);
    }
    if(!requested.fg || !binding->fg){
        auto d=LmvEvidence::Role(2);d.valid|=d.Detail;d.detail=!requested.fg?1u:3u;
        LmvEvidence::Milestone(LmvEvidence::Site::DanielAssetModel,LmvEvidence::EventKind::Transition,d,LmvEvidence::Outcome::NoResult);
    }
    auto enabled=Shared::Enable(requested,supportsNr,nrValid,fgValid);
    bool carrierValid=false;
    if(enabled.nr)carrierValid=LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetCarrier, [&] { return VerifyCarrier(carrierAsset,CarrierPath()); }, LmvEvidence::EvidenceClass::FileIo);
    if(enabled.nr&&!carrierValid){enabled.nr=false;SetNrStatus("copy adapter dosyası/SHA-256 sidecar geçersiz; NR başlatılmadı");}
    else if(requested.nr&&!supportsNr)SetNrStatus("bu host NR için desteklenmiyor; exact v0.10.0-pre.1 gerekli");
    else if(requested.nr&&!nrValid)SetNrStatus("Data/index.ini [nr] kaydı veya model SHA-256 doğrulanamadı");
    state.bootstrapNrValid=requested.nr && nrValid && carrierValid;
    {
        std::lock_guard lock(state.mutex);
        state.available = requested.fg ? fgValid : binding->fg.has_value();
        state.discoveryPaths = configuredPaths;
        state.discoveryTime = state.available ? std::chrono::steady_clock::now() :
                                               std::chrono::steady_clock::time_point{};
    }
    if(requested.fg&&!fgValid)SetStatus("Data/index.ini [fg] kaydı veya model SHA-256 doğrulanamadı");
    if(!enabled.nr&&!enabled.fg)throw std::runtime_error("seçili NR/FG için doğrulanmış kullanılabilir varlık yok");
    const auto originalGetModule = KernelBaseProxy::GetModuleHandleW_();
    const auto originalLoad = KernelBaseProxy::LoadLibraryExW_();
    const auto originalGetProc = KernelBaseProxy::GetProcAddress_();
    if (!originalGetModule || !originalLoad || !originalGetProc)
        throw std::runtime_error("özgün Windows yükleyici işlevleri hazır değil");
    if (enabled.nr)
    {
        try { LoadNrCarrier(originalLoad, originalGetProc); }
        catch (const std::exception& error)
        {
            enabled.nr = false;
            state.bootstrapNrValid=false;
            SetNrStatus(error.what());
            if (!enabled.fg) throw;
        }
    }
    LOG_INFO("Daniel runtime stage=Assets checked_nr={} valid_nr={} checked_fg={} valid_fg={} carrier_valid={} enabled_nr={} enabled_fg={}",
             int(requested.nr), int(nrValid), int(requested.fg), int(fgValid), int(carrierValid),
             int(enabled.nr), int(enabled.fg));
    state.nrSettings=RequestedNrSettings();
    SettingsDirectories directories(*binding, &state.ownedSession);
    PrepareSettings(*binding,{false,enabled.fg},state.nrSettings,enabled.nr);
    state.PublishFast(state.nrSettings.FastStrength());
    if (!OptiInput::InstallDanielOverlayKeyHooks())
        throw std::runtime_error("Daniel katmanının dar tuş filtresi kurulamadı; host yüklenmedi");
    const auto executable = ModulePath(nullptr);
    const auto id = GameId(executable.u16string());
    state.paths = { Directory(binding->storeDirectory), Directory(binding->runtimeDirectory),
                    Directory(binding->dataDirectory), binding->gameIni.wstring(),
                    binding->LogPath().wstring(),
                    Directory(executable.parent_path()), std::wstring(id.begin(), id.end()) };
    state.args = { 80, 1, state.paths[0].c_str(), state.paths[1].c_str(), state.paths[2].c_str(),
                   state.paths[3].c_str(), state.paths[4].c_str(), state.paths[5].c_str(),
                   state.paths[6].c_str(), "version", identity->version.data() };
    LOG_INFO("Daniel runtime kimliği doğrulandı: {}", identity->version);
    LOG_INFO("Daniel diagnostic log: {}", fs::path(state.paths[4]).string());
    // Raw API availability is insufficient: before the host enables its global
    // NGX redirects, both game-facing export interception paths must be ready.
    if (!KernelHooks::DanielRoutingReady())
        throw std::runtime_error("GetProcAddress yönlendirme kancaları hazır değil; Daniel hostu yüklenmedi");
    if (originalGetModule(L"neuralhub_host.dll"))
    {
        state.gate.CommitHostLoad();
        throw std::runtime_error("başka NeuralHub hostu zaten yüklü; oyunu kapatıp Lemmylevni KUR ile kurulum çakışmasını giderin");
    }
    if (!Selected()) throw std::runtime_error("Daniel seçimi başlangıçtan önce değişti; host yüklenmedi");
    if (!state.gate.CommitHostLoad()) throw std::runtime_error("tek başlangıç hakkı kullanılmış");
    state.getProc.store(originalGetProc, std::memory_order_release);
    // host's CheckedAsset remains open without write/delete sharing through load.
    LOG_INFO("Daniel runtime stage=HostLoad event=begin");
    state.retainedModule = originalLoad(hostPath.c_str(), nullptr,
                                       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    const DWORD loadError = state.retainedModule ? ERROR_SUCCESS : GetLastError();
    LOG_INFO("Daniel runtime stage=HostLoad event=end loaded={} error={}", int(state.retainedModule != nullptr), loadError);
    if (!state.retainedModule)
        throw std::runtime_error("Windows hostu yükleyemedi; hata " + std::to_string(loadError) + "; yeniden başlatma gerekli");
    const auto actualPath = ModulePath(state.retainedModule);
    if (!fs::equivalent(actualPath, hostPath, error) || error)
        throw std::runtime_error("yüklenen host yolu doğrulanan dosyayla eşleşmiyor; yeniden başlatma gerekli");
    HMODULE pinned = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                           reinterpret_cast<LPCWSTR>(state.retainedModule), &pinned) || pinned != state.retainedModule)
        throw std::runtime_error("doğrulanan host süreç ömrüne sabitlenemedi; yeniden başlatma gerekli");
    const auto bytes = ImageSize(pinned);
    if (!bytes) throw std::runtime_error("doğrulanan host PE görüntü aralığı okunamadı");
    if(enabled.nr)
        Scope::Install(pinned,state.nrCarrier.load(std::memory_order_acquire),
            {originalGetProc,KernelBaseProxy::GetModuleHandleA_(),originalGetModule,originalLoad});
    state.imageBytes.store(bytes, std::memory_order_relaxed);
    // Publish before any HostStart callback/hook thread. Caller classification
    // only reads atomics and never takes the bootstrap mutex or loader lock.
    state.module.store(pinned, std::memory_order_release);
    const Exports api { reinterpret_cast<AbiFn>(GetExport("NeuralHub_HostAbi")),
                        reinterpret_cast<VersionFn>(GetExport("NeuralHub_HostVersion")),
                        reinterpret_cast<StartFn>(GetExport("NeuralHub_HostStart")) };
    LOG_INFO("Daniel runtime stage=HostBootstrap event=begin abi_export={} version_export={} start_export={}",
             int(api.abi != nullptr), int(api.version != nullptr), int(api.start != nullptr));
    const auto result = Bootstrap(api, state.args);
    LOG_INFO("Daniel runtime stage=HostBootstrap event=end result={}", static_cast<int>(result));
    switch (result)
    {
    case StartResult::MissingExports: throw std::runtime_error("HostAbi/HostVersion/HostStart exportu eksik");
    case StartResult::AbiMismatch: throw std::runtime_error("HostAbi 1 ile eşleşmiyor");
    case StartResult::VersionMismatch: throw std::runtime_error("HostVersion doğrulanan runtime sürümüyle eşleşmiyor");
    case StartResult::InvalidPaths: throw std::runtime_error("HostStart yol sözleşmesi geçersiz");
    case StartResult::Refused: throw std::runtime_error("HostStart başlangıcı reddetti; yeniden başlatma gerekli");
    case StartResult::Started: break;
    }
    state.nrStarted.store(enabled.nr,std::memory_order_relaxed);
    state.fgStarted.store(enabled.fg,std::memory_order_relaxed);
    state.started.store(true, std::memory_order_release);
    LOG_INFO("Daniel runtime stage=HostReady nr_ready={} fg_ready={} model_gpu=unobserved", int(enabled.nr), int(enabled.fg));
    if(enabled.fg)SetStatus(std::string(identity->version) + " hostu başlatıldı; NGX/model/GPU/kare sunumu henüz doğrulanmadı");
    if(enabled.nr)SetNrStatus("host ve kapsam sınırı hazır; public çıktı/NR model çalışması henüz gözlenmedi");
}
DWORD WINAPI Worker(void*)
{
    auto& state = Get();
    state.workerThread.store(GetCurrentThreadId(), std::memory_order_release);
    const auto failed=[&](const char* error){
        if(state.gate.HostLoadCommitted() && !IsStarted()){
            state.terminalNrStatus = "Daniel NR: " + std::string(error);
            state.terminalNrStatusReady.store(true,std::memory_order_release);
        }
        SetStatus(error);
        SetNrStatus(error);
        state.gate.PreparationFailed();
    };
    try { BootstrapHost(); }
    catch (const std::exception& error) { failed(error.what()); }
    catch (...) { failed("beklenmeyen başlangıç hatası"); }
    {
        std::lock_guard lock(state.mutex);
        Asset::Finish(state.bootstrapTicket,Asset::Phase::Checked,false,state.bootstrapNrValid,
                      state.bootstrapNrValid?Asset::Reason::Verified:Asset::Reason::Error);
        state.bootstrapEpoch.fetch_add(1,std::memory_order_release);
        state.workerThread.store(0, std::memory_order_release);
        state.running = false;
    }
    state.completion.notify_all();
    return 0;
}
} // namespace
std::vector<std::wstring> IndexedModelPaths()
{
    const auto config=Config::Instance()->ReadNrAssetConfig();
    const auto& configured=config.paths;
    const auto& modDirectory=config.module;
    const auto& library=config.legacy;
    const fs::path registered = RegistryPath(L"StorePath");
    // Startup publishes the immutable binding before IsStarted() can succeed.
    const auto* liveBinding = IsStarted() && Get().binding ? &*Get().binding : nullptr;
    const auto liveData = liveBinding ? liveBinding->dataDirectory : fs::path{};
    const std::array roots {configured.data, registered / L"data", liveData, modDirectory / L"DanielMFG" / L"data",
        library / L"DanielMFG" / L"data", modDirectory / L"OptiScaler" / L"DanielMFG" / L"lemmylevni-data"};
    std::vector<fs::path> seenRoots;
    std::vector<std::wstring> models;
    const auto reserve = [&](const fs::path& root, std::optional<Paths::ModelRecord> record) {
        if (const auto model = Paths::ValidateModel(root, std::move(record)))
        {
            std::error_code error;
            const auto resolved = fs::canonical(root / model->file, error);
            if (!error) models.push_back(resolved.wstring());
        }
    };
    // A disk edit can retarget the next launch's index without changing these enabled slots.
    if (liveBinding)
    {
        if (NrReady()) reserve(liveData, liveBinding->nr);
        if (FgReady()) reserve(liveData, liveBinding->fg);
    }
    for (const auto& source : roots)
    {
        if (!source.is_absolute()) continue;
        std::error_code error;
        const auto root = fs::canonical(source, error);
        if (error || std::ranges::find(seenRoots, root) != seenRoots.end()) continue;
        seenRoots.push_back(root);
        for (const auto slot : {Paths::Slot::Nr, Paths::Slot::Fg})
            reserve(root, ReadModelIndex(root, slot));
    }
    return models;
}

bool IsIndexedModelPath(const std::filesystem::path& candidate, const std::vector<std::wstring>& models)
{
    if (models.empty()) return false;
    std::error_code error;
    const auto path = fs::canonical(candidate, error).wstring();
    if (error) return false;
    return std::ranges::any_of(models, [&](const auto& model) {
        return CompareStringOrdinal(path.data(), static_cast<int>(path.size()),
                                    model.data(), static_cast<int>(model.size()), TRUE) == CSTR_EQUAL;
    });
}
void CaptureLaunchFg(bool selected) {
    if(launchFgSelected.exchange(selected,std::memory_order_acq_rel)!=selected)Asset::Invalidate();
}
namespace {
std::optional<NrAssetInputs> CaptureInputs(bool synchronous)
{
    auto& state=Get();
    NrAssetInputs input;
    input.publication=Asset::Read();
    input.bootstrap=state.bootstrapEpoch.load(std::memory_order_acquire);
    if(input.bootstrap & 1)return {};
    Config::AssetConfig config;
    if(synchronous)config=Config::Instance()->ReadNrAssetConfig();
    else if(!Config::Instance()->TryCaptureNrAssetConfig(config))return {};
    input.module=std::move(config.module);
    input.legacy=std::move(config.legacy);
    input.original=config.flags.original;
    input.pendingInt4=config.flags.pendingInt4;
    input.wantFg=Requested().fg;
    input.started=IsStarted();
    if(input.started){
        // The started release publishes these process-lifetime directories and args.
        input.runtime=state.binding->runtimeDirectory;
        input.data=state.binding->dataDirectory;
        input.nrStarted=NrReady();
        input.startedVersion=StartedVersion();
    }else{
        input.runtime=std::move(config.paths.runtime);
        input.data=std::move(config.paths.data);
    }
    if(input.bootstrap!=state.bootstrapEpoch.load(std::memory_order_acquire) ||
       input.publication.word!=Asset::Read().word)return {};
    return input;
}
}
std::optional<NrAssetInputs> CaptureNrAssetInputs() {return CaptureInputs(false);}
namespace {
std::optional<Paths::SharedBinding> BindingFor(const NrAssetInputs& input)
{
    if(input.started){
        Paths::SharedBinding bound{};
        bound.runtimeDirectory=input.runtime;
        bound.dataDirectory=input.data;
        return bound;
    }
    Paths::Sources sources;
    sources.modDirectory=input.module;
    sources.legacyLibraryDirectory=input.legacy;
    if(!input.runtime.empty())sources.explicitRuntime=input.runtime;
    if(!input.data.empty())sources.explicitData=input.data;
    return DiscoverOwned(std::move(sources),true,input.wantFg);
}
NrFileIdentity FileIdentity(const fs::path& path,bool& complete)
{
    NrFileIdentity file{};
    file.path=path;
    std::error_code error;
    file.type=fs::symlink_status(path,error).type();
    if(error==std::errc::no_such_file_or_directory)return file;
    const auto failed=[&](NrFileIdentity::Failure stage){
        file.failure=stage;
        complete=false;
        return file;
    };
    if(error)return failed(NrFileIdentity::Failure::Status);
    if(file.type==fs::file_type::symlink){
        file.target=fs::weakly_canonical(path,error);
        if(error)return failed(NrFileIdentity::Failure::Target);
    }
    if(!fs::is_regular_file(path,error)){
        if(error && error!=std::errc::no_such_file_or_directory)return failed(NrFileIdentity::Failure::Regular);
        return file;
    }
    file.size=fs::file_size(path,error);
    if(error)return failed(NrFileIdentity::Failure::Size);
    file.stamp=fs::last_write_time(path,error);
    if(error)return failed(NrFileIdentity::Failure::Stamp);
#ifdef _WIN32
    FileHandle metadata;
    metadata.handle=CreateFileW(path.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                                nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    BY_HANDLE_FILE_INFORMATION identity{};
    if(metadata.handle==INVALID_HANDLE_VALUE)return failed(NrFileIdentity::Failure::Open);
    if(!GetFileInformationByHandle(metadata.handle,&identity) || !(identity.nFileIndexHigh || identity.nFileIndexLow))
        return failed(NrFileIdentity::Failure::ObjectId);
    file.volume=identity.dwVolumeSerialNumber;
    file.file=(std::uint64_t(identity.nFileIndexHigh)<<32)|identity.nFileIndexLow;
#endif
    return file;
}
Asset::Reason CheckNrBinding(const NrAssetInputs& input, const std::optional<Paths::SharedBinding>& binding,
                             const NrAssetIdentity& observed, bool& stable)
{
    if(!binding)return Asset::Reason::Binding;
    const auto path=binding->runtimeDirectory/L"neuralhub_host.dll";
    std::error_code error;
    const auto size=fs::file_size(path,error);
    const auto* identity=error ? nullptr : FindHostBySize(size);
    DlssNr::Backend::CheckedAsset host,model,carrier;
    if(!identity || identity->version!="v0.10.0-pre.1" ||
       !LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetHost,[&]{return host.Open(path,size,identity->sha256);},LmvEvidence::EvidenceClass::FileIo))
        return Asset::Reason::Host;
    FileHandle index;
    index.handle=LmvEvidence::OpenFile(LmvEvidence::Site::DanielAssetIndex,INVALID_HANDLE_VALUE,
        [&]{return CreateFileW((binding->dataDirectory/L"index.ini").c_str(),GENERIC_READ,
                               FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);},[]{return GetLastError();});
    if(index.handle==INVALID_HANDLE_VALUE)return Asset::Reason::Index;
    auto current=*binding;
    const auto indexed=ReadModelIndex(current.dataDirectory,Paths::Slot::Nr);
    if((indexed && (indexed->file!=observed.indexedFile || indexed->sha256!=observed.indexedSha)) ||
       (!indexed && !observed.indexedFile.empty())){
        stable=false;
        return Asset::Reason::Model;
    }
    current.nr=Paths::ValidateModel(current.dataDirectory,indexed);
    if(!LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetModel,[&]{return VerifyModel(current,Paths::Slot::Nr,model);},LmvEvidence::EvidenceClass::FileIo,LmvEvidence::Role(1)))
        return Asset::Reason::Model;
    if(!LmvEvidence::Boolean(LmvEvidence::Site::DanielAssetCarrier,[&]{return VerifyCarrier(carrier,CarrierPath(input.module));},LmvEvidence::EvidenceClass::FileIo))
        return Asset::Reason::Carrier;
    return input.started && (!input.nrStarted || input.startedVersion!=identity->version) ? Asset::Reason::Restart : Asset::Reason::Verified;
}
NrAssetIdentity ObserveBinding(const NrAssetInputs& input,const std::optional<Paths::SharedBinding>& binding)
{
    NrAssetIdentity identity;
    if(binding){
        identity.runtime=binding->runtimeDirectory;
        identity.data=binding->dataDirectory;
        identity.files[0]=FileIdentity(identity.runtime/L"neuralhub_host.dll",identity.complete);
        identity.files[1]=FileIdentity(identity.data/L"index.ini",identity.complete);
        if(auto record=ReadModelIndex(identity.data,Paths::Slot::Nr)){
            identity.indexedFile=record->file;
            identity.indexedSha=record->sha256;
            if(Paths::ValidateModel(identity.data,record))
                identity.files[2]=FileIdentity(identity.data/record->file,identity.complete);
        }
    }
    const auto carrier=CarrierPath(input.module);
    identity.files[3]=FileIdentity(carrier,identity.complete);
    auto sidecar=carrier;sidecar+=L".sha256";
    identity.files[4]=FileIdentity(sidecar,identity.complete);
    return identity;
}
}
NrAssetIdentity ObserveNrAssets(const NrAssetInputs& input)
{
    return ObserveBinding(input,BindingFor(input));
}
NrAssetResult ProbeNrAssets(const NrAssetInputs& input)
{
    std::lock_guard verify(Get().verificationMutex);
    NrAssetResult result;
    result.publication=input.publication;
    result.bootstrap=input.bootstrap;
    const auto binding=BindingFor(input);
    result.identity=ObserveBinding(input,binding);
    result.stable=true;
    try {result.reason=CheckNrBinding(input,binding,result.identity,result.stable);}
    catch(...) {result.reason=Asset::Reason::Error;}
    result.valid=result.reason==Asset::Reason::Verified || result.reason==Asset::Reason::Restart;
    if(result.valid && !result.identity.complete){result.valid=false;result.reason=Asset::Reason::Error;}
    result.stable=result.stable && result.identity==ObserveNrAssets(input);
    LmvEvidence::Observe(LmvEvidence::Site::DanielAssetProbe,LmvEvidence::EventKind::Transition,LmvEvidence::Current(),{},
        result.valid?LmvEvidence::Outcome::Returned:LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Boolean,result.valid);
    return result;
}
bool AcceptNrAssetResult(const NrAssetInputs& input,const NrAssetResult& result,bool mochi)
{
    if(input.publication.word!=result.publication.word || input.bootstrap!=result.bootstrap ||
       input.bootstrap!=Get().bootstrapEpoch.load(std::memory_order_acquire))return false;
    if(!result.stable){Asset::Invalidate(input.publication);return false;}
    return Asset::Finish(input.publication,Asset::Phase::Checked,mochi,result.valid,result.reason);
}
bool VerifyNrAssets()
{
    // This compatibility entry is synchronous. Its callers may wait for the
    // existing bootstrap and path snapshot. The picker uses CaptureNrAssetInputs.
    auto& state=Get();
    if(state.bootstrapEpoch.load(std::memory_order_acquire)&1){
        if(state.workerThread.load(std::memory_order_acquire)==GetCurrentThreadId())return false;
        std::unique_lock lock(state.mutex);
        state.completion.wait(lock,[&state]{return !state.running;});
    }
    auto input=CaptureInputs(true);
    if(!input)return false;
    input->publication=Asset::Advance(input->publication,Asset::Phase::Pending,Asset::Origin::Daniel);
    if(input->publication.State()!=Asset::Phase::Pending)return false;
    try {
        auto result=ProbeNrAssets(*input);
        return AcceptNrAssetResult(*input,result) && result.valid;
    }catch(...){
        Asset::Finish(input->publication,Asset::Phase::Checked,false,false,Asset::Reason::Error);
        return false;
    }
}
bool IsNrAvailable() { return Asset::Read().Daniel(); }
const char* NrAssetStatus(Asset::View view) {
    switch(view.State()){
    case Asset::Phase::Unchecked:return "Dosyalar henüz denetlenmedi.";
    case Asset::Phase::Pending:return "Dosyalar denetleniyor.";
    case Asset::Phase::StartFailed:return "Dosya denetimi başlatılamadı.";
    case Asset::Phase::Checked:break;
    }
    switch(view.Detail()){
    case Asset::Reason::Verified:return "Host, model ve copy adapter dosyaları doğrulandı.";
    case Asset::Reason::Restart:return "Varlıklar hazır; NR için oyun yeniden başlatılmalı.";
    case Asset::Reason::Binding:return "Runtime veya Data yolu bulunamadı.";
    case Asset::Reason::Host:return "v0.10.0-pre.1 host boyutu/SHA-256 doğrulanamadı.";
    case Asset::Reason::Index:return "Data/index.ini okunamadı.";
    case Asset::Reason::Model:return "Data/index.ini [nr] kaydı veya model SHA-256 doğrulanamadı.";
    case Asset::Reason::Carrier:return "Copy adapter dosyası/SHA-256 sidecar doğrulanamadı.";
    default:return "Dosyalar doğrulanamadı.";
    }
}
bool NrReady() { return IsStarted() && Get().nrStarted.load(std::memory_order_relaxed); }
bool FgReady() { return IsStarted() && Get().fgStarted.load(std::memory_order_relaxed); }
bool NrSettingsRestartNeeded()
{
    if (!IsStarted()) return false;
    return DlssNr::Backend::ActiveKindFromConfig()==DlssNr::Backend::Kind::Daniel && !NrReady();
}
Shared::FastRequest CommittedNrFastRequest() { return Get().fastRequest.load(); }
std::optional<Shared::NrSettings> WrittenNrSettings()
{
    if (!NrReady()) return std::nullopt;
    auto& state = Get();
    std::lock_guard lock(state.nrSettingsMutex);
    return state.nrSettings;
}
bool ApplyNrSettings(const Shared::NrSettings& requested)
{
    // The verified 0.10 host polls the HostArgs game INI from its NR Present
    // callback. Keep that public file boundary: no private setter/RVA, host
    // reload, FFX context recreation or GPU synchronization belongs here.
    if (!NrReady()) return false;
    auto& state = Get();
    std::lock_guard dispatch(state.nrSettingsDispatchMutex);
    const auto next = Shared::Normalize(requested);
    std::lock_guard lock(state.nrSettingsMutex);
    const bool demand=state.nrDemand.load(std::memory_order_acquire);
    if (Shared::SameHostRequest(next, state.nrSettings) && !state.nrSettingsWriteFailed &&
        state.nrDelivered.load(std::memory_order_acquire)==demand)
    {
        state.nrSettings = next;
        state.PublishFast(next.FastStrength());
        state.nrSettingsStatus = "Daniel ayarları güncel; son iletim başarılı.";
        return true;
    }
    // A host-changing write can fail or race a frame already in progress.
    // Leave extrapolation inactive until the one-pass request is verified.
    state.PublishFast(1.f, true);
    try
    {
        if (!state.binding) throw std::runtime_error("özel oyun ayar yolu yok");
        const auto& binding = *state.binding;
        SettingsDirectories directories(binding);
        CheckMutableFile(binding.gameIni);
        // The running host keeps its startup FG slot across live NR changes.
        const auto target = LmvEvidence::DanielFileTarget(LmvEvidence::DanielFileRole::GameIni, binding.gameIni.u16string());
        if (!LmvEvidence::Boolean(LmvEvidence::Site::DanielSettingsFile, [&] {
                return WriteAtomic(binding.gameIni, Shared::GameSettings({demand, FgReady()}, next,true), target);
            }, LmvEvidence::EvidenceClass::FileIo, target))
            throw std::runtime_error("özel oyun ayar dosyası atomik yazılamadı/doğrulanamadı");
        state.nrSettings = next;
        state.PublishFast(next.FastStrength());
        state.nrSettingsWriteFailed = false;
        state.nrDemandWriteFailure.store(false,std::memory_order_release);
        state.nrDelivered.store(demand,std::memory_order_release);
        state.nrSettingsStatus = "Daniel ayarları oturum dosyasına yazıldı ve okundu.";
        LOG_INFO("Daniel NR oturum dosyası yazıldı ve okundu: quality={} requestedPasses={} structure={} tone={}",
                 next.quality, next.NetworkPasses(), next.structure, next.tone);
        return true;
    }
    catch (const std::exception& error)
    {
        state.PublishFast(1.f); // File contents may be uncertain after readback failure.
        state.nrSettingsWriteFailed = true;
        state.nrDemandWriteFailure.store(true,std::memory_order_release);
        state.nrSettingsStatus = "Daniel ayar iletimi doğrulanamadı. Yeniden deneyin.";
        LOG_INFO("Daniel NR canlı ayar iletimi başarısız: {}", error.what());
        return false;
    }
}
namespace
{
DWORD WINAPI DemandWorker(void*)
{
    auto& state=Get();
    for(;;)
    {
        std::uint64_t revision;
        {
            std::unique_lock lock(state.demandMutex);
            state.demandChanged.wait(lock,[&]{return state.demandRevision!=state.deliveredRevision;});
            revision=state.demandRevision;
        }
        LmvEvidence::Context cohort(LmvEvidence::Correlation{}); // Multiple owners may contribute to this revision.
        LmvEvidence::Milestone(LmvEvidence::Site::DanielDemandDelivery,LmvEvidence::EventKind::Started,LmvEvidence::Value(revision));
        LmvEvidence::Scope delivery(LmvEvidence::Site::DanielDemandDelivery,LmvEvidence::EvidenceClass::FileIo,{},LmvEvidence::Value(revision));
        bool delivered=false;
        {
            // A demand-only publication must not restore the settings snapshot
            // from before a concurrent successful menu edit.
            std::lock_guard dispatch(state.nrSettingsDispatchMutex);
            Shared::NrSettings settings;
            bool changingModel=false;
            {
                std::lock_guard lock(state.nrSettingsMutex);
                changingModel=state.requestedModel.has_value();
                settings=state.requestedModel.value_or(state.nrSettings);
            }
            if(changingModel){
                // Context create/destroy also serialize on this SDK mutex. The
                // old host cannot observe its new model file before retirement.
                std::lock_guard api(state.apiMutex);
                if(!state.liveNrContexts.load()) {
                    delivered=ApplyNrSettings(settings);
                    if(delivered){std::lock_guard lock(state.nrSettingsMutex);state.requestedModel.reset();}
                }else if(state.retireNrOwner)state.retireNrOwner();
            }else delivered=ApplyNrSettings(settings);
        }
        std::unique_lock lock(state.demandMutex);
        delivery.Finish(delivered?LmvEvidence::Outcome::Returned:LmvEvidence::Outcome::Deferred,LmvEvidence::ResultDomain::Boolean,delivered);
        if(delivered && revision==state.demandRevision){
            state.deliveredRevision=revision;
            LmvEvidence::Milestone(LmvEvidence::Site::DanielDemandDelivery,LmvEvidence::EventKind::Transition,LmvEvidence::Value(revision));
        }
        else state.demandChanged.wait_for(lock,std::chrono::milliseconds(250));
    }
}
}
void SetNrRetirementObserver(void (*callback)()){
    auto& state=Get();std::lock_guard api(state.apiMutex);state.retireNrOwner=callback;
}
void NrContextCreated(){Get().liveNrContexts.fetch_add(1,std::memory_order_release);}
void NrContextDestroyed(){
    auto& state=Get();state.liveNrContexts.fetch_sub(1,std::memory_order_release);state.demandChanged.notify_one();
}
std::optional<Shared::NrSettings> RequestedOrWrittenNrSettings(){
    if(!NrReady())return {};
    auto& state=Get();std::lock_guard lock(state.nrSettingsMutex);
    return state.requestedModel.value_or(state.nrSettings);
}
bool RequestNrSettings(const Shared::NrSettings& requested)
{
    if(!NrReady())return false;
    auto& state=Get();
    const auto next=Shared::Normalize(requested);
    std::lock_guard dispatch(state.nrSettingsDispatchMutex);
    {
        std::unique_lock lock(state.nrSettingsMutex);
        if(!state.requestedModel && state.nrSettings.model==next.model){
            lock.unlock();return ApplyNrSettings(next);
        }
        if(state.requestedModel==next)return true;
        std::lock_guard demand(state.demandMutex);
        if(state.demandRevision==UINT64_MAX)return false;
        if(!state.demandWorker){
            HANDLE thread=CreateThread(nullptr,0,DemandWorker,nullptr,0,nullptr);
            if(!thread)return false;
            state.demandWorker=true;CloseHandle(thread);
        }
        state.requestedModel=next;
        state.nrSettingsStatus="Daniel NR: önceki modelin GPU işi tamamlanana kadar gerçek kare sunuluyor.";
        ++state.demandRevision;
        LmvEvidence::Milestone(LmvEvidence::Site::DanielModelRequest,LmvEvidence::EventKind::Request,LmvEvidence::Value(state.demandRevision));
        DlssNr::Backend::ModelChanged(DlssNr::Backend::Kind::Daniel);
    }
    state.demandChanged.notify_one();return true;
}
bool NrDemandWriteFailed(){return Get().nrDemandWriteFailure.load(std::memory_order_acquire);}
bool SetNrDemand(std::uintptr_t owner,std::uint64_t epoch,bool enabled)
{
    if(!owner || !epoch || !NrReady())return false;
    auto& state=Get();
    std::lock_guard lock(state.demandMutex);
    State::Demand* found=nullptr;
    for(auto& demand:state.demands)if(demand.owner==owner){found=&demand;break;}
    if(found && epoch<found->epoch)return false; // delayed old source/callback
    if(!found){
        if(!enabled)return true;
        for(auto& demand:state.demands)if(!demand.owner){found=&demand;break;}
        if(!found)return false; // bounded owner capacity, never evict a live lease
    }
    if(found->owner!=owner || found->epoch!=epoch || found->enabled!=enabled){
        if(state.demandRevision==UINT64_MAX)return false;
        *found={owner,epoch,enabled};
        bool any=false;for(const auto& demand:state.demands)any|=demand.enabled;
        state.nrDemand.store(any,std::memory_order_release);
        ++state.demandRevision;
        auto d=LmvEvidence::Value(state.demandRevision);d.valid|=d.Object|d.Detail;d.object=owner;d.detail=enabled;
        LmvEvidence::Observe(LmvEvidence::Site::DanielDemand,LmvEvidence::EventKind::Request,LmvEvidence::Owner(LmvEvidence::Current(),epoch),d);
        state.demandChanged.notify_one();
    }
    if(!state.demandWorker){
        HANDLE thread=CreateThread(nullptr,0,DemandWorker,nullptr,0,nullptr);
        if(!thread)return false;
        state.demandWorker=true;CloseHandle(thread);
    }
    return state.deliveredRevision==state.demandRevision &&
        (!enabled || state.nrDelivered.load(std::memory_order_acquire));
}
std::string NrSettingsStatus()
{
    if (!NrReady()) return "Daniel NR oturumu canlı ayar almak için hazır değil.";
    auto& state = Get();
    std::lock_guard lock(state.nrSettingsMutex);
    if (state.nrSettingsWriteFailed)
        return state.nrSettingsStatus + " Hızlı filtre, doğrulanmış geçiş isteği bekliyor.";
    if (state.nrSettings.FastStrength() > 1.f)
        return state.nrSettingsStatus + " Tek ağ geçişi istendi. " + Shared::lastFastRecording.load();
    return state.nrSettingsStatus;
}
std::string NrStatus() {
    auto& state=Get();
    if(state.gate.HostLoadCommitted() && !IsStarted()){
        if(state.terminalNrStatusReady.load(std::memory_order_acquire))return state.terminalNrStatus;
        return "Daniel NR: host başlangıç sonucu bekleniyor";
    }
    const auto view=Asset::Read();
    if(view.Source()==Asset::Origin::Bootstrap && view.State()==Asset::Phase::Pending)
        return "Daniel NR: runtime/model kimliği denetleniyor";
    if(view.Source()==Asset::Origin::Picker || view.Source()==Asset::Origin::Daniel)return NrAssetStatus(view);
    std::unique_lock lock(state.nrStatusMutex,std::try_to_lock);
    return lock ? state.nrStatus : NrAssetStatus(view);
}
HMODULE NrCarrierModule() { return Get().nrCarrier.load(std::memory_order_acquire); }
bool IsNrCarrierLoad(std::wstring_view path) noexcept
{
    if(nrCarrierLoadPath.empty() || path.size()!=nrCarrierLoadPath.size() ||
       path.size()>static_cast<std::size_t>((std::numeric_limits<int>::max)()))return false;
    return CompareStringOrdinal(path.data(),static_cast<int>(path.size()),nrCarrierLoadPath.data(),
                                static_cast<int>(nrCarrierLoadPath.size()),TRUE)==CSTR_EQUAL;
}
bool IsNrCarrier(HMODULE module)
{
    if (!module) return false;
    if (module == NrCarrierModule()) return true;
    const auto loading = Get().loadingCarrier.load(std::memory_order_acquire);
    if (!loading) return false;
    try
    {
        std::error_code error;
        return fs::equivalent(ModulePath(module), *loading, error) && !error;
    }
    catch (...) { return false; }
}
FARPROC GetNrCarrierExport(const char* name)
{
    const auto original = Get().getProc.load(std::memory_order_acquire);
    const auto carrier = NrCarrierModule();
    return original && carrier && name && NrReady() ? original(carrier, name) : nullptr;
}
bool NrCarrierHooksReady()
{
    if (!NrReady() || !Scope::Intact()) return false;
    for (const auto& entry : Get().carrierEntries)
    {
        const auto current = GetNrCarrierExport(entry.name);
        if (!current) return false;
        if (IsHostCaller(reinterpret_cast<const void*>(current))) continue;
        if (current != entry.address || std::memcmp(reinterpret_cast<const void*>(entry.address),
            entry.original.data(), entry.original.size()) == 0) return false;
    }
    return true;
}
std::recursive_mutex& ApiMutex() { return Get().apiMutex; }
bool RetainDeviceForNr() { return NrReady(); }
static bool ProbeFgAvailableForRestart()
{
    auto& state = Get();
    std::lock_guard lock(state.mutex);
    const auto configuredPaths = ReadConfiguredModelPaths();
    const auto now = std::chrono::steady_clock::now();
    if (state.discoveryPaths == configuredPaths && state.discoveryTime.time_since_epoch().count() &&
        now - state.discoveryTime < std::chrono::seconds(2))
        return state.available;
    state.discoveryTime = now;
    state.discoveryPaths = configuredPaths;
    try
    {
        const auto binding = Discover(false, true, configuredPaths);
        state.available = binding && binding->fg.has_value();
        if (binding && !IsStarted()) state.runtimePath = (binding->runtimeDirectory / L"neuralhub_host.dll").string();
    }
    catch (...) { state.available = false; }
    return state.available;
}
bool IsAvailable()
{
    return IsStarted() ? FgReady() : ProbeFgAvailableForRestart();
}
bool FgSelectableForRestart()
{
    // The next launch may use repaired files or different paths even when the
    // current host has committed to a binding without an enabled FG slot.
    return ProbeFgAvailableForRestart();
}
void StartAsync()
{
    if (!Selected()) return;
    auto& state = Get();
    std::unique_lock lock(state.mutex);
    if (state.running || !state.gate.TryBegin()) return;
    state.bootstrapEpoch.fetch_add(1,std::memory_order_acq_rel);
    state.bootstrapNrValid=false;
    do {state.bootstrapTicket=Asset::Advance(Asset::Read(),Asset::Phase::Pending,Asset::Origin::Bootstrap);}
    while (!state.bootstrapTicket.word && Asset::Read().Ticket()!=Asset::MaxTicket);
    state.running = true;
    state.attempted.store(true, std::memory_order_release);
    state.status = "Daniel: runtime/model kimliği ve özel NR/FG ayarları denetleniyor";
    // Called from the end of DllMain. Windows serializes thread entry until the
    // loader lock is released; never wait here or run bootstrap inline.
    HANDLE worker = CreateThread(nullptr, 0, Worker, nullptr, 0, nullptr);
    if (worker) CloseHandle(worker);
    else
    {
        Asset::Finish(state.bootstrapTicket,Asset::Phase::StartFailed,false,false,Asset::Reason::Error);
        state.bootstrapEpoch.fetch_add(1,std::memory_order_release);
        state.running = false;
        state.gate.PreparationFailed();
        state.status = "Daniel: başlangıç iş parçacığı oluşturulamadı";
        state.completion.notify_all();
    }
}
bool EnsureStarted()
{
    if (!Selected()) return false;
    auto& state = Get();
    if (state.started.load(std::memory_order_acquire)) return true;
    // A host callback during its own start must never wait on itself.
    if (state.workerThread.load(std::memory_order_acquire) == GetCurrentThreadId()) return false;
    if (!state.attempted.load(std::memory_order_acquire)) StartAsync();
    std::unique_lock lock(state.mutex);
    if (state.running && !state.completion.wait_for(lock, std::chrono::seconds(5), [&state] { return !state.running; }))
    {
        // Do not overwrite a later terminal error/success; timeout is a snapshot.
        return false;
    }
    return state.started.load(std::memory_order_acquire);
}
bool ProcessTerminating(){return DlssNr::Idle::processTerminating.load(std::memory_order_acquire);}
bool PinFgWorker()
{
    // The provider and its public host callbacks live until normal process
    // shutdown; explicit FreeLibrary cannot unmap code executing on the worker.
    HMODULE self=nullptr;
    return GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
        reinterpret_cast<LPCWSTR>(&PinFgWorker),&self)!=0;
}
bool AwaitFgStartup(std::stop_token stop)
{
    if (!Selected() || stop.stop_requested()) return false;
    auto& state = Get();
    if (!state.attempted.load(std::memory_order_acquire)) StartAsync();
    std::stop_callback wake(stop, [&state] {
        std::lock_guard lock(state.mutex);
        state.completion.notify_all();
    });
    std::unique_lock lock(state.mutex);
    state.completion.wait(lock, [&] { return stop.stop_requested() || !state.running; });
    return !stop.stop_requested() && FgReady();
}
bool IsStarted() { return Get().started.load(std::memory_order_acquire); }
std::string_view StartedVersion()
{
    auto& state = Get();
    // The successful-start release publishes immutable, process-lifetime args.
    // Read-only version queries never load, wait, or call into the vendor host.
    return state.started.load(std::memory_order_acquire) ? state.args.loaderVersion : std::string_view{};
}
HMODULE Module() { return Get().module.load(std::memory_order_acquire); }
FARPROC GetExport(const char* name)
{
    const auto module = Module();
    const auto original = Get().getProc.load(std::memory_order_acquire);
    return module && original && name ? original(module, name) : nullptr;
}
bool IsHostCaller(const void* address)
{
    if (!address) return false;
    auto& state = Get();
    const auto module = state.module.load(std::memory_order_acquire);
    if (!module) return false;
    const auto base = reinterpret_cast<std::uintptr_t>(module);
    const auto caller = reinterpret_cast<std::uintptr_t>(address);
    return caller >= base && caller - base < state.imageBytes.load(std::memory_order_relaxed);
}
bool ShouldSuppressOverlayKey(int key, const void* caller)
{
    return key == kOverlayToggleKey && Contract::SuppressOverlayKey(key, IsHostCaller(caller));
}
std::string Status() { auto& state = Get(); std::lock_guard lock(state.mutex); return state.status; }
std::string RuntimePath() { auto& state = Get(); std::lock_guard lock(state.mutex); return state.runtimePath; }
void SetProviderStatus(const std::string& message) { SetStatus(message); }
} // namespace DanielRuntime
