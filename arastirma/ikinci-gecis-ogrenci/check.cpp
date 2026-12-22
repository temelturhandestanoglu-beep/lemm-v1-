// SPDX-License-Identifier: GPL-3.0-or-later
// One compute shader with three vec4 storage buffers and two uint push constants.
// Inputs and output are headerless native-endian RGBA float32. No GPU timer.
#include <vulkan/vulkan.h>
#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
#define CHECK(call) do { VkResult r_ = (call); if (r_ != VK_SUCCESS) \
    throw std::runtime_error(std::string(#call) + " returned " + std::to_string(r_)); } while (false)

static uint32_t number(const std::string& s) {
    uint32_t n = 0;
    const auto end = s.data() + s.size();
    auto result = std::from_chars(s.data(), end, n);
    if (result.ec != std::errc{} || result.ptr != end || !n)
        throw std::runtime_error("Expected a positive integer");
    return n;
}

static void load(const char* name, void* dst, size_t len) {
    std::ifstream f(name, std::ios::binary | std::ios::ate);
    if (!f || f.tellg() != std::streamoff(len) ||
        !f.seekg(0).read(static_cast<char*>(dst), std::streamsize(len)))
        throw std::runtime_error(std::string("Cannot read or unexpected byte count in ") + name);
}

struct Test {
    VkInstance instance{};
    VkDevice d{};
    VkCommandPool commands{};
    VkDescriptorPool pool{};
    VkDescriptorSetLayout layout{};
    VkPipelineLayout pl{};
    VkShaderModule module{};
    VkPipeline pipeline{};
    struct Buffer { VkBuffer b{}; VkDeviceMemory m{}; void* data{}; };
    std::array<Buffer,3> buffers{};

    ~Test() {
        if (d) {
            vkDeviceWaitIdle(d);
            vkDestroyCommandPool(d,commands,nullptr);
            vkDestroyPipeline(d,pipeline,nullptr);
            vkDestroyShaderModule(d,module,nullptr);
            vkDestroyPipelineLayout(d,pl,nullptr);
            vkDestroyDescriptorPool(d,pool,nullptr);
            vkDestroyDescriptorSetLayout(d,layout,nullptr);
            for (auto& x : buffers) {
                if (x.data) vkUnmapMemory(d,x.m);
                vkDestroyBuffer(d,x.b,nullptr);
                vkFreeMemory(d,x.m,nullptr);
            }
            vkDestroyDevice(d,nullptr);
        }
        vkDestroyInstance(instance,nullptr);
    }

    void run(char** args, uint32_t repetitions) {
        const uint32_t size[2] = {number(args[2]), number(args[3])};
        const uint64_t pixels = uint64_t(size[0])*size[1];
        if (pixels > UINT32_MAX/16) throw std::runtime_error("Image too large");
        const uint32_t bytes = uint32_t(pixels*16);
        std::ifstream spv(args[1],std::ios::binary | std::ios::ate);
        const std::streamoff len = spv.tellg();
        if (len < 20 || len % 4 || len > 64*1024*1024) throw std::runtime_error("Invalid SPIR-V length");
        std::vector<uint32_t> code(size_t(len)/4);
        load(args[1],code.data(),size_t(len));
        if (code[0] != 0x07230203u) throw std::runtime_error("Invalid SPIR-V magic");

        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.apiVersion=VK_API_VERSION_1_2;
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ci.pApplicationInfo=&app;
        CHECK(vkCreateInstance(&ci,nullptr,&instance));
        uint32_t count=0;
        CHECK(vkEnumeratePhysicalDevices(instance,&count,nullptr));
        std::vector<VkPhysicalDevice> devices(count);
        if (count) CHECK(vkEnumeratePhysicalDevices(instance,&count,devices.data()));
        VkPhysicalDevice pd{};
        VkPhysicalDeviceProperties props{};
        uint32_t family=0;
        for (auto candidate : devices) {
            vkGetPhysicalDeviceProperties(candidate,&props);
            if (props.apiVersion < VK_API_VERSION_1_2 || bytes > props.limits.maxStorageBufferRange ||
                (size[0]+7)/8 > props.limits.maxComputeWorkGroupCount[0] ||
                (size[1]+7)/8 > props.limits.maxComputeWorkGroupCount[1]) continue;
            uint32_t n=0;
            vkGetPhysicalDeviceQueueFamilyProperties(candidate,&n,nullptr);
            std::vector<VkQueueFamilyProperties> qs(n);
            vkGetPhysicalDeviceQueueFamilyProperties(candidate,&n,qs.data());
            for (family=0; family<n; ++family) if (qs[family].queueFlags & VK_QUEUE_COMPUTE_BIT) {
                pd=candidate;
                break;
            }
            if (pd) break;
        }
        if (!pd) throw std::runtime_error("No Vulkan 1.2 compute device with adequate limits");
        float priority=1;
        VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,nullptr,0,family,1,&priority};
        VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,nullptr,0,1,&qci};
        CHECK(vkCreateDevice(pd,&dci,nullptr,&d));
        VkQueue q{};
        vkGetDeviceQueue(d,family,0,&q);

        VkPhysicalDeviceMemoryProperties mp{};
        vkGetPhysicalDeviceMemoryProperties(pd,&mp);
        constexpr uint32_t flags=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        constexpr auto storage=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        constexpr auto compute=VK_SHADER_STAGE_COMPUTE_BIT;
        VkDescriptorSetLayoutBinding bindings[3]{};
        VkDescriptorBufferInfo info[3]{};
        for (uint32_t i=0;i<3;++i) {
            auto& x=buffers[i];
            VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,nullptr,0,bytes,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
            CHECK(vkCreateBuffer(d,&bci,nullptr,&x.b));
            VkMemoryRequirements mr{};
            vkGetBufferMemoryRequirements(d,x.b,&mr);
            uint32_t t=0;
            for (;t<mp.memoryTypeCount;++t) {
                if ((mr.memoryTypeBits & (1u<<t)) && (mp.memoryTypes[t].propertyFlags & flags)==flags) break;
            }
            if (t==mp.memoryTypeCount) throw std::runtime_error("Need host-coherent mapped SSBOs");
            VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,nullptr,mr.size,t};
            CHECK(vkAllocateMemory(d,&alloc,nullptr,&x.m));
            CHECK(vkBindBufferMemory(d,x.b,x.m,0));
            CHECK(vkMapMemory(d,x.m,0,VK_WHOLE_SIZE,0,&x.data));
            if (i<2) load(args[4+i],x.data,bytes);
            else std::fill_n(static_cast<float*>(x.data),pixels*4,std::numeric_limits<float>::quiet_NaN());
            bindings[i]={i,storage,1,compute,nullptr};
            info[i]={x.b,0,bytes};
        }
        VkDescriptorSetLayoutCreateInfo lci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,nullptr,0,3,bindings};
        CHECK(vkCreateDescriptorSetLayout(d,&lci,nullptr,&layout));
        VkDescriptorPoolSize poolSize{storage,3};
        VkDescriptorPoolCreateInfo pci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,nullptr,0,1,1,&poolSize};
        CHECK(vkCreateDescriptorPool(d,&pci,nullptr,&pool));
        VkDescriptorSetAllocateInfo dai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,nullptr,pool,1,&layout};
        VkDescriptorSet set{};
        CHECK(vkAllocateDescriptorSets(d,&dai,&set));
        for (uint32_t i=0;i<3;++i) {
            VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,nullptr,set,i,0,1,storage,nullptr,&info[i]};
            vkUpdateDescriptorSets(d,1,&wr,0,nullptr);
        }

        VkPushConstantRange range{compute,0,sizeof(size)};
        VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,nullptr,0,1,&layout,1,&range};
        CHECK(vkCreatePipelineLayout(d,&plci,nullptr,&pl));
        VkShaderModuleCreateInfo sci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,nullptr,0,size_t(len),code.data()};
        CHECK(vkCreateShaderModule(d,&sci,nullptr,&module));
        VkComputePipelineCreateInfo cpci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,nullptr,0,
            {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,nullptr,0,compute,module,"main"},pl};
        CHECK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&cpci,nullptr,&pipeline));
        VkCommandPoolCreateInfo cmdpci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,nullptr,0,family};
        CHECK(vkCreateCommandPool(d,&cmdpci,nullptr,&commands));
        VkCommandBufferAllocateInfo cbi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,nullptr,commands,VK_COMMAND_BUFFER_LEVEL_PRIMARY,1};
        VkCommandBuffer cmd{};
        CHECK(vkAllocateCommandBuffers(d,&cbi,&cmd));
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        CHECK(vkBeginCommandBuffer(cmd,&begin));
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&set,0,nullptr);
        vkCmdPushConstants(cmd,pl,compute,0,sizeof(size),size);
        vkCmdDispatch(cmd,(size[0]+7)/8,(size[1]+7)/8,1);
        VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER,nullptr,VK_ACCESS_SHADER_WRITE_BIT,VK_ACCESS_HOST_READ_BIT};
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&bar,0,nullptr,0,nullptr);
        CHECK(vkEndCommandBuffer(cmd));
        VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO,nullptr,0,nullptr,nullptr,1,&cmd};
        auto dispatch=[&]{
            CHECK(vkQueueSubmit(q,1,&submit,VK_NULL_HANDLE));
            CHECK(vkQueueWaitIdle(q));
        };
        dispatch(); // Untimed warmup. Input buffers do not change.
        using clock=std::chrono::steady_clock;
        const auto start=clock::now();
        for (uint32_t i=0;i<repetitions;++i) dispatch();
        const double elapsed=std::chrono::duration<double,std::milli>(clock::now()-start).count();
        std::ofstream out(args[6],std::ios::binary);
        out.write(static_cast<const char*>(buffers[2].data),bytes);
        out.close();
        if (!out) throw std::runtime_error("Output write failed");
        std::printf("device=%s repeats=%u mean_host_submit_wait_ms=%.6f (wall clock, no GPU timestamps)\n",
                    props.deviceName,repetitions,elapsed/repetitions);
    }
};

int main(int argc,char** argv) {
    if (argc!=7 && argc!=8) {
        std::fprintf(stderr,"usage: check shader.spv w h src.f32 pass1.f32 out.f32 [repeats=1]\n");
        return 2;
    }
    try {
        Test{}.run(argv,argc==8 ? number(argv[7]) : 1u);
        return 0;
    } catch (const std::exception& e) {
        std::fprintf(stderr,"check: %s\n",e.what());
        return 1;
    }
}
