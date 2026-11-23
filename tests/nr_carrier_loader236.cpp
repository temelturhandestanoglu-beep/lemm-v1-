// Narrow Windows regression. The extracted routing functions are unmodified.
// The fixture supplies the normal FFX provider and two harmless DLL identities.
#define NOMINMAX
#include <windows.h>
#include <winternl.h>
#include <detours.h>
#include <array>
#include <cwctype>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace fs = std::filesystem;
namespace DanielRuntime {
bool IsNrCarrierLoad(std::wstring_view) noexcept;
HMODULE Request(decltype(&LoadLibraryExW), const fs::path&);
}
using LdrLoad = NTSTATUS(NTAPI*)(PWSTR, PULONG, PUNICODE_STRING, PHANDLE);
static LdrLoad o_LdrLoadDll;
static decltype(&LoadLibraryExW) kernelLoad;
static HMODULE provider;
static fs::path providerPath, alternatePath, privatePath;
static int redirects;

namespace FfxApiProxy {
HMODULE Dx12Module() { return provider; }
const fs::path& Dx12Module_Path() { return providerPath; }
void InitFfxDx12(HMODULE) { throw std::runtime_error("Unexpected FFX reinitialization"); }
}
namespace NtdllProxy {
// Use the real loader trampoline for the provider path chosen by the shipping alias branch.
HMODULE LoadLibraryExW_Ldr(LPCWSTR path, HANDLE, DWORD) {
    ++redirects;
    const auto bytes = static_cast<USHORT>(wcslen(path) * sizeof(wchar_t));
    UNICODE_STRING name {bytes, bytes, const_cast<PWSTR>(path)};
    HANDLE result = nullptr;
    return o_LdrLoadDll(nullptr, nullptr, &name, &result) >= 0 ? static_cast<HMODULE>(result) : nullptr;
}
}
struct State {
    bool isShuttingDown = false;
    static State& Instance() { static State state; return state; }
    static bool SkipDllChecks() { return false; }
    static std::string SkipDllName() { return {}; }
};
namespace LibraryLoadHooks {
HMODULE LoadLibraryCheckW(std::wstring, LPCWSTR);
void AfterLoadLibrary(HMODULE) {}
bool IsApiSetName(std::wstring_view name) { return name.starts_with(L"api-") || name.starts_with(L"ext-"); }
bool EndsWithInsensitive(std::wstring_view, std::wstring_view) { return false; } // SkipDllChecks is false.
}
static std::wstring string_to_wstring(const std::string& value) { return {value.begin(), value.end()}; }
#define LOG_TRACE(...) ((void)0)
#ifndef STATUS_INVALID_PARAMETER
#define STATUS_INVALID_PARAMETER ((NTSTATUS)0xC000000DL)
#endif
#ifndef STATUS_DLL_NOT_FOUND
#define STATUS_DLL_NOT_FOUND ((NTSTATUS)0xC0000135L)
#endif
#ifndef NT_SUCCESS
#define NT_SUCCESS(status) ((status) >= 0)
#endif
#include "product_hook.inc"

struct Observation {
    std::wstring name;
    bool matched;
};
static std::vector<Observation> observed;
static NTSTATUS NTAPI TraceLoad(PWSTR search, PULONG flags, PUNICODE_STRING name, PHANDLE result) {
    if (name && name->Length) {
        const std::wstring_view incoming(name->Buffer, name->Length / sizeof(wchar_t));
        observed.push_back({std::wstring(incoming), DanielRuntime::IsNrCarrierLoad(incoming)});
    }
    return ProductHook::hkLdrLoadDll(search, flags, name, result);
}

static void Require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}
static void CheckIdentity(HMODULE module, int identity, const fs::path& path) {
    Require(module != nullptr, "No module returned");
    std::array<wchar_t, 32768> actual {};
    const DWORD count = GetModuleFileNameW(module, actual.data(), static_cast<DWORD>(actual.size()));
    Require(count && count < actual.size(), "Failed to read module path");
    const auto check = reinterpret_cast<int(*)()>(GetProcAddress(module, "NrCarrierTestIdentity"));
    Require(check && check() == identity && fs::equivalent(actual.data(), path), "Module identity/path mismatch");
}

static constexpr DWORD loadFlags = LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS;

static HMODULE WINAPI ObserveRequest(LPCWSTR path, HANDLE file, DWORD flags) {
    Require(!file && flags == loadFlags, "Carrier load flags changed");
    Require(DanielRuntime::IsNrCarrierLoad(path), "Carrier scope missing at request");
    // Different directory, same basename, same thread, inside the production scope.
    CheckIdentity(kernelLoad(alternatePath.c_str(), nullptr, flags), 1, providerPath);
    return kernelLoad(path, file, flags);
}

static void Patch(bool enable) {
    Require(DetourTransactionBegin() == NO_ERROR, "Detours begin failed");
    Require(DetourUpdateThread(GetCurrentThread()) == NO_ERROR, "Detours thread update failed");
    auto target = reinterpret_cast<PVOID*>(&o_LdrLoadDll);
    auto replacement = reinterpret_cast<PVOID>(TraceLoad);
    const LONG status = enable ? DetourAttach(target, replacement) : DetourDetach(target, replacement);
    Require(status == NO_ERROR && DetourTransactionCommit() == NO_ERROR, "LdrLoadDll detour failed");
}

int wmain(int argc, wchar_t** argv) {
    try {
        Require(argc == 4, "Expected public provider, private carrier and same-name sibling paths");
        providerPath = fs::path(argv[1]).make_preferred();
        privatePath = fs::path(argv[2]).make_preferred();
        alternatePath = fs::path(argv[3]).make_preferred();
        kernelLoad = reinterpret_cast<decltype(kernelLoad)>(GetProcAddress(GetModuleHandleW(L"kernelbase.dll"), "LoadLibraryExW"));
        o_LdrLoadDll = reinterpret_cast<LdrLoad>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "LdrLoadDll"));
        Require(kernelLoad && o_LdrLoadDll, "Windows loader entry points missing");
        provider = kernelLoad(providerPath.c_str(), nullptr, loadFlags);
        CheckIdentity(provider, 1, providerPath);
        observed.reserve(32);
        Patch(true);

        // Replay the ordinary FFX route on the very same carrier request, outside the exemption.
        CheckIdentity(kernelLoad(privatePath.c_str(), nullptr, loadFlags), 1, providerPath);
        Require(redirects == 1, "Unscoped request did not take FFX alias");
        const HMODULE actual = DanielRuntime::Request(ObserveRequest, privatePath);
        Patch(false);
        CheckIdentity(actual, 2, privatePath);
        Require(redirects == 2, "Incorrect number of FFX redirections");
        Require(!DanielRuntime::IsNrCarrierLoad(privatePath.native()), "Carrier scope leaked");
        int matches = 0, privateOutside = 0, siblingOutside = 0;
        for (const auto& event : observed) {
            std::wcout << L"LdrLoadDll matched=" << event.matched << L" name=" << event.name << L'\n';
            if (event.matched) ++matches;
            if (!event.matched && CompareStringOrdinal(event.name.c_str(), -1, privatePath.c_str(), -1, TRUE) == CSTR_EQUAL)
                ++privateOutside;
            if (!event.matched && CompareStringOrdinal(event.name.c_str(), -1, alternatePath.c_str(), -1, TRUE) == CSTR_EQUAL)
                ++siblingOutside;
        }
        Require(matches == 1 && privateOutside == 1 && siblingOutside == 1, "Actual native request sequence differs");
        std::wcout << L"NR_CARRIER_LOADER_PASS unscoped=provider scoped=private sibling=provider flags=0x1100\n";
        return 0;
    } catch (const std::exception& error) {
        for (const auto& event : observed)
            std::wcerr << L"LdrLoadDll matched=" << event.matched << L" name=" << event.name << L'\n';
        std::cerr << "NR_CARRIER_LOADER_FAIL " << error.what() << "\n";
        return 1;
    }
}
