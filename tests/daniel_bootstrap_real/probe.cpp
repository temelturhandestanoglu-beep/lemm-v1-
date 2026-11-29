// Characterize the public host bootstrap boundary. No FFX dispatch, inference,
// private vendor address, internal callback, or vendor state patch is invoked.
#include "pch.h"
#include <bcrypt.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include "production/DanielHostContract.h"
#include "production/DanielHostScope.h"
#include "production/DanielSharedSettings.h"

namespace fs = std::filesystem;
using Microsoft::WRL::ComPtr;
namespace {
constexpr const char* HostHash = "2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89";
constexpr const char* CarrierHash = "0215790b7c6537d747dd725d0ef65429387c5b48909a926fd3b8f0b89bd6b64d";
constexpr unsigned MaxPresents = 600;
constexpr ULONGLONG PresentBudgetMs = 10000;
ULONGLONG started = 0;
std::string caseName, stage = "entry";
fs::path caseDirectory;

void Require(bool pass, const char* what) { if (!pass) throw std::runtime_error(what); }
std::string Quote(const std::string& text) {
    std::string out = "\"";
    for (unsigned char c : text) {
        if (c == '\\' || c == '"') { out += '\\'; out += char(c); }
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else if (c < 32) { char escaped[7]; std::snprintf(escaped, sizeof escaped, "\\u%04x", c); out += escaped; }
        else out += char(c);
    }
    return out + '"';
}
std::string Utf8(const std::wstring& text) {
    if (text.empty()) return {};
    const int n = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text.data(), int(text.size()), nullptr, 0, nullptr, nullptr);
    Require(n > 0, "UTF-16 conversion");
    std::string out(n, '\0');
    Require(WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text.data(), int(text.size()), out.data(), n, nullptr, nullptr) == n,
            "UTF-16 conversion result");
    return out;
}
std::string Pointer(const void* pointer) {
    std::ostringstream out; out << "0x" << std::hex << reinterpret_cast<std::uintptr_t>(pointer); return out.str();
}
std::string Hex(const unsigned char* data, size_t size) {
    constexpr char digits[] = "0123456789abcdef";
    std::string out(size * 2, '0');
    for (size_t i = 0; i != size; ++i) { out[2*i] = digits[data[i] >> 4]; out[2*i+1] = digits[data[i] & 15]; }
    return out;
}
void Event(const std::string& name, const std::string& fields = {}) {
    std::ofstream out(caseDirectory / "events.jsonl", std::ios::binary | std::ios::app);
    out << "{\"event\":" << Quote(name) << ",\"case\":" << Quote(caseName)
        << ",\"elapsed_ms\":" << (GetTickCount64() - started)
        << ",\"thread_id\":" << GetCurrentThreadId() << ",\"stage\":" << Quote(stage);
    if (!fields.empty()) out << ',' << fields;
    out << "}\n"; out.flush();
    Require(bool(out), "event write");
}
void Stage(const char* value) { stage = value; Event("stage"); }
void Check(HRESULT hr, const char* what) {
    if (FAILED(hr)) {
        Event("hresult_failure", "\"operation\":" + Quote(what) + ",\"hresult\":" + std::to_string(std::uint32_t(hr)));
        throw std::runtime_error(what);
    }
}
std::string Read(const fs::path& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), {});
}
std::string Hash(const fs::path& path) {
    // CNG's object buffer must outlive BCryptDestroyHash, including exceptions.
    std::vector<unsigned char> object;
    struct Handles {
        BCRYPT_ALG_HANDLE algorithm = nullptr;
        BCRYPT_HASH_HANDLE hash = nullptr;
        ~Handles() { if (hash) BCryptDestroyHash(hash); if (algorithm) BCryptCloseAlgorithmProvider(algorithm, 0); }
    } handles;
    Require(BCryptOpenAlgorithmProvider(&handles.algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0) >= 0, "SHA256 provider");
    DWORD objectSize = 0, returned = 0;
    Require(BCryptGetProperty(handles.algorithm, BCRYPT_OBJECT_LENGTH, reinterpret_cast<PUCHAR>(&objectSize),
                             sizeof objectSize, &returned, 0) >= 0, "SHA256 object size");
    object.resize(objectSize);
    Require(BCryptCreateHash(handles.algorithm, &handles.hash, object.data(), objectSize, nullptr, 0, 0) >= 0, "SHA256 hash");
    std::ifstream in(path, std::ios::binary); Require(bool(in), "hash input open");
    std::array<unsigned char, 65536> buffer;
    while (in) {
        in.read(reinterpret_cast<char*>(buffer.data()), buffer.size());
        const auto count = in.gcount();
        if (count) Require(BCryptHashData(handles.hash, buffer.data(), ULONG(count), 0) >= 0, "SHA256 input");
    }
    Require(in.eof() && !in.bad(), "hash input read");
    std::array<unsigned char, 32> digest;
    Require(BCryptFinishHash(handles.hash, digest.data(), ULONG(digest.size()), 0) >= 0, "SHA256 finish");
    return Hex(digest.data(), digest.size());
}
fs::path ModulePath(HMODULE module) {
    std::array<wchar_t, 32768> buffer {};
    const auto n = GetModuleFileNameW(module, buffer.data(), DWORD(buffer.size()));
    Require(n && n < buffer.size(), "loaded module path");
    return fs::path(std::wstring(buffer.data(), n));
}
template<class T> T Proc(HMODULE module, const char* name) {
    const auto address = GetProcAddress(module, name); Require(address != nullptr, name); return reinterpret_cast<T>(address);
}
void Publish(const fs::path& path, const std::string& text) {
    const fs::path temporary = path.wstring() + L".probe-" + std::to_wstring(GetCurrentProcessId());
    HANDLE file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    Require(file != INVALID_HANDLE_VALUE, "create private INI temporary");
    DWORD written = 0;
    const bool ok = WriteFile(file, text.data(), DWORD(text.size()), &written, nullptr) &&
                    written == text.size() && FlushFileBuffers(file);
    const DWORD writeError = ok ? 0 : GetLastError(); CloseHandle(file);
    if (!ok) { DeleteFileW(temporary.c_str()); Event("ini_write_failure", "\"win32\":" + std::to_string(writeError)); }
    Require(ok, "write and flush private INI");
    const bool replaced = MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != FALSE;
    const DWORD replaceError = replaced ? 0 : GetLastError();
    if (!replaced) { DeleteFileW(temporary.c_str()); Event("ini_replace_failure", "\"win32\":" + std::to_string(replaceError)); }
    Require(replaced && Read(path) == text, "atomic INI replacement/readback");
    WIN32_FILE_ATTRIBUTE_DATA attributes {};
    Require(GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &attributes), "published INI attributes");
    const auto stamp = (std::uint64_t(attributes.ftLastWriteTime.dwHighDateTime) << 32) |
                        attributes.ftLastWriteTime.dwLowDateTime;
    Event("file_published", "\"filename\":" + Quote(Utf8(path.filename().wstring())) +
          ",\"bytes\":" + std::to_string(text.size()) + ",\"sha256\":" + Quote(Hash(path)) +
          ",\"last_write_filetime\":" + std::to_string(stamp));
}
void Pump() {
    MSG message {};
    while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&message); DispatchMessageW(&message); }
}

struct Entry { const char* name; FARPROC original = nullptr; std::array<unsigned char, 24> bytes {}; };
struct Observation {
    HMODULE carrier = nullptr, host = nullptr;
    std::size_t hostImageSize = 0;
    std::array<Entry, 2> entries {{{"ffxCreateContext"}, {"ffxDispatch"}}};
    std::array<std::wstring, 7> retainedPaths;
    DanielRuntime::Contract::HostArgs args;
    bool scopeInstalled = false, hostStarted = false;
    std::string previousSignature;
    void Original() {
        for (auto& entry : entries) {
            entry.original = Proc<FARPROC>(carrier, entry.name);
            std::memcpy(entry.bytes.data(), reinterpret_cast<const void*>(entry.original), entry.bytes.size());
            Event("original_export", "\"name\":" + Quote(entry.name) + ",\"address\":" + Quote(Pointer(reinterpret_cast<void*>(entry.original))) +
                  ",\"first24\":" + Quote(Hex(entry.bytes.data(), entry.bytes.size())));
        }
    }
    bool Sample(const char* label, unsigned presents, bool force = false) {
        const bool intact = scopeInstalled && DanielRuntime::Scope::Intact();
        bool both = intact;
        std::string fields = "\"label\":" + Quote(label) + ",\"present_calls\":" + std::to_string(presents) +
                             ",\"scope_intact\":" + (intact ? "true" : "false") + ",\"entries\":[";
        std::string signature = intact ? "intact" : "not-intact";
        for (size_t i = 0; i != entries.size(); ++i) {
            const auto& entry = entries[i];
            const auto current = GetProcAddress(carrier, entry.name);
            std::array<unsigned char, 24> bytes {};
            if (current) std::memcpy(bytes.data(), reinterpret_cast<const void*>(current), bytes.size());
            const auto pointer = reinterpret_cast<std::uintptr_t>(current), base = reinterpret_cast<std::uintptr_t>(host);
            const bool inHost = current && pointer >= base && pointer - base < hostImageSize;
            const bool changed = current && bytes != entry.bytes;
            // This is the production's two-entry patch criterion, observed separately
            // from full NrReady/model/backend readiness; it is not an inference claim.
            const bool observed = current && (inHost || (current == entry.original && changed));
            both = both && observed;
            if (i) fields += ',';
            fields += "{\"name\":" + Quote(entry.name) + ",\"address\":" + Quote(Pointer(reinterpret_cast<void*>(current))) +
                ",\"first24\":" + Quote(Hex(bytes.data(), bytes.size())) +
                ",\"same_address\":" + (current == entry.original ? "true" : "false") +
                ",\"bytes_changed\":" + (changed ? "true" : "false") +
                ",\"export_in_host\":" + (inHost ? "true" : "false") +
                ",\"patch_observed\":" + (observed ? "true" : "false") + "}";
            signature += Pointer(reinterpret_cast<void*>(current)) + Hex(bytes.data(), bytes.size());
        }
        fields += "],\"carrier_hooks_observed\":" + std::string(both ? "true" : "false");
        if (force || signature != previousSignature) Event("sample", fields);
        previousSignature = signature;
        return both;
    }
    bool Poll(const char* label, ULONGLONG milliseconds, bool stopWhenPatched, unsigned presents = 0) {
        const auto end = GetTickCount64() + milliseconds;
        unsigned consecutive = 0;
        bool observed = Sample(label, presents, true);
        do {
            Pump(); Sleep(10);
            observed = Sample(label, presents);
            consecutive = observed ? consecutive + 1 : 0;
            if (stopWhenPatched && consecutive >= 3) break;
        } while (GetTickCount64() < end);
        return Sample(label, presents, true);
    }
};

struct Native {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> adapter;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<IDXGISwapChain1> chain;
    HWND window = nullptr;
    void Create() {
        Stage("native_graphics_create_after_host");
        Check(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice WARP");
        D3D12_COMMAND_QUEUE_DESC queueDesc {}; queueDesc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue)), "CreateCommandQueue");
        WNDCLASSW cls {}; cls.lpfnWndProc = DefWindowProcW; cls.hInstance = GetModuleHandleW(nullptr);
        cls.lpszClassName = L"DanielPublicBootstrapProbe";
        Require(RegisterClassW(&cls) != 0, "RegisterClassW");
        window = CreateWindowExW(0, cls.lpszClassName, L"Daniel public bootstrap probe", WS_OVERLAPPEDWINDOW,
                                0, 0, 320, 240, nullptr, nullptr, cls.hInstance, nullptr);
        Require(window != nullptr, "CreateWindowExW");
        ShowWindow(window, SW_SHOWNOACTIVATE); UpdateWindow(window); Pump();
        DXGI_SWAP_CHAIN_DESC1 desc {}; desc.Width = 160; desc.Height = 120;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM; desc.SampleDesc.Count = 1;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; desc.BufferCount = 2;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        Check(factory->CreateSwapChainForHwnd(queue.Get(), window, &desc, nullptr, nullptr, &chain), "CreateSwapChainForHwnd");
        ComPtr<ID3D12CommandQueue> external;
        const auto externalHr = chain->GetDevice(IID_PPV_ARGS(&external));
        DXGI_ADAPTER_DESC adapterDesc {}; Check(adapter->GetDesc(&adapterDesc), "WARP adapter description");
        Event("native_graphics", "\"device\":" + Quote(Pointer(device.Get())) + ",\"queue\":" + Quote(Pointer(queue.Get())) +
              ",\"swapchain\":" + Quote(Pointer(chain.Get())) + ",\"adapter\":" + Quote(Utf8(adapterDesc.Description)) +
              ",\"vendor_id\":" + std::to_string(adapterDesc.VendorId) + ",\"device_id\":" + std::to_string(adapterDesc.DeviceId) +
              ",\"window_visible\":" + (IsWindowVisible(window) ? "true" : "false") +
              ",\"external_getdevice_queue_hr\":" + std::to_string(std::uint32_t(externalHr)) +
              ",\"external_queue_returned\":" + (external ? "true" : "false"));
        Require(!external && externalHr == E_NOINTERFACE, "host-specific queue discovery leaked to external caller");
    }
};

int Run(const fs::path& hostPath, const fs::path& carrierPath) {
    const bool initiallyOn = caseName == "initial-on";
    Require(initiallyOn || caseName == "off-to-on", "unknown case");
    Require(fs::file_size(hostPath) == 15724544 && Hash(hostPath) == HostHash, "exact host identity");
    Require(fs::file_size(carrierPath) == 140288 && Hash(carrierPath) == CarrierHash, "exact shipped carrier identity");
    Event("inputs_verified", "\"host_sha256\":" + Quote(HostHash) + ",\"carrier_sha256\":" + Quote(CarrierHash) +
          ",\"host_args_bytes\":80,\"model_files_present\":false,\"inference_claimed\":false");
    fs::create_directories(caseDirectory / "store"); fs::create_directories(caseDirectory / "data");
    Publish(caseDirectory / "store/settings.ini", std::string(DanielRuntime::Contract::kGlobalSettings));
    Publish(caseDirectory / "data/index.ini", "");
    Publish(caseDirectory / "neuralhub.ini", DanielRuntime::Shared::GameSettings({initiallyOn, false}, {}, true));
    auto* observation = new Observation; // Host, module and argument lifetimes continue to ExitProcess.
    Stage("carrier_load_before_host");
    observation->carrier = LoadLibraryExW(carrierPath.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    Require(observation->carrier != nullptr, "carrier LoadLibraryExW");
    Require(fs::equivalent(ModulePath(observation->carrier), carrierPath), "carrier loaded path identity");
    using Identity = const char* (*)();
    Require(std::strcmp(Proc<Identity>(observation->carrier, "LemmylevniFfxCopyIdentity")(),
            "Lemmylevni public FFX identity copy adapter 2.3.6 (not AMD FSR)") == 0, "carrier public identity");
    for (const auto* name : {"ffxCreateContext", "ffxDispatch", "ffxConfigure", "ffxQuery", "ffxDestroyContext",
                            "LemmylevniFfxCopyBind", "LemmylevniFfxCopyObserve", "LemmylevniFfxCopyRetainSource"})
        Require(GetProcAddress(observation->carrier, name) != nullptr, name);
    HMODULE pinned = nullptr;
    Require(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
             reinterpret_cast<LPCWSTR>(observation->carrier), &pinned) && pinned == observation->carrier, "carrier pin");
    observation->Original();
    Stage("host_load");
    observation->host = LoadLibraryExW(hostPath.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    Require(observation->host != nullptr, "host LoadLibraryExW");
    Require(fs::equivalent(ModulePath(observation->host), hostPath), "host loaded path identity");
    Require(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
             reinterpret_cast<LPCWSTR>(observation->host), &pinned) && pinned == observation->host, "host pin");
    const auto* bytes = reinterpret_cast<const unsigned char*>(observation->host);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(bytes);
    Require(dos->e_magic == IMAGE_DOS_SIGNATURE, "host loaded DOS image");
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(bytes + dos->e_lfanew);
    Require(nt->Signature == IMAGE_NT_SIGNATURE && nt->OptionalHeader.Magic == IMAGE_NT_OPTIONAL_HDR64_MAGIC, "host loaded PE image");
    observation->hostImageSize = nt->OptionalHeader.SizeOfImage;
    Event("loaded_images", "\"host_module\":" + Quote(Pointer(observation->host)) + ",\"host_image_bytes\":" + std::to_string(observation->hostImageSize) +
          ",\"host_filename\":" + Quote(Utf8(ModulePath(observation->host).filename().wstring())) +
          ",\"carrier_filename\":" + Quote(Utf8(ModulePath(observation->carrier).filename().wstring())) +
          ",\"loaded_paths_match_verified_files\":true");
    observation->Sample("after_host_load_before_scope", 0, true);
    Stage("production_scope_install");
    DanielRuntime::Scope::Install(observation->host, observation->carrier,
                                  {&GetProcAddress, &GetModuleHandleA, &GetModuleHandleW, &LoadLibraryExW});
    observation->scopeInstalled = true;
    Require(DanielRuntime::Scope::Intact(), "scope after install");
    observation->Sample("before_hoststart", 0, true);
    const auto directory = [](const fs::path& path) { auto value = path.wstring(); if (value.back() != L'\\') value += L'\\'; return value; };
    observation->retainedPaths = {directory(caseDirectory / "store"), directory(hostPath.parent_path()),
        directory(caseDirectory / "data"), (caseDirectory / "neuralhub.ini").wstring(),
        (caseDirectory / "neuralhub.log").wstring(), directory(ModulePath(nullptr).parent_path()), L"daniel-public-bootstrap-probe"};
    auto& paths = observation->retainedPaths;
    observation->args = {80, 1, paths[0].c_str(), paths[1].c_str(), paths[2].c_str(), paths[3].c_str(),
                        paths[4].c_str(), paths[5].c_str(), paths[6].c_str(), "version", "v0.10.0-pre.1"};
    using namespace DanielRuntime::Contract;
    const Exports exports {Proc<AbiFn>(observation->host, "NeuralHub_HostAbi"),
        Proc<VersionFn>(observation->host, "NeuralHub_HostVersion"), Proc<StartFn>(observation->host, "NeuralHub_HostStart")};
    Require(exports.abi() == 1 && std::strcmp(exports.version(), "v0.10.0-pre.1") == 0, "exact public host ABI/version");
    Stage("public_hoststart");
    Event("hoststart_begin");
    const auto startResult = Bootstrap(exports, observation->args);
    Event("hoststart_end", "\"result\":" + std::to_string(int(startResult)) +
          ",\"started\":" + (startResult == StartResult::Started ? "true" : "false"));
    Require(startResult == StartResult::Started, "HostStart refused"); observation->hostStarted = true;
    observation->Sample("immediately_after_hoststart", 0, true);
    Stage(initiallyOn ? "initial_on_no_present" : "initial_off_no_present");
    const bool initialHooks = observation->Poll("initial_no_present", initiallyOn ? 10000 : 1000, initiallyOn);
    auto* native = new Native; native->Create();
    // Both cases use the identical ordinary graphics sequence. In the late case
    // the host receives an Off period before the real atomic On publication.
    Stage("ordinary_presents_initial_provider");
    unsigned warmPresents = 0;
    for (; warmPresents < 16; ++warmPresents) {
        Pump(); const auto begin = GetTickCount64();
        Event("present_begin", "\"period\":\"initial\",\"index\":" + std::to_string(warmPresents + 1));
        const auto hr = native->chain->Present(0, 0);
        Event("present_end", "\"period\":\"initial\",\"index\":" + std::to_string(warmPresents + 1) +
              ",\"duration_ms\":" + std::to_string(GetTickCount64() - begin) +
              ",\"hresult\":" + std::to_string(std::uint32_t(hr)));
        Check(hr, "initial ordinary Present");
        observation->Sample("initial_provider_present", warmPresents + 1, warmPresents == 0);
        Sleep(10);
    }
    observation->Sample("initial_provider_period_end", warmPresents, true);
    const auto initialLog = Read(caseDirectory / "neuralhub.log");
    const bool initialHostPresent = initialLog.find("from the first presented swapchain") != std::string::npos;
    {
        std::ofstream snapshot(caseDirectory / "host-before-on.log", std::ios::binary);
        snapshot << initialLog; snapshot.flush(); Require(bool(snapshot), "initial provider host log snapshot");
    }
    Event("initial_provider_period_end", "\"present_calls\":" + std::to_string(warmPresents) +
          ",\"host_present_marker_observed\":" + (initialHostPresent ? "true" : "false") +
          ",\"host_log_bytes\":" + std::to_string(initialLog.size()) +
          ",\"host_log_sha256\":" + Quote(Hash(caseDirectory / "host-before-on.log")));
    bool afterWriteHooks = initialHooks;
    if (!initiallyOn) {
        Stage("publish_nr_on");
        Publish(caseDirectory / "neuralhub.ini", DanielRuntime::Shared::GameSettings({true, false}, {}, true));
        Event("provider_published", "\"provider\":\"DLSS-NR\",\"readback_equal\":true,\"present_calls\":" + std::to_string(warmPresents));
        Stage("on_written_no_further_present");
        afterWriteHooks = observation->Poll("on_written_no_further_present", 500, false, warmPresents);
    }
    Stage("ordinary_warp_presents");
    const auto deadline = GetTickCount64() + PresentBudgetMs;
    unsigned presents = 0, failures = 0, occluded = 0;
    bool finalHooks = false;
    while (presents < MaxPresents && GetTickCount64() < deadline) {
        Pump();
        const auto callStart = GetTickCount64();
        Event("present_begin", "\"period\":\"enabled\",\"index\":" + std::to_string(presents + 1));
        const auto hr = native->chain->Present(0, 0);
        ++presents;
        Event("present_end", "\"period\":\"enabled\",\"index\":" + std::to_string(presents) + ",\"duration_ms\":" + std::to_string(GetTickCount64() - callStart) +
              ",\"hresult\":" + std::to_string(std::uint32_t(hr)));
        if (FAILED(hr)) ++failures;
        if (hr == DXGI_STATUS_OCCLUDED) ++occluded;
        finalHooks = observation->Sample("after_present", presents + warmPresents, presents == 1 || presents % 100 == 0);
        if (FAILED(hr)) break;
        Sleep(10);
    }
    finalHooks = observation->Sample("final", presents + warmPresents, true);
    const auto log = Read(caseDirectory / "neuralhub.log");
    const bool sawPresent = log.find("from the first presented swapchain") != std::string::npos;
    const bool intact = DanielRuntime::Scope::Intact();
    const int code = !intact || failures ? 1 : (initiallyOn && !initialHooks ? 42 : (!initiallyOn && initialHooks ? 43 : 0));
    std::ofstream result(caseDirectory / "result.json", std::ios::binary);
    result << "{\n\"schema\":1,\"case\":" << Quote(caseName)
        << ",\"host_sha256\":" << Quote(HostHash) << ",\"carrier_sha256\":" << Quote(CarrierHash)
        << ",\"host_started\":true,\"scope_intact\":" << (intact ? "true" : "false")
        << ",\"initial_no_present_hooks\":" << (initialHooks ? "true" : "false")
        << ",\"after_write_no_present_hooks\":" << (afterWriteHooks ? "true" : "false")
        << ",\"final_hooks\":" << (finalHooks ? "true" : "false")
        << ",\"initial_provider_present_calls\":" << warmPresents << ",\"enabled_provider_present_calls\":" << presents
        << ",\"present_calls\":" << presents + warmPresents << ",\"present_failures\":" << failures << ",\"occluded_presents\":" << occluded
        << ",\"host_present_marker_observed\":" << (sawPresent ? "true" : "false")
        << ",\"initial_provider_host_present_marker_observed\":" << (initialHostPresent ? "true" : "false")
        << ",\"suitable_host_callback_count_known\":false,\"model_files_present\":false,\"inference_claimed\":false"
        << ",\"compute_log_observed\":" << (log.find("compute:") != std::string::npos ? "true" : "false")
        << ",\"nr_model_log_observed\":" << (log.find("NR model:") != std::string::npos ? "true" : "false")
        << ",\"engine_weights_log_observed\":" << (log.find("engine weights ") != std::string::npos ? "true" : "false")
        << ",\"exit_code\":" << code << "\n}\n";
    result.flush(); Require(bool(result), "result JSON write");
    Stage("complete");
    std::printf("BOOTSTRAP_OBSERVED case=%s initial=%u after-write=%u final=%u presents=%u host-present=%u scope=%u inference=0\n",
                caseName.c_str(), initialHooks, afterWriteHooks, finalHooks, presents, sawPresent, intact);
    return code;
}
LONG WINAPI Unhandled(EXCEPTION_POINTERS* info) {
    try { Event("native_exception", "\"code\":" + std::to_string(info->ExceptionRecord->ExceptionCode)); } catch (...) {}
    return EXCEPTION_EXECUTE_HANDLER;
}
}
int wmain(int argc, wchar_t** argv) {
    started = GetTickCount64();
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    if (argc != 5) { std::fprintf(stderr, "usage: probe case host.dll carrier.dll case-directory\n"); return 2; }
    caseDirectory = fs::absolute(argv[4]); caseName = Utf8(argv[1]);
    SetUnhandledExceptionFilter(Unhandled);
    int code = 1;
    try { code = Run(fs::absolute(argv[2]), fs::absolute(argv[3])); }
    catch (const std::exception& error) {
        try { Event("error", "\"message\":" + Quote(error.what()) + ",\"win32\":" + std::to_string(GetLastError())); } catch (...) {}
        std::fprintf(stderr, "PROBE_ERROR case=%s stage=%s message=%s\n", caseName.c_str(), stage.c_str(), error.what());
    }
    std::fflush(stdout); std::fflush(stderr);
    // No public unload contract exists. Each case has its own process and the
    // parent watchdog can terminate a blocked native Present independently.
    ExitProcess(code);
}
