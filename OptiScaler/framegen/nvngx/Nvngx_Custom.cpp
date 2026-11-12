#include "pch.h"
#include "Nvngx_Custom.h"

#include <proxies/Ntdll_Proxy.h>

namespace CustomFg
{
std::filesystem::path Root()
{
    return std::filesystem::path(Config::Instance()->MainDllPath.value()) / L"custom";
}

std::filesystem::path DllPath(const std::string& name)
{
    if (name.empty() || name.find_first_of("/\\:") != std::string::npos || name == "." || name == "..")
        return {};

    const auto folder = Root() / string_to_wstring(name) / L"dlssg";
    std::error_code error;

    if (std::filesystem::exists(folder / L"nvngx_dlssg.dll", error))
        return folder / L"nvngx_dlssg.dll";

    for (auto& entry : std::filesystem::directory_iterator(folder, error))
    {
        if (_wcsicmp(entry.path().extension().c_str(), L".dll") == 0)
            return entry.path();
    }

    return {};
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
        LOG_ERROR("Custom DLSSG {}: no dll could be loaded from {}", _name,
                  wstring_to_string((CustomFg::Root() / string_to_wstring(_name) / L"dlssg").wstring()));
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
