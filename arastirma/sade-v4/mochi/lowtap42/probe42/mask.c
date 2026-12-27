#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

#define CHECK(x) do { if(!(x)){ fprintf(stderr,"failed line %d %s\n",__LINE__,#x); exit(2); } } while(0)
#define VK(x) CHECK((x)==VK_SUCCESS)
#define INIT(type) { .sType=VK_STRUCTURE_TYPE_##type }
#define LINK(type,next) { .sType=VK_STRUCTURE_TYPE_##type, .pNext=next }
#define ICD "/workspace/scratch/mochi40/large/wave-2eb220aef4dd605d/icd.json"

static void env(const char *key, const char *val) {
    CHECK(getenv(key) && !strcmp(getenv(key),val));
}

int main(void) {
    env("VK_DRIVER_FILES",ICD); env("VK_ICD_FILENAMES",ICD);
    env("GALLIVM_PERF","no_aos_sampling"); env("LP_NATIVE_VECTOR_WIDTH","1024");
    env("LP_NUM_THREADS","1");
    const char *layer="VK_LAYER_KHRONOS_validation";
    VkApplicationInfo app=INIT(APPLICATION_INFO);
    app.apiVersion=VK_API_VERSION_1_3;
    VkInstanceCreateInfo ci=INIT(INSTANCE_CREATE_INFO);
    ci.pApplicationInfo=&app; ci.enabledLayerCount=1; ci.ppEnabledLayerNames=&layer;
    VkInstance inst;
    VK(vkCreateInstance(&ci,NULL,&inst));
    uint32_t count=1;
    VkPhysicalDevice gpu;
    VK(vkEnumeratePhysicalDevices(inst,&count,&gpu)); CHECK(count==1);
    VkPhysicalDeviceFloatControlsProperties fl=INIT(PHYSICAL_DEVICE_FLOAT_CONTROLS_PROPERTIES);
    VkPhysicalDeviceSubgroupSizeControlProperties sg=LINK(PHYSICAL_DEVICE_SUBGROUP_SIZE_CONTROL_PROPERTIES,&fl);
    VkPhysicalDeviceSubgroupProperties ops=LINK(PHYSICAL_DEVICE_SUBGROUP_PROPERTIES,&sg);
    VkPhysicalDeviceProperties2 p=LINK(PHYSICAL_DEVICE_PROPERTIES_2,&ops);
    vkGetPhysicalDeviceProperties2(gpu,&p);
    CHECK(p.properties.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU &&
          !strcmp(p.properties.deviceName,"llvmpipe (LLVM 20.1.2, 1024 bits)"));
    printf("device=%s size=%u..%u native=%u operations=0x%x need=0x19 stages=0x%x required_stages=0x%x\n",
           p.properties.deviceName,sg.minSubgroupSize,sg.maxSubgroupSize,ops.subgroupSize,
           ops.supportedOperations,ops.supportedStages,sg.requiredSubgroupSizeStages);
    CHECK(sg.minSubgroupSize==32 && sg.maxSubgroupSize==32 && ops.subgroupSize==32);
    CHECK((ops.supportedOperations&0x19u)==0x19u &&
          (ops.supportedStages&sg.requiredSubgroupSizeStages&VK_SHADER_STAGE_COMPUTE_BIT));
    CHECK(p.properties.limits.maxComputeWorkGroupInvocations>=64 &&
          p.properties.limits.maxComputeWorkGroupSize[0]>=64 && sg.maxComputeWorkgroupSubgroups>=2);
    VkPhysicalDeviceWorkgroupMemoryExplicitLayoutFeaturesKHR w=INIT(PHYSICAL_DEVICE_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_FEATURES_KHR);
    VkPhysicalDeviceVulkan11Features f11=LINK(PHYSICAL_DEVICE_VULKAN_1_1_FEATURES,&w);
    VkPhysicalDeviceVulkan12Features f12=LINK(PHYSICAL_DEVICE_VULKAN_1_2_FEATURES,&f11);
    VkPhysicalDeviceVulkan13Features f13=LINK(PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,&f12);
    VkPhysicalDeviceFeatures2 f=LINK(PHYSICAL_DEVICE_FEATURES_2,&f13);
    vkGetPhysicalDeviceFeatures2(gpu,&f);
    printf("subgroupSizeControl=%u explicitLayout=%u/%u/%u BDA=%u FP16=%u Int16=%u storage8/16=%u/%u RTE16=%u\n",
        f13.subgroupSizeControl,w.workgroupMemoryExplicitLayout,w.workgroupMemoryExplicitLayout8BitAccess,
        w.workgroupMemoryExplicitLayout16BitAccess,f12.bufferDeviceAddress,f12.shaderFloat16,f.features.shaderInt16,
        f12.storageBuffer8BitAccess,f11.storageBuffer16BitAccess,fl.shaderRoundingModeRTEFloat16);
    CHECK(f13.subgroupSizeControl && w.workgroupMemoryExplicitLayout && w.workgroupMemoryExplicitLayout8BitAccess &&
          w.workgroupMemoryExplicitLayout16BitAccess && f12.bufferDeviceAddress && f12.shaderFloat16 &&
          f.features.shaderInt16 && f12.storageBuffer8BitAccess && f11.storageBuffer16BitAccess &&
          fl.shaderRoundingModeRTEFloat16);
    CHECK(f13.maintenance4 && f.features.shaderStorageImageExtendedFormats &&
          f.features.shaderStorageImageReadWithoutFormat && f.features.shaderStorageImageWriteWithoutFormat);
    printf("maintenance4=1 storageExtended=1 unformattedRead=1 unformattedWrite=1 shared=%u range=%u\n",
           p.properties.limits.maxComputeSharedMemorySize,p.properties.limits.maxStorageBufferRange);
    CHECK(p.properties.limits.maxComputeSharedMemorySize>=65536 && p.properties.limits.maxStorageBufferRange>=307555232);
    VkQueueFamilyProperties qs[16]; count=16;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,qs);
    VkDeviceQueueCreateInfo q=INIT(DEVICE_QUEUE_CREATE_INFO);
    while(q.queueFamilyIndex<count && !(qs[q.queueFamilyIndex].queueFlags&VK_QUEUE_COMPUTE_BIT)) ++q.queueFamilyIndex;
    CHECK(q.queueFamilyIndex<count);
    float prio=1.f; q.queueCount=1; q.pQueuePriorities=&prio;
    const char *ext=VK_KHR_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_EXTENSION_NAME;
    VkDeviceCreateInfo di=LINK(DEVICE_CREATE_INFO,&f);
    di.enabledExtensionCount=1; di.ppEnabledExtensionNames=&ext; di.queueCreateInfoCount=1; di.pQueueCreateInfos=&q;
    VkDevice d; VK(vkCreateDevice(gpu,&di,NULL,&d));
    VkQueue queue; vkGetDeviceQueue(d,q.queueFamilyIndex,0,&queue);

    FILE *in=fopen("vectors.bin","rb"); CHECK(in);
    CHECK(!fseek(in,0,SEEK_END)); long sz=ftell(in); rewind(in);
    CHECK(sz>0 && sz%4112==0 && sz<=2*1024*1024);
    VkBufferCreateInfo bc=INIT(BUFFER_CREATE_INFO);
    bc.size=sz; bc.usage=VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    VkBuffer buf; VK(vkCreateBuffer(d,&bc,NULL,&buf));
    VkPhysicalDeviceMemoryProperties mem; vkGetPhysicalDeviceMemoryProperties(gpu,&mem);
    VkMemoryRequirements r; vkGetBufferMemoryRequirements(d,buf,&r);
    VkMemoryAllocateFlagsInfo flags=INIT(MEMORY_ALLOCATE_FLAGS_INFO);
    flags.flags=VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT;
    VkMemoryAllocateInfo alloc=LINK(MEMORY_ALLOCATE_INFO,&flags); alloc.allocationSize=r.size;
    uint32_t need=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    while(alloc.memoryTypeIndex<mem.memoryTypeCount && (!(r.memoryTypeBits&(1u<<alloc.memoryTypeIndex)) ||
        (mem.memoryTypes[alloc.memoryTypeIndex].propertyFlags&need)!=need)) ++alloc.memoryTypeIndex;
    CHECK(alloc.memoryTypeIndex<mem.memoryTypeCount);
    VkDeviceMemory memory; VK(vkAllocateMemory(d,&alloc,NULL,&memory));
    VK(vkBindBufferMemory(d,buf,memory,0));
    VkBufferDeviceAddressInfo ad=INIT(BUFFER_DEVICE_ADDRESS_INFO);
    ad.buffer=buf; VkDeviceAddress address=vkGetBufferDeviceAddress(d,&ad);
    CHECK(address && address%16==0);
    void *map; VK(vkMapMemory(d,memory,0,sz,0,&map));
    CHECK(fread(map,1,sz,in)==(size_t)sz); fclose(in);
    uint32_t code[16384]; in=fopen("mask.spv","rb"); CHECK(in);
    VkShaderModuleCreateInfo mc=INIT(SHADER_MODULE_CREATE_INFO);
    mc.pCode=code; mc.codeSize=fread(code,1,sizeof(code),in); CHECK(feof(in) && mc.codeSize%4==0); fclose(in);
    VkShaderModule mod; VK(vkCreateShaderModule(d,&mc,NULL,&mod));
    VkPushConstantRange pc={VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(address)};
    VkPipelineLayoutCreateInfo lc=INIT(PIPELINE_LAYOUT_CREATE_INFO);
    lc.pushConstantRangeCount=1; lc.pPushConstantRanges=&pc;
    VkPipelineLayout layout; VK(vkCreatePipelineLayout(d,&lc,NULL,&layout));
    VkPipelineShaderStageRequiredSubgroupSizeCreateInfo req=INIT(PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO);
    req.requiredSubgroupSize=32;
    VkComputePipelineCreateInfo pi=INIT(COMPUTE_PIPELINE_CREATE_INFO);
    pi.layout=layout; pi.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    pi.stage.pNext=&req; pi.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT; pi.stage.module=mod; pi.stage.pName="main";
    VkPipeline pipeline; VK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&pi,NULL,&pipeline));
    VkCommandPoolCreateInfo cp=INIT(COMMAND_POOL_CREATE_INFO);
    cp.queueFamilyIndex=q.queueFamilyIndex; VkCommandPool pool;
    VK(vkCreateCommandPool(d,&cp,NULL,&pool));
    VkCommandBufferAllocateInfo cb=INIT(COMMAND_BUFFER_ALLOCATE_INFO);
    cb.commandPool=pool; cb.commandBufferCount=1;
    VkCommandBuffer cmd; VK(vkAllocateCommandBuffers(d,&cb,&cmd));
    VkCommandBufferBeginInfo bi=INIT(COMMAND_BUFFER_BEGIN_INFO);
    VK(vkBeginCommandBuffer(cmd,&bi));
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
    vkCmdPushConstants(cmd,layout,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(address),&address);
    vkCmdDispatch(cmd,sz/4112,1,1);
    VkMemoryBarrier mb=INIT(MEMORY_BARRIER);
    mb.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT; mb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,NULL,0,NULL);
    VK(vkEndCommandBuffer(cmd));
    VkSubmitInfo si=INIT(SUBMIT_INFO); si.commandBufferCount=1; si.pCommandBuffers=&cmd;
    VK(vkQueueSubmit(queue,1,&si,VK_NULL_HANDLE)); VK(vkQueueWaitIdle(queue));
    FILE *file=fopen("answer.bin","wb"); CHECK(file && fwrite(map,1,sz,file)==(size_t)sz && !fclose(file));
    vkDestroyCommandPool(d,pool,NULL); vkDestroyPipeline(d,pipeline,NULL);
    vkDestroyPipelineLayout(d,layout,NULL); vkDestroyShaderModule(d,mod,NULL);
    vkUnmapMemory(d,memory); vkDestroyBuffer(d,buf,NULL); vkFreeMemory(d,memory,NULL);
    vkDestroyDevice(d,NULL); vkDestroyInstance(inst,NULL);
    return 0;
}
