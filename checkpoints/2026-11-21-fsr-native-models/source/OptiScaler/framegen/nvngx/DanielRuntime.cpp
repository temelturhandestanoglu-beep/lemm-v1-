#include "pch.h"
#include "DanielRuntime.h"
#include "DanielHostContract.h"
#include "DanielRuntimePaths.h"
#include <Config.h>
#include <Util.h>
#include <dlssnr/backend/NrCheckedAsset.h>
#include <menu/input/input_system.h>
#include <hooks/Kernel_Hooks.h>
#include <proxies/KernelBase_Proxy.h>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <fstream>
#include <limits>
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
struct State
{
    std::mutex mutex;
    std::condition_variable completion;
    StartupGate gate;
    bool running = false;
    bool available = false;
    std::chrono::steady_clock::time_point discoveryTime {};
    std::atomic<bool> attempted { false }, started { false };
    std::atomic<DWORD> workerThread { 0 };
    std::atomic<HMODULE> module { nullptr };
    std::atomic<std::size_t> imageBytes { 0 };
    std::atomic<KernelBaseProxy::PFN_GetProcAddress> getProc { nullptr };
    HMODULE retainedModule = nullptr;
    std::array<std::wstring, 7> paths;
    HostArgs args;
    std::string status = "Daniel: başlatılmadı; GPU/kare üretimi doğrulanmadı";
    std::string runtimePath;
};
// HostStart may retain args and path pointers. No process-detach destructor or
// FreeLibrary is safe for this host's worker threads/hooks.
State& Get() { static State* state = new State; return *state; }
bool Selected()
{
    return Config::Instance()->FGNvngxReplacement.value_or_default() == FGNvngxReplacement::Daniel;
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
std::optional<Paths::ModelRecord> ReadModelIndex(const fs::path& data)
{
    if (!Paths::HasFile(data / L"index.ini")) return std::nullopt;
    std::array<wchar_t, 32768> file {};
    std::array<wchar_t, 66> digest {};
    const auto index = data / L"index.ini";
    const DWORD fileLength = GetPrivateProfileStringW(L"fg", L"File", L"", file.data(),
                                                     static_cast<DWORD>(file.size()), index.c_str());
    const DWORD shaLength = GetPrivateProfileStringW(L"fg", L"Sha256", L"", digest.data(),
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
std::optional<Paths::Binding> Discover()
{
    auto* cfg = Config::Instance();
    Paths::Sources sources;
    sources.modDirectory = cfg->MainDllPath.has_value() ? fs::path(cfg->MainDllPath.value())
                                                      : Util::DllPath().parent_path();
    if (cfg->DanielMfgRuntimePath.has_value()) sources.explicitRuntime = cfg->DanielMfgRuntimePath.value();
    if (cfg->DanielMfgDataPath.has_value()) sources.explicitData = cfg->DanielMfgDataPath.value();
    sources.registryRuntime = RegistryPath(L"RuntimePath");
    sources.registryStore = RegistryPath(L"StorePath");
    return Paths::Discover(sources, ReadModelIndex);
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
bool WriteAtomic(const fs::path& path, std::string_view text)
{
    // Only deterministic mod-owned paths call this function. Reparse points in
    // the owned tree would permit an accidental write into a user's real store.
    const DWORD attributes = GetFileAttributesW(path.c_str());
    if (attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_REPARSE_POINT)) return false;
    if (ReadEquals(path, text)) return true;
    fs::path temporary = path;
    temporary += L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-" + std::to_wstring(GetCurrentThreadId());
    bool written = false;
    {
        FileHandle output;
        output.handle = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                     FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, nullptr);
        if (output.handle == INVALID_HANDLE_VALUE) return false;
        DWORD count = 0;
        written = WriteFile(output.handle, text.data(), static_cast<DWORD>(text.size()), &count, nullptr) &&
                  count == text.size() && FlushFileBuffers(output.handle);
    }
    if (!written || !MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
    {
        DeleteFileW(temporary.c_str());
        return false;
    }
    return ReadEquals(path, text);
}
void PrepareSettings(const Paths::Binding& binding)
{
    const auto root = binding.storeDirectory.parent_path();
    for (const auto& directory : { root, binding.storeDirectory })
    {
        const DWORD attributes = GetFileAttributesW(directory.c_str());
        if (attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_REPARSE_POINT))
            throw std::runtime_error("özel ayar dizini başka konuma yönlendirilmiş; başlangıç durduruldu");
        std::error_code error;
        fs::create_directories(directory, error);
        if (error) throw std::runtime_error("özel ayar dizini oluşturulamadı");
    }
    if (!WriteAtomic(binding.storeDirectory / L"settings.ini", kGlobalSettings) ||
        !WriteAtomic(binding.gameIni, kGameSettings))
        throw std::runtime_error("özel FG ayarları atomik yazılamadı/doğrulanamadı; host yüklenmedi");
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
void BootstrapHost()
{
    auto& state = Get();
    const auto binding = Discover();
    if (!binding) throw std::runtime_error("runtime veya Data/index.ini içindeki geçerli fg model kaydı bulunamadı");
    const auto hostPath = binding->runtimeDirectory / L"neuralhub_host.dll";
    {
        std::lock_guard lock(state.mutex);
        state.runtimePath = hostPath.string();
    }
    std::error_code error;
    const auto hostBytes = fs::file_size(hostPath, error);
    const auto* identity = error ? nullptr : FindHostBySize(hostBytes);
    DlssNr::Backend::CheckedAsset host;
    if (!identity || !host.Open(hostPath, identity->bytes, identity->sha256))
        throw std::runtime_error("neuralhub_host.dll boyutu/SHA-256 desteklenen sürümlerle eşleşmiyor");
    // Keep the original index stable while reading and invoking bootstrap. Model
    // assets remain in the user's data location; no global store is copied/written.
    FileHandle index;
    index.handle = CreateFileW((binding->dataDirectory / L"index.ini").c_str(), GENERIC_READ,
                               FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (index.handle == INVALID_HANDLE_VALUE) throw std::runtime_error("model index.ini güvenli okunamadı");
    const auto current = Paths::ValidateModel(binding->dataDirectory, ReadModelIndex(binding->dataDirectory));
    if (!current || binding->dataDirectory / current->file != binding->modelFile || current->sha256 != binding->modelSha256)
        throw std::runtime_error("fg model kaydı hazırlık sırasında değişti");
    const auto modelBytes = fs::file_size(binding->modelFile, error);
    DlssNr::Backend::CheckedAsset model;
    if (error || !model.Open(binding->modelFile, modelBytes, binding->modelSha256))
        throw std::runtime_error("fg model dosyasının SHA-256 değeri index.ini ile eşleşmiyor");
    PrepareSettings(*binding);
    if (!OptiInput::InstallDanielOverlayKeyHooks())
        throw std::runtime_error("Daniel katmanının dar tuş filtresi kurulamadı; host yüklenmedi");
    const auto executable = ModulePath(nullptr);
    const auto id = GameId(executable.u16string());
    state.paths = { Directory(binding->storeDirectory), Directory(binding->runtimeDirectory),
                    Directory(binding->dataDirectory), binding->gameIni.wstring(),
                    (binding->storeDirectory.parent_path() / L"daniel-mfg.log").wstring(),
                    Directory(executable.parent_path()), std::wstring(id.begin(), id.end()) };
    state.args = { 80, 1, state.paths[0].c_str(), state.paths[1].c_str(), state.paths[2].c_str(),
                   state.paths[3].c_str(), state.paths[4].c_str(), state.paths[5].c_str(),
                   state.paths[6].c_str(), "version", identity->version.data() };
    LOG_INFO("Daniel runtime kimliği doğrulandı: {}", identity->version);
    LOG_INFO("Daniel diagnostic log: {}", fs::path(state.paths[4]).string());
    const auto originalGetModule = KernelBaseProxy::GetModuleHandleW_();
    const auto originalLoad = KernelBaseProxy::LoadLibraryExW_();
    const auto originalGetProc = KernelBaseProxy::GetProcAddress_();
    if (!originalGetModule || !originalLoad || !originalGetProc)
        throw std::runtime_error("özgün Windows yükleyici işlevleri hazır değil");
    // Raw API availability is insufficient: before the host enables its global
    // NGX redirects, both game-facing export interception paths must be ready.
    if (!KernelHooks::DanielRoutingReady())
        throw std::runtime_error("GetProcAddress yönlendirme kancaları hazır değil; Daniel hostu yüklenmedi");
    if (originalGetModule(L"neuralhub_host.dll"))
    {
        state.gate.CommitHostLoad();
        throw std::runtime_error("başka NeuralHub hostu zaten yüklü; oyunu yeniden başlatın");
    }
    if (!Selected()) throw std::runtime_error("Daniel seçimi başlangıçtan önce değişti; host yüklenmedi");
    if (!state.gate.CommitHostLoad()) throw std::runtime_error("tek başlangıç hakkı kullanılmış");
    state.getProc.store(originalGetProc, std::memory_order_release);
    // host's CheckedAsset remains open without write/delete sharing through load.
    state.retainedModule = originalLoad(hostPath.c_str(), nullptr,
                                       LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if (!state.retainedModule)
        throw std::runtime_error("Windows hostu yükleyemedi; hata " + std::to_string(GetLastError()) + "; yeniden başlatma gerekli");
    const auto actualPath = ModulePath(state.retainedModule);
    if (!fs::equivalent(actualPath, hostPath, error) || error)
        throw std::runtime_error("yüklenen host yolu doğrulanan dosyayla eşleşmiyor; yeniden başlatma gerekli");
    HMODULE pinned = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                           reinterpret_cast<LPCWSTR>(state.retainedModule), &pinned) || pinned != state.retainedModule)
        throw std::runtime_error("doğrulanan host süreç ömrüne sabitlenemedi; yeniden başlatma gerekli");
    const auto bytes = ImageSize(pinned);
    if (!bytes) throw std::runtime_error("doğrulanan host PE görüntü aralığı okunamadı");
    state.imageBytes.store(bytes, std::memory_order_relaxed);
    // Publish before any HostStart callback/hook thread. Caller classification
    // only reads atomics and never takes the bootstrap mutex or loader lock.
    state.module.store(pinned, std::memory_order_release);
    const Exports api { reinterpret_cast<AbiFn>(GetExport("NeuralHub_HostAbi")),
                        reinterpret_cast<VersionFn>(GetExport("NeuralHub_HostVersion")),
                        reinterpret_cast<StartFn>(GetExport("NeuralHub_HostStart")) };
    const auto result = Bootstrap(api, state.args);
    switch (result)
    {
    case StartResult::MissingExports: throw std::runtime_error("HostAbi/HostVersion/HostStart exportu eksik");
    case StartResult::AbiMismatch: throw std::runtime_error("HostAbi 1 ile eşleşmiyor");
    case StartResult::VersionMismatch: throw std::runtime_error("HostVersion doğrulanan runtime sürümüyle eşleşmiyor");
    case StartResult::InvalidPaths: throw std::runtime_error("HostStart yol sözleşmesi geçersiz");
    case StartResult::Refused: throw std::runtime_error("HostStart başlangıcı reddetti; yeniden başlatma gerekli");
    case StartResult::Started: break;
    }
    state.started.store(true, std::memory_order_release);
    SetStatus(std::string(identity->version) + " hostu başlatıldı; NGX/model/GPU/kare sunumu henüz doğrulanmadı");
}
DWORD WINAPI Worker(void*)
{
    auto& state = Get();
    state.workerThread.store(GetCurrentThreadId(), std::memory_order_release);
    try { BootstrapHost(); }
    catch (const std::exception& error) { SetStatus(error.what()); state.gate.PreparationFailed(); }
    catch (...) { SetStatus("beklenmeyen başlangıç hatası"); state.gate.PreparationFailed(); }
    {
        std::lock_guard lock(state.mutex);
        state.running = false;
    }
    state.workerThread.store(0, std::memory_order_release);
    state.completion.notify_all();
    return 0;
}
} // namespace
bool IsAvailable()
{
    auto& state = Get();
    std::lock_guard lock(state.mutex);
    const auto now = std::chrono::steady_clock::now();
    if (state.discoveryTime.time_since_epoch().count() && now - state.discoveryTime < std::chrono::seconds(2))
        return state.available;
    state.discoveryTime = now;
    try
    {
        const auto binding = Discover();
        state.available = binding.has_value();
        if (binding) state.runtimePath = (binding->runtimeDirectory / L"neuralhub_host.dll").string();
    }
    catch (...) { state.available = false; }
    return state.available;
}
void StartAsync()
{
    if (!Selected()) return;
    auto& state = Get();
    std::unique_lock lock(state.mutex);
    if (!state.gate.TryBegin()) return;
    state.running = true;
    state.attempted.store(true, std::memory_order_release);
    state.status = "Daniel: runtime/model kimliği ve özel FG ayarları denetleniyor";
    // Called from the end of DllMain. Windows serializes thread entry until the
    // loader lock is released; never wait here or run bootstrap inline.
    HANDLE worker = CreateThread(nullptr, 0, Worker, nullptr, 0, nullptr);
    if (worker) CloseHandle(worker);
    else
    {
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
