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

#include "renodx_sdr_copy_140_spies.hpp"

namespace nr::renodx {
extern unsigned fixture_copy_ins;
extern unsigned fixture_copy_outs;
}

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

// Compiles against the pre-change Stage so RED tests missing behavior, not declarations.
template<class T> void owned(T& fr, uint32_t family) {
    if constexpr (requires { fr.owned_sdr_input; fr.owned_queue_family; }) {
        fr.owned_sdr_input = !std::getenv("FIXTURE_LEGACY");
        fr.owned_queue_family = family;
    }
}
struct Scenario {
    const char* name;
    VkFormat format = VK_FORMAT_R8G8B8A8_UNORM;
    uint32_t passes = 1, codec = 2;
    bool first = false, look = false, prep = false, bypass = false, bad_layout = false, downscale = false;
    bool different_output = false, unknown_usage = false, geometry_replaced = false;
    bool no_optin=false, no_ticket=false, age_ticket=false, bad_family=false, fast4=false;
    int fault=0;
};

void run(Fixture& f, const char* shaders, std::ofstream& stream, const Scenario& sc) {
    const bool fp16 = sc.format == VK_FORMAT_R16G16B16A16_SFLOAT;
    const uint32_t NW = sc.downscale ? 49 : W, NH = sc.downscale ? 33 : H;
    const size_t bytes = size_t(W) * H * (fp16 ? 8 : 4), first_bytes = size_t(W) * H * 16;
    const size_t proxy_bytes = size_t(NW) * NH * 8;
    const size_t pass_stride = proxy_bytes + bytes;
    const size_t data_bytes = (sc.bypass ? 0 : sc.passes) * pass_stride + bytes + (sc.first ? first_bytes : 0);
    const Buffer upload = f.buffer(bytes);
    const Buffer readback = f.buffer(data_bytes);
    const Image input = f.image(sc.format, W, H);
    const Image next = sc.geometry_replaced ? f.image(sc.format, W, H) : Image{};
    const Image distinct = sc.different_output ? f.image(sc.format, W, H) : Image{};
    const Image first = sc.first ? f.image(VK_FORMAT_R32G32B32A32_SFLOAT, W, H) : Image{};
    nr::renodx::StageConfig config;
    const std::string shader_root(shaders);
    VkFormat storage_format = sc.format == VK_FORMAT_R8G8B8A8_SRGB ? VK_FORMAT_R8G8B8A8_UNORM : sc.format;
    VkFormatProperties format_properties{};
    vkGetPhysicalDeviceFormatProperties(f.host.physical, storage_format, &format_properties);
    if (!(format_properties.optimalTilingFeatures & VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT) ||
        (std::getenv("FIXTURE_TYPED") && storage_format == VK_FORMAT_B8G8R8A8_UNORM))
        storage_format = VK_FORMAT_R16G16B16A16_SFLOAT;
    std::printf("%s storage_format=%d\n", sc.name, int(storage_format));
    std::fflush(stdout);
    config.shaders = shader_root;
    if (std::getenv("FIXTURE_TYPED"))
        config.shaders += storage_format == VK_FORMAT_R16G16B16A16_SFLOAT ? "/rgba16f" : "/rgba8";
    config.width = W; config.height = H; config.nr_width = NW; config.nr_height = NH;
    config.frame_format = sc.format;
    config.first_format = sc.first ? VK_FORMAT_R32G32B32A32_SFLOAT : VK_FORMAT_UNDEFINED;
    config.settings.passes = sc.passes;
    config.settings.codec_mode = sc.codec;
    config.settings.nr_enabled = !sc.bypass;
    if (sc.look) {
        config.settings.look_mode = true;
        config.settings.look_colour = .7f;
        config.settings.look_halo = .4f;
        config.settings.look_stabilize = 1;
    }
    if (sc.downscale) config.settings.look_upsample = 2;
    nr::renodx::fixture_copy_ins = nr::renodx::fixture_copy_outs = 0;
    unsigned total_callbacks = 0, output_changes = 0;
    constexpr unsigned frames = 4;
    {
        Stage stage(f.host, config);
        if (sc.first) assert(stage.exports_first());
        for (unsigned frame = 0; frame < frames; ++frame) {
            const VkImage colour = frame >= 2 && next.image ? next.image : input.image;
            const VkImage output = distinct.image ? distinct.image : colour;
            if (fp16) {
                auto* texels = static_cast<uint16_t*>(upload.map);
                const uint16_t seed[] = {0x0000u, 0x2800u, 0x3555u, 0x3800u, 0x3c00u, 0x4000u};
                for (size_t i = 0; i < bytes / 2; ++i) texels[i] = seed[(i * 7 + i / 31 + frame) % std::size(seed)];
            } else {
                auto* texels = static_cast<uint8_t*>(upload.map);
                for (size_t i = 0; i < bytes; ++i) texels[i] = uint8_t(i * 29 + i / 128 + frame * 17);
            }
            const auto layout = sc.bad_layout ? kSrc : kGeneral;
            f.begin();
            f.transition(colour, VK_IMAGE_LAYOUT_UNDEFINED, kDst, kAll, 0, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT);
            const auto copy = f.region(W, H);
            vkCmdCopyBufferToImage(f.cmd, upload.buffer, colour, kDst, 1, &copy);
            f.transition(colour, kDst, layout, kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, kAll, kRW);
            if (distinct.image)
                f.transition(output, VK_IMAGE_LAYOUT_UNDEFINED, layout, kAll, 0, kAll, kRW);
            auto ticket = std::make_shared<nr::gpu::Recording>();
            ticket->allow_fallback = sc.age_ticket;
            bool completed = false;
            ticket->submitted([&completed] { return completed; });
            nr::gpu::Scope scope(sc.no_ticket ? nr::gpu::Ticket{} : ticket);
            StageFrame fr;
            owned(fr, f.host.queue_family);
            if(sc.no_optin)fr.owned_sdr_input=false;
            if(sc.bad_family)fr.owned_queue_family=VK_QUEUE_FAMILY_IGNORED;
            nr::fast::FramePlan fast;
            if(sc.fast4){fast.requested.method=4;fr.colour.fast_plan=&fast;}
            fr.colour.image = colour;
            fr.colour.format = sc.format;
            fr.colour.width = W;
            fr.colour.height = H;
            fr.colour.usage = sc.unknown_usage ? 0 : kBridgeUsage;
            fr.colour.before = fr.colour.after = layout;
            fr.output = fr.colour;
            fr.output.image = output;
            fr.first = first.image;
            fr.after_upscale = false;
            fr.reset = frame == 0;
            if (sc.prep) {
                fr.preprocess.enabled = true;
                fr.preprocess.exposure = 2;
                fr.preprocess.bias_ev = .375f;
                fr.preprocess.curve = 3;
            }
            unsigned callbacks = 0;
            auto callback = [&](uint32_t pass, const nr::ColourFrame& proxy, const nr::ColourFrame& neural, bool) {
                assert(pass == callbacks++);
                assert(proxy.image != colour && neural.image != colour && proxy.image != neural.image);
                f.ordered(kAll, kRW, kTransfer, VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT);
                f.capture(proxy.image, kGeneral, readback.buffer, NW, NH, pass * pass_stride);
                f.capture(colour, layout, readback.buffer, W, H, pass * pass_stride + proxy_bytes);
                const VkClearColorValue fake_neural{{.28f + .07f * pass, .52f - .04f * pass, .67f, .5f}};
                const VkImageSubresourceRange colour_range{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
                vkCmdClearColorImage(f.cmd, neural.image, kGeneral, &fake_neural, 1, &colour_range);
                f.ordered(kTransfer, VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT, kAll, kRW);
            };
            if (f.query) {
                vkCmdResetQueryPool(f.cmd, f.query, 0, 2);
                vkCmdWriteTimestamp(f.cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, f.query, 0);
            }
            spy_source=colour;spy_fault=sc.fault;spy_allocation=0;spy_required_sets=sc.codec?4:2;
            spy_current_pool={};spy_borrow_binds=0;spy_final_barrier=false;
            spy_recording=true;spy_retirement_proven=false;
            const unsigned ran = stage.record(f.cmd, fr, callback);
            spy_recording=false;
            if(spy_current_pool){assert(spy_borrow_binds==spy_required_sets);assert(spy_final_barrier);}
            else assert(spy_borrow_binds==0);
            if (f.query) vkCmdWriteTimestamp(f.cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, f.query, 1);
            assert(ran == callbacks && ran == (sc.bypass ? 0u : sc.passes));
            if (sc.first) assert(stage.first_written());
            const size_t final_offset = ran * pass_stride;
            f.transition(output, layout, kSrc, kAll, kRW, kTransfer, VK_ACCESS_TRANSFER_READ_BIT);
            f.capture(output, kSrc, readback.buffer, W, H, final_offset);
            if (sc.first) {
                f.transition(first.image, kGeneral, kSrc, kAll, kRW, kTransfer, VK_ACCESS_TRANSFER_READ_BIT);
                f.capture(first.image, kSrc, readback.buffer, W, H, final_offset + bytes);
            }
            f.ordered(kTransfer, VK_ACCESS_TRANSFER_WRITE_BIT, VK_PIPELINE_STAGE_HOST_BIT, VK_ACCESS_HOST_READ_BIT);
            f.submit();
            spy_retirement_proven=true;
            completed = true;
            ticket->seal();
            assert(ticket->ready());
            const char* data = static_cast<const char*>(readback.map);
            for (unsigned pass = 0; pass < ran; ++pass)
                assert(std::memcmp(data + pass * pass_stride + proxy_bytes, upload.map, bytes) == 0);
            output_changes += std::memcmp(data + final_offset, upload.map, bytes) != 0;
            if (sc.first && ran > 1) {
                assert(std::memcmp(data + final_offset + bytes, data + pass_stride + proxy_bytes, bytes) != 0);
            }
            stream.write(data, data_bytes);
            total_callbacks += callbacks;
        }
    }
    assert(spy_views.empty()&&spy_pools.empty()&&spy_sets.empty());
    assert(output_changes == (sc.bypass ? 0u : frames));
    const bool eligible = !fp16 && sc.format != VK_FORMAT_R8G8B8A8_SRGB && !sc.look &&
        !sc.downscale && !sc.bad_layout && !sc.different_output && !sc.unknown_usage && !sc.bypass &&
        !sc.no_optin && !sc.no_ticket && !sc.age_ticket && !sc.bad_family && !sc.fast4 && !sc.fault;
    const unsigned expected_in = sc.bypass || (eligible && !std::getenv("FIXTURE_LEGACY")) ? 0u : frames;
    if (nr::renodx::fixture_copy_ins != expected_in) {
        std::fprintf(stderr, "FAIL %s: copy_in=%u expected=%u\n", sc.name,
                     nr::renodx::fixture_copy_ins, expected_in);
        throw std::runtime_error("owned SDR copy was not removed");
    }
    assert(nr::renodx::fixture_copy_outs == (sc.bypass ? 0u : frames));
    std::printf("%s frames=%u callbacks=%u copy_in=%u copy_out=%u captured=%zu output_changes=%u\n",
                sc.name, frames, total_callbacks, nr::renodx::fixture_copy_ins, nr::renodx::fixture_copy_outs,
                data_bytes * frames, output_changes);
    f.destroy(first); f.destroy(distinct); f.destroy(next); f.destroy(input); f.destroy(readback); f.destroy(upload);
}
// Recording-only stress: commands are abandoned/reset, never submitted. Real resource
// objects and production Stage collection are exercised with deliberately delayed ticket proof.
void lifetime(Fixture& f,const char* shaders){
    if(std::getenv("FIXTURE_LEGACY"))return;
    nr::renodx::StageConfig c;c.shaders=std::string(shaders)+"/rgba8";
    c.width=c.nr_width=W;c.height=c.nr_height=H;c.frame_format=VK_FORMAT_R8G8B8A8_UNORM;
    auto image=f.image(c.frame_format,W,H), replacement=f.image(c.frame_format,W,H);
    std::vector<nr::gpu::Ticket> tickets;
    std::vector<std::shared_ptr<bool>> flags;
    {
      Stage stage(f.host,c);
      StageFrame fr;owned(fr,f.host.queue_family);
      fr.colour.width=W;fr.colour.height=H;fr.colour.format=c.frame_format;fr.colour.usage=kBridgeUsage;
      spy_fault=0;spy_retirement_proven=false;spy_required_sets=4;
      for(unsigned i=0;i<70;++i){
        auto proof=std::make_shared<nr::gpu::Recording>();proof->allow_fallback=false;
        auto flag=std::make_shared<bool>(false);proof->submitted([flag]{return *flag;});
        tickets.push_back(proof);flags.push_back(flag);nr::gpu::Scope scope(proof);
        fr.colour.image=i<35?image.image:replacement.image;fr.output=fr.colour;
        spy_source=fr.colour.image;spy_allocation=0;spy_current_pool={};spy_borrow_binds=0;
        f.begin();spy_recording=true;
        // Includes a callback failure after encode: the optional objects must still survive.
        try{stage.record(f.cmd,fr,[i](auto,const auto&,const auto&,bool){if(i==69)throw std::runtime_error("abandoned callback");});}
        catch(const std::runtime_error&){assert(i==69);}
        spy_recording=false;vk(vkEndCommandBuffer(f.cmd));proof->seal();
        assert(spy_views.size()==i+1 && spy_pools.size()==i+1);
      }
      nr::gpu::submissions+=10000;
      for(auto&t:tickets)t->touched-=std::chrono::hours(24);
      auto disabled=c.settings;disabled.nr_enabled=false;stage.set(disabled);
      f.begin();stage.record(f.cmd,fr,{});vk(vkEndCommandBuffer(f.cmd));
      assert(spy_views.size()==70); // no age-driven pool reset/destruction
      for(unsigned i=1;i<flags.size();++i)*flags[i]=true;
      f.begin();stage.record(f.cmd,fr,{});vk(vkEndCommandBuffer(f.cmd));
      assert(spy_views.size()==1 && spy_pools.size()==1); // one incomplete proof retained
      *flags[0]=true;
      f.begin();stage.record(f.cmd,fr,{});vk(vkEndCommandBuffer(f.cmd));
      assert(spy_views.empty()&&spy_pools.empty());
      // A new recording after cancellation gets fresh descriptors; Stage destruction may
      // use external owner proof (no commands escaped here), independently of its slot atom.
      stage.set(c.settings);auto proof=std::make_shared<nr::gpu::Recording>();proof->allow_fallback=false;
      proof->submitted([]{return false;});nr::gpu::Scope scope(proof);
      f.begin();spy_recording=true;stage.record(f.cmd,fr,[](auto,const auto&,const auto&,bool){});
      spy_recording=false;vk(vkEndCommandBuffer(f.cmd));proof->seal();
      assert(spy_views.size()==1);spy_retirement_proven=true;
    }
    assert(spy_views.empty()&&spy_pools.empty()&&spy_sets.empty());
    f.destroy(replacement);f.destroy(image);
    std::puts("PASS actual Stage: 70 delayed/abandoned records, same-size source replacement, callback failure, strict age, partial/full cancellation proof, fresh retry, external owner retirement");
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    Fixture fixture;
    fixture.query_stale();
    std::ofstream out(argv[2], std::ios::binary);
    if (!out) return 3;
    const Scenario scenarios[] = {
        {"rgba_default"},
        {.name="bgra_first_2pass", .format=VK_FORMAT_B8G8R8A8_UNORM, .passes=2, .first=true},
        {.name="rgba_first_2pass_prep", .passes=2, .first=true, .prep=true},
        {.name="rgba_geometry_replaced", .passes=2, .first=true, .geometry_replaced=true},
        {.name="rgba_classic", .codec=0},
        {.name="srgb_fallback", .format=VK_FORMAT_R8G8B8A8_SRGB, .passes=2, .first=true},
        {.name="float_encoded_fallback", .format=VK_FORMAT_R16G16B16A16_SFLOAT, .passes=2, .first=true},
        {.name="look_fallback", .passes=2, .first=true, .look=true},
        {.name="scale_fallback", .passes=2, .downscale=true},
        {.name="layout_fallback", .bad_layout=true},
        {.name="distinct_output_fallback", .passes=2, .different_output=true},
        {.name="unknown_usage_fallback", .unknown_usage=true},
        {.name="bypass_fallback", .bypass=true},
        {.name="old_caller_fallback", .no_optin=true},
        {.name="missing_ticket_fallback", .no_ticket=true},
        {.name="age_ticket_fallback", .age_ticket=true},
        {.name="unknown_family_fallback", .bad_family=true},
        {.name="new_fast_fallback", .fast4=true},
        {.name="view_failure", .fault=1},
        {.name="pool_failure", .fault=2},
        {.name="encode_set_failure", .fault=3},
        {.name="decode_set_failure", .fault=4},
        {.name="reduce_set_failure", .fault=5},
        {.name="apply_set_failure", .fault=6},
    };
    const char* selected = std::getenv("FIXTURE_CASE");
    for (const auto& scenario : scenarios) {
        if (selected && std::string_view(scenario.name) != selected) continue;
        if (scenario.look && fixture.properties.limits.maxPushConstantsSize < 140) {
            std::puts("look_fallback skipped: 140-byte push exceeds device limit");
            continue;
        }
        run(fixture, argv[1], out, scenario);
    }
    lifetime(fixture,argv[1]);
    return out ? 0 : 4;
}
