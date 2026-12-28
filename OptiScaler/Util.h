#pragma once
#include "SysUtils.h"

#include <filesystem>
#include <optional>
#include <type_traits>
#include <utility>

#include <dxgi1_6.h>
#include <d3d11.h>
#include <d3d12.h>

namespace Util
{
struct MonitorInfo
{
    HMONITOR handle;
    int x;
    int y;
    int width;
    int height;
    RECT monitorRect;  // full monitor bounds
    RECT workRect;     // work area (taskbar excluded)
    std::wstring name; // e.g., \\.\DISPLAY1
};

struct Luid
{
    DWORD LowPart;
    LONG HighPart;

    auto operator<=>(const Luid&) const = default;
};

std::filesystem::path ExePath();
std::filesystem::path DllPath();
std::optional<std::filesystem::path> NvngxPath();
std::filesystem::path ReShadePath();

double MillisecondsNow();
std::wstring ToLower(std::wstring value);

HWND GetProcessWindow();
bool GetFileVersion(std::wstring dllPath, version_t* fileVersionOut, version_t* productVersionOut = nullptr);
std::string GetFileVersionString(std::wstring dllPath);
bool IsSubpath(const std::filesystem::path& path, const std::filesystem::path& base);
bool GetRealWindowsVersion(OSVERSIONINFOW& osInfo);
std::string GetWindowsName(const OSVERSIONINFOW& os);
void GetExeInfo();
std::wstring GetWindowTitle(HWND hwnd);
std::optional<std::filesystem::path> FindFilePath(const std::filesystem::path& startDir,
                                                  const std::filesystem::path& fileName);
std::string WhoIsTheCaller(void* returnAddress);
HMODULE GetCallerModule(void* returnAddress);
std::filesystem::path ModulePath(HMODULE module);
MonitorInfo GetMonitorInfoForWindow(HWND hwnd);
MonitorInfo GetMonitorInfoForOutput(IDXGIOutput* pOutput);
int GetActiveRefreshRate(HWND hwnd);
bool CheckForRealObject(std::string functionName, IUnknown* pObject, IUnknown** ppRealObject);
void GetDeviceRemovedReason(ID3D11Device* pDevice);
void GetDeviceRemovedReason(ID3D11Device* pDevice, HRESULT result);
void GetDeviceRemovedReason(ID3D12Device* pDevice);
void GetDeviceRemovedReason(ID3D12Device* pDevice, HRESULT result);
void LogDred(ID3D12Device* pDevice);
void LoadProxyLibrary(const std::wstring& name, const std::wstring& optiPath, const std::wstring& overridePath,
                      HMODULE* memoryModule, HMODULE* loadedModule);

std::map<Luid, std::filesystem::path> GetDriverStore();
uint64_t GetTimestamp();

void SetFlagEnvVar(const wchar_t* name, bool enabled);

// Wine's version (ntdll's wine_get_version) when the game runs under Wine or Proton, else nullptr. Read once from
// ntdll's export table, so it works before DllMain's Wine check and past patches that hide the export.
const char* WineVersion();
// Wine's build id (wine_get_build_id), Proton's own name in it, or nullptr
const char* WineBuildId();
inline bool IsWine() { return WineVersion() != nullptr; }

// Calls fn on a stack that has at least headroom bytes left. Some games make their render calls on threads with ~180 KB
// of stack (e.g. Naughty Dog's job threads) and NGX/upscalers with everything hooked into them can need more than that.
// A short stack gets swapped for the thread's own fiber, made on first use, so thread_local/TLS, owned mutexes and the
// thread id stay intact. Fiber-local storage (e.g. CRT errno / FlsAlloc slots) starts empty on that fiber
// and is freed with the thread, and SEH handlers / stack traces on the original stack do not cross the fiber boundary.
void RunWithStackHeadroom(void (*fn)(void*), void* context, size_t headroom);

// OpenNR 5ddf61671f4 frame reserve. The create path retains the previous 512 KiB reserve.
constexpr size_t FrameStackHeadroom = 256 * 1024;

template <typename F> std::invoke_result_t<F&> RunWithStackHeadroom(F&& fn, size_t headroom = 512 * 1024)
{
    using R = std::invoke_result_t<F&>;
    static_assert(!std::is_reference_v<R>, "RunWithStackHeadroom does not support reference return types");

    if constexpr (std::is_void_v<R>)
    {
        auto wrapper = [&] { fn(); };
        RunWithStackHeadroom([](void* context) { (*static_cast<decltype(wrapper)*>(context))(); }, &wrapper, headroom);
    }
    else
    {
        std::optional<R> result;
        auto wrapper = [&] { result.emplace(fn()); };
        RunWithStackHeadroom([](void* context) { (*static_cast<decltype(wrapper)*>(context))(); }, &wrapper, headroom);
        return std::move(*result);
    }
}

template <typename T> void DelayedDestroy(std::unique_ptr<T> ptr)
{
    std::thread([p = std::move(ptr)]() mutable { std::this_thread::sleep_for(std::chrono::seconds(2)); }).detach();
}

}; // namespace Util

inline void ThrowIfFailed(HRESULT hr)
{
    if (FAILED(hr))
    {
        // Set a breakpoint on this line to catch DirectX API errors
        throw std::exception();
    }
}
