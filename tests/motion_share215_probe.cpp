// Lemmylevni 2.1.15 · P2: ask the machine's Vulkan driver what sharing the motion texture with D3D12 would need.
// Test code only. Loads vulkan-1.dll at run time; with no loader or no device it says so and exits 0. Prints the
// capabilities of MotionShare215::Caps and the decision for 2560x1440 and 3840x2160.
//   cl /std:c++20 /EHsc /I"%VULKAN_SDK%\Include" /I tests tests\motion_share215_probe.cpp dxgi.lib
#define VK_NO_PROTOTYPES
#define VK_USE_PLATFORM_WIN32_KHR
#define NOMINMAX
#include <windows.h>
#include <dxgi1_4.h>
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstring>
#include <vector>
#include "motion_share215.h"

#pragma comment(lib, "dxgi.lib")

int main()
{
    HMODULE lib = LoadLibraryW(L"vulkan-1.dll");
    if (!lib)
    {
        std::printf("PROBE no Vulkan loader on this machine: %s\n",
                    MotionShare215::Text(MotionShare215::Decide({})));
        return 0;
    }
    auto gipa = reinterpret_cast<PFN_vkGetInstanceProcAddr>(GetProcAddress(lib, "vkGetInstanceProcAddr"));
    auto createInstance = reinterpret_cast<PFN_vkCreateInstance>(gipa(nullptr, "vkCreateInstance"));
    VkApplicationInfo app { VK_STRUCTURE_TYPE_APPLICATION_INFO };
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ici { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
    ici.pApplicationInfo = &app;
    VkInstance instance {};
    if (!createInstance || createInstance(&ici, nullptr, &instance) != VK_SUCCESS)
    {
        std::printf("PROBE vkCreateInstance failed: %s\n", MotionShare215::Text(MotionShare215::Decide({})));
        return 0;
    }
#define LOAD(name) auto name = reinterpret_cast<PFN_##name>(gipa(instance, #name))
    LOAD(vkEnumeratePhysicalDevices);
    LOAD(vkGetPhysicalDeviceProperties2);
    LOAD(vkEnumerateDeviceExtensionProperties);
    LOAD(vkGetPhysicalDeviceImageFormatProperties2);
    LOAD(vkGetPhysicalDeviceExternalSemaphoreProperties);
    LOAD(vkGetPhysicalDeviceMemoryProperties);
    LOAD(vkDestroyInstance);
    uint32_t count = 0;
    vkEnumeratePhysicalDevices(instance, &count, nullptr);
    std::vector<VkPhysicalDevice> devices(count);
    if (count)
        vkEnumeratePhysicalDevices(instance, &count, devices.data());
    // The D3D12 side's adapters, by LUID.
    std::vector<LUID> luids;
    IDXGIFactory4* factory = nullptr;
    if (SUCCEEDED(CreateDXGIFactory1(__uuidof(IDXGIFactory4), reinterpret_cast<void**>(&factory))))
    {
        IDXGIAdapter1* a = nullptr;
        for (UINT i = 0; factory->EnumAdapters1(i, &a) != DXGI_ERROR_NOT_FOUND; ++i)
        {
            DXGI_ADAPTER_DESC1 d {};
            a->GetDesc1(&d);
            if (!(d.Flags & DXGI_ADAPTER_FLAG_SOFTWARE))
                luids.push_back(d.AdapterLuid);
            a->Release();
        }
        factory->Release();
    }
    if (devices.empty())
        std::printf("PROBE no Vulkan physical device: %s\n", MotionShare215::Text(MotionShare215::Decide({})));
    for (VkPhysicalDevice pd : devices)
    {
        MotionShare215::Caps caps;
        caps.vulkan = true;
        VkPhysicalDeviceIDProperties id { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES };
        VkPhysicalDeviceProperties2 props { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, &id };
        vkGetPhysicalDeviceProperties2(pd, &props);
        caps.luidValid = id.deviceLUIDValid == VK_TRUE;
        for (const LUID& l : luids)
            caps.luidMatches |= caps.luidValid && std::memcmp(&l, id.deviceLUID, sizeof l) == 0;
        uint32_t n = 0;
        vkEnumerateDeviceExtensionProperties(pd, nullptr, &n, nullptr);
        std::vector<VkExtensionProperties> ext(n);
        vkEnumerateDeviceExtensionProperties(pd, nullptr, &n, ext.data());
        bool memory = false, semaphore = false;
        for (const auto& e : ext)
        {
            memory |= !std::strcmp(e.extensionName, VK_KHR_EXTERNAL_MEMORY_WIN32_EXTENSION_NAME);
            semaphore |= !std::strcmp(e.extensionName, VK_KHR_EXTERNAL_SEMAPHORE_WIN32_EXTENSION_NAME);
        }
        caps.externalMemoryWin32 = memory;
        VkPhysicalDeviceExternalImageFormatInfo ext_info { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO };
        ext_info.handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_D3D12_RESOURCE_BIT;
        VkPhysicalDeviceImageFormatInfo2 fi { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2, &ext_info };
        fi.format = VK_FORMAT_R16G16_SFLOAT;
        fi.type = VK_IMAGE_TYPE_2D;
        fi.tiling = VK_IMAGE_TILING_OPTIMAL;
        fi.usage = VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_SAMPLED_BIT;
        VkExternalImageFormatProperties ext_props { VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES };
        VkImageFormatProperties2 fp { VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2, &ext_props };
        const VkResult fr = vkGetPhysicalDeviceImageFormatProperties2(pd, &fi, &fp);
        const auto features = ext_props.externalMemoryProperties.externalMemoryFeatures;
        caps.formatImportable = fr == VK_SUCCESS && (features & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT);
        caps.dedicatedOnly = (features & VK_EXTERNAL_MEMORY_FEATURE_DEDICATED_ONLY_BIT) != 0;
        VkPhysicalDeviceMemoryProperties mp {};
        vkGetPhysicalDeviceMemoryProperties(pd, &mp);
        for (uint32_t i = 0; i < mp.memoryTypeCount; ++i)
            caps.memoryTypeFound |= (mp.memoryTypes[i].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT) != 0;
        VkPhysicalDeviceExternalSemaphoreInfo si { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_SEMAPHORE_INFO };
        VkSemaphoreTypeCreateInfo timeline { VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO };
        timeline.semaphoreType = VK_SEMAPHORE_TYPE_TIMELINE;
        si.pNext = &timeline;
        si.handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_D3D12_FENCE_BIT;
        VkExternalSemaphoreProperties sp { VK_STRUCTURE_TYPE_EXTERNAL_SEMAPHORE_PROPERTIES };
        vkGetPhysicalDeviceExternalSemaphoreProperties(pd, &si, &sp);
        caps.fenceImportable =
            semaphore && (sp.externalSemaphoreFeatures & VK_EXTERNAL_SEMAPHORE_FEATURE_IMPORTABLE_BIT) != 0;
        for (const auto& [w, h] : { std::pair<uint32_t, uint32_t> { 2560, 1440 }, { 3840, 2160 } })
        {
            caps.extentFits = fr == VK_SUCCESS && fp.imageFormatProperties.maxExtent.width >= w &&
                              fp.imageFormatProperties.maxExtent.height >= h;
            std::printf("PROBE %s %ux%u: ext %d, LUID valid %d matches a D3D12 adapter %d, R16G16_SFLOAT importable %d "
                        "(dedicated only %d), device-local memory %d, D3D12 fence as timeline %d -> %s\n",
                        props.properties.deviceName, w, h, caps.externalMemoryWin32, caps.luidValid, caps.luidMatches,
                        caps.formatImportable, caps.dedicatedOnly, caps.memoryTypeFound, caps.fenceImportable,
                        MotionShare215::Text(MotionShare215::Decide(caps)));
        }
    }
    vkDestroyInstance(instance, nullptr);
    return 0;
}
