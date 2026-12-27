// Private lavapipe only. No network, model, timing, or product runtime involved.
#include <vulkan/vulkan.h>
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>
#include "direct.h"
#include "shared.h"

namespace {
namespace fs = std::filesystem;
void require(bool ok, const char* reason) { if (!ok) throw std::runtime_error(reason); }
#define VK_OK(call) do { const VkResult rc = (call); if (rc != VK_SUCCESS) \
    throw std::runtime_error(std::string(#call) + " rc=" + std::to_string(rc)); } while (false)

// Accept only the local manifest written by wavecheck.environment(). Never fall
// back to discovery of system ICDs when the private environment was not set up.
void guard_manifest() {
    const char* d = std::getenv("VK_DRIVER_FILES");
    const char* legacy = std::getenv("VK_ICD_FILENAMES");
    require(d && legacy && !std::strcmp(d, legacy), "expected identical private ICD paths");
    const auto icd = fs::canonical(d);
    const std::string prefix = "/workspace/scratch/mochi40/";
    require(icd.string().starts_with(prefix) && icd.extension() == ".json", "private ICD required");
    std::ifstream file(icd);
    std::string json;
    for (char ch; file >> ch;) json += ch;
    const std::string head = R"({"ICD":{"api_version":"1.4.318","library_path":")";
    const std::string tail = R"("},"file_format_version":"1.0.0"})";
    require(json.starts_with(head) && json.ends_with(tail), "unexpected wavecheck ICD format");
    const auto path = json.substr(head.size(), json.size()-head.size()-tail.size());
    require(path.starts_with(prefix) && path.find('"') == std::string::npos &&
            fs::canonical(path) == path && fs::is_regular_file(path) &&
            fs::path(path).filename() == "libvulkan_lvp.so", "private lavapipe library required");
    std::printf("icd=%s library=%s\n", d, path.c_str());
}

std::atomic<unsigned> errors{0}, warnings{0};
VKAPI_ATTR VkBool32 VKAPI_CALL message(VkDebugUtilsMessageSeverityFlagBitsEXT severity,
        VkDebugUtilsMessageTypeFlagsEXT types, const VkDebugUtilsMessengerCallbackDataEXT* data, void*) {
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT) ++errors;
    else if (types & VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT) ++warnings;
    std::fprintf(stderr, "Vulkan: %s\n", data->pMessage);
    return VK_FALSE;
}

struct Context {
    VkInstance instance{};
    VkDebugUtilsMessengerEXT messenger{};
    PFN_vkDestroyDebugUtilsMessengerEXT destroy{};
    VkPhysicalDevice gpu{};
    VkPhysicalDeviceLimits limits{};
    VkDevice device{};
    VkQueue queue{};
    VkCommandPool commands{};
    VkDescriptorSetLayout set_layout{};
    VkPipelineLayout layout{};

    ~Context() {
        if (device) {
            vkDestroyPipelineLayout(device, layout, nullptr);
            vkDestroyDescriptorSetLayout(device, set_layout, nullptr);
            vkDestroyCommandPool(device, commands, nullptr);
            vkDestroyDevice(device, nullptr);
        }
        if (messenger) destroy(instance, messenger, nullptr);
        if (instance) vkDestroyInstance(instance, nullptr);
    }

    void open() {
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.apiVersion = VK_API_VERSION_1_3;
        const char* layer = "VK_LAYER_KHRONOS_validation";
        const char* extensions[] = {VK_EXT_DEBUG_UTILS_EXTENSION_NAME, VK_EXT_VALIDATION_FEATURES_EXTENSION_NAME};
        VkDebugUtilsMessengerCreateInfoEXT dbg{VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT};
        dbg.messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT |
                              VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT;
        dbg.messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT |
                          VK_DEBUG_UTILS_MESSAGE_TYPE_PERFORMANCE_BIT_EXT |
                          VK_DEBUG_UTILS_MESSAGE_TYPE_GENERAL_BIT_EXT;
        dbg.pfnUserCallback = message;
        VkValidationFeatureEnableEXT sync = VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT;
        VkValidationFeaturesEXT vf{VK_STRUCTURE_TYPE_VALIDATION_FEATURES_EXT, &dbg, 1, &sync};
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, &vf};
        ci.pApplicationInfo = &app;
        ci.enabledLayerCount = 1; ci.ppEnabledLayerNames = &layer;
        ci.enabledExtensionCount = 2; ci.ppEnabledExtensionNames = extensions;
        VK_OK(vkCreateInstance(&ci, nullptr, &instance));
        auto create = reinterpret_cast<PFN_vkCreateDebugUtilsMessengerEXT>(
            vkGetInstanceProcAddr(instance, "vkCreateDebugUtilsMessengerEXT"));
        destroy = reinterpret_cast<PFN_vkDestroyDebugUtilsMessengerEXT>(
            vkGetInstanceProcAddr(instance, "vkDestroyDebugUtilsMessengerEXT"));
        require(create && destroy, "debug messenger unavailable");
        VK_OK(create(instance, &dbg, nullptr, &messenger));
        uint32_t n = 0;
        VK_OK(vkEnumeratePhysicalDevices(instance, &n, nullptr));
        require(n == 1, "expected exactly one CPU device");
        VK_OK(vkEnumeratePhysicalDevices(instance, &n, &gpu));
        VkPhysicalDeviceDriverProperties drv{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
        VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, &drv};
        vkGetPhysicalDeviceProperties2(gpu, &p);
        require(p.properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU &&
                drv.driverID == VK_DRIVER_ID_MESA_LLVMPIPE, "expected CPU llvmpipe");
        require(p.properties.apiVersion >= VK_API_VERSION_1_3, "Vulkan 1.3 required");
        limits = p.properties.limits;
        std::printf("device=%s driver=%s maxStorageBufferRange=%u maxComputeSharedMemorySize=%u "
                    "validation=KHRONOS sync=on\n", p.properties.deviceName, drv.driverInfo,
                    limits.maxStorageBufferRange, limits.maxComputeSharedMemorySize);
        vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, nullptr);
        std::vector<VkQueueFamilyProperties> families(n);
        vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, families.data());
        uint32_t family = 0;
        while (family < n && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family;
        require(family < n, "no compute queue");
        const float priority = 1;
        VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qi.queueFamilyIndex = family; qi.queueCount = 1; qi.pQueuePriorities = &priority;
        VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        di.queueCreateInfoCount = 1; di.pQueueCreateInfos = &qi;
        VK_OK(vkCreateDevice(gpu, &di, nullptr, &device));
        vkGetDeviceQueue(device, family, 0, &queue);
        VkCommandPoolCreateInfo pi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pi.queueFamilyIndex = family;
        VK_OK(vkCreateCommandPool(device, &pi, nullptr, &commands));
        VkDescriptorSetLayoutBinding binding{0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT};
        VkDescriptorSetLayoutCreateInfo si{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        si.bindingCount = 1; si.pBindings = &binding;
        VK_OK(vkCreateDescriptorSetLayout(device, &si, nullptr, &set_layout));
        VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(uint32_t)};
        VkPipelineLayoutCreateInfo li{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        li.setLayoutCount = 1; li.pSetLayouts = &set_layout;
        li.pushConstantRangeCount = 1; li.pPushConstantRanges = &pc;
        VK_OK(vkCreatePipelineLayout(device, &li, nullptr, &layout));
    }
};

constexpr uint32_t initial(uint32_t i) { return (i * 0x9e3779b1u + 0x23142abdu) & 0x7fffffffu; }
constexpr uint32_t expected(uint32_t i, bool shared) {
    if (!shared) return initial(i) ^ 0xd5a6c3b9u;
    return initial(i / 16384u * 16384u + (i + 129u) % 16384u) ^ 0xf13579bdu;
}

struct Run {
    Context& c;
    VkDevice d;
    VkBuffer buffer{};
    VkDeviceMemory memory{};
    void* mapping{};
    VkDescriptorPool pool{};
    VkShaderModule module{};
    VkPipeline pipeline{};
    VkCommandBuffer cmd{};

    explicit Run(Context& context) : c(context), d(c.device) {}
    ~Run() {
        if (cmd) vkFreeCommandBuffers(d, c.commands, 1, &cmd);
        vkDestroyPipeline(d, pipeline, nullptr);
        vkDestroyShaderModule(d, module, nullptr);
        vkDestroyDescriptorPool(d, pool, nullptr);
        if (mapping) vkUnmapMemory(d, memory);
        vkDestroyBuffer(d, buffer, nullptr);
        vkFreeMemory(d, memory, nullptr);
    }

    bool test(uint32_t size, bool shared) {
        const uint32_t count = size / 4;
        const uint32_t nx = shared ? count / 16384 : 1024;
        const uint32_t ny = shared ? 1 : (count + 131071u) / 131072u;
        require(size % 4 == 0 && (!shared || size % 65536u == 0), "wrong buffer size");
        if (size > c.limits.maxStorageBufferRange ||
                (shared && c.limits.maxComputeSharedMemorySize < 65536u)) {
            std::printf("FAIL unavailable bytes=%u shared=%u\n", size, shared ? 65536u : 0u);
            return false;
        }

        VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bi.size = size;
        bi.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
        VK_OK(vkCreateBuffer(d, &bi, nullptr, &buffer));
        VkMemoryRequirements req{};
        vkGetBufferMemoryRequirements(d, buffer, &req);
        const VkDeviceSize pad = std::max<VkDeviceSize>(req.alignment, 65536);
        VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        ai.allocationSize = req.size + 2 * pad;
        VkPhysicalDeviceMemoryProperties props{};
        vkGetPhysicalDeviceMemoryProperties(c.gpu, &props);
        constexpr VkMemoryPropertyFlags wanted = VK_MEMORY_PROPERTY_HOST_COHERENT_BIT |
                                                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT;
        for (; ai.memoryTypeIndex < props.memoryTypeCount; ++ai.memoryTypeIndex)
            if ((req.memoryTypeBits & (1u << ai.memoryTypeIndex)) &&
                (props.memoryTypes[ai.memoryTypeIndex].propertyFlags & wanted) == wanted) break;
        require(ai.memoryTypeIndex < props.memoryTypeCount, "no coherent memory");
        VK_OK(vkAllocateMemory(d, &ai, nullptr, &memory));
        VK_OK(vkBindBufferMemory(d, buffer, memory, pad));
        VK_OK(vkMapMemory(d, memory, 0, VK_WHOLE_SIZE, 0, &mapping));
        auto raw = static_cast<unsigned char*>(mapping);
        std::memset(raw, 0xa5, pad);
        std::memset(raw + pad + size, 0x5a, ai.allocationSize - pad - size);
        auto words = reinterpret_cast<uint32_t*>(raw + pad);
        for (uint32_t i = 0; i < count; ++i) words[i] = initial(i);

        VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1};
        VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        dp.maxSets = 1; dp.poolSizeCount = 1; dp.pPoolSizes = &ps;
        VK_OK(vkCreateDescriptorPool(d, &dp, nullptr, &pool));
        VkDescriptorSetAllocateInfo sa{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sa.descriptorPool = pool; sa.descriptorSetCount = 1; sa.pSetLayouts = &c.set_layout;
        VkDescriptorSet set{};
        VK_OK(vkAllocateDescriptorSets(d, &sa, &set));
        VkDescriptorBufferInfo db{buffer, 0, VK_WHOLE_SIZE};
        VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        write.dstSet = set; write.descriptorCount = 1;
        write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; write.pBufferInfo = &db;
        vkUpdateDescriptorSets(d, 1, &write, 0, nullptr);

        VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        sm.codeSize = shared ? sizeof(probe_shared) : sizeof(probe_direct);
        sm.pCode = shared ? probe_shared : probe_direct;
        VK_OK(vkCreateShaderModule(d, &sm, nullptr, &module));
        VkComputePipelineCreateInfo pi{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        pi.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
        pi.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        pi.stage.module = module; pi.stage.pName = "main"; pi.layout = c.layout;
        VK_OK(vkCreateComputePipelines(d, VK_NULL_HANDLE, 1, &pi, nullptr, &pipeline));
        VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ca.commandPool = c.commands; ca.commandBufferCount = 1;
        VK_OK(vkAllocateCommandBuffers(d, &ca, &cmd));
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        VK_OK(vkBeginCommandBuffer(cmd, &begin));
        VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        mb.srcAccessMask = VK_ACCESS_HOST_WRITE_BIT;
        mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_HOST_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                             0, 1, &mb, 0, nullptr, 0, nullptr);
        vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, c.layout, 0, 1, &set, 0, nullptr);
        vkCmdPushConstants(cmd, c.layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(count), &count);
        vkCmdDispatch(cmd, nx, ny, 1);
        mb.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT; mb.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                             0, 1, &mb, 0, nullptr, 0, nullptr);
        VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        submit.commandBufferCount = 1; submit.pCommandBuffers = &cmd;
        VK_OK(vkQueueSubmit(c.queue, 1, &submit, VK_NULL_HANDLE));
        VK_OK(vkQueueWaitIdle(c.queue));

        uint32_t bad = 0;
        for (uint32_t i = 0; i < count; ++i) {
            const auto ref = expected(i, shared);
            if (words[i] != ref && ++bad == 1)
                std::printf("first_bad byte=%u got=%08x expected=%08x\n", i * 4, words[i], ref);
        }
        const auto guard_bad = std::count_if(raw, raw + pad, [](auto b){ return b != 0xa5; }) +
            std::count_if(raw + pad + size, raw + ai.allocationSize, [](auto b){ return b != 0x5a; });
        for (uint32_t at : {0u, 65532u, 65536u, (1u<<27)-4, 1u<<27, (1u<<27)+4,
                            (1u<<28)-4, 1u<<28, (1u<<28)+4, size-4})
            if (at < size) std::printf("sample bytes=%u byte=%u got=%08x expected=%08x\n",
                                       size, at, words[at/4], expected(at/4, shared));
        std::printf("check bytes=%u range=VK_WHOLE_SIZE shared=%u groups=%ux%u words=%u "
                    "mismatch=%u guard_bad=%td\n", size, shared ? 65536u : 0u, nx, ny, count, bad, guard_bad);
        return bad == 0 && guard_bad == 0;
    }
};
} // namespace

int main() {
    try {
        std::setvbuf(stdout, nullptr, _IOLBF, 0);
        guard_manifest();
        bool pass = true;
        {
            Context c;
            c.open();
            pass &= Run(c).test(307555232u, false);
            pass &= Run(c).test(233112480u, false);
            pass &= Run(c).test(8u * 65536u, true);
        }
        pass &= !errors && !warnings;
        std::printf("%s range_probe validation_errors=%u validation_warnings=%u\n",
                    pass ? "PASS" : "FAIL", errors.load(), warnings.load());
        return pass ? 0 : 1;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "FAIL range_probe: %s\n", e.what());
        return 2;
    }
}
