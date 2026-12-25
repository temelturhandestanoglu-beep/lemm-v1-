// Linux llvmpipe only. Real graph arenas, staging, buffer bookkeeping and GPU
// transfers. Payloads are packaged data, never FP8 execution or game frames.
// g++ -std=c++20 -O0 -ffunction-sections -fdata-sections -Wl,--gc-sections -I. -I"$LEMMYLEVNI_VULKAN_HEADERS" -Ithird_party/mochizuki/windows/src/core tests/rdna4_switch219.cpp -l:libvulkan.so.1 -lcrypto -o /tmp/test-switch219
// /tmp/test-switch219 <path-to-dlssnr-amd>
#include <vulkan/vulkan.h>
#include <openssl/sha.h>
#include <atomic>
#include <map>
#include <stdexcept>
#include <string_view>
#include <filesystem>
#include <fstream>

static void require(bool ok, const std::string& what) {
    if (!ok) throw std::runtime_error(what);
}

// Count actual Vulkan allocations independently of the runtime's size table.
static std::map<VkDeviceMemory, VkDeviceSize> live;
static VkResult allocate(VkDevice d, const VkMemoryAllocateInfo* info, const VkAllocationCallbacks* a,
                         VkDeviceMemory* m) {
    auto r = vkAllocateMemory(d, info, a, m);
    if (r == VK_SUCCESS) require(live.emplace(*m, info->allocationSize).second, "duplicate memory");
    return r;
}
static void release(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks* a) {
    if (m) require(live.erase(m) == 1, "unknown memory");
    vkFreeMemory(d, m, a);
}
#define vkAllocateMemory allocate
#define vkFreeMemory release
#define NR_NO_MAIN 1
#include "nr_graph.cpp"
#undef vkAllocateMemory
#undef vkFreeMemory

static std::atomic<unsigned> messages{};
static VKAPI_ATTR VkBool32 VKAPI_CALL diagnostic(VkDebugUtilsMessageSeverityFlagBitsEXT,
        VkDebugUtilsMessageTypeFlagsEXT, const VkDebugUtilsMessengerCallbackDataEXT* data, void*) {
    ++messages;
    std::fprintf(stderr, "%s\n", data->pMessage);
    return VK_FALSE;
}

static void load(const std::filesystem::path& root, std::vector<char> (&payload)[2]) {
    constexpr struct { const char *path, *sha; } files[] = {
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/Rdna4Files.inc"
    };
    static_assert(std::size(files) == 232);
    for (auto [name, sha] : files) {
        std::ifstream f(root / name, std::ios::binary | std::ios::ate);
        require(f && f.tellg() > 0, name);
        std::vector<char> b(static_cast<size_t>(f.tellg()));
        f.seekg(0);
        require(bool(f.read(b.data(), b.size())), name);
        unsigned char digest[32];
        SHA256(reinterpret_cast<unsigned char*>(b.data()), b.size(), digest);
        char hex[65];
        for (int i=0; i<32; i++) std::snprintf(hex + 2*i, 3, "%02x", digest[i]);
        require(std::string_view(hex) == sha, name);
        const std::string_view path(name);
        bool shared = path.starts_with("aco/r4/records/");
        bool small = path.starts_with("aco/r4-small/");
        require(shared || small || path.starts_with("aco/r4-silver/"), name);
        for (int n=0; n<2; ++n)
            if (shared || small == (n == 0)) payload[n].insert(payload[n].end(), b.begin(), b.end());
    }
    for (auto& b : payload) b.resize((b.size() + 3) & ~size_t(3));
}

static std::shared_ptr<GraphArenas> prepare(nrvk::Context& ctx, const std::vector<char>& data) {
    auto a = std::make_shared<GraphArenas>();
    a->act = std::make_shared<GraphAct>();
    GraphStaging stage;
    a->device = a->act->device = stage.device = ctx.device;
    // llvmpipe has no dedicated VRAM. Use its coherent heap for every buffer.
    a->wgt = ctx.buffer(data.size(), true);
    a->act->buf = ctx.buffer(data.size(), true);
    stage.buf = ctx.buffer(data.size(), true);
    std::memcpy(stage.buf.mapped, data.data(), data.size());
    ctx.one_shot([&](VkCommandBuffer cmd) {
        VkBufferCopy region{0, 0, data.size()};
        vkCmdCopyBuffer(cmd, stage.buf.handle, a->wgt.handle, 1, &region);
        VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        barrier.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
        barrier.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
                             0, 1, &barrier, 0, nullptr, 0, nullptr);
        vkCmdCopyBuffer(cmd, a->wgt.handle, a->act->buf.handle, 1, &region);
        barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                             0, 1, &barrier, 0, nullptr, 0, nullptr);
    });
    require(!std::memcmp(data.data(), a->act->buf.mapped, data.size()), "transfer mismatch");
    return a;
}

int main(int argc, char** argv) try {
    require(argc == 2, "expected dlssnr-amd directory");
    std::vector<char> payload[2];
    load(argv[1], payload);
    nrvk::Context ctx;
    const char* layer = "VK_LAYER_KHRONOS_validation";
    const char* extensions[] = {VK_EXT_DEBUG_UTILS_EXTENSION_NAME, VK_EXT_VALIDATION_FEATURES_EXTENSION_NAME};
    VkValidationFeatureEnableEXT sync = VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT;
    VkValidationFeaturesEXT features{VK_STRUCTURE_TYPE_VALIDATION_FEATURES_EXT};
    features.enabledValidationFeatureCount = 1;
    features.pEnabledValidationFeatures = &sync;
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ii.pNext = &features;
    ii.pApplicationInfo = &app;
    ii.enabledLayerCount = 1;
    ii.ppEnabledLayerNames = &layer;
    ii.enabledExtensionCount = 2;
    ii.ppEnabledExtensionNames = extensions;
    NRVK_CHECK(vkCreateInstance(&ii, nullptr, &ctx.instance));
    auto create = reinterpret_cast<PFN_vkCreateDebugUtilsMessengerEXT>(
        vkGetInstanceProcAddr(ctx.instance, "vkCreateDebugUtilsMessengerEXT"));
    auto destroy = reinterpret_cast<PFN_vkDestroyDebugUtilsMessengerEXT>(
        vkGetInstanceProcAddr(ctx.instance, "vkDestroyDebugUtilsMessengerEXT"));
    require(create && destroy, "missing validation callbacks");
    VkDebugUtilsMessengerCreateInfoEXT m{VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT};
    m.messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT;
    m.messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_TYPE_GENERAL_BIT_EXT;
    m.pfnUserCallback = diagnostic;
    VkDebugUtilsMessengerEXT messenger;
    NRVK_CHECK(create(ctx.instance, &m, nullptr, &messenger));
    uint32_t count = 1;
    NRVK_CHECK(vkEnumeratePhysicalDevices(ctx.instance, &count, &ctx.physical));
    require(count == 1, "select one lavapipe ICD");
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(ctx.physical, &props);
    require(props.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU &&
            std::string_view(props.deviceName).starts_with("llvmpipe"), "lavapipe required");
    vkGetPhysicalDeviceMemoryProperties(ctx.physical, &ctx.mem);
    VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    float priority = 1;
    q.queueCount = 1;
    q.pQueuePriorities = &priority;
    VkDeviceCreateInfo d{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    d.queueCreateInfoCount = 1;
    d.pQueueCreateInfos = &q;
    NRVK_CHECK(vkCreateDevice(ctx.physical, &d, nullptr, &ctx.device));
    vkGetDeviceQueue(ctx.device, 0, 0, &ctx.queue);

    VkDeviceSize steady[2]{};
    std::shared_ptr<GraphArenas> active;
    for (int step=0; step<=100; ++step) {
        const int n = step % 2;
        std::weak_ptr<GraphArenas> previous = active;
        active = prepare(ctx, payload[n]);
        require(previous.expired(), "old network retained");
        require(live.size() == 2, "old allocation retained");
        const auto& sizes = nrvk::buffer_sizes();
        require(sizes.size() == 2 && sizes.at(active->wgt.handle) == payload[n].size() &&
                sizes.at(active->act->buf.handle) == payload[n].size(),
                "stale nrvk::buffer_sizes entries at step " + std::to_string(step) +
                " (expected 2, found " + std::to_string(sizes.size()) + ")");
        const VkDeviceSize bytes = live.at(active->wgt.memory) + live.at(active->act->buf.memory);
        if (step < 2) steady[n] = bytes;
        require(bytes == steady[n], "growing Vulkan memory");
    }
    active.reset();
    require(live.empty() && nrvk::buffer_sizes().empty(), "unreleased memory or size entries");
    vkDestroyDevice(ctx.device, nullptr);
    destroy(ctx.instance, messenger, nullptr);
    vkDestroyInstance(ctx.instance, nullptr);
    require(!messages, "Vulkan validation errors or warnings");
    std::printf("PASS %s, 100 graph arena switches, 232 verified files, steady bytes %llu/%llu, "
                "0 remaining allocations, 0 validation messages, NO FP8 inference\n", props.deviceName,
                (unsigned long long)steady[0], (unsigned long long)steady[1]);
} catch (const std::exception& e) {
    std::fprintf(stderr, "FAIL %s\n", e.what());
    return 1;
}
