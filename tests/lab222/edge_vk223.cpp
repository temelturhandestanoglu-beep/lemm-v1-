// Headless guard replay on a Vulkan CPU ICD. Offline test only, all CPU waits belong to this tool.
// Each process uses one pipeline and one reusable command buffer. Binary input and output via Python.
#include <vulkan/vulkan.h>

#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
void require(bool ok, const char* what)
{
    if (!ok)
        throw std::runtime_error(what);
}
void check(VkResult result)
{
    if (result != VK_SUCCESS)
        throw std::runtime_error("VkResult " + std::to_string(result));
}
void readBytes(void* p, size_t n)
{
    require(fread(p, 1, n, stdin) == n, "truncated input");
}

constexpr VkImageSubresourceRange range { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
constexpr VkPipelineStageFlags compute = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, host = VK_PIPELINE_STAGE_HOST_BIT;
constexpr auto general = VK_IMAGE_LAYOUT_GENERAL;

struct Image
{
    VkImage image {};
    VkImageView view {};
    VkDeviceMemory memory {};
    unsigned char* data {};
    VkDeviceSize pitch {};
};
struct Replay
{
    VkInstance instance {};
    VkPhysicalDevice physical {};
    VkDevice device {};
    VkQueue queue {};
    VkCommandPool pool {};
    VkCommandBuffer cmd {};
    VkDescriptorPool descriptors {};
    VkDescriptorSetLayout layout {};
    VkPipelineLayout pipelineLayout {};
    VkShaderModule module {};
    VkPipeline pipeline {};
    VkBuffer buffer {};
    VkDeviceMemory uniform {};
    Image tex[4] {};

    void open()
    {
        VkApplicationInfo app { VK_STRUCTURE_TYPE_APPLICATION_INFO };
        app.apiVersion = VK_API_VERSION_1_1;
        VkInstanceCreateInfo info { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
        info.pApplicationInfo = &app;
        check(vkCreateInstance(&info, nullptr, &instance));
        uint32_t n = 0;
        check(vkEnumeratePhysicalDevices(instance, &n, nullptr));
        std::vector<VkPhysicalDevice> devices(n);
        check(vkEnumeratePhysicalDevices(instance, &n, devices.data()));
        for (auto gpu : devices)
        {
            VkPhysicalDeviceProperties p {};
            vkGetPhysicalDeviceProperties(gpu, &p);
            if (p.deviceType != VK_PHYSICAL_DEVICE_TYPE_CPU)
                continue;
            physical = gpu;
            fprintf(stderr, "%s Vulkan %u.%u.%u driver=%u\n", p.deviceName, VK_VERSION_MAJOR(p.apiVersion),
                    VK_VERSION_MINOR(p.apiVersion), VK_VERSION_PATCH(p.apiVersion), p.driverVersion);
            break;
        }
        require(physical, "no Vulkan CPU device");
        vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, nullptr);
        std::vector<VkQueueFamilyProperties> queues(n);
        vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, queues.data());
        uint32_t family = 0;
        while (family < n && !(queues[family].queueFlags & VK_QUEUE_COMPUTE_BIT))
            ++family;
        require(family < n, "missing compute queue");
        float priority = 1;
        VkDeviceQueueCreateInfo qi { VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO };
        qi.queueFamilyIndex = family;
        qi.queueCount = 1;
        qi.pQueuePriorities = &priority;
        VkPhysicalDeviceFeatures features {};
        features.shaderStorageImageWriteWithoutFormat = VK_TRUE;
        VkDeviceCreateInfo di { VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO };
        di.pEnabledFeatures = &features;
        di.queueCreateInfoCount = 1;
        di.pQueueCreateInfos = &qi;
        check(vkCreateDevice(physical, &di, nullptr, &device));
        vkGetDeviceQueue(device, family, 0, &queue);
        VkCommandPoolCreateInfo pi { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO };
        pi.queueFamilyIndex = family;
        pi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        check(vkCreateCommandPool(device, &pi, nullptr, &pool));
        VkCommandBufferAllocateInfo ai { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO };
        ai.commandPool = pool;
        ai.commandBufferCount = 1;
        check(vkAllocateCommandBuffers(device, &ai, &cmd));
    }

    VkDeviceMemory allocate(VkMemoryRequirements r)
    {
        VkPhysicalDeviceMemoryProperties p {};
        vkGetPhysicalDeviceMemoryProperties(physical, &p);
        const auto want = VK_MEMORY_PROPERTY_HOST_COHERENT_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT;
        for (uint32_t i = 0; i < p.memoryTypeCount; ++i)
            if ((r.memoryTypeBits & (1u << i)) && (p.memoryTypes[i].propertyFlags & want) == want)
            {
                VkDeviceMemory m {};
                VkMemoryAllocateInfo a { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
                a.allocationSize = r.size;
                a.memoryTypeIndex = i;
                check(vkAllocateMemory(device, &a, nullptr, &m));
                return m;
            }
        throw std::runtime_error("coherent memory unavailable");
    }

    void send()
    {
        VkSubmitInfo s { VK_STRUCTURE_TYPE_SUBMIT_INFO };
        s.commandBufferCount = 1;
        s.pCommandBuffers = &cmd;
        check(vkQueueSubmit(queue, 1, &s, VK_NULL_HANDLE));
        check(vkQueueWaitIdle(queue));
    }

    void prepare(uint32_t w, uint32_t h, const uint32_t* params, bool half)
    {
        VkBufferCreateInfo bi { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
        bi.size = 48;
        bi.usage = VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT;
        check(vkCreateBuffer(device, &bi, nullptr, &buffer));
        VkMemoryRequirements r {};
        vkGetBufferMemoryRequirements(device, buffer, &r);
        uniform = allocate(r);
        check(vkBindBufferMemory(device, buffer, uniform, 0));
        void* ptr {};
        check(vkMapMemory(device, uniform, 0, VK_WHOLE_SIZE, 0, &ptr));
        memcpy(ptr, params, bi.size);
        vkUnmapMemory(device, uniform);

        VkCommandBufferBeginInfo begin { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
        check(vkBeginCommandBuffer(cmd, &begin));
        for (auto& t : tex)
        {
            const bool scalar = &t == &tex[3];
            const bool out = scalar || &t == &tex[2];
            VkImageCreateInfo ii { VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
            ii.imageType = VK_IMAGE_TYPE_2D;
            ii.extent = { w, h, 1 };
            ii.mipLevels = ii.arrayLayers = 1;
            ii.samples = VK_SAMPLE_COUNT_1_BIT;
            ii.tiling = VK_IMAGE_TILING_LINEAR;
            ii.format = scalar ? VK_FORMAT_R32_SFLOAT : out && half ? VK_FORMAT_R16G16B16A16_SFLOAT : VK_FORMAT_R32G32B32A32_SFLOAT;
            ii.usage = out ? VK_IMAGE_USAGE_STORAGE_BIT : VK_IMAGE_USAGE_SAMPLED_BIT;
            check(vkCreateImage(device, &ii, nullptr, &t.image));
            vkGetImageMemoryRequirements(device, t.image, &r);
            t.memory = allocate(r);
            check(vkBindImageMemory(device, t.image, t.memory, 0));
            VkImageViewCreateInfo vi { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
            vi.image = t.image;
            vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
            vi.format = ii.format;
            vi.subresourceRange = range;
            check(vkCreateImageView(device, &vi, nullptr, &t.view));
            VkImageSubresource sub { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0 };
            VkSubresourceLayout sl {};
            vkGetImageSubresourceLayout(device, t.image, &sub, &sl);
            check(vkMapMemory(device, t.memory, 0, VK_WHOLE_SIZE, 0, &ptr));
            t.data = static_cast<unsigned char*>(ptr) + sl.offset;
            t.pitch = sl.rowPitch;

            VkImageMemoryBarrier b { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER };
            b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
            b.image = t.image;
            b.subresourceRange = range;
            b.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
            b.newLayout = general;
            b.dstAccessMask = VK_ACCESS_HOST_WRITE_BIT;
            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, host, 0, 0, nullptr, 0, nullptr, 1, &b);
        }
        check(vkEndCommandBuffer(cmd));
        send();
    }

    void record(const char* name, const std::vector<uint32_t>& spirv, uint32_t w, uint32_t h)
    {
        // Register map is checked by the Python frontend. Unused Apply inputs and outputs
        // are bound to valid views but never accessed with only the bright guard enabled.
        const uint32_t slots[] = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 13, 14, 16 };
        VkDescriptorPoolSize sizes[] = { { VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 8 },
                                         { VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, 1 },
                                         { VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 4 } };
        std::vector<VkDescriptorSetLayoutBinding> bindings;
        for (uint32_t i : slots)
            bindings.push_back({ i, sizes[i < 8 ? 0 : i == 8 ? 1 : 2].type, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr });
        VkDescriptorSetLayoutCreateInfo li { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
        li.bindingCount = uint32_t(bindings.size());
        li.pBindings = bindings.data();
        check(vkCreateDescriptorSetLayout(device, &li, nullptr, &layout));
        VkDescriptorPoolCreateInfo pi { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
        pi.maxSets = 1;
        pi.poolSizeCount = 3;
        pi.pPoolSizes = sizes;
        check(vkCreateDescriptorPool(device, &pi, nullptr, &descriptors));
        VkDescriptorSetAllocateInfo ai { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
        ai.descriptorPool = descriptors;
        ai.descriptorSetCount = 1;
        ai.pSetLayouts = &layout;
        VkDescriptorSet set {};
        check(vkAllocateDescriptorSets(device, &ai, &set));
        for (auto binding : bindings)
        {
            const uint32_t i = binding.binding;
            VkDescriptorImageInfo view { {}, tex[i == 13 ? 3 : i == 1 ? 1 : i < 8 ? 0 : 2].view, general };
            VkDescriptorBufferInfo ub { buffer, 0, 48 };
            VkWriteDescriptorSet write { VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET };
            write.dstSet = set;
            write.dstBinding = i;
            write.descriptorCount = 1;
            write.descriptorType = binding.descriptorType;
            write.pImageInfo = &view;
            write.pBufferInfo = &ub;
            vkUpdateDescriptorSets(device, 1, &write, 0, nullptr);
        }
        VkPipelineLayoutCreateInfo pl { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
        pl.setLayoutCount = 1;
        pl.pSetLayouts = &layout;
        check(vkCreatePipelineLayout(device, &pl, nullptr, &pipelineLayout));
        VkShaderModuleCreateInfo sm { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
        sm.codeSize = spirv.size() * 4;
        sm.pCode = spirv.data();
        check(vkCreateShaderModule(device, &sm, nullptr, &module));
        VkComputePipelineCreateInfo cp { VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO };
        cp.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        cp.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        cp.stage.module = module;
        cp.stage.pName = name;
        cp.layout = pipelineLayout;
        check(vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &cp, nullptr, &pipeline));

        VkCommandBufferBeginInfo begin { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
        check(vkBeginCommandBuffer(cmd, &begin));
        VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
        b.srcAccessMask = VK_ACCESS_HOST_WRITE_BIT;
        b.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_UNIFORM_READ_BIT;
        vkCmdPipelineBarrier(cmd, host, compute, 0, 1, &b, 0, nullptr, 0, nullptr);
        vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipelineLayout, 0, 1, &set, 0, nullptr);
        vkCmdDispatch(cmd, (w + 7) / 8, (h + 7) / 8, 1);
        b.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        b.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd, compute, host, 0, 1, &b, 0, nullptr, 0, nullptr);
        check(vkEndCommandBuffer(cmd));
    }

    ~Replay()
    {
        if (device)
        {
            vkDeviceWaitIdle(device);
            vkDestroyCommandPool(device, pool, nullptr);
            vkDestroyPipeline(device, pipeline, nullptr);
            vkDestroyShaderModule(device, module, nullptr);
            vkDestroyPipelineLayout(device, pipelineLayout, nullptr);
            vkDestroyDescriptorPool(device, descriptors, nullptr);
            vkDestroyDescriptorSetLayout(device, layout, nullptr);
            for (auto& t : tex)
            {
                if (t.data)
                    vkUnmapMemory(device, t.memory);
                vkDestroyImageView(device, t.view, nullptr);
                vkDestroyImage(device, t.image, nullptr);
                vkFreeMemory(device, t.memory, nullptr);
            }
            vkDestroyBuffer(device, buffer, nullptr);
            vkFreeMemory(device, uniform, nullptr);
            vkDestroyDevice(device, nullptr);
        }
        vkDestroyInstance(instance, nullptr);
    }
};
} // namespace

int main(int argc, char** argv)
try
{
    require(argc == 2, "expected entry point");
    uint32_t header[17];
    readBytes(header, sizeof header);
    const uint32_t w = header[0], h = header[1], count = header[2], half = header[3], words = header[4];
    require(w && w <= 16384 && h && h <= 16384 && count && half <= 1 && words >= 5 && words < 4000000, "bad dimensions");
    std::vector<uint32_t> spirv(words);
    readBytes(spirv.data(), words * 4);
    Replay r;
    r.open();
    r.prepare(w, h, header + 5, half != 0);
    r.record(argv[1], spirv, w, h);
    const auto stride = w * (half ? 8 : 16);
    auto& out = r.tex[2];
    for (uint32_t i = 0; i < count; ++i)
    {
        for (unsigned input : { 0, 1 })
            for (uint32_t y = 0; y < h; ++y)
                readBytes(r.tex[input].data + y * r.tex[input].pitch, w * 16);
        for (uint32_t y = 0; y < h; ++y)
            memset(out.data + y * out.pitch, 0xff, stride); // NaN poison flags missed stores
        r.send();
        for (uint32_t y = 0; y < h; ++y)
            require(fwrite(out.data + y * out.pitch, 1, stride, stdout) == stride, "short write");
    }
    require(fgetc(stdin) == EOF && fflush(stdout) == 0, "trailing data or failed write");
    return 0;
}
catch (const std::exception& e)
{
    fprintf(stderr, "edge_vk223: %s\n", e.what());
    return 1;
}
