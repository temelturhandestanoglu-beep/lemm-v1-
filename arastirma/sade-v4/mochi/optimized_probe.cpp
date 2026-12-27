// Read-only capability inspection. Never selects an optimized model on an unrelated architecture.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <stdexcept>

static void check(bool ok) { if (!ok) throw std::runtime_error("Vulkan capability query failed"); }
int main() try {
    const auto a = std::getenv("VK_DRIVER_FILES");
    const auto b = std::getenv("VK_ICD_FILENAMES");
    check(a && b && !std::strcmp(a,b) && std::strstr(a, "/wave-2eb220aef4dd605d/icd.json"));
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion=VK_API_VERSION_1_3;
    VkInstanceCreateInfo info{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    info.pApplicationInfo=&app;
    VkInstance instance{};
    check(vkCreateInstance(&info,nullptr,&instance)==VK_SUCCESS);
    uint32_t count=1;
    VkPhysicalDevice dev{};
    check(vkEnumeratePhysicalDevices(instance,&count,&dev)==VK_SUCCESS && count==1);
    VkPhysicalDeviceDriverProperties driver{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
    VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,&driver};
    vkGetPhysicalDeviceProperties2(dev,&p);
    auto &prop=p.properties;
    check(driver.driverID==VK_DRIVER_ID_MESA_LLVMPIPE && prop.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU);
    std::printf("%s | %s | type=%u vendor=%04x\n",prop.deviceName,driver.driverInfo,prop.deviceType,prop.vendorID);
    count=0;
    check(vkEnumerateDeviceExtensionProperties(dev,nullptr,&count,nullptr)==VK_SUCCESS);
    std::vector<VkExtensionProperties> ext(count);
    check(vkEnumerateDeviceExtensionProperties(dev,nullptr,&count,ext.data())==VK_SUCCESS);
    for (auto n : {"VK_KHR_pipeline_binary","VK_KHR_workgroup_memory_explicit_layout",
                   "VK_KHR_cooperative_matrix","VK_EXT_pipeline_robustness"}) {
        bool yes=false;
        for (auto const& e:ext) if (!std::strcmp(n,e.extensionName)) yes=true;
        std::printf("%s=%u\n",n,unsigned(yes));
    }
    vkDestroyInstance(instance,nullptr);
    return 0;
} catch(const std::exception& e) { std::fprintf(stderr,"%s\n",e.what()); return 1; }
