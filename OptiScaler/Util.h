#pragma once
#include "SysUtils.h"

#include <filesystem>

#include <dxgi1_6.h>
#include <d3d11.h>
#include <d3d12.h>

namespace Util
{
// Overlay swapchains are tiny; a 0 side takes the window's client size first.
bool IsOverlaySwapchain(HWND hwnd, UINT width, UINT height);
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
bool IsDx9BridgeHost();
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
                                                  const std::filesystem::path& fileName,
                                                  bool includeStreamlineDirectory = false);
std::string WhoIsTheCaller(void* returnAddress);
HMODULE GetCallerModule(void* returnAddress);
std::filesystem::path ModulePath(HMODULE module);
MonitorInfo GetMonitorInfoForWindow(HWND hwnd);
MonitorInfo GetMonitorInfoForOutput(IDXGIOutput* pOutput);
int GetActiveRefreshRate(HWND hwnd);
struct DisplayCadence
{
    Luid adapterLuid {};
    uint32_t targetId=0, numerator=0, denominator=0;
    bool fixedKnown=false; // nominal physical signal; Windows does not prove active VRR absence
    bool operator==(const DisplayCadence&) const = default;
};
std::optional<DisplayCadence> GetActiveDisplayCadence(IDXGISwapChain* swapchain, HWND hwnd);
void InvalidateDisplayCadence();
bool CheckForRealObject(std::string functionName, IUnknown* pObject, IUnknown** ppRealObject);
void GetDeviceRemovedReason(ID3D11Device* pDevice);
void GetDeviceRemovedReason(ID3D12Device* pDevice);
// DRED configuration is effective only for devices created after this call.
void EnableDredBeforeDeviceCreation();
// Reserve provider bytes for an already loaded or selected normal ASI plugin.
bool MfgUnlockerOwnsProvider();
// Loads the selected DLL pair only; no SDK calls or readiness claim.
void PreloadMfgUnlockerProviders();
void LoadProxyLibrary(const std::wstring& name, const std::wstring& optiPath, const std::wstring& overridePath,
                      HMODULE* memoryModule, HMODULE* loadedModule);

std::map<Luid, std::filesystem::path> GetDriverStore();
uint64_t GetTimestamp();

void SetFlagEnvVar(const wchar_t* name, bool enabled);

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
