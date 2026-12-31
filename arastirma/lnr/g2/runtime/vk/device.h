#pragma once
#include "compose.inc"
#include "gate16.inc"
#include "gate32.inc"
#include "net16.inc"
#include "net32.inc"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>
#include <vulkan/vulkan.h>

using namespace std;
using Clock = chrono::steady_clock;
inline double elapsed(Clock::time_point start) {
    return chrono::duration<double, milli>(Clock::now() - start).count();
}
inline void check(bool b, const string &why) {
    if (!b)
        throw runtime_error(why);
}
#define VK(call)                                                                                        \
    do {                                                                                                \
        VkResult err = (call);                                                                          \
        check(err == VK_SUCCESS, #call " error " + to_string(err));                                     \
    } while (false)

constexpr int Slots = 3, Bindings = 6, Stamps = 5;
struct Params {
    int w, h, channels, first, rows, stage;
};

struct Device {
    VkInstance instance{};
    VkPhysicalDevice gpu{};
    VkDevice dev{};
    VkQueue queue{};
    VkPhysicalDeviceProperties props{};
    VkPhysicalDeviceMemoryProperties memory{};
    VkDescriptorSetLayout layout{};
    VkDescriptorPool descriptors{};
    VkCommandPool commands{};
    VkPipelineLayout pipelineLayout{};
    VkPipeline net{}, post{};
    VkQueryPool times{};
    unsigned family = 0, bits = 0;
    bool extBudget = false;
    size_t allocated = 0, peak = 0;
    double compileMs = 0;

    void init(bool half, bool gate) {
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.pApplicationName = "LNR-G2";
        app.apiVersion = VK_API_VERSION_1_2;
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ci.pApplicationInfo = &app;
        VK(vkCreateInstance(&ci, nullptr, &instance));
        uint32_t n = 0;
        VK(vkEnumeratePhysicalDevices(instance, &n, nullptr));
        check(n != 0, "No Vulkan device");
        vector<VkPhysicalDevice> devices(n);
        VK(vkEnumeratePhysicalDevices(instance, &n, devices.data()));
        gpu = devices.front();
        for (auto d : devices) {
            VkPhysicalDeviceProperties p;
            vkGetPhysicalDeviceProperties(d, &p);
            if (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) {
                gpu = d;
                break;
            }
        }
        vkGetPhysicalDeviceProperties(gpu, &props);
        vkGetPhysicalDeviceMemoryProperties(gpu, &memory);
        check(props.apiVersion >= VK_API_VERSION_1_2, "Vulkan 1.2 required");
        check(props.limits.maxPerStageDescriptorStorageBuffers >= Bindings &&
                  props.limits.maxDescriptorSetStorageBuffers >= Bindings,
              "Requires 6 storage buffers");
        vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, nullptr);
        vector<VkQueueFamilyProperties> qs(n);
        vkGetPhysicalDeviceQueueFamilyProperties(gpu, &n, qs.data());
        for (; family < n; family++) {
            auto &q = qs[family];
            if ((q.queueFlags & VK_QUEUE_COMPUTE_BIT) && q.timestampValidBits) {
                bits = q.timestampValidBits;
                break;
            }
        }
        check(bits > 0, "No timestamp-capable compute queue");
        VkPhysicalDeviceShaderFloat16Int8Features f16{
            VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES};
        VkPhysicalDeviceFeatures2 feats{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2};
        feats.pNext = &f16;
        vkGetPhysicalDeviceFeatures2(gpu, &feats);
        check(!half || f16.shaderFloat16, "No shaderFloat16 support");
        f16.shaderFloat16 = half;
        f16.shaderInt8 = false;
        float priority = 1;
        VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qci.queueFamilyIndex = family;
        qci.queueCount = 1;
        qci.pQueuePriorities = &priority;
        VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        dci.queueCreateInfoCount = 1;
        dci.pQueueCreateInfos = &qci;
        dci.pNext = &f16;
        VK(vkEnumerateDeviceExtensionProperties(gpu, nullptr, &n, nullptr));
        vector<VkExtensionProperties> exts(n);
        VK(vkEnumerateDeviceExtensionProperties(gpu, nullptr, &n, exts.data()));
        const char *name = VK_EXT_MEMORY_BUDGET_EXTENSION_NAME;
        for (auto &e : exts)
            if (!strcmp(e.extensionName, name)) {
                extBudget = true;
                dci.enabledExtensionCount = 1;
                dci.ppEnabledExtensionNames = &name;
            }
        VK(vkCreateDevice(gpu, &dci, nullptr, &dev));
        vkGetDeviceQueue(dev, family, 0, &queue);

        VkDescriptorSetLayoutBinding binds[Bindings]{};
        for (uint32_t i = 0; i < Bindings; i++)
            binds[i] = {i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
        VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        li.bindingCount = Bindings;
        li.pBindings = binds;
        VK(vkCreateDescriptorSetLayout(dev, &li, nullptr, &layout));
        VkDescriptorPoolSize size{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, Slots * Bindings};
        VkDescriptorPoolCreateInfo di{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        di.maxSets = Slots;
        di.poolSizeCount = 1;
        di.pPoolSizes = &size;
        VK(vkCreateDescriptorPool(dev, &di, nullptr, &descriptors));
        VkCommandPoolCreateInfo cmd{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        cmd.queueFamilyIndex = family;
        cmd.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        VK(vkCreateCommandPool(dev, &cmd, nullptr, &commands));
        VkQueryPoolCreateInfo qi{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
        qi.queryType = VK_QUERY_TYPE_TIMESTAMP;
        qi.queryCount = Slots * Stamps;
        VK(vkCreateQueryPool(dev, &qi, nullptr, &times));
        VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Params)};
        VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        pl.setLayoutCount = 1;
        pl.pSetLayouts = &layout;
        pl.pushConstantRangeCount = 1;
        pl.pPushConstantRanges = &range;
        VK(vkCreatePipelineLayout(dev, &pl, nullptr, &pipelineLayout));
        auto start = Clock::now();
        if (gate)
            net = half ? pipeline(gate16, sizeof(gate16)) : pipeline(gate32, sizeof(gate32));
        else
            net = half ? pipeline(net16, sizeof(net16)) : pipeline(net32, sizeof(net32));
        post = pipeline(compose, sizeof(compose));
        compileMs = elapsed(start);
    }

    VkPipeline pipeline(const unsigned char *source, size_t len) {
        VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        sm.codeSize = len;
        sm.pCode = reinterpret_cast<const uint32_t *>(source);
        VkShaderModule module;
        VK(vkCreateShaderModule(dev, &sm, nullptr, &module));
        VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        ci.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        ci.stage.module = module;
        ci.stage.pName = "main";
        ci.layout = pipelineLayout;
        VkPipeline result{};
        auto status = vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &result);
        vkDestroyShaderModule(dev, module, nullptr);
        VK(status);
        return result;
    }
    int64_t heapUsage() const {
        if (!extBudget)
            return -1;
        VkPhysicalDeviceMemoryBudgetPropertiesEXT budget{
            VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MEMORY_BUDGET_PROPERTIES_EXT};
        VkPhysicalDeviceMemoryProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MEMORY_PROPERTIES_2};
        p.pNext = &budget;
        vkGetPhysicalDeviceMemoryProperties2(gpu, &p);
        int64_t bytes = 0;
        for (unsigned i = 0; i < memory.memoryHeapCount; i++)
            if (memory.memoryHeaps[i].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT)
                bytes += budget.heapUsage[i];
        return bytes;
    }
    ~Device() {
        if (dev) {
            vkDestroyPipeline(dev, net, nullptr);
            vkDestroyPipeline(dev, post, nullptr);
            vkDestroyPipelineLayout(dev, pipelineLayout, nullptr);
            vkDestroyDescriptorPool(dev, descriptors, nullptr);
            vkDestroyDescriptorSetLayout(dev, layout, nullptr);
            vkDestroyCommandPool(dev, commands, nullptr);
            vkDestroyQueryPool(dev, times, nullptr);
            vkDestroyDevice(dev, nullptr);
        }
        if (instance)
            vkDestroyInstance(instance, nullptr);
    }
};

struct Buffer {
    Device *owner{};
    VkDeviceMemory mem{};
    VkBuffer buf{};
    VkDeviceSize bytes = 0;
    float *mapped{};
    Buffer() = default;
    Buffer(const Buffer &) = delete;
    Buffer &operator=(const Buffer &) = delete;
    void init(Device &d, size_t size, bool host = false) {
        owner = &d;
        VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bi.size = size;
        bi.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT |
                   VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        VK(vkCreateBuffer(d.dev, &bi, nullptr, &buf));
        VkMemoryRequirements req;
        vkGetBufferMemoryRequirements(d.dev, buf, &req);
        VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        ai.allocationSize = req.size;
        VkMemoryPropertyFlags flags =
            host ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
                 : VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
        auto &i = ai.memoryTypeIndex;
        for (; i < d.memory.memoryTypeCount; i++)
            if ((req.memoryTypeBits & (1u << i)) &&
                (d.memory.memoryTypes[i].propertyFlags & flags) == flags)
                break;
        check(i < d.memory.memoryTypeCount, "No matching memory type");
        VK(vkAllocateMemory(d.dev, &ai, nullptr, &mem));
        bytes = req.size;
        d.allocated += bytes;
        d.peak = max(d.allocated, d.peak);
        VK(vkBindBufferMemory(d.dev, buf, mem, 0));
        if (host) {
            void *ptr = nullptr;
            VK(vkMapMemory(d.dev, mem, 0, size, 0, &ptr));
            mapped = static_cast<float *>(ptr);
        }
    }
    ~Buffer() {
        if (owner) {
            if (mapped)
                vkUnmapMemory(owner->dev, mem);
            vkDestroyBuffer(owner->dev, buf, nullptr);
            vkFreeMemory(owner->dev, mem, nullptr);
            owner->allocated -= bytes;
        }
    }
};
