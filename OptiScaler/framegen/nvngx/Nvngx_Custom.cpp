#include "pch.h"
#include "Nvngx_Custom.h"

#include <proxies/Ntdll_Proxy.h>

#include <fstream>
#include <string_view>

namespace CustomFg
{
std::filesystem::path Root()
{
    return std::filesystem::path(Config::Instance()->MainDllPath.value()) / L"custom";
}

// True when the dll's export table names NVSDK_NGX_D3D12_Init or NVSDK_NGX_VULKAN_Init. Read from the file, the dll
// isn't loaded: a provider's own dependencies (libxell.dll, libxess_fg.dll ...) can sort before it in the folder.
static bool ExportsNgxInit(const std::filesystem::path& path)
{
    std::error_code sizeError;
    const auto size = std::filesystem::file_size(path, sizeError);
    if (sizeError || size > 256ull * 1024 * 1024) // read once at startup; a model blob is not a provider dll
        return false;

    std::ifstream file(path, std::ios::binary);
    if (!file)
        return false;

    std::vector<char> data((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
    auto read32 = [&](size_t at) -> uint32_t
    { return at + 4 <= data.size() ? *reinterpret_cast<const uint32_t*>(data.data() + at) : 0; };
    auto read16 = [&](size_t at) -> uint16_t
    { return at + 2 <= data.size() ? *reinterpret_cast<const uint16_t*>(data.data() + at) : 0; };

    if (data.size() < 0x40 || read16(0) != 0x5A4D)
        return false;

    const size_t pe = read32(0x3C);
    if (read32(pe) != 0x00004550)
        return false;

    const size_t sections = read16(pe + 6);
    const size_t optSize = read16(pe + 20);
    const size_t opt = pe + 24;
    const uint16_t magic = read16(opt);
    const size_t dirs = opt + (magic == 0x20B ? 112 : 96);
    const uint32_t exportRva = read32(dirs);
    if (exportRva == 0)
        return false;

    const size_t sectionTable = opt + optSize;
    auto toOffset = [&](uint32_t rva) -> size_t
    {
        for (size_t i = 0; i < sections && i < 96; i++)
        {
            const size_t sec = sectionTable + i * 40;
            const uint32_t va = read32(sec + 12), rawSize = read32(sec + 16), raw = read32(sec + 20);
            const uint32_t size = (std::max)(read32(sec + 8), rawSize);
            if (rva >= va && rva < va + size)
                return (size_t) raw + (rva - va);
        }
        return 0;
    };

    const size_t exp = toOffset(exportRva);
    if (exp == 0)
        return false;

    const uint32_t count = read32(exp + 24);
    const size_t names = toOffset(read32(exp + 32));
    if (names == 0)
        return false;

    for (uint32_t i = 0; i < count && i < 65536; i++)
    {
        const size_t at = toOffset(read32(names + i * 4));
        if (at == 0 || at >= data.size())
            continue;

        const std::string_view exportName(data.data() + at, strnlen(data.data() + at, data.size() - at));
        if (exportName == "NVSDK_NGX_D3D12_Init" || exportName == "NVSDK_NGX_VULKAN_Init")
            return true;
    }

    return false;
}

std::filesystem::path DllPath(const std::string& name)
{
    if (name.empty() || name.find_first_of("/\\:") != std::string::npos || name == "." || name == "..")
        return {};

    const auto folder = Root() / string_to_wstring(name) / L"dlssg";
    std::error_code error;

    if (std::filesystem::exists(folder / L"nvngx_dlssg.dll", error))
        return folder / L"nvngx_dlssg.dll";

    // MFG Unlocker OptiScaler 1.7.1 (ngxprov.1): the first dll exporting the NGX init is the provider, else the first
    std::filesystem::path first;
    for (auto& entry : std::filesystem::directory_iterator(folder, error))
    {
        if (_wcsicmp(entry.path().extension().c_str(), L".dll") != 0)
            continue;

        if (ExportsNgxInit(entry.path()))
            return entry.path();

        if (first.empty())
            first = entry.path();
    }

    return first;
}

const std::vector<std::string>& Names()
{
    static const auto names = []
    {
        std::vector<std::string> found;
        std::error_code error;

        for (auto& entry : std::filesystem::directory_iterator(Root(), error))
        {
            auto name = wstring_to_string(entry.path().filename().wstring());

            if (!DllPath(name).empty())
                found.push_back(name);
        }

        return found;
    }();

    return names;
}

bool Has(const std::string& name)
{
    for (auto& n : Names())
        if (_stricmp(n.c_str(), name.c_str()) == 0)
            return true;

    return false;
}
} // namespace CustomFg

void Nvngx_Custom::LoadLibraries()
{
    const auto path = CustomFg::DllPath(_name);

    // The altered search path lets the dll find the files it ships next to itself
    dll = path.empty() ? nullptr : NtdllProxy::LoadLibraryExW_Ldr(path.c_str(), NULL, LOAD_WITH_ALTERED_SEARCH_PATH);

    if (dll == nullptr)
    {
        const auto loadError = GetLastError();
        LOG_ERROR("Custom DLSSG {}: no dll could be loaded from {} (dll {}, error {}{})", _name,
                  wstring_to_string((CustomFg::Root() / string_to_wstring(_name) / L"dlssg").wstring()),
                  wstring_to_string(path.filename().wstring()), loadError,
                  loadError == 1114 ? ": the dll refused to load" : "");
        return;
    }

    _DLSSG_D3D12_Init = (PFN_D3D12_Init) GetProcAddress(dll, "NVSDK_NGX_D3D12_Init");
    _DLSSG_D3D12_Init_Ext = (PFN_D3D12_Init_Ext) GetProcAddress(dll, "NVSDK_NGX_D3D12_Init_Ext");
    _DLSSG_D3D12_Shutdown = (PFN_D3D12_Shutdown) GetProcAddress(dll, "NVSDK_NGX_D3D12_Shutdown");
    _DLSSG_D3D12_Shutdown1 = (PFN_D3D12_Shutdown1) GetProcAddress(dll, "NVSDK_NGX_D3D12_Shutdown1");
    _DLSSG_D3D12_GetScratchBufferSize =
        (PFN_D3D12_GetScratchBufferSize) GetProcAddress(dll, "NVSDK_NGX_D3D12_GetScratchBufferSize");
    _DLSSG_D3D12_CreateFeature = (PFN_D3D12_CreateFeature) GetProcAddress(dll, "NVSDK_NGX_D3D12_CreateFeature");
    _DLSSG_D3D12_ReleaseFeature = (PFN_D3D12_ReleaseFeature) GetProcAddress(dll, "NVSDK_NGX_D3D12_ReleaseFeature");
    _DLSSG_D3D12_GetFeatureRequirements =
        (PFN_D3D12_GetFeatureRequirements) GetProcAddress(dll, "NVSDK_NGX_D3D12_GetFeatureRequirements");
    _DLSSG_D3D12_EvaluateFeature = (PFN_D3D12_EvaluateFeature) GetProcAddress(dll, "NVSDK_NGX_D3D12_EvaluateFeature");
    _DLSSG_D3D12_PopulateParameters_Impl =
        (PFN_D3D12_PopulateParameters_Impl) GetProcAddress(dll, "NVSDK_NGX_D3D12_PopulateParameters_Impl");

    _DLSSG_VULKAN_Init = (PFN_VULKAN_Init) GetProcAddress(dll, "NVSDK_NGX_VULKAN_Init");
    _DLSSG_VULKAN_Init_Ext = (PFN_VULKAN_Init_Ext) GetProcAddress(dll, "NVSDK_NGX_VULKAN_Init_Ext");
    _DLSSG_VULKAN_Init_Ext2 = (PFN_VULKAN_Init_Ext2) GetProcAddress(dll, "NVSDK_NGX_VULKAN_Init_Ext2");
    _DLSSG_VULKAN_Shutdown = (PFN_VULKAN_Shutdown) GetProcAddress(dll, "NVSDK_NGX_VULKAN_Shutdown");
    _DLSSG_VULKAN_Shutdown1 = (PFN_VULKAN_Shutdown1) GetProcAddress(dll, "NVSDK_NGX_VULKAN_Shutdown1");
    _DLSSG_VULKAN_GetScratchBufferSize =
        (PFN_VULKAN_GetScratchBufferSize) GetProcAddress(dll, "NVSDK_NGX_VULKAN_GetScratchBufferSize");
    _DLSSG_VULKAN_CreateFeature = (PFN_VULKAN_CreateFeature) GetProcAddress(dll, "NVSDK_NGX_VULKAN_CreateFeature");
    _DLSSG_VULKAN_CreateFeature1 = (PFN_VULKAN_CreateFeature1) GetProcAddress(dll, "NVSDK_NGX_VULKAN_CreateFeature1");
    _DLSSG_VULKAN_ReleaseFeature = (PFN_VULKAN_ReleaseFeature) GetProcAddress(dll, "NVSDK_NGX_VULKAN_ReleaseFeature");
    _DLSSG_VULKAN_GetFeatureRequirements =
        (PFN_VULKAN_GetFeatureRequirements) GetProcAddress(dll, "NVSDK_NGX_VULKAN_GetFeatureRequirements");
    _DLSSG_VULKAN_EvaluateFeature = (PFN_VULKAN_EvaluateFeature) GetProcAddress(dll, "NVSDK_NGX_VULKAN_EvaluateFeature");
    _DLSSG_VULKAN_PopulateParameters_Impl =
        (PFN_VULKAN_PopulateParameters_Impl) GetProcAddress(dll, "NVSDK_NGX_VULKAN_PopulateParameters_Impl");

    // The capacity is asked after the provider's own Init succeeded (Nvngx_DllProxy::OnInitResult),
    // not here: a third party dll isn't called before it has been initialised.
    LOG_INFO("Custom DLSSG {} loaded from {} (D3D12: {}, Vulkan: {})", _name, wstring_to_string(path.wstring()),
             isDx12Available(), isVulkanAvailable());
}
