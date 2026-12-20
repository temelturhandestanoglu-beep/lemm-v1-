// Pixel A/B for the D3D12 bridge's Vulkan work. Real RenoDX SPIR-V, synthetic model output.
// Usage: reno_gpu216_vk shader_directory [--timing]. Timing requires a physical Vulkan GPU.
#include "nr_renodx.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
using nr::renodx::Stage;
using nr::renodx::StageConfig;
using nr::renodx::StageFrame;

void require(bool ok, const std::string& message)
{
    if (!ok)
        throw std::runtime_error(message);
}
#define VK_OK(call)                                                                                                    \
    do                                                                                                                 \
    {                                                                                                                  \
        VkResult rc = (call);                                                                                          \
        if (rc != VK_SUCCESS)                                                                                          \
            throw std::runtime_error(std::string(#call) + " returned " + std::to_string(int(rc)));                     \
    } while (false)

void option(const char* name, const char* value)
{
#ifdef _WIN32
    require(_putenv_s(name, value) == 0, name);
#else
    require(setenv(name, value, 1) == 0, name);
#endif
}

constexpr VkImageUsageFlags bridgeUsage =
    VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
constexpr VkImageSubresourceLayers layer { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 };
constexpr VkImageSubresourceRange range { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
constexpr auto all = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
constexpr auto transfer = VK_PIPELINE_STAGE_TRANSFER_BIT;
constexpr VkAccessFlags rw = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT;

struct Gpu : nr::HostDevice
{
    VkCommandPool pool {};
    VkCommandBuffer cmd {};
    VkQueryPool queries {};
    uint32_t validBits {};
    float period {};
    VkPhysicalDeviceMemoryProperties memory {};

    void open(bool timing)
    {
        VkApplicationInfo application { VK_STRUCTURE_TYPE_APPLICATION_INFO };
        application.apiVersion = VK_API_VERSION_1_3;
        VkInstanceCreateInfo ci { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
        ci.pApplicationInfo = &application;
        VK_OK(vkCreateInstance(&ci, nullptr, &instance));
        uint32_t count = 0;
        VK_OK(vkEnumeratePhysicalDevices(instance, &count, nullptr));
        require(count > 0, "No Vulkan ICD/device available");
        std::vector<VkPhysicalDevice> devices(count);
        VK_OK(vkEnumeratePhysicalDevices(instance, &count, devices.data()));
        for (auto candidate : devices)
        {
            VkPhysicalDeviceProperties p {};
            vkGetPhysicalDeviceProperties(candidate, &p);
            const bool hw = p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU ||
                            p.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;
            std::printf("Vulkan %u.%u %s type=%d maxPushConstantsSize=%u\n", VK_API_VERSION_MAJOR(p.apiVersion),
                        VK_API_VERSION_MINOR(p.apiVersion), p.deviceName, p.deviceType, p.limits.maxPushConstantsSize);
            if (p.apiVersion < VK_API_VERSION_1_3 || (timing && !hw))
                continue;
            uint32_t n = 0;
            vkGetPhysicalDeviceQueueFamilyProperties(candidate, &n, nullptr);
            std::vector<VkQueueFamilyProperties> families(n);
            vkGetPhysicalDeviceQueueFamilyProperties(candidate, &n, families.data());
            for (uint32_t i = 0; i < n; ++i)
            {
                constexpr auto both = VK_QUEUE_COMPUTE_BIT | VK_QUEUE_GRAPHICS_BIT;
                if ((families[i].queueFlags & both) != both || (timing && !families[i].timestampValidBits))
                    continue;
                require(p.limits.maxPushConstantsSize >= 140,
                        "RenoDX look_compose requires 140 bytes, maxPushConstantsSize=" +
                            std::to_string(p.limits.maxPushConstantsSize));
                physical = candidate;
                queue_family = i;
                validBits = families[i].timestampValidBits;
                period = p.limits.timestampPeriod;
                break;
            }
            if (physical)
                break;
        }
        require(physical, timing ? "--timing requires a Vulkan 1.3 discrete/integrated GPU with timestamps"
                                 : "Vulkan 1.3 graphics + compute queue required");
        vkGetPhysicalDeviceMemoryProperties(physical, &memory);
        VkPhysicalDeviceVulkan13Features f13 { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES };
        VkPhysicalDeviceFeatures2 features { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f13 };
        vkGetPhysicalDeviceFeatures2(physical, &features);
        std::printf(
            "maintenance4=%u storageExtendedFormats=%u storageReadWithoutFormat=%u storageWriteWithoutFormat=%u\n",
            f13.maintenance4, features.features.shaderStorageImageExtendedFormats,
            features.features.shaderStorageImageReadWithoutFormat,
            features.features.shaderStorageImageWriteWithoutFormat);
        require(f13.maintenance4 && features.features.shaderStorageImageWriteWithoutFormat,
                "RenoDX requires maintenance4 and storage writes without format");
        const float priority = 1.f;
        VkDeviceQueueCreateInfo qi { VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO };
        qi.queueFamilyIndex = queue_family;
        qi.queueCount = 1;
        qi.pQueuePriorities = &priority;
        VkDeviceCreateInfo di { VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &features };
        di.queueCreateInfoCount = 1;
        di.pQueueCreateInfos = &qi;
        VK_OK(vkCreateDevice(physical, &di, nullptr, &device));
        vkGetDeviceQueue(device, queue_family, 0, &queue);
        VkCommandPoolCreateInfo pi { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO };
        pi.queueFamilyIndex = queue_family;
        pi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        VK_OK(vkCreateCommandPool(device, &pi, nullptr, &pool));
        VkCommandBufferAllocateInfo ai { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO };
        ai.commandPool = pool;
        ai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
        ai.commandBufferCount = 1;
        VK_OK(vkAllocateCommandBuffers(device, &ai, &cmd));
        if (timing)
        {
            VkQueryPoolCreateInfo info { VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO };
            info.queryCount = 2;
            info.queryType = VK_QUERY_TYPE_TIMESTAMP;
            VK_OK(vkCreateQueryPool(device, &info, nullptr, &queries));
        }
    }

    void allocate(const VkMemoryRequirements& req, VkMemoryPropertyFlags wanted, VkDeviceMemory& out) const
    {
        for (uint32_t i = 0; i < memory.memoryTypeCount; ++i)
            if ((req.memoryTypeBits & (1u << i)) && (memory.memoryTypes[i].propertyFlags & wanted) == wanted)
            {
                VkMemoryAllocateInfo info { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
                info.memoryTypeIndex = i;
                info.allocationSize = req.size;
                VK_OK(vkAllocateMemory(device, &info, nullptr, &out));
                return;
            }
        throw std::runtime_error("Required Vulkan memory type missing");
    }

    ~Gpu()
    {
        if (device)
            vkDeviceWaitIdle(device);
        if (queries)
            vkDestroyQueryPool(device, queries, nullptr);
        if (pool)
            vkDestroyCommandPool(device, pool, nullptr);
        if (device)
            vkDestroyDevice(device, nullptr);
        if (instance)
            vkDestroyInstance(instance, nullptr);
    }
};

void transition(VkCommandBuffer cmd, VkImage image, VkImageLayout oldLayout, VkImageLayout newLayout,
                VkPipelineStageFlags src, VkAccessFlags before, VkPipelineStageFlags dst, VkAccessFlags after)
{
    VkImageMemoryBarrier b { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER };
    b.image = image;
    b.oldLayout = oldLayout;
    b.newLayout = newLayout;
    b.srcAccessMask = before;
    b.dstAccessMask = after;
    b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    b.subresourceRange = range;
    vkCmdPipelineBarrier(cmd, src, dst, 0, 0, nullptr, 0, nullptr, 1, &b);
}

// The same non-identity operation in both arms. Rotate the actual encoded proxy by a few columns.
// The image format and both subresources match, and every output pixel is written exactly once.
void synthetic(VkCommandBuffer cmd, uint32_t pass, const nr::ColourFrame& proxy, const nr::ColourFrame& neural)
{
    require(proxy.image != neural.image && proxy.format == neural.format && proxy.width == neural.width &&
                proxy.height == neural.height,
            "Unexpected stage proxy");
    const uint32_t shift = 3 + pass;
    VkImageCopy copies[2] {};
    for (auto& c : copies)
        c.srcSubresource = c.dstSubresource = layer;
    copies[0].srcOffset.x = int32_t(shift);
    copies[0].extent = { proxy.width - shift, proxy.height, 1 };
    copies[1].dstOffset.x = int32_t(proxy.width - shift);
    copies[1].extent = { shift, proxy.height, 1 };
    VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
    b.srcAccessMask = rw;
    b.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    vkCmdPipelineBarrier(cmd, all, transfer, 0, 1, &b, 0, nullptr, 0, nullptr);
    vkCmdCopyImage(cmd, proxy.image, VK_IMAGE_LAYOUT_GENERAL, neural.image, VK_IMAGE_LAYOUT_GENERAL, 2, copies);
    b.srcAccessMask = b.dstAccessMask;
    b.dstAccessMask = rw;
    vkCmdPipelineBarrier(cmd, transfer, all, 0, 1, &b, 0, nullptr, 0, nullptr);
}

struct Frame
{
    Gpu& gpu;
    VkImage image {}, converted {};
    VkBuffer staging {};
    VkDeviceMemory texture {}, convertedMemory {}, host {};
    uint8_t* mapped {};
    uint32_t w {}, h {}, texel {}, pitch {};
    size_t plane {};
    VkFormat format {};

    void create(const StageConfig& cfg, VkFormat inputFormat)
    {
        w = cfg.width;
        h = cfg.height;
        format = inputFormat;
        texel = format == VK_FORMAT_R16G16B16A16_SFLOAT ? 8 : 4;
        pitch = (w * texel + 255u) & ~255u;
        plane = size_t(pitch) * h;
        VkImageCreateInfo ii { VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
        ii.imageType = VK_IMAGE_TYPE_2D;
        ii.format = format;
        ii.extent = { w, h, 1 };
        ii.mipLevels = ii.arrayLayers = 1;
        ii.samples = VK_SAMPLE_COUNT_1_BIT;
        ii.tiling = VK_IMAGE_TILING_OPTIMAL;
        ii.usage = bridgeUsage;
        VK_OK(vkCreateImage(gpu.device, &ii, nullptr, &image));
        VkMemoryRequirements req {};
        vkGetImageMemoryRequirements(gpu.device, image, &req);
        gpu.allocate(req, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, texture);
        VK_OK(vkBindImageMemory(gpu.device, image, texture, 0));

        if (inputFormat != cfg.frame_format)
        {
            ii.format = cfg.frame_format;
            VK_OK(vkCreateImage(gpu.device, &ii, nullptr, &converted));
            vkGetImageMemoryRequirements(gpu.device, converted, &req);
            gpu.allocate(req, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, convertedMemory);
            VK_OK(vkBindImageMemory(gpu.device, converted, convertedMemory, 0));
        }

        VkBufferCreateInfo bi { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
        bi.size = plane * 3;
        bi.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        VK_OK(vkCreateBuffer(gpu.device, &bi, nullptr, &staging));
        vkGetBufferMemoryRequirements(gpu.device, staging, &req);
        gpu.allocate(req, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, host);
        VK_OK(vkBindBufferMemory(gpu.device, staging, host, 0));
        void* ptr {};
        VK_OK(vkMapMemory(gpu.device, host, 0, VK_WHOLE_SIZE, 0, &ptr));
        mapped = static_cast<uint8_t*>(ptr);
    }

    void fill(uint32_t seed)
    {
        // Different output sentinels make two missed writes a mismatch, even for HDR.
        std::memset(mapped, 0xA5, plane * 2);
        std::memset(mapped + plane * 2, 0x5A, plane);
        for (uint32_t y = 0; y < h; ++y)
            for (uint32_t x = 0; x < w; ++x)
            {
                auto* p = mapped + y * pitch + x * texel;
                const uint32_t v = x * 29 + y * 17 + seed * 47 + ((x ^ y) & 32) * 5;
                if (texel == 8)
                {
                    // Finite positive binary16, including values above the SDR range.
                    const uint16_t rgba[] = { uint16_t(0x3000 + v % 4096), uint16_t(0x3000 + (7 * v) % 4096),
                                              uint16_t(0x3000 + (11 * v) % 4096), uint16_t(0x3800 + v % 1024) };
                    std::memcpy(p, rgba, sizeof rgba);
                }
                else if (format == VK_FORMAT_B10G11R11_UFLOAT_PACK32)
                {
                    // Unsigned 5-bit float exponents away from zero and infinity. Red occupies the low bits.
                    const uint32_t pixel =
                        (640 + v % 384) | ((640 + (v * 13 + y) % 384) << 11) | ((320 + (v * 7 + x) % 192) << 22);
                    std::memcpy(p, &pixel, sizeof pixel);
                }
                else
                {
                    p[0] = uint8_t(v);
                    p[1] = uint8_t(v * 13 + y);
                    p[2] = uint8_t(v * 7 + x);
                    p[3] = converted ? 255 : uint8_t(255 - v);
                }
            }
    }

    double run(Stage& stage, uint32_t passes, bool direct)
    {
        const auto cmd = gpu.cmd;
        VK_OK(vkResetCommandBuffer(cmd, 0));
        VkCommandBufferBeginInfo bi { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK_OK(vkBeginCommandBuffer(cmd, &bi));
        if (gpu.queries)
        {
            vkCmdResetQueryPool(cmd, gpu.queries, 0, 2);
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, gpu.queries, 0);
        }
        // Match the bridge's usage, pitch and transitions. Coherent host writes precede queue submission.
        VkBufferImageCopy region {};
        region.bufferRowLength = pitch / texel;
        region.bufferImageHeight = h;
        region.imageExtent = { w, h, 1 };
        region.imageSubresource = layer;
        transition(cmd, image, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, all, 0, transfer,
                   VK_ACCESS_TRANSFER_WRITE_BIT);
        vkCmdCopyBufferToImage(cmd, staging, image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &region);
        transition(cmd, image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                   VK_ACCESS_TRANSFER_WRITE_BIT, all, rw);

        const auto convert = [&](VkImage src, VkImage dst)
        {
            VkImageBlit rect {};
            rect.srcSubresource = rect.dstSubresource = layer;
            rect.srcOffsets[1] = rect.dstOffsets[1] = { int32_t(w), int32_t(h), 1 };
            vkCmdBlitImage(cmd, src, VK_IMAGE_LAYOUT_GENERAL, dst, VK_IMAGE_LAYOUT_GENERAL, 1, &rect,
                           VK_FILTER_NEAREST);
        };
        if (converted)
        {
            transition(cmd, converted, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL, all, 0, transfer,
                       VK_ACCESS_TRANSFER_WRITE_BIT);
            convert(image, converted);
            transition(cmd, converted, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                       VK_ACCESS_TRANSFER_WRITE_BIT, all, rw);
        }

        StageFrame sf {};
        sf.reset = true;
        sf.after_upscale = false;
        sf.colour.image = converted ? converted : image;
        sf.colour.format = converted ? VK_FORMAT_R16G16B16A16_SFLOAT : format;
        sf.colour.width = w;
        sf.colour.height = h;
        sf.colour.usage = bridgeUsage;
        sf.output = sf.colour;
        uint32_t calls = 0;
        Stage::Network network = [&](uint32_t pass, const auto& p, const auto& n, bool)
        {
            require(pass == calls++, "Unexpected RenoDX pass index");
            synthetic(cmd, pass, p, n);
        };
        VkImage result = sf.colour.image;
        if (direct)
        {
            result = stage.record_for_readback(cmd, sf, network);
            require(result && result != sf.colour.image, "Optimized path was not used");
        }
        else
            require(stage.record(cmd, sf, network) == passes, "Reference network bypassed");
        require(calls == passes, "Network call count changed");
        if (converted)
        {
            transition(cmd, result, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_GENERAL, all, VK_ACCESS_MEMORY_WRITE_BIT,
                       transfer, VK_ACCESS_TRANSFER_READ_BIT);
            transition(cmd, image, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                       VK_ACCESS_TRANSFER_READ_BIT, transfer, VK_ACCESS_TRANSFER_WRITE_BIT);
            convert(result, image);
            if (direct)
                transition(cmd, result, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                           VK_ACCESS_TRANSFER_READ_BIT, all, rw);
            result = image;
        }
        transition(cmd, result, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all,
                   VK_ACCESS_MEMORY_WRITE_BIT, transfer, VK_ACCESS_TRANSFER_READ_BIT);
        region.bufferOffset = plane * (direct ? 2 : 1);
        vkCmdCopyImageToBuffer(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, staging, 1, &region);
        if (direct && !converted)
            transition(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                       VK_ACCESS_TRANSFER_READ_BIT, all, rw);
        VkMemoryBarrier visible { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
        visible.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
        visible.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &visible, 0, nullptr, 0, nullptr);
        if (gpu.queries)
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, gpu.queries, 1);
        VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo submit { VK_STRUCTURE_TYPE_SUBMIT_INFO };
        submit.commandBufferCount = 1;
        submit.pCommandBuffers = &cmd;
        VK_OK(vkQueueSubmit(gpu.queue, 1, &submit, VK_NULL_HANDLE));
        VK_OK(vkQueueWaitIdle(gpu.queue)); // Test only. No production waits.
        if (!gpu.queries)
            return 0;
        uint64_t ticks[2] {};
        VK_OK(vkGetQueryPoolResults(gpu.device, gpu.queries, 0, 2, sizeof ticks, ticks, sizeof(uint64_t),
                                    VK_QUERY_RESULT_64_BIT));
        const uint64_t mask = UINT64_MAX >> (64 - gpu.validBits);
        return double((ticks[1] - ticks[0]) & mask) * gpu.period * 1e-6;
    }

    void compare() const
    {
        size_t changed = 0;
        for (uint32_t y = 0; y < h; ++y)
        {
            const auto* src = mapped + y * pitch;
            const auto* a = src + plane;
            const auto* b = a + plane;
            for (uint32_t x = 0; x < w; ++x)
            {
                const auto offset = x * texel;
                if (std::memcmp(a + offset, b + offset, texel))
                    throw std::runtime_error("A/B pixel mismatch at " + std::to_string(x) + "," + std::to_string(y));
                changed += std::memcmp(a + offset, src + offset, texel) != 0;
                if (format == VK_FORMAT_R8G8B8A8_UNORM || format == VK_FORMAT_B8G8R8A8_UNORM)
                    if (a[offset + 3] != src[offset + 3])
                        throw std::runtime_error("SDR alpha changed");
            }
            for (uint32_t i = w * texel; i < pitch; ++i)
                require(a[i] == 0xA5 && b[i] == 0x5A, "Pitch padding overwritten");
        }
        require(changed > size_t(w) * h / 4, "Ineffective synthetic model or bypassed output");
    }

    ~Frame()
    {
        if (mapped)
            vkUnmapMemory(gpu.device, host);
        if (staging)
            vkDestroyBuffer(gpu.device, staging, nullptr);
        if (image)
            vkDestroyImage(gpu.device, image, nullptr);
        if (converted)
            vkDestroyImage(gpu.device, converted, nullptr);
        if (convertedMemory)
            vkFreeMemory(gpu.device, convertedMemory, nullptr);
        if (host)
            vkFreeMemory(gpu.device, host, nullptr);
        if (texture)
            vkFreeMemory(gpu.device, texture, nullptr);
    }
};

void test(Gpu& gpu, const char* shaders, VkFormat format, uint32_t width, uint32_t height, bool convert = false)
{
    VkFormatProperties3 props { VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_3 };
    VkFormatProperties2 properties { VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2, &props };
    const auto stageFormat = convert ? VK_FORMAT_R16G16B16A16_SFLOAT : format;
    if (convert)
    {
        for (auto f : { format, stageFormat })
        {
            // Same eligibility as Session::Blittable. Lavapipe may not support R11G11B10 blit destinations.
            VkFormatProperties fp {};
            vkGetPhysicalDeviceFormatProperties(gpu.physical, f, &fp);
            constexpr VkFormatFeatureFlags need = VK_FORMAT_FEATURE_BLIT_SRC_BIT | VK_FORMAT_FEATURE_BLIT_DST_BIT |
                                                  VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT;
            if ((fp.optimalTilingFeatures & need) == need)
                continue;
            require(format == VK_FORMAT_B10G11R11_UFLOAT_PACK32 && f == format,
                    "Mandatory control format lacks conversion support");
            std::printf(
                "SKIP R11G11B10 to RGBA16F: VkFormat %u optimal=%#x need=%#x, bridge would not select this route\n",
                unsigned(f), fp.optimalTilingFeatures, need);
            return;
        }
    }
    vkGetPhysicalDeviceFormatProperties2(gpu.physical, stageFormat, &properties);
    constexpr auto required = VK_FORMAT_FEATURE_2_STORAGE_IMAGE_BIT |
                              VK_FORMAT_FEATURE_2_STORAGE_WRITE_WITHOUT_FORMAT_BIT |
                              VK_FORMAT_FEATURE_2_SAMPLED_IMAGE_BIT | VK_FORMAT_FEATURE_2_TRANSFER_SRC_BIT |
                              VK_FORMAT_FEATURE_2_TRANSFER_DST_BIT;
    if ((props.optimalTilingFeatures & required) != required)
    {
        require(stageFormat != VK_FORMAT_R8G8B8A8_UNORM && stageFormat != VK_FORMAT_R16G16B16A16_SFLOAT,
                "Required RenoDX storage format unsupported");
        std::printf("SKIP optional VkFormat %u, unsupported format features\n", unsigned(format));
        return;
    }

    StageConfig cfg {};
    cfg.shaders = shaders;
    cfg.frame_format = stageFormat;
    cfg.width = cfg.nr_width = width;
    cfg.height = cfg.nr_height = height;
    cfg.settings.color_strength = 0.75f;
    if (stageFormat == VK_FORMAT_R16G16B16A16_SFLOAT)
        cfg.settings.linear_unit_nits = 80.f; // Keep HDR absolute, with no time-varying exposure.
    Frame frame { gpu };
    frame.create(cfg, format);
    Stage original(gpu, cfg), optimized(gpu, cfg);
    for (uint32_t passes : { 1u, 2u, 3u })
    {
        if (width >= 1708 && passes > 1)
            break;
        auto settings = cfg.settings;
        settings.passes = passes;
        original.set(settings);
        optimized.set(settings);
        const unsigned pairs = gpu.queries ? 14 : width == 3840 ? 1 : 2;
        std::vector<double> a, b;
        for (unsigned i = 0; i < pairs; ++i)
        {
            frame.fill(13 * passes + i);
            double t[2] {};
            for (unsigned order : { 0u, 1u })
            {
                const bool direct = (order ^ (i & 1)) != 0;
                t[direct] = frame.run(direct ? optimized : original, passes, direct);
            }
            frame.compare();
            if (gpu.queries && i >= 2)
            {
                a.push_back(t[0]);
                b.push_back(t[1]);
            }
        }
        std::printf("PASS VkFormat=%u stage=%u %ux%u passes=%u pairs=%u compared=%llu pixels differing=0",
                    unsigned(format), unsigned(stageFormat), width, height, passes, pairs,
                    static_cast<unsigned long long>(width) * height * pairs);
        if (gpu.queries)
        {
            const auto median = [](std::vector<double>& v)
            {
                std::sort(v.begin(), v.end());
                return (v[v.size() / 2 - 1] + v[v.size() / 2]) * 0.5;
            };
            std::printf(" synthetic Vulkan upload+stage+readback median over %zu pairs A=%.4f ms B=%.4f ms", a.size(),
                        median(a), median(b));
        }
        std::puts("");
    }
}
// Model the bridge's ownership contract. Images belong to a buffer generation, while both
// stages survive replacements. All prior submissions have completed before a generation dies.
struct StablePlane : Frame
{
    StageFrame::StableView token {};
    nr::ColourFrame input {};

    StablePlane(Gpu& owner, StageConfig cfg, VkFormat fmt, uint64_t serial) : Frame { owner }
    {
        cfg.frame_format = fmt;
        create(cfg, fmt);
        VkImageViewCreateInfo vi { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
        vi.image = image;
        vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
        vi.format = fmt;
        vi.subresourceRange = range;
        VkImageView view {};
        VK_OK(vkCreateImageView(gpu.device, &vi, nullptr, &view));
        token = { image, view, fmt, serial };
        input.image = image;
        input.format = fmt;
        input.width = w;
        input.height = h;
        input.usage = bridgeUsage;
    }

    void upload(const VkBufferImageCopy* region, float guide = 0.f)
    {
        transition(gpu.cmd, image, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, all, 0,
                   transfer, VK_ACCESS_TRANSFER_WRITE_BIT);
        if (region)
            vkCmdCopyBufferToImage(gpu.cmd, staging, image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, region);
        else
        {
            VkClearColorValue value {};
            value.float32[0] = guide;
            vkCmdClearColorImage(gpu.cmd, image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, &value, 1, &range);
        }
        transition(gpu.cmd, image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                   VK_ACCESS_TRANSFER_WRITE_BIT, all, rw);
    }

    ~StablePlane() { vkDestroyImageView(gpu.device, token.view, nullptr); }
};

void stableViews217(Gpu& gpu, const char* shaders)
{
    StageConfig cfg {};
    cfg.shaders = shaders;
    cfg.frame_format = VK_FORMAT_R8G8B8A8_UNORM;
    cfg.width = cfg.nr_width = 128;
    cfg.height = cfg.nr_height = 72;
    auto& s = cfg.settings;
    s.passes = s.fast_interleaved_passes = s.fast_interleaved_preset = 2;
    s.passes_mode = 1;
    s.fast_method = 0;
    Stage transient(gpu, cfg), cached(gpu, cfg);
    unsigned hits = 0, frames = 0;
    for (unsigned generation = 0; generation < 4; ++generation)
    {
        const auto serial = 3 * generation + 1;
        StablePlane rgb(gpu, cfg, cfg.frame_format, serial);
        StablePlane motion(gpu, cfg, VK_FORMAT_R16G16_SFLOAT, serial + 1);
        StablePlane depth(gpu, cfg, VK_FORMAT_R32_SFLOAT, serial + 2);
        for (unsigned i = 0; i < 20; ++i, ++frames)
        {
            const bool missing = i == 7 || i == 8;
            const bool guided = i >= 12 && i < 16;
            s.fast_strength = guided ? 3.f : 2.f;
            transient.set(s);
            cached.set(s);
            rgb.fill(frames);
            auto cmd = gpu.cmd;
            VK_OK(vkResetCommandBuffer(cmd, 0));
            VkCommandBufferBeginInfo begin { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
            begin.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
            VK_OK(vkBeginCommandBuffer(cmd, &begin));
            VkBufferImageCopy copy {};
            copy.bufferRowLength = rgb.pitch / rgb.texel;
            copy.bufferImageHeight = rgb.h;
            copy.imageExtent = { rgb.w, rgb.h, 1 };
            copy.imageSubresource = layer;
            rgb.upload(&copy);
            motion.upload(nullptr, generation % 2 ? 2.f : -1.f);
            if (guided)
                depth.upload(nullptr, (i & 1) ? .25f : .75f);
            for (unsigned arm = 0; arm < 2; ++arm)
            {
                auto& stage = arm ? cached : transient;
                StageFrame sf {};
                sf.colour = sf.output = rgb.input;
                sf.reset = i == 0 || i == 17;
                sf.after_upscale = false;
                sf.fast_motion_available = !missing;
                sf.motion_scale_x = 1.f / rgb.w;
                sf.motion_scale_y = 1.f / rgb.h;
                sf.depth_gain_only = true;
                if (!missing)
                    sf.motion = motion.input;
                if (guided)
                    sf.depth = depth.input;
                if (arm)
                {
                    sf.stable_colour = rgb.token;
                    if (!missing)
                        sf.stable_motion = motion.token;
                    if (guided)
                        sf.stable_depth = depth.token;
                }
                unsigned calls = 0;
                auto result = stage.record_for_readback(cmd, sf, [&](uint32_t pass, const auto& p, const auto& n, bool) {
                    ++calls;
                    synthetic(cmd, pass, p, n);
                });
                require(result && result != rgb.image, "Fast bridge did not use direct readback");
                require(calls == (sf.reset || i == 9 ? 2u : 1u), "Fast bridge changed the number of model calls");
                const auto facts = stage.facts();
                require(facts.interleaved == !missing, "Fast bridge selected a stale motion path");
                if (!arm)
                    require(!facts.stable_inputs && !facts.descriptor_hits, "Borrowed handles persisted");
                else if (!generation && i < 7)
                {
                    require(facts.stable_inputs, "Stable bridge views bypassed");
                    hits += facts.descriptor_hits;
                }
                transition(cmd, result, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all,
                           VK_ACCESS_MEMORY_WRITE_BIT, transfer, VK_ACCESS_TRANSFER_READ_BIT);
                copy.bufferOffset = rgb.plane * (arm + 1);
                vkCmdCopyImageToBuffer(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, rgb.staging, 1, &copy);
                transition(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                           VK_ACCESS_TRANSFER_READ_BIT, all, rw);
            }
            VkMemoryBarrier visible { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
            visible.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            visible.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &visible, 0, nullptr, 0, nullptr);
            VK_OK(vkEndCommandBuffer(cmd));
            VkSubmitInfo submit { VK_STRUCTURE_TYPE_SUBMIT_INFO };
            submit.commandBufferCount = 1;
            submit.pCommandBuffers = &cmd;
            VK_OK(vkQueueSubmit(gpu.queue, 1, &submit, VK_NULL_HANDLE));
            VK_OK(vkQueueWaitIdle(gpu.queue)); // Test-only readback and explicit retirement of the previous inputs.
            rgb.compare();
        }
    }
    require(hits > 0, "No immutable descriptor reuse observed");
    std::printf("PASS Vulkan owned vs transient: %u frames, %u pixels, 4 generations, %u initial descriptor hits\n",
                frames, frames * cfg.width * cfg.height, hits);
}
} // namespace

int main(int argc, char** argv)
try
{
    require(argc == 2 || (argc == 3 && !std::strcmp(argv[2], "--timing")),
            "Usage: reno_gpu216_vk shader_directory [--timing]");
    option("NR_RENODX_ROBUST", "1"); // No dependency on VK_EXT_pipeline_robustness.
    option("NR_RDX_DIRECT_READBACK", "1");
    option("NR_RDX_SDR_INPLACE", "1");
    option("NR_RDX_CD", "0");
    option("NR_RENODX_PROF", "0");
    Gpu gpu;
    gpu.open(argc == 3);
    std::puts("Real Vulkan RenoDX encode/decode with a synthetic proxy rotation in place of model inference");
    for (auto format : { VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_B8G8R8A8_UNORM, VK_FORMAT_A2B10G10R10_UNORM_PACK32,
                         VK_FORMAT_R16G16B16A16_SFLOAT })
        test(gpu, argv[1], format, 257, 145);
    test(gpu, argv[1], VK_FORMAT_R16G16B16A16_SFLOAT, 1708, 960);
    // Force a two-blit control independently of the optional packed float capabilities.
    // This RGBA8 control exercises the transfers, it is not a production colour configuration.
    test(gpu, argv[1], VK_FORMAT_R8G8B8A8_UNORM, 1708, 960, true);
    test(gpu, argv[1], VK_FORMAT_B10G11R11_UFLOAT_PACK32, 1708, 960, true);
    test(gpu, argv[1], VK_FORMAT_R8G8B8A8_UNORM, 3840, 2160);
    if (!gpu.queries)
        stableViews217(gpu, argv[1]);
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "FAIL RenoDX Vulkan A/B: %s\n", e.what());
    return 1;
}
