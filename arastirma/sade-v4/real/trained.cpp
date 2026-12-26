// Linux test only. Reuse the repository's Vk allocation / stream helpers.
// Enable the additional device features required by the production RDNA2 graph.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <stdexcept>
#include <string>
struct Unsupported : std::runtime_error { using std::runtime_error::runtime_error; };
static VkResult trainedDevice(VkPhysicalDevice p,const VkDeviceCreateInfo* info,
                              const VkAllocationCallbacks* alloc,VkDevice* device)
{
    VkPhysicalDeviceWorkgroupMemoryExplicitLayoutFeaturesKHR w{
        VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_FEATURES_KHR};
    VkPhysicalDeviceVulkan11Features v11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES,&w};
    VkPhysicalDeviceVulkan12Features v12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES,&v11};
    VkPhysicalDeviceVulkan13Features v13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,&v12};
    VkPhysicalDeviceFeatures2 f{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,&v13};
    vkGetPhysicalDeviceFeatures2(p,&f);
    VkPhysicalDeviceSubgroupSizeControlProperties sg{
        VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SUBGROUP_SIZE_CONTROL_PROPERTIES};
    VkPhysicalDeviceProperties2 props{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,&sg};
    vkGetPhysicalDeviceProperties2(p,&props);
    const bool wave = v13.subgroupSizeControl && sg.minSubgroupSize <= 32 &&
                      sg.maxSubgroupSize >= 32 && (sg.requiredSubgroupSizeStages & VK_SHADER_STAGE_COMPUTE_BIT);
    std::printf("subgroup=%u..%u compute32=%d explicitLayout=%u/%u/%u FP16=%u storage8/16=%u/%u BDA=%u\n",
        sg.minSubgroupSize,sg.maxSubgroupSize,int(wave),w.workgroupMemoryExplicitLayout,
        w.workgroupMemoryExplicitLayout8BitAccess,w.workgroupMemoryExplicitLayout16BitAccess,
        v12.shaderFloat16,v12.storageBuffer8BitAccess,v11.storageBuffer16BitAccess,v12.bufferDeviceAddress);
    if (!wave || !w.workgroupMemoryExplicitLayout || !w.workgroupMemoryExplicitLayout8BitAccess ||
        !w.workgroupMemoryExplicitLayout16BitAccess || !v12.shaderFloat16 || !v12.storageBuffer8BitAccess ||
        !v11.storageBuffer16BitAccess || !v12.bufferDeviceAddress)
        throw Unsupported("Missing RDNA2 graph features");
    VkDeviceCreateInfo di=*info;
    const char* ext=VK_KHR_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_EXTENSION_NAME;
    di.pNext=&f;
    di.pEnabledFeatures=nullptr;
    di.enabledExtensionCount=1;
    di.ppEnabledExtensionNames=&ext;
    return vkCreateDevice(p,&di,alloc,device);
}
#define vkCreateDevice trainedDevice
#define main unused_reno216_main
#include "reno_gpu216_vk.cpp"
#undef main
#undef vkCreateDevice
#include "nr_runtime.hpp"
#include "nr_native_plan.hpp"
#include <fstream>

namespace {
constexpr unsigned side=320;
#include "wave32.h"
// A claimed subgroup width is insufficient. Verify a cross-lane operation as well.
void checkWave(Gpu& gpu)
{
    auto d=gpu.device;
    const VkDeviceSize bytes=32*4*sizeof(uint32_t);
    VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    b.size=bytes;
    b.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT;
    VkBuffer buf{};
    VK_OK(vkCreateBuffer(d,&b,nullptr,&buf));
    VkMemoryRequirements r{};
    vkGetBufferMemoryRequirements(d,buf,&r);
    VkMemoryAllocateFlagsInfo flags{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO};
    flags.flags=VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT;
    VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,&flags};
    ai.allocationSize=r.size;
    auto wanted=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    for(;ai.memoryTypeIndex<gpu.memory.memoryTypeCount;++ai.memoryTypeIndex)
        if((r.memoryTypeBits&(1u<<ai.memoryTypeIndex)) &&
            (gpu.memory.memoryTypes[ai.memoryTypeIndex].propertyFlags&wanted)==unsigned(wanted)) break;
    require(ai.memoryTypeIndex<gpu.memory.memoryTypeCount,"No coherent memory for wave probe");
    VkDeviceMemory mem{};
    VK_OK(vkAllocateMemory(d,&ai,nullptr,&mem));
    VK_OK(vkBindBufferMemory(d,buf,mem,0));
    VkBufferDeviceAddressInfo ad{VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO};
    ad.buffer=buf;
    const auto ptr=vkGetBufferDeviceAddress(d,&ad);
    void* mapped{};
    VK_OK(vkMapMemory(d,mem,0,bytes,0,&mapped));
    std::memset(mapped,0,bytes);
    VkShaderModuleCreateInfo m{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    m.pCode=mz_wave32;
    m.codeSize=sizeof(mz_wave32);
    VkShaderModule mod{};
    VK_OK(vkCreateShaderModule(d,&m,nullptr,&mod));
    VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(ptr)};
    VkPipelineLayoutCreateInfo li{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    li.pushConstantRangeCount=1;
    li.pPushConstantRanges=&pc;
    VkPipelineLayout pl{};
    VK_OK(vkCreatePipelineLayout(d,&li,nullptr,&pl));
    VkPipelineShaderStageRequiredSubgroupSizeCreateInfo req{
        VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO,nullptr,32};
    VkComputePipelineCreateInfo pi{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    pi.layout=pl;
    pi.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,&req};
    pi.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
    pi.stage.module=mod;
    pi.stage.pName="main";
    VkPipeline pipeline{};
    VK_OK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&pipeline));
    auto cmd=gpu.cmd;
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    VK_OK(vkBeginCommandBuffer(cmd,&begin));
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
    vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(ptr),&ptr);
    vkCmdDispatch(cmd,1,1,1);
    VkMemoryBarrier vis{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    vis.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT;
    vis.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,
                         1,&vis,0,nullptr,0,nullptr);
    VK_OK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount=1;
    submit.pCommandBuffers=&cmd;
    VK_OK(vkQueueSubmit(gpu.queue,1,&submit,VK_NULL_HANDLE));
    VK_OK(vkQueueWaitIdle(gpu.queue));
    auto data=static_cast<uint32_t*>(mapped);
    uint32_t mask=0;
    for(unsigned i=0;i<32;++i){
        auto v=data+i*4;
        if(v[0]==32 && v[1]==1 && v[2]<32 && v[3]==131-v[2]) mask|=1u<<v[2];
    }
    std::printf("measured subgroup=%u subgroups=%u shuffle-mask=%08x\n",data[0],data[1],mask);
    vkDestroyPipeline(d,pipeline,nullptr);
    vkDestroyPipelineLayout(d,pl,nullptr);
    vkDestroyShaderModule(d,mod,nullptr);
    vkUnmapMemory(d,mem);
    vkDestroyBuffer(d,buf,nullptr);
    vkFreeMemory(d,mem,nullptr);
    if(mask!=0xffffffffu) throw Unsupported("32-lane subgroup execution mismatch");
}
nr::ColourFrame upload(Frame& image)
{
    const auto cmd=image.gpu.cmd;
    VkBufferImageCopy c{};
    c.bufferRowLength=image.pitch/4;
    c.imageExtent={side,side,1};
    c.imageSubresource=layer;
    transition(cmd,image.image,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,
               all,0,transfer,VK_ACCESS_TRANSFER_WRITE_BIT);
    vkCmdCopyBufferToImage(cmd,image.staging,image.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&c);
    transition(cmd,image.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,
               transfer,VK_ACCESS_TRANSFER_WRITE_BIT,all,rw);
    nr::ColourFrame out{};
    out.image=image.image;
    out.format=image.format;
    out.width=out.height=side;
    out.usage=bridgeUsage;
    return out;
}
void finish(Frame& image)
{
    auto cmd=image.gpu.cmd;
    transition(cmd,image.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
               all,VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
    VkBufferImageCopy c{};
    c.bufferOffset=image.plane;
    c.bufferRowLength=image.pitch/4;
    c.imageExtent={side,side,1};
    c.imageSubresource=layer;
    vkCmdCopyImageToBuffer(cmd,image.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,image.staging,1,&c);
    VkMemoryBarrier vis{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    vis.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    vis.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd,transfer,VK_PIPELINE_STAGE_HOST_BIT,0,1,&vis,0,nullptr,0,nullptr);
    VK_OK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount=1;
    submit.pCommandBuffers=&cmd;
    VK_OK(vkQueueSubmit(image.gpu.queue,1,&submit,VK_NULL_HANDLE));
    VK_OK(vkQueueWaitIdle(image.gpu.queue)); // Testing only, no timing.
}
void run(Gpu& gpu,const char* root,const char* shaders,bool small,unsigned frames)
{
    nr::RuntimeConfig config;
    config.root=root;
    config.width=config.height=side;
    config.colour_format=VK_FORMAT_R16G16B16A16_SFLOAT;
    config.native_compose=config.motion_point=true;
    config.network=small?1:0;
    config.arch=nr::Arch::rdna2;
    config.max_passes=1;
    nr::TemporalConfig temporal;
    temporal.enable=true;
    nr::HostDevice host=gpu;
    host.arch=nr::Arch::rdna2;
    host.buffer_device_address=true;
    nr::Runtime rt(host,config,nr::ControlMaskConfig{},temporal);
    require(rt.network()==(small?nr::NetworkModel::SmallFp8:nr::NetworkModel::SilverAardwold) &&
            !rt.optimized() && !rt.small_fp8_optimized() && rt.network_note().empty() && rt.network_steps(),
            "Unexpected model or fallback: "+rt.network_note());
    std::printf("model=%s steps=%u extent=%ux%u\n",small?"Small":"Silver",rt.network_steps(),
                rt.model_width(),rt.model_height());
    StageConfig cfg{};
    cfg.shaders=shaders;
    cfg.width=cfg.height=cfg.nr_width=cfg.nr_height=side;
    Frame colour{gpu}, motion{gpu};
    cfg.frame_format=VK_FORMAT_R16G16_SFLOAT;
    motion.create(cfg,cfg.frame_format);
    cfg.frame_format=VK_FORMAT_R8G8B8A8_UNORM;
    colour.create(cfg,cfg.frame_format);
    auto& s=cfg.settings;
    s.passes_mode=true;
    s.passes=s.fast_interleaved_passes=s.fast_interleaved_preset=2;
    s.fast_method=0;
    const std::string strength=std::getenv("SADE_STRENGTH")?std::getenv("SADE_STRENGTH"):"3";
    require(strength=="1" || strength=="2" || strength=="3","SADE_STRENGTH must be 1, 2 or 3");
    s.fast_strength=std::stof(strength);
    std::printf("Sade V3 strength=%s\n",strength.c_str());
    s.fast_sade=3;
    Stage stage(gpu,cfg);
    unsigned histories=0;
    std::ofstream raw;
    if (auto path=std::getenv("SADE_RGBA")) {
        raw.exceptions(std::ios::failbit|std::ios::badbit);
        raw.open(path,std::ios::binary);
    }
    for(unsigned t=0;t<frames;++t){
        for(unsigned y=0;y<side;++y) for(unsigned x=0;x<side;++x){
            const bool stripe=x>=32+8*(t%28) && x<56+8*(t%28) && y>20 && y<300;
            auto p=colour.mapped+y*colour.pitch+4*x;
            p[0]=stripe?240:32+(x%32);
            p[1]=stripe?190:32+(y%32);
            p[2]=stripe?100:32+((x^y)%32);
            p[3]=255;
            uint16_t mv[2]={uint16_t(stripe && t%28 ? 0xc800 : 0),0}; // -8 pixels in FP16
            std::memcpy(motion.mapped+y*motion.pitch+4*x,mv,sizeof(mv));
        }
        VK_OK(vkResetCommandBuffer(gpu.cmd,0));
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        VK_OK(vkBeginCommandBuffer(gpu.cmd,&begin));
        StageFrame f{};
        f.reset=t%28==0;
        f.output=f.colour=upload(colour);
        f.fast_motion_available=true;
        f.motion=upload(motion);
        f.motion_scale_x=f.motion_scale_y=1.f/side;
        unsigned calls=0,dispatches=0;
        Stage::Network net=[&](uint32_t pass,const auto& p,const auto& n,bool reset){
            const auto nm=stage.network_motion();
            nr::EngineFrame e{};
            e.colour=p;
            e.target=n;
            e.feature=pass+1;
            e.reset=reset;
            e.motion=nm.use?nm.motion:f.motion;
            e.motion_texture_width=e.motion.width;
            e.motion_texture_height=e.motion.height;
            e.motion_scale_x=e.motion_scale_y=nm.use?1.f:1.f/side;
            if(nm.history.image) e.history=nm.history;
            nr::Controls controls{};
            if(nm.raw) controls.intensity=1.f;
            rt.set_style_grade(!nm.raw);
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            require(result.frame.network_dispatches>0,"No graph dispatch");
            dispatches+=result.frame.network_dispatches;
            histories+=result.history_consumed;
            ++calls;
        };
        stage.record(gpu.cmd,f,net);
        require(stage.sade_active()==3 && calls==(f.reset?2u:1u),"Requested Sade version inactive or call count changed");
        finish(colour);
        unsigned changed=0,minimum=255,maximum=0;
        for(unsigned y=0;y<side;++y){
            auto row=colour.mapped+colour.plane+y*colour.pitch;
            for(unsigned x=0;x<side;++x){
                auto p=row+x*4;
                require(p[3]==255,"Alpha mismatch");
                changed+=std::memcmp(p,p-colour.plane,3)!=0;
                minimum=std::min(minimum,unsigned(p[0]));
                maximum=std::max(maximum,unsigned(p[0]));
            }
            if(raw.is_open()) raw.write(reinterpret_cast<const char*>(row),side*4);
        }
        std::printf("frame=%u calls=%u dispatches=%u cumulative_history=%u changed=%u R=%u..%u\n",
                    t,calls,dispatches,histories,changed,minimum,maximum);
        require(changed && maximum>minimum,"Empty or bypassed frame");
    }
    if(raw.is_open()) raw.close();
    require(histories>0,"No temporal history consumed");
}
}
int main(int argc,char** argv)
try {
    const bool probe=argc==2 && std::string(argv[1])=="--probe";
    require(probe || (argc==5 && (std::string(argv[3])=="small" || std::string(argv[3])=="silver")),
            "trained --probe | ROOT RENODX_DIR small|silver FRAMES");
    Gpu gpu;
    try { gpu.open(false); }
    catch(const std::exception& e){ throw Unsupported(e.what()); }
    checkWave(gpu);
    if(probe) return 0;
    const auto count=std::stoul(argv[4]);
    require(count>=4 && count<=10000,"Expected 4..10000 frames");
    run(gpu,argv[1],argv[2],std::string(argv[3])=="small",count);
    std::puts("TRAINED_SMOKE_PASS");
    return 0;
}
catch(const Unsupported& e){ std::fprintf(stderr,"UNSUPPORTED: %s\n",e.what()); return 77; }
catch(const std::exception& e){ std::fprintf(stderr,"FAIL: %s\n",e.what()); return 1; }
