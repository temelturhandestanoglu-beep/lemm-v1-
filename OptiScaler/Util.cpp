#include "pch.h"
#include "diagnostics/FaultEvidenceOperations.h"
#include <numeric>

#include "Util.h"
#include "misc/OverlaySwapchain.h"
#include "Config.h"
#include <framegen/nvngx/DanielRuntime.h>
#include <wrl/client.h>
#include <string>


#include <proxies/Ntdll_Proxy.h>
#include <proxies/KernelBase_Proxy.h>
#include <proxies/D3D12_Proxy.h>

#include <shlobj.h>
#include <cwctype>
#include <queue>

#include <hooks/Gdi32_Hooks.h>

typedef LONG(WINAPI* RtlGetVersionPtr)(PRTL_OSVERSIONINFOW);
typedef decltype(&GetFileVersionInfoSizeW) PFN_GetFileVersionInfoSizeW;
typedef decltype(&GetFileVersionInfoW) PFN_GetFileVersionInfoW;
typedef decltype(&VerQueryValueW) PFN_VerQueryValueW;

static IID streamlineRiid {};

/// <summary>
/// Returns caller module filename
/// Don't forget to add #pragma intrinsic(_ReturnAddress)
/// </summary>
/// <param name="returnAddress">Use _ReturnAddress() for this</param>
/// <returns>Caller module filename</returns>
std::string Util::WhoIsTheCaller(void* returnAddress)
{
    char callerPath[MAX_PATH] = { 0 };

    // Get the return address from the current function call.
    // void* returnAddress = _ReturnAddress();

    // Get the base address of the module containing the return address.
    if (HMODULE hModule = GetCallerModule(returnAddress); hModule != nullptr)
    {
        // Get the full path of the calling module.
        GetModuleFileNameA(hModule, callerPath, sizeof(callerPath));
        auto path = std::filesystem::path(callerPath);

        return wstring_to_string(path.filename().wstring());
    }

    return "";
}

std::filesystem::path Util::ModulePath(HMODULE module)
{
    wchar_t path[MAX_PATH] = { 0 };
    GetModuleFileNameW(module, path, MAX_PATH);
    return std::filesystem::path(path);
}

HMODULE Util::GetCallerModule(void* returnAddress)
{
    HMODULE hModule = NULL;

    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       (LPCSTR) returnAddress, &hModule);

    return hModule;
}

std::wstring Util::GetWindowTitle(HWND hwnd)
{
    const int maxLength = 512;
    wchar_t buffer[maxLength] = { 0 };

    // First, check if the window is valid and visible
    if (!IsWindow(hwnd) || !IsWindowVisible(hwnd))
        return L"";

    // Try to get the text using SendMessageTimeout to avoid hanging
    LRESULT result = 0;
    if (SendMessageTimeoutW(hwnd, WM_GETTEXT, (WPARAM) maxLength, (LPARAM) buffer, SMTO_ABORTIFHUNG | SMTO_BLOCK, 2,
                            (PDWORD_PTR) &result) != 0)
    {
        return std::wstring(buffer);
    }

    return L"";
}

bool Util::GetRealWindowsVersion(OSVERSIONINFOW& osInfo)
{
    HMODULE hMod = ::GetModuleHandleW(L"ntdll.dll");
    if (hMod)
    {
        RtlGetVersionPtr fxPtr = (RtlGetVersionPtr)::GetProcAddress(hMod, "RtlGetVersion");
        if (fxPtr != nullptr)
        {
            osInfo.dwOSVersionInfoSize = sizeof(osInfo);

            if (fxPtr(&osInfo) == 0) // STATUS_SUCCESS == 0
                return true;
        }
    }

    return false;
}

std::string Util::GetWindowsName(const OSVERSIONINFOW& os)
{
    DWORD major = os.dwMajorVersion;
    DWORD minor = os.dwMinorVersion;
    DWORD build = os.dwBuildNumber;

    if (major == 10 && build >= 22000)
        return "Windows 11";
    if (major == 10)
        return "Windows 10";
    if (major == 6 && minor == 3)
        return "Windows 8.1";
    if (major == 6 && minor == 2)
        return "Windows 8";
    if (major == 6 && minor == 1)
        return "Windows 7";
    if (major == 6 && minor == 0)
        return "Windows Vista";
    if (major == 5 && minor == 1)
        return "Windows XP";

    return "Unknown Windows Version";
}

std::wstring Util::ToLower(std::wstring value)
{
    std::transform(value.begin(), value.end(), value.begin(),
                   [](wchar_t c) { return static_cast<wchar_t>(std::towlower(c)); });

    return value;
}

static bool ContainsAny(const std::wstring& value, std::initializer_list<std::wstring_view> needles)
{
    for (auto needle : needles)
    {
        if (value.find(needle) != std::wstring::npos)
            return true;
    }

    return false;
}

static bool HasUnrealBinariesParentStructure(const std::filesystem::path& exePath)
{
    auto platformDir = exePath.parent_path();

    if (platformDir.empty())
        return false;

    auto binariesDir = platformDir.parent_path();

    if (binariesDir.empty())
        return false;

    std::wstring binariesName = Util::ToLower(binariesDir.filename().wstring());

    bool isBinariesFolder = binariesName == L"binaries";

    if (!isBinariesFolder)
        return false;

    std::wstring platformName = Util::ToLower(platformDir.filename().wstring());

    bool isWindowsPlatformFolder = platformName == L"win64" || platformName == L"win32" || platformName == L"wingdk" ||
                                   platformName == L"windows" || platformName.starts_with(L"win");

    return isBinariesFolder && isWindowsPlatformFolder;
}

void Util::GetExeInfo()
{
    // In case of working ag version.dll
    // Loading original dll from system

    auto exePath = Util::ExePath();
    auto exeDir = exePath.parent_path();
    auto exePathFilename = exePath.filename().string();
    auto exePathFilenameW = exePath.filename().wstring();
    State::Instance().gameExe = exePathFilename;

    wchar_t sysFolder[MAX_PATH];
    GetSystemDirectory(sysFolder, MAX_PATH);
    std::filesystem::path sysPath(sysFolder);

    auto dll = NtdllProxy::LoadLibraryExW_Ldr(L"version.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);

    if (dll == nullptr)
        return;

    auto o_GetFileVersionInfoSizeW = (PFN_GetFileVersionInfoSizeW) GetProcAddress(dll, "GetFileVersionInfoSizeW");
    auto o_GetFileVersionInfoW = (PFN_GetFileVersionInfoW) GetProcAddress(dll, "GetFileVersionInfoW");
    auto o_VerQueryValueW = (PFN_VerQueryValueW) GetProcAddress(dll, "VerQueryValueW");

    if (o_GetFileVersionInfoSizeW == nullptr || o_GetFileVersionInfoW == nullptr || o_VerQueryValueW == nullptr)
        return;

    DWORD handle = 0;
    DWORD versionSize = o_GetFileVersionInfoSizeW(Util::ExePath().c_str(), &handle);
    if (versionSize == 0)
        return;

    std::vector<BYTE> versionData(versionSize);
    if (!o_GetFileVersionInfoW(Util::ExePath().c_str(), handle, versionSize, versionData.data()))
        return;

    struct LANGANDCODEPAGE
    {
        WORD wLanguage;
        WORD wCodePage;
    }* lpTranslate;

    UINT cbTranslate = 0;
    if (!o_VerQueryValueW(versionData.data(), L"\\VarFileInfo\\Translation", (LPVOID*) &lpTranslate, &cbTranslate))
        return;

    auto QueryVersionString = [&](const wchar_t* name) -> std::wstring
    {
        std::wstring query = L"\\StringFileInfo\\" +
                             std::format(L"{:04x}{:04x}", lpTranslate[0].wLanguage, lpTranslate[0].wCodePage) + L"\\" +
                             name;

        LPWSTR value = nullptr;
        UINT size = 0;

        if (o_VerQueryValueW(versionData.data(), query.c_str(), reinterpret_cast<LPVOID*>(&value), &size) && value &&
            size > 0)
        {
            return value;
        }

        return {};
    };

    std::wstring productName = QueryVersionString(L"ProductName");
    std::wstring productVersion = QueryVersionString(L"ProductVersion");
    std::wstring fileVersion = QueryVersionString(L"FileVersion");
    std::wstring legalCopyright = QueryVersionString(L"LegalCopyright");
    std::wstring companyName = QueryVersionString(L"CompanyName");
    std::wstring fileDescription = QueryVersionString(L"FileDescription");

    if (!productName.empty())
    {
        State::Instance().gameName = wstring_to_string(productName);
    }

    if (!productVersion.empty())
    {
        State::Instance().gameVersion = wstring_to_string(productVersion);
    }
    else if (!fileVersion.empty())
    {
        State::Instance().gameVersion = wstring_to_string(fileVersion);
    }

    std::wstring productLower = ToLower(productName);
    std::wstring copyrightLower = ToLower(legalCopyright);
    std::wstring companyLower = ToLower(companyName);
    std::wstring descriptionLower = ToLower(fileDescription);
    std::wstring exeLower = ToLower(exePathFilenameW);

    bool hasUnityFiles =
        std::filesystem::exists(exeDir / L"UnityPlayer.dll") || std::filesystem::exists(exeDir / L"GameAssembly.dll");

    bool isUnity = hasUnityFiles || ContainsAny(productLower, { L"unity" }) ||
                   ContainsAny(companyLower, { L"unity", L"unity technologies" }) ||
                   ContainsAny(copyrightLower, { L"unity", L"unity technologies" }) ||
                   ContainsAny(descriptionLower, { L"unity" });

    if (isUnity)
    {
        State::Instance().gameEngine = GameEngineType::Unity;
        return;
    }

    bool hasUnrealShippingExePattern =
        exeLower.ends_with(L"-win64-shipping.exe") || exeLower.ends_with(L"-wingdk-shipping.exe") ||
        exeLower.ends_with(L"-windows-shipping.exe") || exeLower.ends_with(L"-win64-test.exe") ||
        exeLower.ends_with(L"-win64-debug.exe") || exeLower.ends_with(L"-windows-test.exe") ||
        exeLower.ends_with(L"-windows-debug.exe");

    bool hasUnrealBinariesStructure = HasUnrealBinariesParentStructure(exePath);

    bool isUnreal = ContainsAny(productLower, { L"unreal", L"unreal engine" }) ||
                    ContainsAny(companyLower, { L"epic games", L"epic games, inc." }) ||
                    ContainsAny(copyrightLower, { L"epic games", L"unreal", L"unreal engine" }) ||
                    ContainsAny(descriptionLower, { L"unreal", L"unreal engine" }) || hasUnrealShippingExePattern ||
                    hasUnrealBinariesStructure;

    if (isUnreal)
    {
        State::Instance().gameEngine = GameEngineType::Unreal;
        return;
    }
}

std::filesystem::path Util::DllPath()
{
    static std::filesystem::path dll;

    if (dll.empty())
    {
        wchar_t dllPath[MAX_PATH];
        GetModuleFileNameW(dllModule, dllPath, MAX_PATH);
        dll = std::filesystem::path(dllPath);

        LOG_INFO("{0}", wstring_to_string(dll.wstring()));
    }

    return dll;
}

std::optional<std::filesystem::path> Util::NvngxPath()
{
    // Checking _nvngx.dll / nvngx.dll location from registry based on DLSSTweaks
    // https://github.com/emoose/DLSSTweaks/blob/7ebf418c79670daad60a079c0e7b84096c6a7037/src/ProxyNvngx.cpp#L303
    LOG_INFO("trying to load nvngx from registry path!");

    HKEY regNGXCore;
    LSTATUS ls;
    std::optional<std::filesystem::path> result;

    ls = RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"System\\CurrentControlSet\\Services\\nvlddmkm\\NGXCore", 0, KEY_READ,
                       &regNGXCore);

    if (ls == ERROR_SUCCESS)
    {
        wchar_t regNGXCorePath[260] {};
        DWORD NGXCorePathSize = 260;

        ls = RegQueryValueExW(regNGXCore, L"NGXPath", nullptr, nullptr, (LPBYTE) regNGXCorePath, &NGXCorePathSize);

        if (ls == ERROR_SUCCESS)
        {
            auto path = std::filesystem::path(regNGXCorePath);
            LOG_INFO(L"nvngx registry path: {0}", path.wstring());
            return path;
        }
    }

    return result;
}

double Util::MillisecondsNow()
{
    static LARGE_INTEGER s_frequency;
    static BOOL s_use_qpc = QueryPerformanceFrequency(&s_frequency);
    double milliseconds = 0;

    if (s_use_qpc)
    {
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        milliseconds = double(1000.0 * now.QuadPart) / s_frequency.QuadPart;
    }
    else
    {
        milliseconds = double(GetTickCount64());
    }

    return milliseconds;
}

std::filesystem::path Util::ExePath()
{
    static std::filesystem::path exe;

    if (exe.empty())
    {
        wchar_t exePath[MAX_PATH];
        GetModuleFileNameW(nullptr, exePath, MAX_PATH);
        exe = std::filesystem::path(exePath);
    }

    return exe;
}

bool Util::IsDx9BridgeHost()
{
    static const bool host = _wcsicmp(ExePath().filename().c_str(), L"OptiScalerDx9Host.exe") == 0;
    return host;
}

// ReShade checks for "d3d12" in its own name so also accept d3d12-ReShade64.dll
std::filesystem::path Util::ReShadePath()
{
    auto dir = ExePath().parent_path();
    auto rsFile = dir / L"ReShade64.dll";

    if (!std::filesystem::exists(rsFile) && std::filesystem::exists(dir / L"d3d12-ReShade64.dll"))
        rsFile = dir / L"d3d12-ReShade64.dll";

    return rsFile;
}

static BOOL CALLBACK EnumWindowsCallback(HWND handle, LPARAM lParam)
{
    const auto isMainWindow = [handle]()
    { return GetWindow(handle, GW_OWNER) == nullptr && IsWindowVisible(handle) && handle != GetConsoleWindow(); };

    DWORD pID = 0;
    GetWindowThreadProcessId(handle, &pID);

    if (pID != processId || !isMainWindow() || handle == GetConsoleWindow())
        return TRUE;

    *reinterpret_cast<HWND*>(lParam) = handle;

    return FALSE;
}

HWND Util::GetProcessWindow()
{
    HWND hwnd = nullptr;
    EnumWindows(EnumWindowsCallback, reinterpret_cast<LPARAM>(&hwnd));

    if (hwnd == nullptr)
    {
        LOG_DEBUG("EnumWindows returned null using GetForegroundWindow()");
        hwnd = GetForegroundWindow();
    }

    return hwnd;
}

static inline std::string LogLastError()
{
    DWORD errorCode = GetLastError();
    LPWSTR errorBuffer = nullptr;
    FormatMessage(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, NULL,
                  errorCode, 0, (LPWSTR) &errorBuffer, 0, NULL);

    std::string result;

    if (errorBuffer)
    {
        std::wstring errMsg(errorBuffer);
        result =
            std::format("{} ({})", errorCode,
                        wstring_to_string(errMsg).erase(wstring_to_string(errMsg).find_last_not_of("\t\n\v\f\r ") + 1));
        LocalFree(errorBuffer);
    }
    else
    {
        result = std::format("Unknown error ({}).", errorCode);
    }

    return result;
}

bool Util::GetFileVersion(std::wstring dllPath, version_t* fileVersionOut, version_t* productVersionOut)
{
    // Step 1: Get the size of the version information
    DWORD handle = 0;
    DWORD versionSize = GetFileVersionInfoSizeW(dllPath.c_str(), &handle);

    if (versionSize == 0)
    {
        // LOG_ERROR("Failed to get version info size: {0:X}", LogLastError());
        return false;
    }

    // Step 2: Allocate buffer and get the version information
    std::vector<BYTE> versionInfo(versionSize);
    if (!GetFileVersionInfoW(dllPath.c_str(), handle, versionSize, versionInfo.data()))
    {
        // LOG_ERROR("Failed to get version info: {0:X}", LogLastError());
        return false;
    }

    // Step 3: Extract the version information
    VS_FIXEDFILEINFO* fileInfo = nullptr;
    UINT size = 0;
    if (!VerQueryValueW(versionInfo.data(), L"\\", reinterpret_cast<LPVOID*>(&fileInfo), &size))
    {
        // LOG_ERROR("Failed to query version value: {0:X}", LogLastError());
        return false;
    }

    if (fileInfo != nullptr && fileVersionOut != nullptr)
    {
        // Extract major, minor, build, and revision numbers from version information
        DWORD fileVersionMS = fileInfo->dwFileVersionMS;
        DWORD fileVersionLS = fileInfo->dwFileVersionLS;

        fileVersionOut->major = (fileVersionMS >> 16) & 0xffff;
        fileVersionOut->minor = (fileVersionMS >> 0) & 0xffff;
        fileVersionOut->patch = (fileVersionLS >> 16) & 0xffff;
        fileVersionOut->reserved = (fileVersionLS >> 0) & 0xffff;

        if (productVersionOut != nullptr)
        {
            DWORD productVersionMS = fileInfo->dwProductVersionMS;
            DWORD productVersionLS = fileInfo->dwProductVersionLS;

            productVersionOut->major = (productVersionMS >> 16) & 0xffff;
            productVersionOut->minor = (productVersionMS >> 0) & 0xffff;
            productVersionOut->patch = (productVersionLS >> 16) & 0xffff;
            productVersionOut->reserved = (productVersionLS >> 0) & 0xffff;
        }
    }
    else
    {
        LOG_ERROR("No version information found!");
        return false;
    }
    return true;
}

// ProductVersion string from the version resource, falling back to FileVersion
std::string Util::GetFileVersionString(std::wstring dllPath)
{
    DWORD handle = 0;
    DWORD versionSize = GetFileVersionInfoSizeW(dllPath.c_str(), &handle);
    if (versionSize == 0)
        return {};

    std::vector<BYTE> versionInfo(versionSize);
    if (!GetFileVersionInfoW(dllPath.c_str(), handle, versionSize, versionInfo.data()))
        return {};

    struct LANGANDCODEPAGE
    {
        WORD wLanguage;
        WORD wCodePage;
    }* lpTranslate = nullptr;

    UINT cbTranslate = 0;
    if (!VerQueryValueW(versionInfo.data(), L"\\VarFileInfo\\Translation", (LPVOID*) &lpTranslate, &cbTranslate) ||
        cbTranslate < sizeof(LANGANDCODEPAGE))
    {
        return {};
    }

    for (const wchar_t* name : { L"ProductVersion", L"FileVersion" })
    {
        std::wstring query = std::format(L"\\StringFileInfo\\{:04x}{:04x}\\{}", lpTranslate[0].wLanguage,
                                         lpTranslate[0].wCodePage, name);

        LPWSTR value = nullptr;
        UINT size = 0;

        if (VerQueryValueW(versionInfo.data(), query.c_str(), reinterpret_cast<LPVOID*>(&value), &size) && value &&
            size > 1)
        {
            return wstring_to_string(value);
        }
    }

    return {};
}

bool Util::IsSubpath(const std::filesystem::path& path, const std::filesystem::path& base)
{
    auto lowerPath = path.lexically_normal().wstring();
    auto lowerBase = base.lexically_normal().wstring();
    to_lower_in_place(lowerPath);
    to_lower_in_place(lowerBase);

    auto rel = std::filesystem::path(lowerPath).lexically_relative(lowerBase);
    if (rel.empty())
        return false;

    auto first = *rel.begin();
    return first != "." && first != "..";
}

std::optional<std::filesystem::path> Util::FindFilePath(const std::filesystem::path& startDir,
                                                        const std::filesystem::path& fileName,
                                                        bool includeStreamlineDirectory)
{
    std::filesystem::path optiPath(Config::Instance()->MainDllPath.value());
    optiPath /= L"streamline";
    auto normalizedStreamlinePath = optiPath.lexically_normal();

    const bool isDlssgOutput = State::Instance().activeFgOutput == FGOutput::DLSSG;
    // Daniel consumes these models through its indexed data binding. A generic
    // basename lookup must not offer them to the game's own NGX/Streamline SDK.
    const auto modDirectory = DllPath().parent_path();
    const auto managedDanielData = modDirectory / L"OptiScaler" / L"DanielMFG" / L"lemmylevni-data";
    const auto localDanielData = modDirectory / L"DanielMFG" / L"data";
    const auto legacyDanielData = optiPath.parent_path() / L"DanielMFG" / L"data";
    std::optional<std::vector<std::wstring>> indexedDanielModels;
    const auto isDanielData = [&](const std::filesystem::path& file) {
        if (IsSubpath(file, managedDanielData) || IsSubpath(file, localDanielData) || IsSubpath(file, legacyDanielData))
            return true;
        // Read current indexes once per search, only when a plausible SDK file is found.
        if (!indexedDanielModels) indexedDanielModels = DanielRuntime::IndexedModelPaths();
        return DanielRuntime::IsIndexedModelPath(file, *indexedDanielModels);
    };

    const auto isInstallerHistory = [](const std::filesystem::path& path) {
        for (const auto& component : path)
        {
            auto name = component.wstring();
            // The installer uses the same ASCII identifier in every locale.
            for (auto& letter : name)
            {
                if (letter >= L'A' && letter <= L'Z')
                    letter = static_cast<wchar_t>(letter - L'A' + L'a');
            }
            if (name == L"lemmylevni-h024-history")
                return true;
        }
        return false;
    };

    // 1) Direct check in startDir
    std::filesystem::path candidate = startDir / fileName;
    if (!isInstallerHistory(candidate) && std::filesystem::exists(candidate) &&
        std::filesystem::is_regular_file(candidate) && !isDanielData(candidate))
    {
        LOG_INFO(L"{} found at {}", fileName.wstring(), candidate.parent_path().wstring());
        return candidate;
    }

    // Helper lambda to perform a Breadth-First Search (shallowest files first)
    auto SearchDirectoryBFS = [&](const std::filesystem::path& root) -> std::optional<std::filesystem::path>
    {
        if (isInstallerHistory(root))
            return std::nullopt;

        std::queue<std::filesystem::path> directoriesToSearch;
        directoriesToSearch.push(root);

        while (!directoriesToSearch.empty())
        {
            std::filesystem::path currentDir = directoriesToSearch.front();
            directoriesToSearch.pop();

            std::error_code ec;
            auto dirIterator = std::filesystem::directory_iterator(
                currentDir, std::filesystem::directory_options::skip_permission_denied, ec);

            if (ec)
                continue;

            for (const auto& entry : dirIterator)
            {
                // The parent is eligible, so only the newly appended component can be history.
                if (entry.is_directory())
                {
                    if (!isInstallerHistory(entry.path().filename()))
                        directoriesToSearch.push(entry.path());
                }
                else if (const auto name = entry.path().filename(); name == fileName && !isInstallerHistory(name))
                {
                    auto normalizedPath = entry.path().lexically_normal();
                    if ((includeStreamlineDirectory || isDlssgOutput || !IsSubpath(normalizedPath, normalizedStreamlinePath)) &&
                        !isDanielData(entry.path()))
                    {
                        return entry.path();
                    }
                }
            }
        }
        return std::nullopt;
    };

    // 2) Breadth-First search under startDir
    if (auto foundPath = SearchDirectoryBFS(startDir))
    {
        LOG_INFO(L"{} found at {}", fileName.wstring(), foundPath.value().wstring());
        return foundPath;
    }

    // 3) Unreal-Engine/WinGDK fallback: check for Win64 or WinGDK in parent
    std::filesystem::path parent = startDir.parent_path().parent_path();
    uint32_t cnt = 0;
    for (const char* folder : { "Win64", "WinGDK", "Win64MasterMasterSteamPGO" })
    {
        if (std::filesystem::exists(parent / folder) && std::filesystem::is_directory(parent / folder))
        {
            // Move up two more levels from 'parent' to reach UE project root but one level for KCD2
            std::filesystem::path gameRoot;
            if (cnt < 2)
            {
                do
                {
                    // Check one below Win64, old UE games have binaries here
                    gameRoot = parent.parent_path();

                    if (std::filesystem::exists(gameRoot / "Binaries") &&
                        std::filesystem::is_directory(gameRoot / "Binaries"))
                    {
                        gameRoot = gameRoot.parent_path();
                        break;
                    }

                    // Check two below Win64, newer UE games have binaries here
                    gameRoot = gameRoot.parent_path();

                    if (std::filesystem::exists(gameRoot / "Binaries") &&
                        std::filesystem::is_directory(gameRoot / "Binaries"))
                    {
                        gameRoot = gameRoot.parent_path();
                        break;
                    }
                } while (false);
            }
            else
                gameRoot = parent.parent_path();

            // Run Breadth-First Search on the gameRoot fallback
            if (auto foundPath = SearchDirectoryBFS(gameRoot))
            {
                LOG_INFO(L"{} found at {}", fileName.wstring(), foundPath.value().wstring());
                return foundPath;
            }

            // If not found under this folder, break to avoid double-search
            break;
        }

        cnt++;
    }

    // 4) 1.1.7.1 (upstream ba1815fa, Phantom Blade Zero): for quirked games only, look under the
    // nearest Plugins folders of up to four ancestor directories, at most five levels deep.
    if (State::Instance().gameQuirks & GameQuirk::ExtendedSearch)
    {
        std::filesystem::path ancestor = startDir;
        for (uint32_t level = 0; level < 4 && !ancestor.empty(); ++level)
        {
            std::vector<std::filesystem::path> pluginRoots;
            std::error_code ec;
            if (std::filesystem::is_directory(ancestor, ec) && !ec)
            {
                std::filesystem::recursive_directory_iterator it(
                    ancestor, std::filesystem::directory_options::skip_permission_denied, ec);
                const std::filesystem::recursive_directory_iterator end;
                while (!ec && it != end)
                {
                    if (it.depth() >= 5)
                        it.disable_recursion_pending();
                    std::error_code entryEc;
                    if (it->is_directory(entryEc) && !entryEc && it->path().filename() == L"Plugins")
                    {
                        pluginRoots.push_back(it->path());
                        it.disable_recursion_pending();
                    }
                    it.increment(ec);
                }
            }
            for (const auto& pluginRoot : pluginRoots)
            {
                LOG_INFO(L"Extended search: searching at {}", pluginRoot.wstring());
                if (auto foundPath = SearchDirectoryBFS(pluginRoot))
                {
                    LOG_INFO(L"{} found by extended search at {}", fileName.wstring(), foundPath.value().wstring());
                    return foundPath;
                }
            }

            if (!pluginRoots.empty())
                break;
            const auto parentPath = ancestor.parent_path();
            if (parentPath == ancestor)
                break;
            ancestor = parentPath;
        }
    }

    // Not found anywhere
    return std::nullopt;
}

namespace
{
std::atomic_uint64_t displayCadenceEpoch {1};
struct DisplayCadenceCache
{
    std::mutex mutex;
    IDXGISwapChain* owner=nullptr;
    HWND window=nullptr;
    HMONITOR monitor=nullptr;
    uint64_t epoch=0, checked=0;
    std::optional<Util::DisplayCadence> value;
} displayCadenceCache;
}

void Util::InvalidateDisplayCadence() { ++displayCadenceEpoch; }

std::optional<Util::DisplayCadence> Util::GetActiveDisplayCadence(IDXGISwapChain* swapchain, HWND hwnd)
{
    if (!swapchain || !hwnd || GetSystemMetrics(SM_REMOTESESSION)) return {};
    IDXGIOutput* output=nullptr;
    if (FAILED(swapchain->GetContainingOutput(&output)) || !output) return {};
    DXGI_OUTPUT_DESC desc {};
    const auto described=output->GetDesc(&desc);
    IDXGIAdapter* adapter=nullptr;
    DXGI_ADAPTER_DESC adapterDesc {};
    const bool adapterKnown=SUCCEEDED(output->GetParent(IID_PPV_ARGS(&adapter))) && adapter &&
                            SUCCEEDED(adapter->GetDesc(&adapterDesc));
    if (adapter) adapter->Release();
    output->Release();
    if (FAILED(described) || !desc.AttachedToDesktop || !desc.Monitor ||
        desc.Monitor!=MonitorFromWindow(hwnd,MONITOR_DEFAULTTONULL) || !adapterKnown) return {};
    const auto epoch=displayCadenceEpoch.load();
    const auto now=GetTickCount64();
    {
        std::scoped_lock lock(displayCadenceCache.mutex);
        const auto& c=displayCadenceCache;
        if (c.owner==swapchain && c.window==hwnd && c.monitor==desc.Monitor && c.epoch==epoch && now-c.checked<2000)
            return c.value;
    }
    // No metadata lock spans COM or display configuration calls. Cache unknown too.
    std::optional<DisplayCadence> value;
    OSVERSIONINFOW os {}; os.dwOSVersionInfoSize=sizeof(os);
    UINT32 flags=QDC_ONLY_ACTIVE_PATHS | QDC_VIRTUAL_MODE_AWARE;
    if (GetRealWindowsVersion(os) && os.dwBuildNumber>=22000) flags|=0x40; // QDC_VIRTUAL_REFRESH_RATE_AWARE
    for (unsigned retry=0;retry<3;++retry)
    {
        UINT32 pathCount=0,modeCount=0;
        if (GetDisplayConfigBufferSizes(flags,&pathCount,&modeCount)!=ERROR_SUCCESS || pathCount>128 || modeCount>512) break;
        std::vector<DISPLAYCONFIG_PATH_INFO> paths(pathCount);
        std::vector<DISPLAYCONFIG_MODE_INFO> modes(modeCount);
        auto result=QueryDisplayConfig(flags,&pathCount,paths.data(),&modeCount,modes.data(),nullptr);
        if (result==ERROR_INSUFFICIENT_BUFFER) continue;
        if (result!=ERROR_SUCCESS) break;
        unsigned matches=0;
        for (UINT32 n=0;n<pathCount;++n)
        {
            const auto& path=paths[n];
            DISPLAYCONFIG_SOURCE_DEVICE_NAME source {};
            source.header.type=DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME;
            source.header.size=sizeof(source);
            source.header.adapterId=path.sourceInfo.adapterId;
            source.header.id=path.sourceInfo.id;
            if (DisplayConfigGetDeviceInfo(&source.header)!=ERROR_SUCCESS ||
                _wcsicmp(source.viewGdiDeviceName,desc.DeviceName)!=0) continue;
            ++matches; // clones are ambiguous even when one target is being removed
            const auto& target=path.targetInfo;
            const auto idx=(path.flags & DISPLAYCONFIG_PATH_SUPPORT_VIRTUAL_MODE)
                ? target.targetModeInfoIdx : target.modeInfoIdx;
            if (!target.targetAvailable || !(path.flags & DISPLAYCONFIG_PATH_ACTIVE) || idx>=modeCount ||
                target.adapterId.LowPart!=adapterDesc.AdapterLuid.LowPart ||
                target.adapterId.HighPart!=adapterDesc.AdapterLuid.HighPart) continue;
            const auto& mode=modes[idx];
            if (mode.infoType!=DISPLAYCONFIG_MODE_INFO_TYPE_TARGET || mode.id!=target.id ||
                mode.adapterId.LowPart!=target.adapterId.LowPart || mode.adapterId.HighPart!=target.adapterId.HighPart) continue;
            const auto signal=mode.targetMode.targetVideoSignalInfo.vSyncFreq;
            const auto rate=target.refreshRate;
            if (!signal.Numerator || !signal.Denominator || !rate.Numerator || !rate.Denominator ||
                uint64_t(signal.Numerator)*rate.Denominator!=uint64_t(rate.Numerator)*signal.Denominator) continue;
            const auto divisor=std::gcd(signal.Numerator,signal.Denominator);
            value=DisplayCadence{{target.adapterId.LowPart,target.adapterId.HighPart},target.id,
                                 signal.Numerator/divisor,signal.Denominator/divisor,false};
        }
        if (matches!=1) value.reset();
        break;
    }
    {
        std::scoped_lock lock(displayCadenceCache.mutex);
        if (epoch!=displayCadenceEpoch.load()) return {};
        auto& c=displayCadenceCache;
        c.owner=swapchain;c.window=hwnd;c.monitor=desc.Monitor;c.epoch=epoch;c.checked=now;c.value=value;
    }
    return value;
}

int Util::GetActiveRefreshRate(HWND hwnd)
{
    // Step 1: Get monitor handle
    HMONITOR hMon = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);
    if (!hMon)
        return 0;

    // Step 2: Get monitor device name
    MONITORINFOEXW mi = {};
    mi.cbSize = sizeof(mi);

    if (!GetMonitorInfoW(hMon, &mi))
        return 0;

    // Step 3: Query active display mode
    DEVMODEW dm = {};
    dm.dmSize = sizeof(dm);

    // Use ENUM_CURRENT_SETTINGS to get ACTUAL active mode
    if (!EnumDisplaySettingsW(mi.szDevice, ENUM_CURRENT_SETTINGS, &dm))
        return 0;

    // Note: dmDisplayFrequency may contain 0 or 1 for "unspecified" in rare driver cases.
    return dm.dmDisplayFrequency;
}

Util::MonitorInfo Util::GetMonitorInfoForWindow(HWND hwnd)
{
    MonitorInfo out {};
    out.handle = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);

    MONITORINFOEXW mi {};
    mi.cbSize = sizeof(mi);
    if (GetMonitorInfoW(out.handle, &mi))
    {
        out.x = mi.rcMonitor.left;
        out.y = mi.rcMonitor.top;
        out.width = mi.rcMonitor.right - mi.rcMonitor.left;
        out.height = mi.rcMonitor.bottom - mi.rcMonitor.top;
        out.monitorRect = mi.rcMonitor;
        out.workRect = mi.rcWork;

        wchar_t bufName[32];
        std::wcsncpy(bufName, mi.szDevice, _countof(bufName) - 1);
        bufName[_countof(bufName) - 1] = L'\0';
        out.name = std::wstring(bufName);
    }
    return out;
}

Util::MonitorInfo Util::GetMonitorInfoForOutput(IDXGIOutput* pOutput)
{
    MonitorInfo out {};

    DXGI_OUTPUT_DESC desc {};
    pOutput->GetDesc(&desc);

    out.handle = desc.Monitor;

    MONITORINFOEXW mi {};
    mi.cbSize = sizeof(mi);
    if (GetMonitorInfoW(out.handle, &mi))
    {
        out.x = mi.rcMonitor.left;
        out.y = mi.rcMonitor.top;
        out.width = mi.rcMonitor.right - mi.rcMonitor.left;
        out.height = mi.rcMonitor.bottom - mi.rcMonitor.top;
        out.monitorRect = mi.rcMonitor;
        out.workRect = mi.rcWork;

        wchar_t bufName[32];
        std::wcsncpy(bufName, mi.szDevice, _countof(bufName) - 1);
        bufName[_countof(bufName) - 1] = L'\0';
        out.name = std::wstring(bufName);
    }
    return out;
}

bool Util::CheckForRealObject(std::string functionName, IUnknown* pObject, IUnknown** ppRealObject)
{
    // Need to check if this is necessary

    if (streamlineRiid.Data1 == 0)
    {
        auto iidResult = IIDFromString(L"{ADEC44E2-61F0-45C3-AD9F-1B37379284FF}", &streamlineRiid);

        if (iidResult != S_OK)
            return false;
    }

    auto qResult = pObject->QueryInterface(streamlineRiid, (void**) ppRealObject);

    if (qResult == S_OK && *ppRealObject != nullptr)
    {
        LOG_INFO("{} Streamline proxy found!", functionName);
        (*ppRealObject)->Release();
        return true;
    }

    return false;
}

void Util::GetDeviceRemovedReason(ID3D11Device* pDevice)
{
    auto reason = LmvEvidence::HResult(LmvEvidence::Site::DeviceReason11, [&] { return pDevice->GetDeviceRemovedReason(); }, LmvEvidence::Object(pDevice));

    switch (reason)
    {
    case DXGI_ERROR_DEVICE_HUNG:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DEVICE_HUNG");
        break;

    case DXGI_ERROR_DEVICE_RESET:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DEVICE_RESET");
        break;

    case DXGI_ERROR_DRIVER_INTERNAL_ERROR:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DRIVER_INTERNAL_ERROR");
        break;

    case DXGI_ERROR_INVALID_CALL:
        LOG_ERROR("Device removed reason: DXGI_ERROR_INVALID_CALL");
        break;

    case E_OUTOFMEMORY:
        LOG_ERROR("Device removed reason: E_OUTOFMEMORY");
        break;

    case E_FAIL:
        LOG_ERROR("Device removed reason: E_FAIL");
        break;

    default:
        LOG_ERROR("Device removed reason: Unknown ({:X})", reason);
    }
}

void Util::EnableDredBeforeDeviceCreation()
{
    if (!Config::Instance()->Dx12CrashDiagnostics.value_or_default())
        return;

    Microsoft::WRL::ComPtr<ID3D12DeviceRemovedExtendedDataSettings> dred;
    const auto getDebugInterface = D3d12Proxy::Module() == nullptr
                                       ? &D3D12GetDebugInterface
                                       : D3d12Proxy::D3D12GetDebugInterface_();
    const HRESULT result = getDebugInterface ? getDebugInterface(IID_PPV_ARGS(&dred)) : E_NOINTERFACE;
    if (SUCCEEDED(result) && dred)
    {
        dred->SetAutoBreadcrumbsEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON);
        dred->SetPageFaultEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON);
    }
    // Probing adapters can create many devices. Do not flood the failure log.
    static std::atomic<unsigned> reports { 0 };
    if (reports.fetch_add(1, std::memory_order_relaxed) < 4)
    {
        if (SUCCEEDED(result) && dred)
            LOG_INFO("DRED enabled before D3D12 device creation");
        else
            LOG_WARN("DRED configuration unavailable: {:X}", (UINT) result);
    }
}

void Util::GetDeviceRemovedReason(ID3D12Device* pDevice)
{
    if (!pDevice)
        return;
    auto reason = LmvEvidence::HResult(LmvEvidence::Site::DeviceReason12, [&] { return pDevice->GetDeviceRemovedReason(); }, LmvEvidence::Object(pDevice));

    switch (reason)
    {
    case DXGI_ERROR_DEVICE_HUNG:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DEVICE_HUNG");
        break;

    case DXGI_ERROR_DEVICE_RESET:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DEVICE_RESET");
        break;

    case DXGI_ERROR_DRIVER_INTERNAL_ERROR:
        LOG_ERROR("Device removed reason: DXGI_ERROR_DRIVER_INTERNAL_ERROR");
        break;

    case DXGI_ERROR_INVALID_CALL:
        LOG_ERROR("Device removed reason: DXGI_ERROR_INVALID_CALL");
        break;

    case E_OUTOFMEMORY:
        LOG_ERROR("Device removed reason: E_OUTOFMEMORY");
        break;

    case E_FAIL:
        LOG_ERROR("Device removed reason: E_FAIL");
        break;

    default:
        LOG_ERROR("Device removed reason: Unknown ({:X})", (UINT) reason);
    }

    // DRED (only filled when Dx12CrashDiagnostics was on at device creation): the last GPU operations per command
    // list and the faulting address. Logged as numbers; nothing is interpreted here.
    if (FAILED(reason))
    {
        Microsoft::WRL::ComPtr<ID3D12DeviceRemovedExtendedData> dred;
        if (SUCCEEDED(pDevice->QueryInterface(IID_PPV_ARGS(&dred))) && dred)
        {
            D3D12_DRED_AUTO_BREADCRUMBS_OUTPUT crumbs {};
            if (SUCCEEDED(dred->GetAutoBreadcrumbsOutput(&crumbs)))
            {
                int lists = 0;
                for (auto node = crumbs.pHeadAutoBreadcrumbNode; node && lists < 32; node = node->pNext, ++lists)
                {
                    const UINT done = node->pLastBreadcrumbValue ? *node->pLastBreadcrumbValue : 0;
                    if (done >= node->BreadcrumbCount)
                        continue; // this list finished
                    std::string ops;
                    // DRED stores at most 64 Ki operations in a ring even when the absolute counter is larger.
                    // Use wide bounds so a counter near UINT_MAX cannot wrap the diagnostic loop.
                    constexpr uint64_t historySize = 65536;
                    const uint64_t retainedBegin = node->BreadcrumbCount > historySize
                                                       ? uint64_t(node->BreadcrumbCount) - historySize
                                                       : 0;
                    const uint64_t begin = std::max<uint64_t>(done > 4 ? uint64_t(done) - 4 : 0, retainedBegin);
                    const uint64_t end = std::min<uint64_t>(node->BreadcrumbCount, uint64_t(done) + 3);
                    if (node->pCommandHistory)
                        for (uint64_t i = begin; i < end; ++i)
                            ops += (i == done ? " >" : " ") +
                                   std::to_string((int) node->pCommandHistory[i % historySize]);
                    LOG_ERROR("DRED list '{}' queue '{}' stopped at {}/{} ops:{}",
                              node->pCommandListDebugNameA ? node->pCommandListDebugNameA : "?",
                              node->pCommandQueueDebugNameA ? node->pCommandQueueDebugNameA : "?", done,
                              node->BreadcrumbCount, ops);
                }
            }
            D3D12_DRED_PAGE_FAULT_OUTPUT fault {};
            if (SUCCEEDED(dred->GetPageFaultAllocationOutput(&fault)) && fault.PageFaultVA)
            {
                LOG_ERROR("DRED page fault VA {:X}", (unsigned long long) fault.PageFaultVA);
                int n = 0;
                for (auto a = fault.pHeadExistingAllocationNode; a && n < 8; a = a->pNext, ++n)
                    LOG_ERROR("DRED existing allocation '{}' type {}", a->ObjectNameA ? a->ObjectNameA : "?",
                              (int) a->AllocationType);
                n = 0;
                for (auto a = fault.pHeadRecentFreedAllocationNode; a && n < 8; a = a->pNext, ++n)
                    LOG_ERROR("DRED freed allocation '{}' type {}", a->ObjectNameA ? a->ObjectNameA : "?",
                              (int) a->AllocationType);
            }
        }
    }
}

bool Util::MfgUnlockerOwnsProvider()
{
    // The plugin can already be loaded by another ASI loader. Never apply
    // our byte patches over its model/shader port, regardless of our INI.
    if (KernelBaseProxy::GetModuleHandleW_()(L"MFGUnlocker.asi") != nullptr)
        return true;

    if (!Config::Instance()->LoadAsiPlugins.value_or_default() || !Config::Instance()->LoadMfgUnlocker.value_or_default())
        return false;

    // Ordinary startup loads the provider before LoadAsiPlugins. Reserve
    // its pristine bytes for the configured plugin as well as a loaded one.
    // A failed plugin load leaves the stock provider and its real limits.
    auto pluginPath = std::filesystem::path(Config::Instance()->PluginPath.value_or(L"plugins"));
    if (pluginPath.is_relative())
        pluginPath = Util::DllPath().parent_path() / pluginPath;

    std::error_code error;
    return std::filesystem::is_regular_file(pluginPath / L"MFGUnlocker.asi", error);
}

void Util::LoadProxyLibrary(const std::wstring& name, const std::wstring& optiPath, const std::wstring& overridePath,
                            HMODULE* memoryModule, HMODULE* loadedModule)
{
    HMODULE result = nullptr;

    result = KernelBaseProxy::GetModuleHandleW_()(name.c_str());
    if (result != nullptr && result != dllModule)
    {
        LOG_INFO("{} already loaded at memory: {:X}", wstring_to_string(name), (size_t) result);
        *memoryModule = result;
    }
    result = nullptr;

    if (overridePath.size() > 0)
    {
        auto path = std::filesystem::path(overridePath);

        if (std::filesystem::exists(path))
        {
            if (std::filesystem::is_directory(path))
                path = path / name;

            result = NtdllProxy::LoadLibraryExW_Ldr(path.c_str(), NULL, NULL);

            if (result != nullptr && result != dllModule)
            {
                LOG_INFO("{} loaded from override path: {}", wstring_to_string(name), path.string());
                *loadedModule = result;
            }
        }
    }

    if (optiPath.size() > 0 && *loadedModule == nullptr)
    {
        auto path = std::filesystem::path(optiPath);

        if (std::filesystem::exists(path))
        {
            if (std::filesystem::is_directory(path))
                path = path / name;

            result = NtdllProxy::LoadLibraryExW_Ldr(path.c_str(), NULL, NULL);

            if (result != nullptr && result != dllModule)
            {
                LOG_INFO("{} loaded from Opti dll path: {}", wstring_to_string(name), path.string());
                *loadedModule = result;
            }
        }
    }

    if (*loadedModule == nullptr)
    {
        result = NtdllProxy::LoadLibraryExW_Ldr(name.c_str(), NULL, NULL);
        if (result != nullptr && result != dllModule)
        {
            LOG_INFO("{} loaded from system path", wstring_to_string(name));
            *loadedModule = result;
        }
    }

    if (*loadedModule == nullptr)
        LOG_WARN("Can't find {}, returning nullptr!", wstring_to_string(name));
}

void Util::PreloadMfgUnlockerProviders()
{
    auto* config = Config::Instance();
    if (config->FGOutput.value_or_default() != FGOutput::XeFG || !MfgUnlockerOwnsProvider())
        return;

    // MFGUnlocker 1.7 selects one complete SDK pair on its first discovery.
    // Make the same modules our proxies will use visible before loading the ASI,
    // even when a game has already loaded an older pair. Loading alone does not
    // call an SDK entry point, patch the providers, or confirm ASI readiness.
    const auto& optiPath = config->MainDllPath.value();
    HMODULE memoryModule = nullptr;
    HMODULE fgModule = nullptr;
    HMODULE llModule = nullptr;
    LoadProxyLibrary(L"libxell.dll", optiPath, config->XeLLLibrary.value_or(L""), &memoryModule, &llModule);
    memoryModule = nullptr;
    LoadProxyLibrary(L"libxess_fg.dll", optiPath, config->XeFGLibrary.value_or(L""), &memoryModule, &fgModule);

    if (fgModule != nullptr && llModule != nullptr)
        LOG_INFO("Preloaded XeFG/XeLL modules for MFGUnlocker.asi: FG={}, XeLL={}",
                 wstring_to_string(ModulePath(fgModule).wstring()), wstring_to_string(ModulePath(llModule).wstring()));
    else
        LOG_WARN("MFGUnlocker.asi provider preload incomplete: XeFG={}, XeLL={}",
                 fgModule != nullptr, llModule != nullptr);
}

std::map<Util::Luid, std::filesystem::path> Util::GetDriverStore()
{
    std::map<Util::Luid, std::filesystem::path> result;

    // Load D3DKMT functions dynamically
    bool libraryLoaded = false;
    HMODULE hGdi32 = KernelBaseProxy::GetModuleHandleW_()(L"Gdi32.dll");

    if (hGdi32 == nullptr)
    {
        hGdi32 = NtdllProxy::LoadLibraryExW_Ldr(L"Gdi32.dll", NULL, 0);
        libraryLoaded = hGdi32 != nullptr;
    }

    if (hGdi32 == nullptr)
    {
        LOG_ERROR("Failed to load Gdi32.dll");
        return result;
    }

    do
    {
        auto o_D3DKMTEnumAdapters =
            (PFN_D3DKMTEnumAdapters) KernelBaseProxy::GetProcAddress_()(hGdi32, "D3DKMTEnumAdapters");
        auto o_D3DKMTQueryAdapterInfo =
            (PFN_D3DKMTQueryAdapterInfo) KernelBaseProxy::GetProcAddress_()(hGdi32, "D3DKMTQueryAdapterInfo");
        auto o_D3DKMTCloseAdapter =
            (PFN_D3DKMTCloseAdapter) KernelBaseProxy::GetProcAddress_()(hGdi32, "D3DKMTCloseAdapter");

        if (o_D3DKMTEnumAdapters == nullptr || o_D3DKMTQueryAdapterInfo == nullptr || o_D3DKMTCloseAdapter == nullptr)
        {
            LOG_ERROR("Failed to resolve D3DKMT functions");
            break;
        }

        D3DKMT_UMDFILENAMEINFO umdFileInfo = {};
        D3DKMT_QUERYADAPTERINFO queryAdapterInfo = {};

        queryAdapterInfo.Type = KMTQAITYPE_UMDRIVERNAME;
        queryAdapterInfo.pPrivateDriverData = &umdFileInfo;
        queryAdapterInfo.PrivateDriverDataSize = sizeof(umdFileInfo);

        D3DKMT_ENUMADAPTERS enumAdapters = {};

        // Query the number of adapters first
        if (o_D3DKMTEnumAdapters(&enumAdapters) != 0)
        {
            LOG_ERROR("Failed to enumerate adapters.");
            break;
        }

        // If there are any adapters, the first one should be in the list
        if (enumAdapters.NumAdapters > 0)
        {
            for (size_t i = 0; i < enumAdapters.NumAdapters; i++)
            {
                D3DKMT_ADAPTERINFO adapter = enumAdapters.Adapters[i];
                queryAdapterInfo.hAdapter = adapter.hAdapter;

                auto hr = o_D3DKMTQueryAdapterInfo(&queryAdapterInfo);

                if (hr != 0)
                    LOG_WARN("Failed to query adapter info {:X}", hr);
                else
                {
                    Util::Luid luid(adapter.AdapterLuid.LowPart, adapter.AdapterLuid.HighPart);
                    result.emplace(std::move(luid), std::filesystem::path(umdFileInfo.UmdFileName).parent_path());
                }

                D3DKMT_CLOSEADAPTER closeAdapter = {};
                closeAdapter.hAdapter = adapter.hAdapter;
                auto closeResult = o_D3DKMTCloseAdapter(&closeAdapter);
                if (closeResult != 0)
                    LOG_ERROR("D3DKMTCloseAdapter error: {:X}", closeResult);
            }
        }
        else
        {
            LOG_ERROR("No adapters found.");
            break;
        }

    } while (false);

    if (libraryLoaded)
        NtdllProxy::FreeLibrary_Ldr(hGdi32);

    return result;
}

uint64_t Util::GetTimestamp()
{
    FILETIME fileTime;
    GetSystemTimePreciseAsFileTime(&fileTime);

    uint64_t time = (static_cast<uint64_t>(fileTime.dwHighDateTime) << 32) | fileTime.dwLowDateTime;

    return time * 100;
}

void Util::SetFlagEnvVar(const wchar_t* name, bool enabled)
{
    const wchar_t* crtValue = enabled ? L"1" : L"";
    _wputenv_s(name, crtValue);
    SetEnvironmentVariableW(name, enabled ? L"1" : nullptr);

    if (auto ucrt = GetModuleHandleW(L"ucrtbase.dll"))
    {
        if (auto ucrtPutenv = reinterpret_cast<decltype(&_wputenv_s)>(GetProcAddress(ucrt, "_wputenv_s")))
            ucrtPutenv(name, crtValue);
    }
}

bool Util::IsOverlaySwapchain(HWND hwnd, UINT width, UINT height)
{
    RECT rect {};
    bool windowSize = false;
    if ((width == 0 || height == 0) && hwnd != nullptr && GetClientRect(hwnd, &rect))
    {
        windowSize = true;
        if (width == 0)
            width = static_cast<UINT>(rect.right - rect.left);
        if (height == 0)
            height = static_cast<UINT>(rect.bottom - rect.top);
    }
    const bool overlay = Lemmylevni::Overlay::TinySwapchain(width, height);
    if (overlay && windowSize)
        LOG_INFO("0 sized swapchain uses window size {}x{}, treating it as overlay", width, height);
    return overlay;
}
