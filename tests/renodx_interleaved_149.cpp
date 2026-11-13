#include "nr_renodx.hpp"
#include "nr_gpu_completion.hpp"

#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string_view>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>



namespace {
using nr::renodx::Stage;
using nr::renodx::StageFrame;
constexpr auto kBridgeUsage = VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT |
                              VK_IMAGE_USAGE_SAMPLED_BIT;
constexpr auto kAll = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
constexpr auto kTransfer = VK_PIPELINE_STAGE_TRANSFER_BIT;
constexpr auto kRW = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT;
constexpr auto kGeneral = VK_IMAGE_LAYOUT_GENERAL;
constexpr auto kSrc = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
constexpr auto kDst = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
constexpr uint32_t W = 65, H = 47;

void vk(VkResult r) {
    if (r != VK_SUCCESS) throw std::runtime_error("VkResult " + std::to_string(r));
}

struct Buffer { VkBuffer buffer{}; VkDeviceMemory memory{}; void* map{}; };
struct Image { VkImage image{}; VkDeviceMemory memory{}; };

struct Fixture {
    nr::HostDevice host;
    VkPhysicalDeviceProperties properties{};
    VkPhysicalDeviceMemoryProperties memory{};
    VkCommandPool pool{};
    VkCommandBuffer cmd{};
    VkFence fence{};
    VkQueryPool query{};
    uint32_t timestamp_bits{};

    Fixture() {
        VkApplicationInfo ai{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        ai.apiVersion = VK_API_VERSION_1_3;
        VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ii.pApplicationInfo = &ai;
        vk(vkCreateInstance(&ii, nullptr, &host.instance));
        uint32_t count = 0;
        vk(vkEnumeratePhysicalDevices(host.instance, &count, nullptr));
        if (!count) throw std::runtime_error("No software Vulkan device");
        std::vector<VkPhysicalDevice> devices(count);
        vk(vkEnumeratePhysicalDevices(host.instance, &count, devices.data()));
        host.physical = devices.front();
        vkGetPhysicalDeviceProperties(host.physical, &properties);
        vkGetPhysicalDeviceMemoryProperties(host.physical, &memory);
        vkGetPhysicalDeviceQueueFamilyProperties(host.physical, &count, nullptr);
        std::vector<VkQueueFamilyProperties> families(count);
        vkGetPhysicalDeviceQueueFamilyProperties(host.physical, &count, families.data());
        for (; host.queue_family < count; ++host.queue_family)
            if ((families[host.queue_family].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT)) ==
                (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT)) break;
        if (host.queue_family == count) throw std::runtime_error("No graphics+compute queue");
        timestamp_bits = families[host.queue_family].timestampValidBits;
        std::printf("device=%s timestamp_valid_bits=%u timestamp_ns=%g\n", properties.deviceName,
                    timestamp_bits, properties.limits.timestampPeriod);
        std::fflush(stdout);
        VkPhysicalDeviceVulkan13Features f13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
        VkPhysicalDeviceVulkan12Features f12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, &f13};
        VkPhysicalDeviceFeatures2 features{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f12};
        vkGetPhysicalDeviceFeatures2(host.physical, &features);
        std::printf("formatless_storage_read=%u formatless_storage_write=%u max_push_bytes=%u\n",
                    features.features.shaderStorageImageReadWithoutFormat,
                    features.features.shaderStorageImageWriteWithoutFormat, properties.limits.maxPushConstantsSize);
        std::fflush(stdout);
        float priority = 1.f;
        VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qi.queueFamilyIndex = host.queue_family;
        qi.queueCount = 1;
        qi.pQueuePriorities = &priority;
        VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &features};
        di.queueCreateInfoCount = 1;
        di.pQueueCreateInfos = &qi;
        vk(vkCreateDevice(host.physical, &di, nullptr, &host.device));
        vkGetDeviceQueue(host.device, host.queue_family, 0, &host.queue);
        VkCommandPoolCreateInfo pi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        pi.queueFamilyIndex = host.queue_family;
        vk(vkCreateCommandPool(host.device, &pi, nullptr, &pool));
        VkCommandBufferAllocateInfo ci{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ci.commandPool = pool;
        ci.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
        ci.commandBufferCount = 1;
        vk(vkAllocateCommandBuffers(host.device, &ci, &cmd));
        VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        vk(vkCreateFence(host.device, &fi, nullptr, &fence));
        if (timestamp_bits) {
            VkQueryPoolCreateInfo q{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
            q.queryType = VK_QUERY_TYPE_TIMESTAMP;
            q.queryCount = 2;
            vk(vkCreateQueryPool(host.device, &q, nullptr, &query));
        }
    }

    ~Fixture() {
        if (query) vkDestroyQueryPool(host.device, query, nullptr);
        vkDestroyFence(host.device, fence, nullptr);
        vkDestroyCommandPool(host.device, pool, nullptr);
        vkDestroyDevice(host.device, nullptr);
        vkDestroyInstance(host.instance, nullptr);
    }

    VkDeviceMemory allocate(VkMemoryRequirements r, VkMemoryPropertyFlags flags) {
        for (uint32_t i = 0; i < memory.memoryTypeCount; ++i) {
            if (!(r.memoryTypeBits & (1u << i)) || (memory.memoryTypes[i].propertyFlags & flags) != flags) continue;
            VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
            ai.allocationSize = r.size;
            ai.memoryTypeIndex = i;
            VkDeviceMemory result{};
            vk(vkAllocateMemory(host.device, &ai, nullptr, &result));
            return result;
        }
        throw std::runtime_error("No suitable memory type");
    }

    Buffer buffer(size_t bytes) {
        Buffer b;
        VkBufferCreateInfo ci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        ci.size = bytes;
        ci.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        vk(vkCreateBuffer(host.device, &ci, nullptr, &b.buffer));
        VkMemoryRequirements req{};
        vkGetBufferMemoryRequirements(host.device, b.buffer, &req);
        b.memory = allocate(req, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
        vk(vkBindBufferMemory(host.device, b.buffer, b.memory, 0));
        vk(vkMapMemory(host.device, b.memory, 0, bytes, 0, &b.map));
        return b;
    }

    Image image(VkFormat format, uint32_t width, uint32_t height) {
        Image i;
        VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ci.imageType = VK_IMAGE_TYPE_2D;
        ci.format = format;
        ci.extent = {width, height, 1};
        ci.mipLevels = ci.arrayLayers = 1;
        ci.samples = VK_SAMPLE_COUNT_1_BIT;
        ci.tiling = VK_IMAGE_TILING_OPTIMAL;
        ci.usage = kBridgeUsage;
        vk(vkCreateImage(host.device, &ci, nullptr, &i.image));
        VkMemoryRequirements req{};
        vkGetImageMemoryRequirements(host.device, i.image, &req);
        i.memory = allocate(req, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        vk(vkBindImageMemory(host.device, i.image, i.memory, 0));
        return i;
    }

    void destroy(Buffer b) {
        vkUnmapMemory(host.device, b.memory);
        vkDestroyBuffer(host.device, b.buffer, nullptr);
        vkFreeMemory(host.device, b.memory, nullptr);
    }

    void destroy(Image i) {
        if (!i.image) return;
        vkDestroyImage(host.device, i.image, nullptr);
        vkFreeMemory(host.device, i.memory, nullptr);
    }

    void transition(VkImage i, VkImageLayout old_layout, VkImageLayout new_layout,
                    VkPipelineStageFlags before, VkAccessFlags src, VkPipelineStageFlags after, VkAccessFlags dst) {
        VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        b.srcAccessMask = src; b.dstAccessMask = dst;
        b.oldLayout = old_layout; b.newLayout = new_layout;
        b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        b.image = i; b.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
        vkCmdPipelineBarrier(cmd, before, after, 0, 0, nullptr, 0, nullptr, 1, &b);
    }

    void ordered(VkPipelineStageFlags before, VkAccessFlags src, VkPipelineStageFlags after, VkAccessFlags dst) {
        VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        b.srcAccessMask = src; b.dstAccessMask = dst;
        vkCmdPipelineBarrier(cmd, before, after, 0, 1, &b, 0, nullptr, 0, nullptr);
    }

    static VkBufferImageCopy region(uint32_t width, uint32_t height, VkDeviceSize offset = 0) {
        VkBufferImageCopy copy{};
        copy.bufferOffset = offset;
        copy.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
        copy.imageExtent = {width, height, 1};
        return copy;
    }

    void capture(VkImage i, VkImageLayout layout, VkBuffer b, uint32_t width, uint32_t height, VkDeviceSize offset) {
        const auto copy = region(width, height, offset);
        vkCmdCopyImageToBuffer(cmd, i, layout, b, 1, &copy);
    }

    void begin() {
        vk(vkResetCommandBuffer(cmd, 0));
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        vk(vkBeginCommandBuffer(cmd, &bi));
    }

    void submit() {
        vk(vkEndCommandBuffer(cmd));
        vk(vkResetFences(host.device, 1, &fence));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        si.commandBufferCount = 1;
        si.pCommandBuffers = &cmd;
        vk(vkQueueSubmit(host.queue, 1, &si, fence));
        vk(vkWaitForFences(host.device, 1, &fence, VK_TRUE, UINT64_MAX));
    }

    // Actual query behavior with reset and writes merely recorded into a new
    // command buffer. Old ready results can still be read before submission.
    void query_stale() {
        if (!query) return;
        auto write = [&] {
            vkCmdResetQueryPool(cmd, query, 0, 2);
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, query, 0);
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, query, 1);
        };
        auto read = [&] {
            std::array<uint64_t, 4> data{};
            vk(vkGetQueryPoolResults(host.device, query, 0, 2, sizeof data, data.data(), 16,
                                     VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WITH_AVAILABILITY_BIT));
            assert(data[1] && data[3]);
            return data;
        };
        begin(); write(); submit();
        const auto completed = read();
        begin(); write();
        const auto old_ready = read();
        assert(old_ready == completed);
        submit();
        const auto new_ready = read();
        assert(new_ready[0] != old_ready[0] || new_ready[2] != old_ready[2]);
        std::puts("query_stale=ready_old_pair_observed_before_new_submit");
    }
};


// Lemmylevni 1.4.9: Passes (fast) Interleaved (mochi 0.0.9, ported) on the actual RenoDX Stage, software Vulkan.
// The fake network writes a constant answer, so legacy N passes and Interleaved N reach the same proxy-space answer on a
// still picture; this checks the slot schedule (reset: every slot, then one a frame in turn), the history handed to
// each slot's network, that the IL programs load and dispatch, and that the output matches legacy N within fp16.
std::vector<uint8_t> run_case(Fixture& f, const char* shaders, uint32_t passes, uint32_t interleaved, uint32_t preset,
                              unsigned frames, std::vector<uint32_t>* schedule, unsigned* histories, float move = 0.f) {
    const VkFormat format = VK_FORMAT_R8G8B8A8_UNORM;
    const size_t bytes = size_t(W) * H * 4;
    const Buffer upload = f.buffer(bytes);
    const Buffer readback = f.buffer(bytes);
    const Image input = f.image(format, W, H);
    const Image motion = f.image(VK_FORMAT_R16G16_SFLOAT, W, H);
    nr::renodx::StageConfig config;
    config.shaders = std::string(shaders) + "/rgba8";
    config.width = W; config.height = H; config.nr_width = W; config.nr_height = H;
    config.frame_format = format;
    config.settings.passes = passes;
    config.settings.codec_mode = 2;
    config.settings.interleaved_passes = interleaved;
    config.settings.interleaved_preset = preset;
    std::vector<uint8_t> last(bytes);
    {
        Stage stage(f.host, config);
        for (unsigned frame = 0; frame < frames; ++frame) {
            auto* texels = static_cast<uint8_t*>(upload.map);
            for (size_t i = 0; i < bytes; ++i) texels[i] = uint8_t(i * 29 + i / 128);   // a still picture
            f.begin();
            f.transition(input.image, VK_IMAGE_LAYOUT_UNDEFINED, kDst, kAll, 0, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT);
            const auto copy = f.region(W, H);
            vkCmdCopyBufferToImage(f.cmd, upload.buffer, input.image, kDst, 1, &copy);
            f.transition(input.image, kDst, kGeneral, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, kAll, kRW);
            f.transition(motion.image, VK_IMAGE_LAYOUT_UNDEFINED, kDst, kAll, 0, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT);
            const VkClearColorValue still{{move, -0.5f * move, 0.f, 0.f}};
            const VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
            vkCmdClearColorImage(f.cmd, motion.image, kDst, &still, 1, &range);
            f.transition(motion.image, kDst, kGeneral, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, kAll, kRW);
            auto ticket = std::make_shared<nr::gpu::Recording>();
            bool completed = false;
            ticket->submitted([&completed] { return completed; });
            nr::gpu::Scope scope(ticket);
            StageFrame fr;
            fr.colour.image = input.image; fr.colour.format = format; fr.colour.width = W; fr.colour.height = H;
            fr.colour.usage = kBridgeUsage; fr.colour.before = fr.colour.after = kGeneral;
            fr.output = fr.colour;
            fr.motion = fr.colour;
            fr.motion.image = motion.image; fr.motion.format = VK_FORMAT_R16G16_SFLOAT;
            fr.motion_scale_x = fr.motion_scale_y = 1.f;
            fr.after_upscale = false;
            fr.reset = frame == 0;
            auto network = [&](uint32_t pass, const nr::ColourFrame&, const nr::ColourFrame& neural, bool) {
                if (schedule) schedule->push_back(frame * 16 + pass);
                const auto nm = stage.network_motion();
                if (histories && nm.history.image) ++*histories;
                f.ordered(kAll, kRW, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT);
                const VkClearColorValue answer{{.30f, .55f, .65f, .5f}};
                vkCmdClearColorImage(f.cmd, neural.image, kGeneral, &answer, 1, &range);
                f.ordered(kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, kAll, kRW);
            };
            stage.record(f.cmd, fr, network);
            f.transition(input.image, kGeneral, kSrc, kAll, kRW, kTransfer, VK_ACCESS_TRANSFER_READ_BIT);
            f.capture(input.image, kSrc, readback.buffer, W, H, 0);
            f.ordered(kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, VK_PIPELINE_STAGE_HOST_BIT, VK_ACCESS_HOST_READ_BIT);
            f.submit();
            completed = true;
            ticket->seal();
            const auto& facts=stage.facts();
            if (interleaved >= 2) {
                assert(facts.interleaved && facts.il_motion);
                assert(!facts.il_depth && facts.il_reset==(frame==0));
            } else {
                assert(!facts.interleaved && !facts.il_depth && !facts.il_reset);
            }
            std::memcpy(last.data(), readback.map, bytes);
        }
    }
    f.destroy(motion); f.destroy(input); f.destroy(readback); f.destroy(upload);
    return last;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    Fixture fixture;
    int failures = 0;
    for (uint32_t preset : {1u, 2u}) {
        for (uint32_t n : {2u, 3u, 4u}) {
            std::vector<uint32_t> schedule;
            unsigned histories = 0;
            const unsigned frames = 2 * n + 2;
            const auto il = run_case(fixture, argv[1], 1, n, preset, frames, &schedule, &histories);
            const auto legacy = run_case(fixture, argv[1], n, 0, 1, frames, nullptr, nullptr);
            // the schedule: frame 0 every slot, then slot (k mod n) on frame k (il_frame counts from 1 after the reset)
            std::vector<uint32_t> want;
            for (uint32_t j = 0; j < n; ++j) want.push_back(j);
            for (unsigned k = 1; k < frames; ++k) want.push_back(k * 16 + (k % n));
            const bool schedule_ok = schedule == want;
            const bool history_ok = histories == frames - 1;   // every non-reset frame's slot gets its one frame old history
            int worst = 0;
            for (size_t i = 0; i < il.size(); ++i) worst = std::max(worst, std::abs(int(il[i]) - int(legacy[i])));
            const bool close = worst <= 2;   // 8-bit output, fp16 increments
            std::printf("preset %u N=%u frames=%u schedule %s history %u/%u max |IL - legacy N| = %d %s\n", preset, n,
                        frames, schedule_ok ? "ok" : "WRONG", histories, frames - 1, worst,
                        schedule_ok && history_ok && close ? "PASS" : "FAIL");
            if (!(schedule_ok && history_ok && close)) {
                ++failures;
                for (auto s : schedule) std::printf(" %u.%u", s / 16, s % 16);
                std::printf("\n");
            }
        }
    }
    // Vectors that say 2% / -1% of the frame a frame over a picture that does not move (vectors that lie, as on a
    // cut): the slots' increments are moved and the anti-ghost tests run. Not equal to legacy by design (increments
    // land where the picture differs); the check is no runaway: within a quarter of the range of the constant answer.
    for (uint32_t preset : {1u, 2u}) {
        const auto moving = run_case(fixture, argv[1], 1, 3, preset, 9, nullptr, nullptr, 0.02f);
        const auto legacy = run_case(fixture, argv[1], 3, 0, 1, 9, nullptr, nullptr, 0.02f);
        int worst = 0;
        for (size_t i = 0; i < moving.size(); ++i) worst = std::max(worst, std::abs(int(moving[i]) - int(legacy[i])));
        std::printf("moving preset %u N=3: max |IL - legacy 3| = %d %s\n", preset, worst, worst <= 64 ? "PASS (bounded)" : "FAIL");
        failures += worst > 64;
    }
    return failures ? 1 : 0;
}
