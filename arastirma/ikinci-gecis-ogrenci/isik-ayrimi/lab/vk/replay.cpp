// Fixed-size, host-coherent replay harness. stdin and stdout are little-endian
// 32-bit planes. No renderer, network calls or image-quality measurements.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>

#define VK(expr) do { VkResult r=(expr); if (r!=VK_SUCCESS) { \
    std::fprintf(stderr,"%s: VkResult %d\n",#expr,r); return 1; } } while (0)
constexpr size_t Plane = 10 * 256 * 256 * sizeof(uint32_t);
constexpr size_t Bytes = 23 * Plane;

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    std::ifstream file(argv[1], std::ios::binary | std::ios::ate);
    if (!file || file.tellg() <= 0 || file.tellg() % 4) return 2;
    std::vector<uint32_t> code(file.tellg() / 4);
    file.seekg(0);
    if (!file.read(reinterpret_cast<char*>(code.data()), code.size()*4)) return 2;

    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ic.pApplicationInfo = &app;
    VkInstance instance;
    VK(vkCreateInstance(&ic,nullptr,&instance));
    uint32_t n = 1;
    VkPhysicalDevice pd;
    VK(vkEnumeratePhysicalDevices(instance,&n,&pd));
    if (!n) return 3;
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(pd,&props);
    std::fprintf(stderr,"%s\n",props.deviceName);
    if (!std::strstr(props.deviceName,"SwiftShader") ||
        props.limits.maxStorageBufferRange < Bytes) return 3;
    vkGetPhysicalDeviceQueueFamilyProperties(pd,&n,nullptr);
    std::vector<VkQueueFamilyProperties> families(n);
    vkGetPhysicalDeviceQueueFamilyProperties(pd,&n,families.data());
    uint32_t family = 0;
    while (family < n && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) family++;
    if (family == n) return 3;

    float priority = 1;
    VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,nullptr,
                               0,family,1,&priority};
    VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,nullptr,0,1,&qi};
    VkDevice d;
    VK(vkCreateDevice(pd,&di,nullptr,&d));
    VkQueue queue;
    vkGetDeviceQueue(d,family,0,&queue);
    VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,nullptr,0,Bytes,
                          VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
    VkBuffer b;
    VK(vkCreateBuffer(d,&bi,nullptr,&b));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(d,b,&req);
    VkPhysicalDeviceMemoryProperties mp;
    vkGetPhysicalDeviceMemoryProperties(pd,&mp);
    constexpr auto flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    uint32_t type = 0;
    for (;type < mp.memoryTypeCount; ++type)
        if ((req.memoryTypeBits & (1u<<type)) &&
            (mp.memoryTypes[type].propertyFlags & flags) == flags) break;
    if (type == mp.memoryTypeCount) return 3;
    VkMemoryAllocateInfo mi{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,nullptr,req.size,type};
    VkDeviceMemory mem;
    VK(vkAllocateMemory(d,&mi,nullptr,&mem));
    VK(vkBindBufferMemory(d,b,mem,0));
    void *mapped;
    VK(vkMapMemory(d,mem,0,Bytes,0,&mapped));
    auto data = static_cast<unsigned char*>(mapped);

    VkDescriptorSetLayoutBinding binding{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,
                                         VK_SHADER_STAGE_COMPUTE_BIT};
    VkDescriptorSetLayoutCreateInfo sli{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
                                        nullptr,0,1,&binding};
    VkDescriptorSetLayout sl;
    VK(vkCreateDescriptorSetLayout(d,&sli,nullptr,&sl));
    VkDescriptorPoolSize size{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};
    VkDescriptorPoolCreateInfo dpi{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
                                    nullptr,0,1,1,&size};
    VkDescriptorPool pool;
    VK(vkCreateDescriptorPool(d,&dpi,nullptr,&pool));
    VkDescriptorSetAllocateInfo ai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
                                    nullptr,pool,1,&sl};
    VkDescriptorSet set;
    VK(vkAllocateDescriptorSets(d,&ai,&set));
    VkDescriptorBufferInfo range{b,0,Bytes};
    VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,nullptr,set,
                                0,0,1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,nullptr,&range};
    vkUpdateDescriptorSets(d,1,&write,0,nullptr);
    VkPushConstantRange push{VK_SHADER_STAGE_COMPUTE_BIT,0,8};
    VkPipelineLayoutCreateInfo li{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
                                   nullptr,0,1,&sl,1,&push};
    VkPipelineLayout layout;
    VK(vkCreatePipelineLayout(d,&li,nullptr,&layout));
    VkShaderModuleCreateInfo smi{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
                                  nullptr,0,code.size()*4,code.data()};
    VkShaderModule shader;
    VK(vkCreateShaderModule(d,&smi,nullptr,&shader));
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,nullptr,0,
        {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,nullptr,0,
         VK_SHADER_STAGE_COMPUTE_BIT,shader,"main"},layout};
    VkPipeline pipeline;
    VK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&ci,nullptr,&pipeline));

    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,nullptr,0,family};
    VkCommandPool cp;
    VK(vkCreateCommandPool(d,&cpi,nullptr,&cp));
    VkCommandBufferAllocateInfo cai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,nullptr,
                                     cp,VK_COMMAND_BUFFER_LEVEL_PRIMARY,1};
    VkCommandBuffer cmd;
    VK(vkAllocateCommandBuffers(d,&cai,&cmd));
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    VK(vkBeginCommandBuffer(cmd,&begin));
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
    vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,nullptr);
    auto dispatch = [&](int32_t stage, int32_t start, uint32_t count) {
        int32_t params[2] = {stage,start};
        vkCmdPushConstants(cmd,layout,VK_SHADER_STAGE_COMPUTE_BIT,0,8,params);
        vkCmdDispatch(cmd,32,32,count);
        VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER,nullptr,VK_ACCESS_SHADER_WRITE_BIT,
            stage == 2 ? VK_ACCESS_HOST_READ_BIT : VK_ACCESS_SHADER_READ_BIT};
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
            stage == 2 ? VK_PIPELINE_STAGE_HOST_BIT : VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
            0,1,&bar,0,nullptr,0,nullptr);
    };
    dispatch(0,1,9); // minimum reprojection error, independent frame slices
    for (int t=1; t<10; ++t) dispatch(1,t,1); // hit and age depend on t-1
    dispatch(2,0,10); // candidates, including the unchanged initial frame
    VK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO,nullptr,0,nullptr,nullptr,1,&cmd};

    while (true) {
        size_t bytes = std::fread(data,1,11*Plane,stdin);
        if (!bytes && std::feof(stdin)) break;
        if (bytes != 11*Plane) return 4;
        std::memset(data + 11*Plane,0xff,Plane); // unsigned max for atomicMin
        std::memset(data + 12*Plane,0,11*Plane);
        VK(vkQueueSubmit(queue,1,&submit,VK_NULL_HANDLE));
        VK(vkQueueWaitIdle(queue));
        if (std::fwrite(data + 12*Plane,1,11*Plane,stdout) != 11*Plane ||
            std::fflush(stdout)) return 4;
    }
    vkDestroyCommandPool(d,cp,nullptr);
    vkDestroyPipeline(d,pipeline,nullptr);
    vkDestroyShaderModule(d,shader,nullptr);
    vkDestroyPipelineLayout(d,layout,nullptr);
    vkDestroyDescriptorPool(d,pool,nullptr);
    vkDestroyDescriptorSetLayout(d,sl,nullptr);
    vkUnmapMemory(d,mem);
    vkDestroyBuffer(d,b,nullptr);
    vkFreeMemory(d,mem,nullptr);
    vkDestroyDevice(d,nullptr);
    vkDestroyInstance(instance,nullptr);
    return 0;
}
