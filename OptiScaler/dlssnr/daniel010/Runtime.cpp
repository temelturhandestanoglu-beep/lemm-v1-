#include "pch.h"
// Lemmylevni 2.0 (GPL-3.0). See Runtime.h.
#include "Runtime.h"
#include "CheckedAsset.h"
#include "Contract.h"
#include "HostScope.h"
#include "Paths.h"
#include <Config.h>
#include <Util.h>
#include <proxies/KernelBase_Proxy.h>
#include <array>
#include <atomic>
#include <fstream>
#include <memory>
#include <optional>
#include <stdexcept>

#pragma comment(lib, "advapi32.lib")

namespace Daniel010
{
namespace
{
namespace fs = std::filesystem;
using namespace Contract;

thread_local std::wstring_view carrierLoadPath;
class ScopedCarrierLoad
{
    std::wstring path;
    std::wstring_view previous;

  public:
    explicit ScopedCarrierLoad(const fs::path& requested) : path(requested.wstring()), previous(carrierLoadPath)
    {
        carrierLoadPath = path;
    }
    ~ScopedCarrierLoad() { carrierLoadPath = previous; }
    ScopedCarrierLoad(const ScopedCarrierLoad&) = delete;
    ScopedCarrierLoad& operator=(const ScopedCarrierLoad&) = delete;
};

struct FileHandle
{
    HANDLE handle = INVALID_HANDLE_VALUE;
    FileHandle() = default;
    FileHandle(const FileHandle&) = delete;
    FileHandle& operator=(const FileHandle&) = delete;
    ~FileHandle()
    {
        if (handle != INVALID_HANDLE_VALUE)
            CloseHandle(handle);
    }
};

struct State
{
    std::mutex mutex;
    StartupGate gate;
    std::atomic<Phase> phase { Phase::Idle };
    std::atomic<bool> requested { false };
    std::atomic<HMODULE> module { nullptr }, carrier { nullptr };
    std::atomic<std::size_t> imageBytes { 0 };
    std::string status = "Daniel 0.10: henüz başlatılmadı";
    std::optional<Paths::Binding> binding;
    std::array<std::wstring, 7> paths;
    HostArgs args;
    std::uint64_t processBirth = 0;
    std::string written;
    std::recursive_mutex api;
};
// HostStart keeps pointers into args and paths, and the host has no unload contract: never destroyed.
State& Get()
{
    static State* state = new State;
    return *state;
}

void SetStatus(std::string message)
{
    auto& s = Get();
    const auto line = "Daniel 0.10: " + std::move(message);
    {
        std::lock_guard lock(s.mutex);
        if (s.status == line)
            return;
        s.status = line;
    }
    LOG_INFO("{}", line);
}

std::wstring RegistryPath(const wchar_t* name)
{
    DWORD bytes = 0;
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Danielblnc\\NeuralHub", name, RRF_RT_REG_SZ, nullptr, nullptr,
                     &bytes) != ERROR_SUCCESS ||
        bytes < sizeof(wchar_t) || bytes > 65536 || bytes % sizeof(wchar_t))
        return {};
    std::wstring value(bytes / sizeof(wchar_t), L'\0');
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Danielblnc\\NeuralHub", name, RRF_RT_REG_SZ, nullptr,
                     value.data(), &bytes) != ERROR_SUCCESS)
        return {};
    const auto zero = value.find(L'\0');
    if (zero == value.npos)
        return {};
    value.resize(zero);
    return value;
}

std::optional<Paths::ModelRecord> ReadModelIndex(const fs::path& data)
{
    const auto index = data / L"index.ini";
    if (!Paths::HasFile(index))
        return std::nullopt;
    std::array<wchar_t, 32768> file {};
    std::array<wchar_t, 66> digest {};
    const DWORD fileLength =
        GetPrivateProfileStringW(L"nr", L"File", L"", file.data(), static_cast<DWORD>(file.size()), index.c_str());
    const DWORD shaLength = GetPrivateProfileStringW(L"nr", L"Sha256", L"", digest.data(),
                                                     static_cast<DWORD>(digest.size()), index.c_str());
    if (!fileLength || fileLength >= file.size() - 1 || shaLength != 64)
        return std::nullopt;
    std::string sha;
    for (DWORD i = 0; i < shaLength; ++i)
    {
        if (digest[i] > 127)
            return std::nullopt;
        sha += static_cast<char>(digest[i]);
    }
    return Paths::ModelRecord { fs::path(file.data()), std::move(sha) };
}

bool ReadEquals(const fs::path& path, std::string_view expected)
{
    std::ifstream stream(path, std::ios::binary);
    if (!stream)
        return false;
    std::string actual((std::istreambuf_iterator<char>(stream)), std::istreambuf_iterator<char>());
    return !stream.bad() && actual == expected;
}

// Write a new file beside the target, flush it and move it over the target: the host never reads half a file.
bool WriteAtomic(const fs::path& path, std::string_view text)
{
    if (ReadEquals(path, text))
        return true;
    static std::atomic<std::uint64_t> next { 0 };
    const auto prefix = path.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-";
    for (unsigned attempt = 0; attempt < 16; ++attempt)
    {
        const fs::path temporary = prefix + std::to_wstring(next.fetch_add(1, std::memory_order_relaxed));
        bool written = false;
        {
            FileHandle output;
            output.handle = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                        FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, nullptr);
            if (output.handle == INVALID_HANDLE_VALUE)
            {
                const DWORD error = GetLastError();
                if (error == ERROR_FILE_EXISTS || error == ERROR_ALREADY_EXISTS)
                    continue;
                return false;
            }
            DWORD count = 0;
            written = WriteFile(output.handle, text.data(), static_cast<DWORD>(text.size()), &count, nullptr) &&
                      count == text.size() && FlushFileBuffers(output.handle);
        }
        if (!written ||
            !MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
        {
            DeleteFileW(temporary.c_str());
            return false;
        }
        return ReadEquals(path, text);
    }
    return false;
}

// The settings folders, created in order and held open without following links: nothing can move them between the
// check and the write.
struct SettingsDirectories
{
    std::array<FileHandle, 4> pins;
    explicit SettingsDirectories(const Paths::Binding& binding)
    {
        const auto session = binding.gameIni.parent_path();
        const auto sessions = session.parent_path();
        const std::array dirs { sessions.parent_path(), sessions, session, binding.storeDirectory };
        for (size_t i = 0; i < dirs.size(); ++i)
        {
            std::error_code error;
            fs::create_directory(dirs[i], error);
            if (error)
                throw std::runtime_error("ayar klasörü oluşturulamadı: " + dirs[i].string());
            pins[i].handle =
                CreateFileW(dirs[i].c_str(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, nullptr);
            BY_HANDLE_FILE_INFORMATION info {};
            if (pins[i].handle == INVALID_HANDLE_VALUE || !GetFileInformationByHandle(pins[i].handle, &info) ||
                !(info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ||
                (info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT))
                throw std::runtime_error("ayar klasörü yok ya da başka yere yönlendirilmiş: " + dirs[i].string());
        }
    }
};

void CheckMutableFile(const fs::path& path)
{
    const DWORD attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES)
    {
        if (GetLastError() == ERROR_FILE_NOT_FOUND)
            return;
    }
    else if (!(attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)))
    {
        std::error_code error;
        if (fs::hard_link_count(path, error) == 1 && !error)
            return;
    }
    throw std::runtime_error("ayar dosyası güvenle açılamadı: " + path.string());
}

std::wstring Directory(const fs::path& path)
{
    auto result = path.wstring();
    if (!result.empty() && result.back() != L'\\' && result.back() != L'/')
        result += L'\\';
    return result;
}

fs::path ModulePath(HMODULE module)
{
    std::array<wchar_t, 32768> buffer {};
    const DWORD count = GetModuleFileNameW(module, buffer.data(), static_cast<DWORD>(buffer.size()));
    if (!count || count >= buffer.size())
        throw std::runtime_error("yüklenen modülün yolu okunamadı");
    return fs::path(std::wstring(buffer.data(), count));
}

std::size_t ImageSize(HMODULE module)
{
    const auto* base = reinterpret_cast<const unsigned char*>(module);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0)
        return 0;
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE)
        return 0;
    return nt->OptionalHeader.SizeOfImage;
}

// The carrier's .sha256 sidecar: one line of 64 hex digits.
bool VerifyCarrier(CheckedAsset& asset, const fs::path& path)
{
    auto sidecar = path;
    sidecar += L".sha256";
    std::error_code error;
    const auto sidecarBytes = fs::file_size(sidecar, error);
    if (error || sidecarBytes < 64 || sidecarBytes > 128)
        return false;
    std::ifstream stream(sidecar, std::ios::binary);
    std::string hash, tail;
    if (!std::getline(stream, hash))
        return false;
    if (!hash.empty() && hash.back() == '\r')
        hash.pop_back();
    if (hash.size() != 64)
        return false;
    for (char& c : hash)
    {
        if (c >= 'A' && c <= 'F')
            c += 'a' - 'A';
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')))
            return false;
    }
    while (std::getline(stream, tail))
        if (!tail.empty() && tail != "\r")
            return false;
    const auto bytes = fs::file_size(path, error);
    return !error && asset.Open(path, bytes, hash);
}

constexpr std::string_view kCarrierIdentity = "Lemmylevni public FFX identity copy adapter 2.3.6 (not AMD FSR)";

HMODULE LoadCarrier(KernelBaseProxy::PFN_LoadLibraryExW load, KernelBaseProxy::PFN_GetProcAddress getProc)
{
    const auto path = CarrierPath();
    HMODULE carrier = nullptr;
    {
        const ScopedCarrierLoad exempt(path);
        carrier = load(path.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    }
    if (!carrier)
        throw std::runtime_error("kopya taşıyıcısı yüklenemedi (hata " + std::to_string(GetLastError()) + ")");
    std::error_code error;
    if (!fs::equivalent(ModulePath(carrier), path, error) || error)
        throw std::runtime_error("yüklenen kopya taşıyıcısı doğrulanan dosya değil");
    const auto identity = reinterpret_cast<const char* (*) ()>(getProc(carrier, "LemmylevniFfxCopyIdentity"));
    const char* name = identity ? identity() : nullptr;
    if (!name || std::string_view(name) != kCarrierIdentity)
        throw std::runtime_error("kopya taşıyıcısının kimliği eşleşmiyor");
    for (const auto* entry : { "ffxCreateContext", "ffxDispatch", "ffxConfigure", "ffxQuery", "ffxDestroyContext",
                               "LemmylevniFfxCopyBind", "LemmylevniFfxCopyObserve", "LemmylevniFfxCopyRetainSource" })
        if (!getProc(carrier, entry))
            throw std::runtime_error(std::string("kopya taşıyıcısında işlev eksik: ") + entry);
    HMODULE pinned = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                            reinterpret_cast<LPCWSTR>(carrier), &pinned) ||
        pinned != carrier)
        throw std::runtime_error("kopya taşıyıcısı sabitlenemedi");
    return carrier;
}

void Bootstrap()
{
    auto& s = Get();
    auto* cfg = Config::Instance();
    // 1. Discovery.
    Paths::Sources sources;
    sources.modDirectory = Util::DllPath().parent_path();
    if (const auto runtime = cfg->DanielMfgRuntimePath.value_for_config(); runtime.has_value() && !runtime->empty())
        sources.explicitRuntime = fs::path(*runtime);
    if (const auto data = cfg->DanielMfgDataPath.value_for_config(); data.has_value() && !data->empty())
        sources.explicitData = fs::path(*data);
    sources.registryRuntime = RegistryPath(L"RuntimePath");
    sources.registryStore = RegistryPath(L"StorePath");
    const auto discovered = Paths::Discover(sources, ReadModelIndex);
    if (!discovered)
        throw std::runtime_error(
            "NeuralHub bulunamadı ya da içe aktarılmış NR modeli yok (neuralhub_host.dll ve data\\index.ini [nr])");
    FILETIME created {}, exited {}, kernel {}, user {};
    if (!GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user))
        throw std::runtime_error("süreç başlangıç zamanı okunamadı");
    s.processBirth = (std::uint64_t(created.dwHighDateTime) << 32) | created.dwLowDateTime;
    const auto binding = Paths::ForProcessSession(*discovered, GetCurrentProcessId(), s.processBirth);
    if (!binding)
        throw std::runtime_error("ayar oturumu kurulamadı");
    {
        std::lock_guard lock(s.mutex);
        s.binding = binding;
    }
    // 2. Identities, held open without write sharing until the host is loaded.
    const auto hostPath = binding->runtimeDirectory / L"neuralhub_host.dll";
    std::error_code error;
    const auto hostBytes = fs::file_size(hostPath, error);
    CheckedAsset host, model, carrier;
    if (error || hostBytes != kHostSize || !host.Open(hostPath, hostBytes, kHostSha256))
        throw std::runtime_error("neuralhub_host.dll " + std::string(kVersion) + " değil (boyut ya da SHA-256 farklı): " +
                                 hostPath.string());
    const auto modelPath = binding->dataDirectory / binding->nr.file;
    const auto modelBytes = fs::file_size(modelPath, error);
    if (error || !model.Open(modelPath, modelBytes, binding->nr.sha256))
        throw std::runtime_error("NR modelinin SHA-256'sı index.ini ile eşleşmiyor: " + modelPath.string());
    if (!VerifyCarrier(carrier, CarrierPath()))
        throw std::runtime_error("kopya taşıyıcısı ya da .sha256 dosyası eksik veya bozuk: " + CarrierPath().string());
    // 3. Settings.
    SettingsDirectories directories(*binding);
    const auto global = binding->storeDirectory / L"settings.ini";
    CheckMutableFile(global);
    CheckMutableFile(binding->gameIni);
    CheckMutableFile(binding->LogPath());
    const auto settings = GameSettings(ConfiguredSettings());
    if (!WriteAtomic(global, kGlobalSettings) || !WriteAtomic(binding->gameIni, settings))
        throw std::runtime_error("NeuralHub ayarları yazılamadı: " + binding->gameIni.string());
    {
        std::lock_guard lock(s.mutex);
        s.written = settings;
    }
    // 4. Carrier, host and the host's import scope.
    const auto originalModuleW = KernelBaseProxy::GetModuleHandleW_();
    const auto originalModuleA = KernelBaseProxy::GetModuleHandleA_();
    const auto originalLoad = KernelBaseProxy::LoadLibraryExW_();
    const auto originalGetProc = KernelBaseProxy::GetProcAddress_();
    if (!originalModuleW || !originalModuleA || !originalLoad || !originalGetProc)
        throw std::runtime_error("Windows yükleyici işlevleri hazır değil");
    if (originalModuleW(L"neuralhub_host.dll"))
        throw std::runtime_error("bu oyunda başka bir NeuralHub hostu zaten yüklü (NeuralHub'ın kendi kurulumu ya da "
                                 "OpenNR'nin daniel motoru); ikisi birlikte çalışmaz");
    const HMODULE carrierModule = LoadCarrier(originalLoad, originalGetProc);
    s.carrier.store(carrierModule, std::memory_order_release);
    const auto executable = ModulePath(nullptr);
    const auto id = GameId(executable.u16string());
    s.paths = { Directory(binding->storeDirectory),    Directory(binding->runtimeDirectory),
                Directory(binding->dataDirectory),     binding->gameIni.wstring(),
                binding->LogPath().wstring(),          Directory(executable.parent_path()),
                std::wstring(id.begin(), id.end()) };
    s.args = { 80,
               1,
               s.paths[0].c_str(),
               s.paths[1].c_str(),
               s.paths[2].c_str(),
               s.paths[3].c_str(),
               s.paths[4].c_str(),
               s.paths[5].c_str(),
               s.paths[6].c_str(),
               "version",
               kVersion.data() };
    if (!s.gate.CommitHostLoad())
        throw std::runtime_error("host bu oturumda zaten bir kez yüklenmeye çalışıldı");
    LOG_INFO("Daniel 0.10: loading {}", hostPath.string());
    const HMODULE loaded =
        originalLoad(hostPath.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if (!loaded)
        throw std::runtime_error("Windows hostu yükleyemedi (hata " + std::to_string(GetLastError()) +
                                 "); oyunu yeniden başlatın");
    if (!fs::equivalent(ModulePath(loaded), hostPath, error) || error)
        throw std::runtime_error("yüklenen host doğrulanan dosya değil; oyunu yeniden başlatın");
    HMODULE pinned = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                            reinterpret_cast<LPCWSTR>(loaded), &pinned) ||
        pinned != loaded)
        throw std::runtime_error("host sabitlenemedi; oyunu yeniden başlatın");
    const auto bytes = ImageSize(pinned);
    if (!bytes)
        throw std::runtime_error("hostun bellek görüntüsü okunamadı");
    Scope::Install(pinned, carrierModule, { originalGetProc, originalModuleA, originalModuleW, originalLoad });
    s.imageBytes.store(bytes, std::memory_order_relaxed);
    s.module.store(pinned, std::memory_order_release);
    // 5. Start.
    const Exports api { reinterpret_cast<AbiFn>(originalGetProc(pinned, "NeuralHub_HostAbi")),
                        reinterpret_cast<VersionFn>(originalGetProc(pinned, "NeuralHub_HostVersion")),
                        reinterpret_cast<StartFn>(originalGetProc(pinned, "NeuralHub_HostStart")) };
    switch (Contract::Bootstrap(api, s.args))
    {
    case StartResult::MissingExports:
        throw std::runtime_error("hostta NeuralHub_HostAbi/HostVersion/HostStart yok");
    case StartResult::AbiMismatch:
        throw std::runtime_error("host ABI 1 değil");
    case StartResult::VersionMismatch:
        throw std::runtime_error(std::string("host sürümü ") + std::string(kVersion) + " değil");
    case StartResult::InvalidPaths:
        throw std::runtime_error("HostStart yolları geçersiz");
    case StartResult::Refused:
        throw std::runtime_error("NeuralHub_HostStart başlatmayı reddetti; oyunu yeniden başlatın");
    case StartResult::Started:
        break;
    }
}

DWORD WINAPI Worker(void*)
{
    auto& s = Get();
    try
    {
        Bootstrap();
        s.phase.store(Phase::Ready, std::memory_order_release);
        SetStatus("host başlatıldı; NR ilk karede doğrulanacak");
    }
    catch (const std::exception& e)
    {
        if (!s.gate.HostLoadCommitted())
            s.gate.PreparationFailed();
        s.phase.store(Phase::Failed, std::memory_order_release);
        SetStatus(e.what());
    }
    catch (...)
    {
        if (!s.gate.HostLoadCommitted())
            s.gate.PreparationFailed();
        s.phase.store(Phase::Failed, std::memory_order_release);
        SetStatus("beklenmeyen başlatma hatası");
    }
    return 0;
}
} // namespace

Phase CurrentPhase() { return Get().phase.load(std::memory_order_acquire); }

void StartAsync()
{
    auto& s = Get();
    if (s.requested.exchange(true))
        return;
    if (!s.gate.TryBegin())
        return;
    s.phase.store(Phase::Starting, std::memory_order_release);
    SetStatus("NeuralHub hostu hazırlanıyor");
    if (auto thread = CreateThread(nullptr, 0, Worker, nullptr, 0, nullptr))
        CloseHandle(thread);
    else
    {
        s.gate.PreparationFailed();
        s.phase.store(Phase::Failed, std::memory_order_release);
        SetStatus("başlatma iş parçacığı açılamadı");
    }
}

bool NrReady() { return CurrentPhase() == Phase::Ready && Scope::Intact(); }

std::string Status()
{
    auto& s = Get();
    std::lock_guard lock(s.mutex);
    return s.status;
}

HMODULE Module() { return Get().module.load(std::memory_order_acquire); }

bool IsHostCaller(const void* address)
{
    auto& s = Get();
    const auto base = reinterpret_cast<std::uintptr_t>(s.module.load(std::memory_order_acquire));
    const auto bytes = s.imageBytes.load(std::memory_order_relaxed);
    const auto at = reinterpret_cast<std::uintptr_t>(address);
    return base && bytes && at >= base && at - base < bytes;
}

bool IsNrCarrierLoad(std::wstring_view path) noexcept
{
    return !carrierLoadPath.empty() && path.size() == carrierLoadPath.size() &&
           CompareStringOrdinal(path.data(), static_cast<int>(path.size()), carrierLoadPath.data(),
                                static_cast<int>(carrierLoadPath.size()), TRUE) == CSTR_EQUAL;
}

FARPROC CarrierExport(const char* name)
{
    const auto carrier = Get().carrier.load(std::memory_order_acquire);
    const auto getProc = KernelBaseProxy::GetProcAddress_();
    return carrier && getProc ? getProc(carrier, name) : nullptr;
}

std::recursive_mutex& ApiMutex() { return Get().api; }

std::filesystem::path CarrierPath()
{
    return Util::DllPath().parent_path() / L"OptiScaler" / L"Daniel010" / L"amd_fidelityfx_dx12.dll";
}

NrSettings ConfiguredSettings()
{
    const auto& cfg = *Config::Instance();
    return Normalize({ cfg.DanielNrPasses.value_or_default(), cfg.DanielNrQuality.value_or_default(),
                       cfg.DanielNrStructure.value_or_default(), cfg.DanielNrTone.value_or_default(),
                       cfg.DanielNrModel.value_or_default() });
}

bool ApplySettings()
{
    auto& s = Get();
    if (CurrentPhase() != Phase::Ready)
        return false;
    const auto text = GameSettings(ConfiguredSettings());
    std::lock_guard api(s.api);
    std::optional<Paths::Binding> binding;
    {
        std::lock_guard lock(s.mutex);
        if (s.written == text)
            return true;
        binding = s.binding;
    }
    if (!binding || !WriteAtomic(binding->gameIni, text))
    {
        SetStatus("ayar değişikliği yazılamadı");
        return false;
    }
    std::lock_guard lock(s.mutex);
    s.written = text;
    return true;
}
} // namespace Daniel010
